#!/usr/bin/env python3
"""
Interactive AI Freight Negotiator - Live Negotiation Chat
Negotiate exactly like Dan BvB Freight in real-time
"""

import os
import csv
import json
from pathlib import Path
import requests
from datetime import datetime

# Gemini Configuration
GEMINI_API_KEYS = {
    "key1": "AIzaSyBwjNs8OBw0gkm3Z4bl1yIVltbjXuQEKwk",
    "key2": "AIzaSyD73CmLOvGhRMAgMK8twpMyjOtto2Vlfx0"
}

GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"

LOADS_CSV = "AB LOADS - AB LOADS.csv"
TODAY = "2/11/2026"

class NegotiationSession:
    """Track negotiation state for one load"""
    
    def __init__(self, load_data):
        self.load = load_data
        self.history = []
        self.carrier_last_offer = None
        self.our_last_offer = None
        self.counter_attempts = 0
        self.max_counters = 2
        self.is_closed = False
        self.outcome = None  # 'accepted', 'rejected', 'ongoing'
    
    def add_message(self, role, message, rate=None):
        """Add message to negotiation history"""
        self.history.append({
            'role': role,
            'message': message,
            'rate': rate,
            'timestamp': datetime.now().strftime('%H:%M:%S')
        })
        
        if role == 'carrier' and rate:
            self.carrier_last_offer = rate
        elif role == 'dan' and rate:
            self.our_last_offer = rate
            if 'and load is yours' in message.lower() or 'stuck at' in message.lower():
                self.counter_attempts += 1
    
    def get_budget(self):
        """Get maximum rate we can pay"""
        return int(self.load['rate']) if self.load['rate'].isdigit() else 0
    
    def should_walk_away(self):
        """Determine if we should walk away from negotiation"""
        return self.counter_attempts >= self.max_counters

def load_all_loads():
    """Load all today's loads from CSV"""
    loads = []
    try:
        with open(LOADS_CSV, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) >= 7 and row[0] == TODAY:
                    loads.append({
                        'date': row[0],
                        'type': row[1],
                        'pickup': row[2],
                        'dropoff': row[3],
                        'broker': row[4],
                        'ref': row[5],
                        'rate': row[6],
                        'status': row[7] if len(row) > 7 else ''
                    })
    except Exception as e:
        print(f"Error loading CSV: {e}")
    return loads

def find_load_by_route(pickup_query, dropoff_query, loads):
    """Find load matching pickup/dropoff"""
    for load in loads:
        pickup_match = all(term.upper() in load['pickup'].upper() for term in pickup_query.split(',')[0].split())
        dropoff_match = all(term.upper() in load['dropoff'].upper() for term in dropoff_query.split(',')[0].split())
        
        if pickup_match and dropoff_match:
            return load
    return None

def extract_rate_from_message(message):
    """Extract dollar amount from message"""
    import re
    match = re.search(r'\$?(\d+)', message)
    if match:
        return int(match.group(1))
    return None

def create_negotiation_prompt(session, user_message):
    """Create dynamic prompt based on negotiation state"""
    
    load = session.load
    budget = session.get_budget()
    
    # Extract rate from user message if present
    user_rate = extract_rate_from_message(user_message)
    
    # Build conversation history
    history_text = "\n".join([
        f"{msg['timestamp']} {msg['role'].upper()}: {msg['message']}"
        for msg in session.history[-5:]  # Last 5 messages
    ])
    
    # Determine strategy
    if len(session.history) == 0:
        # First message - carrier asking for info
        strategy = "Provide load details and ask 'Rate ?'"
        situation = "FIRST_CONTACT"
    elif user_rate and user_rate > budget:
        # Carrier wants too much
        if session.counter_attempts == 0:
            strategy = f"Counter with: '{budget}$ and load is yours'"
            situation = "FIRST_COUNTER"
        elif session.counter_attempts == 1:
            strategy = f"Stay firm: 'Stuck at {budget}$'"
            situation = "HOLD_LINE"
        else:
            strategy = "Walk away politely or offer way below"
            situation = "WALK_AWAY"
    elif user_rate and user_rate <= budget:
        # Acceptable rate
        strategy = f"Accept immediately: 'Ok lets go ${user_rate}'"
        situation = "ACCEPT"
    else:
        # No rate mentioned or unclear
        strategy = "Ask: 'Rate ?'"
        situation = "ASK_RATE"
    
    prompt = f"""You are Dan BvB Freight (Dan Rogers). Negotiate EXACTLY like Dan does.

REAL NEGOTIATION EXAMPLE (STUDY THIS):
Carrier: "$2100?"
Dan: "1900$ and load is yours"
Carrier: "$2000 and gtg"
Dan: "Stuck at 1900$"  ← FIRM! Doesn't budge
Carrier: "Ok lets go $1900"  ← Dan wins!

CURRENT LOAD:
{load['pickup']}
{load['dropoff']}
Type: {load['type']}
Our Maximum Budget: ${budget}

NEGOTIATION HISTORY:
{history_text if history_text else "No previous messages"}

CARRIER'S LATEST MESSAGE:
{user_message}

SITUATION: {situation}
STRATEGY: {strategy}

RULES:
1. Format like Dan (4 lines max):
   Line 1: PICKUP TIME
   Line 2: DROPOFF TIME
   Line 3: Type Weight
   Line 4: Rate negotiation

2. Use ONLY these phrases:
   - "Rate ?"
   - "{budget}$ and load is yours"
   - "Stuck at {budget}$"
   - "Ok lets go $[amount]"

3. NEVER exceed ${budget}
4. Be FIRM - don't negotiate against yourself
5. After 2 counters, walk away if carrier won't meet price

RESPOND AS DAN (SHORT):"""
    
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

def main():
    """Interactive negotiation chatbot"""
    
    print("\n" + "=" * 80)
    print("           INTERACTIVE FREIGHT NEGOTIATOR - DAN BVB STYLE")
    print("=" * 80)
    print(f"Date: {TODAY}")
    print("\nCommands:")
    print("  'loads' - Show available loads")
    print("  'start [pickup] to [dropoff]' - Start negotiation for specific route")
    print("  'status' - Check current negotiation status")
    print("  'quit' - Exit")
    print("=" * 80 + "\n")
    
    # Load all loads
    all_loads = load_all_loads()
    print(f"Loaded {len(all_loads)} loads for today\n")
    
    current_session = None
    api_key = GEMINI_API_KEYS["key2"]
    
    while True:
        user_input = input("Carrier: ").strip()
        
        if not user_input:
            continue
        
        if user_input.lower() == 'quit':
            print("\nDan: Thanks for reaching out. Good luck!")
            break
        
        if user_input.lower() == 'loads':
            print("\n" + "=" * 80)
            print("TODAY'S AVAILABLE LOADS:")
            print("=" * 80)
            for i, load in enumerate(all_loads[:10], 1):
                status = "HOT" if load['status'] == 'HOT' else ""
                print(f"{i}. {load['pickup']} -> {load['dropoff']}")
                print(f"   Rate: ${load['rate']} | Type: {load['type']} {status}")
            print("=" * 80 + "\n")
            continue
        
        if user_input.lower().startswith('start '):
            # Parse route: "start PORTLAND, OR to HAYDEN, ID"
            try:
                route_part = user_input[6:].lower().replace('start', '').strip()
                parts = route_part.split(' to ')
                if len(parts) == 2:
                    pickup, dropoff = parts[0].strip(), parts[1].strip()
                    
                    load = find_load_by_route(pickup, dropoff, all_loads)
                    
                    if load:
                        current_session = NegotiationSession(load)
                        print(f"\n✓ Starting negotiation for:")
                        print(f"  {load['pickup']} -> {load['dropoff']}")
                        print(f"  Budget: ${load['rate']} | Type: {load['type']}")
                        print(f"\nNegotiation started! Carrier can now make offer.\n")
                    else:
                        print("✗ Load not found. Type 'loads' to see available loads.\n")
                else:
                    print("✗ Format: start [pickup] to [dropoff]\n")
            except:
                print("✗ Format: start [pickup] to [dropoff]\n")
            continue
        
        if user_input.lower() == 'status':
            if current_session:
                print(f"\nNegotiation Status:")
                print(f"Load: {current_session.load['pickup']} -> {current_session.load['dropoff']}")
                print(f"Budget: ${current_session.get_budget()}")
                print(f"Counter attempts: {current_session.counter_attempts}/{current_session.max_counters}")
                print(f"Last carrier offer: ${current_session.carrier_last_offer}" if current_session.carrier_last_offer else "No offer yet")
                print(f"Our last offer: ${current_session.our_last_offer}" if current_session.our_last_offer else "Not offered yet")
                print()
            else:
                print("✗ No active negotiation. Use 'start [route]' to begin.\n")
            continue
        
        # Regular negotiation message
        if not current_session:
            print("✗ No active negotiation. Type 'start [pickup] to [dropoff]' first.\n")
            continue
        
        if current_session.is_closed:
            print("✗ This negotiation is closed. Start a new one with 'start [route]'.\n")
            continue
        
        # Add carrier message to history
        user_rate = extract_rate_from_message(user_input)
        current_session.add_message('carrier', user_input, user_rate)
        
        # Check if carrier accepted our offer
        if any(word in user_input.lower() for word in ['ok', 'lets go', 'deal', 'accept', 'agree']):
            if current_session.our_last_offer:
                print(f"\nDan: Great! Sending you setup.\n")
                print(f"✓ DEAL CLOSED at ${current_session.our_last_offer}")
                print(f"  Reference: {current_session.load['ref']}")
                print(f"  Broker: {current_session.load['broker']}\n")
                current_session.is_closed = True
                current_session.outcome = 'accepted'
                continue
        
        # Generate Dan's response
        print("-" * 80)
        prompt = create_negotiation_prompt(current_session, user_input)
        response = call_gemini_api(prompt, api_key)
        
        # Extract rate from Dan's response
        dan_rate = extract_rate_from_message(response)
        current_session.add_message('dan', response, dan_rate)
        
        print(f"Dan: {response}\n")
        
        # Check if we should walk away
        if current_session.should_walk_away() and user_rate and user_rate > current_session.get_budget():
            print(f"[NOTE: Maximum counter attempts reached. Consider walking away if carrier doesn't accept.]\n")

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nExiting... Goodbye!")
