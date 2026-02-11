#!/usr/bin/env python3
"""
Quick test of Gemini Chatbot
"""
import sys
sys.path.insert(0, '.')

from chatbot_gemini import load_all_email_content, load_todays_loads, create_gemini_prompt, call_gemini_api, GEMINI_API_KEYS

print("Testing Gemini Chatbot...\n")

# Load data
print("[1] Loading email context...")
email_context = load_all_email_content()
print(f"✓ Loaded {len(email_context)} chars of email context")

print("\n[2] Loading today's loads...")
loads = load_todays_loads()
print(f"✓ Found {len(loads)} loads for today")

print("\n[3] Creating system prompt...")
system_prompt = create_gemini_prompt(email_context, loads)
print(f"✓ Prompt ready ({len(system_prompt)} chars)")

print("\n[4] Testing Gemini API...")
api_key = GEMINI_API_KEYS["key2"]
test_message = "Hi Dan, do you have any loads from New York to Florida today?"

response = call_gemini_api(system_prompt, test_message, [], api_key)
print(f"\nQuery: {test_message}")
print(f"Response: {response}")
