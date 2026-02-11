#!/usr/bin/env python3
"""
AI Freight Negotiator Chatbot - Responds like Dan BvB Freight
Uses OpenAI API with style learned from past emails
"""

import os
import csv
from pathlib import Path
from datetime import datetime
import openai
from dotenv import load_dotenv

load_dotenv()

# Configuration
LOADS_CSV = "AB LOADS - AB LOADS.csv"
SYSTEM_PROMPT_FILE = "negotiator_prompt.txt"
TODAY = "2/11/2026"

def load_system_prompt():
    """Load pre-generated system prompt"""
    try:
        with open(SYSTEM_PROMPT_FILE, 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        print(f"Error: {SYSTEM_PROMPT_FILE} not found. Run freight_ai_negotiator.py first")
        exit(1)

def load_loads_data():
    """Load load data for context"""
    loads = {}
    try:
        with open(LOADS_CSV, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) >= 7 and row[0] == TODAY:
                    key = f"{row[2]} to {row[3]}"
                    loads[key.lower()] = {
                        'pickup': row[2],
                        'dropoff': row[3],
                        'rate': row[6],
                        'broker': row[4],
                        'status': row[7] if len(row) > 7 else ''
                    }
    except Exception as e:
        print(f"Error loading loads: {e}")
    return loads

def chat_with_ai(user_message, system_prompt, conversation_history):
    """Call OpenAI API with conversation context"""
    
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        return """[NOTE: OpenAI API key not set. Set OPENAI_API_KEY environment variable.
        
To use: export OPENAI_API_KEY="sk-your-key"
        
For now, here's a template response based on Dan's style:
"Hey! Thanks for reaching out. We've got some good loads coming through. 
What are you looking for - pickup/dropoff? I'll check what we got available."]"""
    
    client = openai.OpenAI(api_key=api_key)
    
    # Build messages
    messages = conversation_history + [
        {"role": "user", "content": user_message}
    ]
    
    try:
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": system_prompt},
                *messages
            ],
            temperature=0.7,
            max_tokens=500
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"[Error: {str(e)}]"

def main():
    """Main chatbot loop"""
    
    print("\n" + "=" * 70)
    print("🚛 FREIGHT AI NEGOTIATOR - BVB FREIGHT STYLE")
    print("=" * 70)
    print(f"Operating Date: {TODAY}")
    print("Type 'quit' to exit | 'loads' to see available loads\n")
    
    system_prompt = load_system_prompt()
    loads = load_loads_data()
    conversation_history = []
    
    print("Loading AI model...")
    print("Ready!\n")
    print("User: Hello, what loads do you have available?")
    print("-" * 70)
    
    # Initial greeting
    initial_msg = "Hey! What loads are you looking for today?"
    print(f"Dan (AI): {initial_msg}\n")
    conversation_history.append({"role": "assistant", "content": initial_msg})
    
    while True:
        user_input = input("You: ").strip()
        
        if not user_input:
            continue
        
        if user_input.lower() == 'quit':
            print("\nDan (AI): Thanks for the chat! Good luck out there!")
            break
        
        if user_input.lower() == 'loads':
            print("\n" + "=" * 70)
            print("TODAY'S AVAILABLE LOADS (Sample):")
            print("=" * 70)
            for i, (key, load) in enumerate(list(loads.items())[:5], 1):
                print(f"{i}. {load['pickup']} → {load['dropoff']}")
                print(f"   Rate: ${load['rate']} | {load['broker']} ({load['status']})")
            print("=" * 70 + "\n")
            continue
        
        # Get AI response
        print("-" * 70)
        response = chat_with_ai(user_input, system_prompt, conversation_history)
        print(f"Dan (AI): {response}\n")
        
        # Add to conversation history
        conversation_history.append({"role": "user", "content": user_input})
        conversation_history.append({"role": "assistant", "content": response})
        
        # Keep history manageable (last 10 messages)
        if len(conversation_history) > 20:
            conversation_history = conversation_history[-20:]

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nExiting... Goodbye!")
