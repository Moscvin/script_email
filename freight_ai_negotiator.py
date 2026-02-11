import os
import csv
import pandas as pd
import numpy as np
from datetime import datetime
from pathlib import Path
import openai
from dotenv import load_dotenv

load_dotenv()

# Configuration
LOADS_CSV = "AB LOADS - AB LOADS.csv"
EMAILS_FOLDER = "emails_corpus"
TODAY = "2/11/2026"

def load_csv_data(csv_file):
    """Load and parse CSV data"""
    loads = []
    try:
        with open(csv_file, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) >= 7:
                    loads.append({
                        'date': row[0],
                        'type': row[1],
                        'pickup': row[2],
                        'dropoff': row[3],
                        'broker': row[4],
                        'ref_number': row[5],
                        'rate': row[6],
                        'status': row[7] if len(row) > 7 else ''
                    })
    except Exception as e:
        print(f"Error loading CSV: {e}")
    return loads

def filter_todays_loads(loads, target_date):
    """Filter loads for specific date"""
    today_loads = [load for load in loads if load['date'] == target_date]
    return today_loads

def analyze_email_style(emails_folder):
    """Analyze email style and tone from sent emails"""
    style_samples = []
    
    if not os.path.exists(emails_folder):
        print(f"Folder {emails_folder} not found")
        return ""
    
    email_files = list(Path(emails_folder).glob("*.txt"))[:20]  # First 20
    
    for email_file in email_files:
        try:
            with open(email_file, 'r', encoding='utf-8') as f:
                content = f.read()
                style_samples.append(content)
        except Exception as e:
            print(f"Error reading {email_file}: {e}")
    
    return "\n\n".join(style_samples[:5])  # Use first 5 emails

def create_system_prompt(email_samples, loads):
    """Create system prompt for AI based on user's style"""
    
    loads_text = "\n".join([
        f"- {load['pickup']} to {load['dropoff']}: ${load['rate']} ({load['broker']})"
        for load in loads[:10]
    ])
    
    prompt = f"""You are an AI assistant trained to respond to freight load inquiries exactly like Dan BvB Freight.

ANALYSIS OF DAN'S COMMUNICATION STYLE:
{email_samples[:1000]}

TODAY'S AVAILABLE LOADS ({TODAY}):
{loads_text}

INSTRUCTIONS:
1. Respond in a professional but friendly manner, matching Dan's style
2. When asked about loads, reference the list above
3. Provide rates from the CSV data when asked
4. Be helpful and gather information about pickup/dropoff
5. Use short, direct sentences like Dan does
6. Show enthusiasm for good loads (HOT status)
7. Always confirm details before finalizing

Respond naturally as if you're Dan managing freight operations."""
    
    return prompt

def main():
    print("=" * 60)
    print("FREIGHT AI NEGOTIATOR - BVB FREIGHT STYLE")
    print("=" * 60)
    
    # Load data
    print("\n[1] Loading CSV data...")
    all_loads = load_csv_data(LOADS_CSV)
    todays_loads = filter_todays_loads(all_loads, TODAY)
    print(f"✓ Found {len(todays_loads)} loads for {TODAY}")
    
    print(f"\n[2] Analyzing email style...")
    email_style = analyze_email_style(EMAILS_FOLDER)
    print(f"✓ Analyzed {len(email_style)} characters from emails")
    
    print(f"\n[3] Creating AI model...")
    system_prompt = create_system_prompt(email_style, todays_loads)
    
    print("\n" + "=" * 60)
    print("TODAY'S HOT LOADS:")
    print("=" * 60)
    for i, load in enumerate(todays_loads[:10], 1):
        status_marker = "🔥" if load['status'] == 'HOT' else "📦"
        print(f"{i}. {status_marker} {load['pickup']} → {load['dropoff']}")
        print(f"   Rate: ${load['rate']} | Broker: {load['broker']}")
        print()
    
    # Save system prompt for later use
    with open('negotiator_prompt.txt', 'w', encoding='utf-8') as f:
        f.write(system_prompt)
    
    print("System prompt saved to 'negotiator_prompt.txt'")
    print("\nAI Model ready! You can now use it for negotiation.")
    print("Next step: Test with actual load inquiries")

if __name__ == '__main__':
    main()
