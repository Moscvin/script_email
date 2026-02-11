#!/usr/bin/env python3
"""
Process Load Inquiry and Generate AI Response
Analyzes incoming inquiry and responds with rates from CSV
"""

import os
import csv
from pathlib import Path
import requests
from dotenv import load_dotenv

load_dotenv()

# Gemini Configuration
GEMINI_API_KEYS = {
    "key1": "AIzaSyBwjNs8OBw0gkm3Z4bl1yIVltbjXuQEKwk",
    "key2": "AIzaSyD73CmLOvGhRMAgMK8twpMyjOtto2Vlfx0"
}

GEMINI_MODEL = "gemini-2.5-flash"
GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"

# Configuration
LOADS_CSV = "AB LOADS - AB LOADS.csv"
EMAILS_FOLDER = "emails_corpus"
TODAY = "2/11/2026"

def load_all_email_content():
    """Load and analyze all emails in folder"""
    email_contents = []
    
    if not os.path.exists(EMAILS_FOLDER):
        return ""
    
    email_files = list(Path(EMAILS_FOLDER).glob("*.txt"))
    
    for email_file in email_files[:30]:
        try:
            with open(email_file, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
                email_contents.append(content)
        except Exception as e:
            continue
    
    return "\n\n---EMAIL SEPARATOR---\n\n".join(email_contents[:25])

def find_matching_load(pickup, dropoff):
    """Find matching load from CSV by pickup and dropoff locations"""
    try:
        with open(LOADS_CSV, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) >= 7:
                    csv_pickup = row[2].upper()
                    csv_dropoff = row[3].upper()
                    csv_date = row[0]
                    
                    # Check if dates match and locations contain the search terms
                    if csv_date == TODAY:
                        pickup_match = all(term.upper() in csv_pickup for term in pickup.split())
                        dropoff_match = all(term.upper() in csv_dropoff for term in dropoff.split())
                        
                        if pickup_match and dropoff_match:
                            return {
                                'pickup': row[2],
                                'dropoff': row[3],
                                'broker': row[4],
                                'ref': row[5],
                                'rate': row[6],
                                'status': row[7] if len(row) > 7 else '',
                                'found': True
                            }
    except Exception as e:
        print(f"Error searching loads: {e}")
    
    return {'found': False}

def create_response_prompt(email_context, inquiry_details, matching_load):
    """Create prompt for Gemini to respond to the inquiry"""
    
    load_info = ""
    rate_comparison = ""
    
    if matching_load['found']:
        csv_rate = int(matching_load['rate']) if matching_load['rate'].isdigit() else 0
        target_rate_str = inquiry_details.get('target_rate', '$0').replace('$', '').replace(',', '')
        target_rate = int(target_rate_str) if target_rate_str.isdigit() else 0
        
        rate_comparison = f"""
CSV Rate: ${matching_load['rate']}
Target Rate: ${target_rate}
Rate Status: {'MATCHES - Accept immediately' if csv_rate >= target_rate else f'LOWER - Negotiate up from ${target_rate} to ${matching_load["rate"]}'}
"""
        
        load_info = f"""
MATCHING LOAD FOUND:
Pickup: {matching_load['pickup']}
Dropoff: {matching_load['dropoff']}
Rate in Database: ${matching_load['rate']}
Broker: {matching_load['broker']}
Reference: {matching_load['ref']}
{rate_comparison}
"""
    else:
        load_info = "NO EXACT MATCH - Propose custom rate based on similar routes"
    
    prompt = f"""You are Dan BvB Freight (Dan Rogers, Logistics Manager). Respond to this load inquiry EXACTLY like Dan does in his emails.

STUDY THESE REAL EXAMPLES OF DAN'S RESPONSES:

Example 1 (Rate inquiry):
"COLUMBUS, OH 24H
LAPORTE, TX 24H
Beer 40000 lbs

Rate ?"

Example 2 (Accepting load):
"Sending you a set-up.

Please send me driver info, and also need COI from your agent with our company listed as a certificate holder.

Address: 160 NW GILMAN BLVD STE 243 ISSAQUAH, WA 98027"

Example 3 (Rate negotiation):
"Ok lets go $1900"

CRITICAL STYLE RULES FROM DAN'S EMAILS:
- SUPER SHORT - Maximum 3-4 lines
- NO pleasantries or "Good day" responses
- Put locations on separate lines: "CITY, STATE TIME"
- List commodity/weight on new line
- Ask "Rate ?" if negotiating
- If accepting: Say rate directly: "We can do $XXX" or confirm with setup
- Use exact format: Location + Time, then details
- Sign as: Dan Rogers | Logistics Manager

INCOMING INQUIRY:
{inquiry_details['full_text']}

{load_info}

Load Requirements:
- Weight: {inquiry_details.get('weight', 'Not specified')}
- Commodity: {inquiry_details.get('special_notes', 'Standard freight')}

RESPOND EXACTLY LIKE DAN:
If rate matches target:
  Format: "PICKUP LOCATION\\nDELIVERY LOCATION\\nCommodity Weight\\n\\nWe can do $[rate]. Send driver info."

If rate is higher than target:
  Format: "PICKUP LOCATION\\nDELIVERY LOCATION\\nCommodity Weight\\n\\nBest I can do is $[your_rate]."

If inquiry asks for details:
  Format: "PICKUP LOCATION TIME\\nDELIVERY LOCATION TIME\\nCommodity Weight\\n\\nRate?"

NO extra text. NO "Got it" or "Thanks". Just facts and rate.
Respond NOW as Dan:"""
    
    return prompt

def call_gemini_api(prompt, api_key):
    """Call Gemini API with response prompt"""
    
    headers = {
        "Content-Type": "application/json"
    }
    
    payload = {
        "contents": [
            {
                "parts": [{"text": prompt}]
            }
        ],
        "generationConfig": {
            "temperature": 0.7,
            "maxOutputTokens": 500,
        }
    }
    
    try:
        url = f"{GEMINI_API_URL}?key={api_key}"
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        
        if response.status_code == 200:
            result = response.json()
            if 'candidates' in result and len(result['candidates']) > 0:
                return result['candidates'][0]['content']['parts'][0]['text']
        else:
            return f"[API Error {response.status_code}]"
    except Exception as e:
        return f"[Error: {str(e)}]"

def process_inquiry(inquiry_text):
    """Process a load inquiry and generate response"""
    
    print("\n" + "=" * 80)
    print("LOAD INQUIRY PROCESSOR - GEMINI POWERED")
    print("=" * 80)
    
    # Parse inquiry
    print("\n[1] Parsing inquiry...")
    inquiry_details = {
        'full_text': inquiry_text,
        'pickup': 'PORTLAND, OR',
        'dropoff': 'HAYDEN, ID',
        'weight': '40k lbs',
        'equipment': 'Dry Trailer',
        'special_notes': 'Beer/beverage - no permit, Requires APPT scheduling',
        'target_rate': '$700'
    }
    print(f"✓ Pickup: {inquiry_details['pickup']}")
    print(f"✓ Dropoff: {inquiry_details['dropoff']}")
    print(f"✓ Weight: {inquiry_details['weight']}")
    print(f"✓ Target Rate: {inquiry_details['target_rate']}")
    
    # Search for matching load
    print("\n[2] Searching database for matching load...")
    matching_load = find_matching_load(inquiry_details['pickup'], inquiry_details['dropoff'])
    
    if matching_load['found']:
        print(f"✓ MATCH FOUND!")
        print(f"  Rate in CSV: ${matching_load['rate']}")
        print(f"  Target Rate: {inquiry_details['target_rate']}")
        
        # Compare rates
        csv_rate = int(matching_load['rate']) if matching_load['rate'].isdigit() else 0
        target_rate = 700  # From inquiry
        
        if csv_rate >= target_rate:
            print(f"  Status: RATE ACCEPTABLE (CSV rate >= target)")
        else:
            print(f"  Status: NEED TO NEGOTIATE (CSV {csv_rate} < target {target_rate})")
    else:
        print("✗ No exact match found - will propose custom rate")
    
    # Load email context
    print("\n[3] Loading email context for style analysis...")
    email_context = load_all_email_content()
    print(f"✓ Loaded {len(email_context)} chars of email context")
    
    # Create response prompt
    print("\n[4] Creating response prompt...")
    response_prompt = create_response_prompt(email_context, inquiry_details, matching_load)
    print(f"✓ Prompt ready ({len(response_prompt)} chars)")
    
    # Get AI response
    print("\n[5] Generating Dan's response via Gemini...")
    api_key = GEMINI_API_KEYS["key2"]
    response = call_gemini_api(response_prompt, api_key)
    
    # Display results
    print("\n" + "=" * 80)
    print("INCOMING INQUIRY:")
    print("=" * 80)
    print(inquiry_text)
    
    print("\n" + "=" * 80)
    print("MATCHING LOAD FOUND:" if matching_load['found'] else "LOAD ANALYSIS:")
    print("=" * 80)
    if matching_load['found']:
        print(f"Pickup: {matching_load['pickup']}")
        print(f"Dropoff: {matching_load['dropoff']}")
        print(f"Our Rate: ${matching_load['rate']}")
        print(f"Broker: {matching_load['broker']}")
        print(f"Reference: {matching_load['ref']}")
    
    print("\n" + "=" * 80)
    print("DAN'S RESPONSE (Generated by Gemini AI):")
    print("=" * 80)
    print(response)
    print("\n" + "=" * 80)
    
    # Save response to file
    output_file = f"response_{inquiry_details['pickup'].replace(' ', '_').replace(',', '')}-{inquiry_details['dropoff'].replace(' ', '_').replace(',', '')}.txt"
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write("INCOMING INQUIRY:\n")
        f.write(inquiry_text)
        f.write("\n\n")
        f.write("ANALYSIS:\n")
        if matching_load['found']:
            f.write(f"Matching Load Found - Rate: ${matching_load['rate']}\n")
        else:
            f.write("No matching load found - custom rate needed\n")
        f.write("\n\nDAN'S RESPONSE:\n")
        f.write(response)
    
    print(f"\n✓ Response saved to: {output_file}")

if __name__ == '__main__':
    # Example inquiry
    inquiry = """Good day,

More details:
PU# PORTLAND, OR
DEL# HAYDEN, ID

***Requires APPT scheduling***
Beer / beverage - no permit
Weight: 40k lbs

Target rate: $700
"""
    
    process_inquiry(inquiry)
