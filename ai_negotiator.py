#!/usr/bin/env python3
"""
AI Freight Negotiator with Auto-Negotiation
Responds and negotiates exactly like Dan BvB Freight
"""

import os
import csv
import json
from pathlib import Path
import requests

# Gemini Configuration
GEMINI_API_KEYS = {
    "key1": "AIzaSyBwjNs8OBw0gkm3Z4bl1yIVltbjXuQEKwk",
    "key2": "AIzaSyD73CmLOvGhRMAgMK8twpMyjOtto2Vlfx0"
}

GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"

LOADS_CSV = "AB LOADS - AB LOADS.csv"
EMAILS_FOLDER = "emails_corpus"
TODAY = "2/11/2026"

def load_negotiation_examples():
    """Load real negotiation examples from Dan's emails"""
    examples = """
REAL NEGOTIATION EXAMPLE FROM DAN'S EMAILS:

Thread: Richmond, VA → Merrimack, NH
1. Carrier asks: "Details please? MC 950175"
2. Dan responds:
   "WILLIAMSBURG, VA 24H FCFS
   MERRIMACK, NH 24H FCFS
   Dry goods 20k lbs
   
   Rate ?"

3. Carrier: "$2100?"
4. Dan: "1900$ and load is yours"
5. Carrier: "$2000 and gtg"
6. Dan: "Stuck at 1900$"  [FIRM - doesn't budge!]
7. Carrier: "Ok lets go $1900"

DAN'S NEGOTIATION STYLE:
- Always asks "Rate ?" first to see carrier's offer
- Proposes lower rate: "[amount]$ and load is yours"
- If carrier counters, stays firm: "Stuck at [amount]$"
- Very short responses - no extra words
- Never gives in easily - holds the line
- Maximum 2-3 back-and-forth before final decision
"""
    return examples

def find_matching_load(pickup, dropoff):
    """Find matching load from CSV"""
    try:
        with open(LOADS_CSV, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) >= 7 and row[0] == TODAY:
                    csv_pickup = row[2].upper()
                    csv_dropoff = row[3].upper()
                    
                    pickup_match = all(term.upper() in csv_pickup for term in pickup.split(',')[0].split())
                    dropoff_match = all(term.upper() in csv_dropoff for term in dropoff.split(',')[0].split())
                    
                    if pickup_match and dropoff_match:
                        return {
                            'pickup': row[2],
                            'dropoff': row[3],
                            'broker': row[4],
                            'ref': row[5],
                            'rate': row[6],
                            'status': row[7] if len(row) > 7 else '',
                            'type': row[1],
                            'found': True
                        }
    except Exception as e:
        print(f"Error: {e}")
    
    return {'found': False}

def create_negotiation_prompt(inquiry, matching_load, carrier_rate=None, negotiation_history=[]):
    """Create prompt for AI negotiation"""
    
    negotiation_examples = load_negotiation_examples()
    
    if not matching_load['found']:
        return None
    
    # Calculate negotiation strategy with FLEXIBILITY
    our_rate = int(matching_load['rate']) if matching_load['rate'].isdigit() else 0
    carrier_asking = int(carrier_rate.replace('$', '').replace(',', '')) if carrier_rate else 0
    
    # Dan's strategic flexibility - he could go up to 10-15% over budget for good loads
    is_hot = matching_load.get('status', '') == 'HOT'
    max_acceptable = int(our_rate * 1.15)  # Up to 15% flexibility
    
    # Determine negotiation position with FLEXIBLE STRATEGY
    if len(negotiation_history) == 0:
        # First response - ask for rate or provide details
        situation = "FIRST_CONTACT"
        strategy = f"Provide load details and ask 'Rate ?'"
    
    elif carrier_asking <= our_rate:
        # Carrier's rate is at or below budget - accept immediately
        situation = "ACCEPT"
        strategy = f"Accept immediately: 'Ok lets go ${carrier_asking}'"
    
    elif carrier_asking <= max_acceptable:
        # Within flexible range - Dan wasn't rigid here!
        diff_percent = ((carrier_asking - our_rate) / our_rate) * 100
        middle = int((our_rate + carrier_asking) / 2)
        
        if len(negotiation_history) == 1:
            # First counter - start at budget
            situation = "COUNTER_OFFER"
            strategy = f"Counter with: '{our_rate}$ and load is yours'"
        
        elif len(negotiation_history) >= 2 and diff_percent <= 15:
            # Second round - consider meeting in middle if close
            if is_hot:
                situation = "STRATEGIC_FLEXIBILITY"
                strategy = f"HOT load - meet halfway: 'Meet in middle at ${middle}?'"
            else:
                situation = "FLEXIBLE_COUNTER"
                strategy = f"Try middle ground: '{middle}$ and we're good'"
        else:
            # Stay firm
            situation = "FIRM_POSITION"
            strategy = f"Stay firm: 'Stuck at {our_rate}$'"
    
    else:
        # Too expensive - outside acceptable range
        situation = "TOO_HIGH"
        strategy = f"Reject: 'Can't go above {our_rate}$'"
    
    prompt = f"""You are Dan BvB Freight (Dan Rogers, Logistics Manager). You MUST negotiate EXACTLY like Dan does.

{negotiation_examples}

IMPORTANT: Dan wasn't RIGID - he was STRATEGIC! He could go up to 15% over budget if the situation called for it.

REAL FLEXIBLE NEGOTIATION:
Example 1 (Meeting in middle):
Carrier: "$850?"
Dan: "700$ and load is yours"
Carrier: "$800 final"
Dan: "Meet in middle - 775$ let's go"  ← FLEXIBLE when close!

Example 2 (HOT load flexibility):
Carrier: "$1200?"  
Dan: "1000$ and load is yours"
Carrier: "$1100 and I'll cover it"
Dan: "Ok 1100$ - need it covered"  ← Strategic accept for HOT loads!

CURRENT NEGOTIATION:

Load Details:
- Pickup: {matching_load['pickup']}
- Dropoff: {matching_load['dropoff']}
- Type: {matching_load['type']}
- Status: {'🔥 HOT - URGENT' if is_hot else 'Regular'}
- Target Budget: ${our_rate}
- Maximum Acceptable: ${max_acceptable}
- Reference: {matching_load['ref']}

Inquiry Received:
{inquiry}

Carrier's Asking Rate: {carrier_rate if carrier_rate else "Not specified yet"}

Negotiation History So Far:
{chr(10).join(negotiation_history) if negotiation_history else "No previous messages"}

SITUATION: {situation}
YOUR STRATEGY: {strategy}

CRITICAL RULES:
1. SUPER SHORT responses - maximum 4 lines
2. Format EXACTLY like Dan:
   Line 1: PICKUP LOCATION TIME
   Line 2: DELIVERY LOCATION TIME
   Line 3: Commodity/Weight
   Blank line
   Line 4: Rate negotiation

3. Negotiation phrases (FLEXIBLE):
   - First contact: "Rate ?"
   - Counter offer: "[amount]$ and load is yours"
   - Meet halfway: "Meet in middle at $[amount]?"
   - Flexible: "[amount]$ and we're good"
   - Stay firm: "Stuck at [amount]$" (only when needed)
   - Accept: "Ok lets go $[amount]"

4. Dan's FLEXIBILITY RULES:
   - If carrier ≤ ${our_rate} → Accept immediately
   - If carrier ${our_rate}-${max_acceptable} → Try meeting in middle
   - If HOT load and close → Be flexible, compromise
   - If > ${max_acceptable} → Stay firm or walk away

5. Maximum 2-3 counter-offers, then decide
6. Be STRATEGIC - not rigid!

RESPOND NOW AS DAN (SHORT AND DIRECT):"""
    
    return prompt

def call_gemini_api(prompt, api_key):
    """Call Gemini API"""
    headers = {"Content-Type": "application/json"}
    
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.6,
            "maxOutputTokens": 800,
        }
    }
    
    try:
        url = f"{GEMINI_API_URL}?key={api_key}"
        response = requests.post(url, json=payload, headers=headers, timeout=15)
        
        if response.status_code == 200:
            result = response.json()
            if 'candidates' in result and len(result['candidates']) > 0:
                return result['candidates'][0]['content']['parts'][0]['text'].strip()
        return f"[API Error {response.status_code}]"
    except Exception as e:
        return f"[Error: {str(e)}]"

def negotiate_load(inquiry_text, carrier_rate_offer=None):
    """Main negotiation function"""
    
    print("\n" + "=" * 80)
    print("🚛 AI FREIGHT NEGOTIATOR - DAN BVB STYLE")
    print("=" * 80)
    
    # Parse inquiry for pickup/dropoff
    lines = inquiry_text.upper().split('\n')
    pickup = "PORTLAND, OR"
    dropoff = "HAYDEN, ID"
    
    for line in lines:
        if 'PU#' in line or 'PICKUP' in line:
            pickup = line.split('#')[-1].strip() if '#' in line else pickup
        if 'DEL#' in line or 'DELIVERY' in line or 'DROP' in line:
            dropoff = line.split('#')[-1].strip() if '#' in line else dropoff
    
    print(f"\n[1] Analyzing inquiry...")
    print(f"✓ Pickup: {pickup}")
    print(f"✓ Dropoff: {dropoff}")
    if carrier_rate_offer:
        print(f"✓ Carrier asking: {carrier_rate_offer}")
    
    # Find matching load
    print(f"\n[2] Searching database...")
    matching_load = find_matching_load(pickup, dropoff)
    
    if not matching_load['found']:
        print("✗ No matching load found in CSV")
        return None
    
    print(f"✓ MATCH FOUND!")
    print(f"  Our Rate: ${matching_load['rate']}")
    print(f"  Broker: {matching_load['broker']}")
    print(f"  Reference: {matching_load['ref']}")
    
    # Prepare negotiation
    print(f"\n[3] Preparing negotiation strategy...")
    
    negotiation_history = []
    if carrier_rate_offer:
        negotiation_history.append(f"Carrier: {carrier_rate_offer}")
    
    prompt = create_negotiation_prompt(
        inquiry_text,
        matching_load,
        carrier_rate_offer,
        negotiation_history
    )
    
    if not prompt:
        print("✗ Cannot create negotiation strategy")
        return None
    
    print(f"✓ Strategy ready")
    
    # Get AI response
    print(f"\n[4] Generating Dan's response...")
    api_key = GEMINI_API_KEYS["key2"]
    response = call_gemini_api(prompt, api_key)
    
    # Display results
    print("\n" + "=" * 80)
    print("INCOMING INQUIRY:")
    print("=" * 80)
    print(inquiry_text)
    
    if carrier_rate_offer:
        print(f"\n💰 Carrier asking: {carrier_rate_offer}")
        print(f"💼 Our budget: ${matching_load['rate']}")
        
        carrier_amount = int(carrier_rate_offer.replace('$', '').replace(',', ''))
        our_amount = int(matching_load['rate'])
        
        if carrier_amount > our_amount:
            print(f"⚠️  NEGOTIATE DOWN by ${carrier_amount - our_amount}")
        else:
            print(f"✅ ACCEPTABLE - within budget!")
    
    print("\n" + "=" * 80)
    print("DAN'S RESPONSE:")
    print("=" * 80)
    print(response)
    print("=" * 80)
    
    # Save response
    output_file = f"negotiation_{pickup.replace(' ', '_').replace(',', '')}-{dropoff.replace(' ', '_').replace(',', '')}.txt"
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write("INCOMING INQUIRY:\n")
        f.write(inquiry_text)
        f.write("\n\n")
        if carrier_rate_offer:
            f.write(f"CARRIER RATE: {carrier_rate_offer}\n")
        f.write(f"OUR BUDGET: ${matching_load['rate']}\n\n")
        f.write("DAN'S RESPONSE:\n")
        f.write(response)
    
    print(f"\n✓ Saved to: {output_file}\n")
    
    return response

if __name__ == '__main__':
    # Example 1: Initial inquiry (no rate mentioned)
    print("\n" + "=" * 80)
    print("SCENARIO 1: Initial Inquiry (Carrier asks for details)")
    print("=" * 80)
    
    inquiry1 = """Good day,

More details:
PU# PORTLAND, OR
DEL# HAYDEN, ID

***Requires APPT scheduling***
Beer / beverage - no permit
Weight: 40k lbs

Target rate: $700"""
    
    negotiate_load(inquiry1)
    
    # Example 2: Carrier offers rate (above budget)
    print("\n" + "=" * 80)
    print("SCENARIO 2: Carrier Offers $850 (Our budget: $700)")
    print("=" * 80)
    
    inquiry2 = """Details on Portland, OR to Hayden, ID

We can do $850"""
    
    negotiate_load(inquiry2, carrier_rate_offer="$850")
    
    # Example 3: Carrier offers acceptable rate
    print("\n" + "=" * 80)
    print("SCENARIO 3: Carrier Offers $700 (Matches budget!)")
    print("=" * 80)
    
    inquiry3 = """Portland OR to Hayden ID

$700?"""
    
    negotiate_load(inquiry3, carrier_rate_offer="$700")
