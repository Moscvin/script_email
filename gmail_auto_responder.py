#!/usr/bin/env python3
"""
Gmail Auto-Responder with AI Negotiator
Monitors Gmail inbox and responds automatically using Dan's negotiation style
"""

import os
import csv
import re
import base64
import time
from pathlib import Path
from datetime import datetime
import requests
from email.mime.text import MIMEText
from dotenv import load_dotenv

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# Load environment variables from .env file
load_dotenv()

# Gemini Configuration
GEMINI_API_KEYS = {
    "key1": os.getenv("GEMINI_API_KEY1"),
    "key2": os.getenv("GEMINI_API_KEY2")
}

GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"

# Gmail OAuth Tokens (loaded from .env)
GMAIL_ACCESS_TOKEN = os.getenv("GMAIL_ACCESS_TOKEN")
GMAIL_REFRESH_TOKEN = os.getenv("GMAIL_REFRESH_TOKEN")

# Configuration
LOADS_CSV = "AB LOADS - AB LOADS.csv"
TODAY = "2/11/2026"
PROCESSED_EMAILS_FILE = "processed_emails.txt"

def get_gmail_service():
    """Create Gmail API service with OAuth credentials"""
    creds = Credentials(
        token=GMAIL_ACCESS_TOKEN,
        refresh_token=GMAIL_REFRESH_TOKEN,
        token_uri="https://oauth2.googleapis.com/token",
        client_id="YOUR_CLIENT_ID",  # Optional - nu e necesar pentru refresh
        client_secret="YOUR_CLIENT_SECRET"
    )
    
    try:
        service = build('gmail', 'v1', credentials=creds)
        return service
    except Exception as e:
        print(f"Error creating Gmail service: {e}")
        return None

def load_processed_emails():
    """Load list of already processed email IDs"""
    if os.path.exists(PROCESSED_EMAILS_FILE):
        with open(PROCESSED_EMAILS_FILE, 'r') as f:
            return set(line.strip() for line in f)
    return set()

def save_processed_email(email_id):
    """Save email ID as processed"""
    with open(PROCESSED_EMAILS_FILE, 'a') as f:
        f.write(f"{email_id}\n")

def get_unread_load_inquiries(service):
    """Get unread emails that look like load inquiries"""
    try:
        # Search for unread emails
        results = service.users().messages().list(
            userId='me',
            q='is:unread',
            maxResults=10
        ).execute()
        
        messages = results.get('messages', [])
        
        if not messages:
            return []
        
        processed_ids = load_processed_emails()
        
        inquiries = []
        for msg in messages:
            msg_id = msg['id']
            
            if msg_id in processed_ids:
                continue
            
            # Get full message
            message = service.users().messages().get(
                userId='me',
                id=msg_id,
                format='full'
            ).execute()
            
            # Extract details
            headers = message['payload']['headers']
            subject = next((h['value'] for h in headers if h['name'] == 'Subject'), '')
            from_email = next((h['value'] for h in headers if h['name'] == 'From'), '')
            
            # Get body
            body = ''
            if 'parts' in message['payload']:
                for part in message['payload']['parts']:
                    if part['mimeType'] == 'text/plain':
                        body = base64.urlsafe_b64decode(part['body']['data']).decode('utf-8')
                        break
            else:
                if 'data' in message['payload']['body']:
                    body = base64.urlsafe_b64decode(message['payload']['body']['data']).decode('utf-8')
            
            # Check if it's a load inquiry
            keywords = ['load', 'pickup', 'delivery', 'rate', 'pu#', 'del#']
            if any(kw in body.lower() or kw in subject.lower() for kw in keywords):
                inquiries.append({
                    'id': msg_id,
                    'from': from_email,
                    'subject': subject,
                    'body': body,
                    'thread_id': message['threadId']
                })
        
        return inquiries
    
    except HttpError as error:
        print(f"Gmail API error: {error}")
        return []

def extract_route_from_email(text):
    """Extract pickup and dropoff from email text"""
    text_upper = text.upper()
    
    pickup = None
    dropoff = None
    
    # Pattern 1: PU# CITY, STATE
    pu_match = re.search(r'PU[#:\s]+([A-Z\s]+,\s*[A-Z]{2})', text_upper)
    if pu_match:
        pickup = pu_match.group(1).strip()
    
    # Pattern 2: DEL# CITY, STATE
    del_match = re.search(r'DEL[#:\s]+([A-Z\s]+,\s*[A-Z]{2})', text_upper)
    if del_match:
        dropoff = del_match.group(1).strip()
    
    # Pattern 3: "from X to Y" or "X to Y"
    if not pickup or not dropoff:
        route_match = re.search(r'(?:from\s+)?([A-Z\s]+,\s*[A-Z]{2})\s+to\s+([A-Z\s]+,\s*[A-Z]{2})', text_upper)
        if route_match:
            pickup = route_match.group(1).strip()
            dropoff = route_match.group(2).strip()
    
    return pickup, dropoff

def extract_carrier_rate(text):
    """Extract rate if carrier mentioned it"""
    rate_match = re.search(r'\$?(\d+)', text)
    if rate_match:
        return int(rate_match.group(1))
    return None

def find_matching_load(pickup, dropoff):
    """Find load from CSV matching route"""
    if not pickup or not dropoff:
        return None
    
    try:
        with open(LOADS_CSV, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) >= 7 and row[0] == TODAY:
                    csv_pickup = row[2].upper()
                    csv_dropoff = row[3].upper()
                    
                    pickup_match = all(term in csv_pickup for term in pickup.split(',')[0].split())
                    dropoff_match = all(term in csv_dropoff for term in dropoff.split(',')[0].split())
                    
                    if pickup_match and dropoff_match:
                        return {
                            'pickup': row[2],
                            'dropoff': row[3],
                            'broker': row[4],
                            'ref': row[5],
                            'rate': row[6],
                            'status': row[7] if len(row) > 7 else '',
                            'type': row[1]
                        }
    except Exception as e:
        print(f"Error finding load: {e}")
    
    return None

def generate_dan_response(inquiry_text, load, carrier_rate=None):
    """Generate Dan-style response using Gemini with FLEXIBLE negotiation"""
    
    budget = int(load['rate']) if load['rate'].isdigit() else 0
    is_hot = load.get('status', '') == 'HOT'
    max_acceptable = int(budget * 1.15)  # Dan could go up to 15% over for good loads
    
    # FLEXIBLE NEGOTIATION STRATEGY
    if not carrier_rate:
        situation = "FIRST_CONTACT"
        strategy = "Provide details and ask 'Rate ?'"
    
    elif carrier_rate <= budget:
        situation = "ACCEPT"
        strategy = f"Accept immediately: 'Ok lets go ${carrier_rate}'"
    
    elif carrier_rate <= max_acceptable:
        # Within flexible range - consider middle ground
        diff_percent = ((carrier_rate - budget) / budget) * 100
        middle = int((budget + carrier_rate) / 2)
        
        if is_hot and diff_percent <= 15:
            situation = "STRATEGIC_FLEXIBILITY"
            strategy = f"HOT load - meet halfway: 'Meet in middle at ${middle}?'"
        elif diff_percent <= 10:
            situation = "FLEXIBLE_COUNTER"
            strategy = f"Close enough - negotiate: '{middle}$ and we're good'"
        else:
            situation = "FIRM_COUNTER"
            strategy = f"Counter firm: '{budget}$ and load is yours'"
    
    else:
        # Too expensive
        situation = "TOO_HIGH"
        strategy = f"Reject: 'Can't go above {budget}$. That's my max.'"
    
    prompt = f"""You are Dan BvB Freight (Dan Rogers, Logistics Manager). Respond EXACTLY like Dan.

REAL NEGOTIATION PATTERNS (Dan was STRATEGIC, not rigid!):

Pattern 1 - Flexible (when close):
Carrier: "$850?"
Dan: "700$ and load is yours"
Carrier: "$800 final"
Dan: "Meet in middle at 775$ let's go"  ← FLEXIBLE when close

Pattern 2 - Firm (when too far):
Carrier: "$2100?"
Dan: "1900$ and load is yours"
Carrier: "$2000 and gtg"
Dan: "Stuck at 1900$"  ← FIRM when gap is big

Pattern 3 - Strategic HOT load:
Carrier: "$1200?"
Dan: "1100$ and load is yours"
Carrier: "$1150 and I'll cover it"
Dan: "Ok 1150$ - need it covered"  ← Accepts for urgent loads

CURRENT LOAD:
{load['pickup']}
{load['dropoff']}
Type: {load['type']}
Status: {'🔥 HOT - URGENT' if is_hot else 'Regular'}
Target Budget: ${budget}
Maximum Acceptable: ${max_acceptable}

CARRIER'S INQUIRY:
{inquiry_text}

Carrier's Rate: ${carrier_rate if carrier_rate else 'Not mentioned'}

SITUATION: {situation}
STRATEGY: {strategy}

DAN'S NEGOTIATION RULES:
1. If carrier ≤ ${budget} → Accept immediately
2. If carrier ${budget}-${max_acceptable} → Try meeting in middle
3. If HOT load and within range → Be flexible
4. If > ${max_acceptable} → Stay firm or reject

FORMAT (4 lines max):
Line 1: PICKUP TIME
Line 2: DROPOFF TIME  
Line 3: Type/commodity Weight
Line 4: Rate negotiation

PHRASES (use appropriately):
- "Rate ?"  
- "{budget}$ and load is yours"
- "Meet in middle at $[amount]?"
- "[amount]$ and we're good"
- "Ok lets go $[amount]"
- "Stuck at [amount]$" (only when firm)

RESPOND AS DAN (SHORT):"""
    
    api_key = GEMINI_API_KEYS["key2"]
    
    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.6,
            "maxOutputTokens": 400,
        }
    }
    
    try:
        url = f"{GEMINI_API_URL}?key={api_key}"
        response = requests.post(url, json=payload, headers=headers, timeout=15)
        
        if response.status_code == 200:
            result = response.json()
            if 'candidates' in result and len(result['candidates']) > 0:
                return result['candidates'][0]['content']['parts'][0]['text'].strip()
    except Exception as e:
        print(f"Gemini API error: {e}")
    
    return None

def send_email_reply(service, to_email, subject, body, thread_id):
    """Send email reply through Gmail"""
    try:
        # Add signature
        full_body = f"{body}\n\n--\n\nBest regards,\n\nDan Rogers | Logistics Manager\n\nD: (425-440-0305)\n\nMC - 1164350\n160 NW GILMAN BLVD STE 243 ISSAQUAH, WA 98027"
        
        message = MIMEText(full_body)
        message['to'] = to_email
        message['subject'] = f"Re: {subject}"
        
        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')
        
        send_message = service.users().messages().send(
            userId='me',
            body={
                'raw': raw_message,
                'threadId': thread_id
            }
        ).execute()
        
        print(f"  ✓ Sent reply to {to_email}")
        return True
    
    except HttpError as error:
        print(f"  ✗ Error sending email: {error}")
        return False

def process_inquiries():
    """Main processing loop"""
    
    print("\n" + "=" * 80)
    print("        GMAIL AUTO-RESPONDER - AI FREIGHT NEGOTIATOR")
    print("=" * 80)
    print(f"Date: {TODAY}")
    print(f"Monitoring: dan@bvbfreight.com")
    print("=" * 80 + "\n")
    
    service = get_gmail_service()
    
    if not service:
        print("✗ Failed to connect to Gmail")
        return
    
    print("✓ Connected to Gmail\n")
    
    while True:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Checking for new inquiries...")
        
        inquiries = get_unread_load_inquiries(service)
        
        if inquiries:
            print(f"  Found {len(inquiries)} new inquiry(ies)")
            
            for inquiry in inquiries:
                print(f"\n  Processing: {inquiry['subject']}")
                print(f"  From: {inquiry['from']}")
                
                # Extract route
                pickup, dropoff = extract_route_from_email(inquiry['body'])
                
                if not pickup or not dropoff:
                    print(f"  ✗ Could not extract route from email")
                    save_processed_email(inquiry['id'])
                    continue
                
                print(f"  Route: {pickup} -> {dropoff}")
                
                # Find matching load
                load = find_matching_load(pickup, dropoff)
                
                if not load:
                    print(f"  ✗ No matching load in database")
                    save_processed_email(inquiry['id'])
                    continue
                
                print(f"  ✓ Found load! Rate: ${load['rate']}")
                
                # Extract carrier rate if mentioned
                carrier_rate = extract_carrier_rate(inquiry['body'])
                if carrier_rate:
                    print(f"  Carrier rate: ${carrier_rate}")
                
                # Generate response
                print(f"  Generating Dan's response...")
                response = generate_dan_response(inquiry['body'], load, carrier_rate)
                
                if not response:
                    print(f"  ✗ Failed to generate response")
                    continue
                
                print(f"  Response:")
                for line in response.split('\n'):
                    print(f"    {line}")
                
                # Send reply
                success = send_email_reply(
                    service,
                    inquiry['from'],
                    inquiry['subject'],
                    response,
                    inquiry['thread_id']
                )
                
                if success:
                    save_processed_email(inquiry['id'])
                    print(f"  ✓ Email processed successfully!\n")
                else:
                    print(f"  ✗ Failed to send reply\n")
        
        else:
            print("  No new inquiries")
        
        print(f"\n  Waiting 30 seconds before next check...")
        time.sleep(30)

if __name__ == '__main__':
    try:
        process_inquiries()
    except KeyboardInterrupt:
        print("\n\nStopping auto-responder... Goodbye!")
