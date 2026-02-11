#!/usr/bin/env python3
"""
AI Freight Negotiator - Google Gemini Version
Analyzes all emails to learn Dan's negotiation style
Responds to load inquiries with context-aware answers
"""

import os
import csv
import json
from pathlib import Path
from datetime import datetime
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

# Local Configuration
LOADS_CSV = "AB LOADS - AB LOADS.csv"
EMAILS_FOLDER = "emails_corpus"
TODAY = "2/11/2026"

def load_all_email_content():
    """Load and analyze all emails in folder"""
    email_contents = []
    
    if not os.path.exists(EMAILS_FOLDER):
        print(f"Warning: {EMAILS_FOLDER} not found")
        return ""
    
    email_files = list(Path(EMAILS_FOLDER).glob("*.txt"))
    print(f"Loading {len(email_files)} emails for analysis...")
    
    for email_file in email_files[:50]:  # Analyze first 50 for context
        try:
            with open(email_file, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
                email_contents.append(content)
        except Exception as e:
            continue
    
    return "\n\n---EMAIL SEPARATOR---\n\n".join(email_contents[:30])

def load_todays_loads():
    """Load today's loads from CSV"""
    loads = []
    try:
        with open(LOADS_CSV, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) >= 7 and row[0] == TODAY:
                    loads.append({
                        'pickup': row[2],
                        'dropoff': row[3],
                        'broker': row[4],
                        'ref': row[5],
                        'rate': row[6],
                        'status': row[7] if len(row) > 7 else ''
                    })
    except Exception as e:
        print(f"Error loading loads: {e}")
    return loads

def create_gemini_prompt(email_context, loads):
    """Create comprehensive prompt for Gemini"""
    
    loads_text = "\n".join([
        f"• {load['pickup']} → {load['dropoff']}: ${load['rate']} ({load['broker']}) [{'HOT' if load['status'] == 'HOT' else 'Regular'}]"
        for load in loads[:15]
    ])
    
    prompt = f"""You are Dan BvB Freight, a professional truck load broker who responds to load inquiries and negotiations.

CONTEXT - ANALYZE THESE PAST EMAILS TO LEARN THE COMMUNICATION STYLE:
{email_context[:3000]}

TODAY'S AVAILABLE LOADS ({TODAY}):
{loads_text}

IMPORTANT INSTRUCTIONS:
1. Respond EXACTLY like Dan would - professional but personable
2. Use similar language, tone, and expressions from the emails above
3. When someone asks about a load, check if it matches what's available
4. Always provide rate information from today's list
5. Ask clarifying questions about pickup/dropoff if needed
6. Be brief and direct - no unnecessary words
7. Show expertise about the freight industry
8. If HOT load, express interest/urgency

RESPONSE STYLE RULES:
- Keep responses short (2-3 sentences typically)
- Use industry terminology naturally
- Ask for specific details: date/time, trailer type, weight
- Negotiate rates if the conversation goes that way
- Be helpful and professional

Respond as Dan would now."""
    
    return prompt

def call_gemini_api(prompt, user_message, conversation_history, api_key):
    """Call Google Gemini API"""
    
    # Build conversation context
    messages_for_api = []
    
    # Add system prompt
    messages_for_api.append({
        "role": "user",
        "content": prompt
    })
    messages_for_api.append({
        "role": "model", 
        "content": "Understood. I'm ready to respond to load inquiries as Dan BvB Freight would."
    })
    
    # Add conversation history
    for msg in conversation_history:
        messages_for_api.append({
            "role": msg["role"],
            "content": msg["content"]
        })
    
    # Add current user message
    messages_for_api.append({
        "role": "user",
        "content": user_message
    })
    
    headers = {
        "Content-Type": "application/json"
    }
    
    payload = {
        "contents": [
            {
                "parts": [{"text": line["content"]}]
            }
            for line in messages_for_api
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
            return f"[API Error {response.status_code}: {response.text[:100]}]"
    except Exception as e:
        return f"[Error: {str(e)}]"

def main():
    """Main chatbot loop"""
    
    print("\n" + "=" * 80)
    print("🚛 FREIGHT AI NEGOTIATOR - GEMINI POWERED")
    print("=" * 80)
    print(f"Operating Date: {TODAY}")
    print("Analyzing emails to learn negotiation style...")
    print("-" * 80)
    
    # Load context
    email_context = load_all_email_content()
    loads = load_todays_loads()
    
    print(f"✓ Loaded {len(email_context)} characters of email context")
    print(f"✓ Found {len(loads)} loads for today")
    print("\nType 'quit' to exit | 'loads' to see available loads\n")
    print("=" * 80 + "\n")
    
    # Create system prompt
    system_prompt = create_gemini_prompt(email_context, loads)
    conversation_history = []
    
    # Use first API key
    api_key = GEMINI_API_KEYS["key2"]
    
    # Initial greeting
    print("Initializing AI model...")
    print("-" * 80)
    
    while True:
        user_input = input("You: ").strip()
        
        if not user_input:
            continue
        
        if user_input.lower() == 'quit':
            print("\nDan (AI): Thanks! Let me know if you need anything else. Good luck!")
            break
        
        if user_input.lower() == 'loads':
            print("\n" + "=" * 80)
            print("TODAY'S AVAILABLE LOADS:")
            print("=" * 80)
            for i, load in enumerate(loads[:10], 1):
                status = "🔥 HOT" if load['status'] == 'HOT' else "📦"
                print(f"{i}. {status} {load['pickup']} → {load['dropoff']}")
                print(f"   Rate: ${load['rate']} | Ref: {load['ref']} | {load['broker']}")
            print("=" * 80 + "\n")
            continue
        
        # Get AI response
        print("-" * 80)
        response = call_gemini_api(system_prompt, user_input, conversation_history, api_key)
        print(f"Dan (AI): {response}\n")
        
        # Add to conversation history
        conversation_history.append({"role": "user", "content": user_input})
        conversation_history.append({"role": "model", "content": response})
        
        # Keep history manageable
        if len(conversation_history) > 20:
            conversation_history = conversation_history[-20:]

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nExiting... Goodbye!")
