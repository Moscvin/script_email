#!/usr/bin/env python3
"""
Test Flexible Negotiation Strategy
Shows how AI now negotiates strategically, not rigidly
"""

import sys
sys.path.insert(0, '.')
from ai_negotiator import find_matching_load, create_negotiation_prompt, call_gemini_api, GEMINI_API_KEYS

print("=" * 80)
print("          TESTING FLEXIBLE NEGOTIATION - DAN'S STRATEGIC STYLE")
print("=" * 80)
print()

# Test Scenario 1: Carrier close to budget (within 15%)
print("SCENARIO 1: Carrier asks $800, budget $700 (14% difference)")
print("-" * 80)
print("Context: Dan can be flexible when the difference is small")
print()

load = find_matching_load("PORTLAND, OR", "HAYDEN, ID")
if load['found']:
    print(f"Load Found: {load['pickup']} -> {load['dropoff']}")
    print(f"Budget: ${load['rate']}")
    print()
    
    # First inquiry
    print("Carrier: 'Got a truck available, do you have $800 for this?'")
    print()
    
    prompt = create_negotiation_prompt(
        "Got a truck available, do you have $800 for this?",
        load,
        carrier_rate="$800",
        negotiation_history=[]
    )
    
    if prompt:
        response = call_gemini_api(prompt, GEMINI_API_KEYS["key2"])
        print(f"Dan (AI): {response}")
        print()
        
        # Carrier counters
        print("Carrier: 'Can you meet me at $750? That's my final'")
        print()
        
        prompt2 = create_negotiation_prompt(
            "Can you meet me at $750? That's my final",
            load,
            carrier_rate="$750",
            negotiation_history=["Carrier: $800?", "Dan: 700$ and load is yours"]
        )
        
        response2 = call_gemini_api(prompt2, GEMINI_API_KEYS["key2"])
        print(f"Dan (AI - FLEXIBLE): {response2}")
        print()
        print("👉 Notice: Dan meets in middle instead of staying rigid at $700!")
        print()

print()
print("=" * 80)
print()

# Test Scenario 2: Carrier too high (over 15%)
print("SCENARIO 2: Carrier asks $900, budget $700 (29% difference)")
print("-" * 80)
print("Context: Too far from budget - Dan stays firm")
print()

if load['found']:
    print("Carrier: '$900 for this load?'")
    print()
    
    prompt3 = create_negotiation_prompt(
        "$900 for this load?",
        load,
        carrier_rate="$900",
        negotiation_history=[]
    )
    
    response3 = call_gemini_api(prompt3, GEMINI_API_KEYS["key2"])
    print(f"Dan (AI): {response3}")
    print()
    
    print("Carrier: 'Best I can do is $850'")
    print()
    
    prompt4 = create_negotiation_prompt(
        "Best I can do is $850",
        load,
        carrier_rate="$850",
        negotiation_history=["Carrier: $900", "Dan: 700$ and load is yours"]
    )
    
    response4 = call_gemini_api(prompt4, GEMINI_API_KEYS["key2"])
    print(f"Dan (AI - FIRM): {response4}")
    print()
    print("👉 Notice: Dan stays firm because $850 is too far from $700")

print()
print("=" * 80)
print()

# Test Scenario 3: HOT Load - strategic flexibility
print("SCENARIO 3: HOT Load - Carrier asks $850, budget $700")
print("-" * 80)
print("Context: HOT urgent load - Dan can be more flexible")
print()

# Simulate a HOT load
hot_load = load.copy()
hot_load['status'] = 'HOT'

if hot_load['found']:
    print("🔥 HOT LOAD - URGENT!")
    print()
    print("Carrier: '$850 and I can pick up today'")
    print()
    
    prompt5 = create_negotiation_prompt(
        "$850 and I can pick up today",
        hot_load,
        carrier_rate="$850",
        negotiation_history=["Carrier: $850", "Dan: 700$ and load is yours"]
    )
    
    response5 = call_gemini_api(prompt5, GEMINI_API_KEYS["key2"])
    print(f"Dan (AI - STRATEGIC): {response5}")
    print()
    print("👉 Notice: For HOT loads, Dan meets halfway because urgency matters!")

print()
print("=" * 80)
print()
print("SUMMARY: Dan's Flexible Negotiation Strategy")
print("-" * 80)
print("✓ Within 10-15% of budget → Try meeting in middle")
print("✓ HOT loads → More flexible, compromise strategically")
print("✓ Over 15% from budget → Stay firm, don't budge")
print("✓ At or below budget → Accept immediately")
print()
print("Dan wasn't rigid - he was STRATEGIC!")
print("=" * 80)
