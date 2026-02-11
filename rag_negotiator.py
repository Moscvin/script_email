#!/usr/bin/env python3
"""
RAG-Enhanced Negotiator - Folosește vector search pentru a găsi exemple relevante
"""

import os
import json
import requests
import numpy as np
from dotenv import load_dotenv

load_dotenv()

# Configurație
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY2")
GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
EMBEDDINGS_API = "https://generativelanguage.googleapis.com/v1beta/models/text-embedding-004:embedContent"
VECTOR_DB_FILE = "email_vectors.json"

def get_embedding(text):
    """Obține embedding pentru text"""
    headers = {"Content-Type": "application/json"}
    payload = {
        "model": "models/text-embedding-004",
        "content": {"parts": [{"text": text[:1000]}]}
    }
    
    try:
        url = f"{EMBEDDINGS_API}?key={GEMINI_API_KEY}"
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        if response.status_code == 200:
            return response.json()['embedding']['values']
    except:
        pass
    return None

def cosine_similarity(vec1, vec2):
    """Similaritate cosinus"""
    vec1, vec2 = np.array(vec1), np.array(vec2)
    return np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2))

def find_similar_negotiations(inquiry, top_k=5):
    """Găsește cele mai similare negocieri din istoric"""
    
    if not os.path.exists(VECTOR_DB_FILE):
        print("⚠️ Vector database not found. Using default examples.")
        return []
    
    # Încarcă DB
    with open(VECTOR_DB_FILE, 'r', encoding='utf-8') as f:
        vector_db = json.load(f)
    
    # Obține embedding pentru inquiry
    query_embedding = get_embedding(inquiry)
    if not query_embedding:
        return []
    
    # Calculează similarități
    similarities = []
    for email in vector_db:
        sim = cosine_similarity(query_embedding, email['embedding'])
        similarities.append({
            'content': email['content'],
            'subject': email['subject'],
            'similarity': sim
        })
    
    # Sortează și returnează top K
    similarities.sort(key=lambda x: x['similarity'], reverse=True)
    return similarities[:top_k]

def negotiate_with_rag(inquiry, carrier_rate=None, budget=700):
    """Negociază folosind RAG - căutare semantică în istoric"""
    
    print("=" * 80)
    print("        RAG-ENHANCED NEGOTIATOR")
    print("=" * 80)
    print()
    
    print("🔍 Searching for similar negotiations in email history...")
    similar_emails = find_similar_negotiations(inquiry, top_k=5)
    
    if similar_emails:
        print(f"✅ Found {len(similar_emails)} similar negotiations:")
        for i, email in enumerate(similar_emails, 1):
            print(f"  {i}. Similarity: {email['similarity']:.3f} - {email['subject'][:60]}")
        print()
    else:
        print("⚠️ No similar negotiations found, using default strategy")
        print()
    
    # Creează context din email-urile similare
    rag_context = "\n\n".join([
        f"Example {i}: {email['subject']}\n{email['content'][:300]}"
        for i, email in enumerate(similar_emails, 1)
    ]) if similar_emails else "No specific examples found"
    
    # Creează prompt cu RAG context
    prompt = f"""You are Dan BvB Freight. Respond using these REAL similar negotiations from your history:

SIMILAR NEGOTIATIONS FROM YOUR EMAIL HISTORY:
{rag_context}

CURRENT INQUIRY:
{inquiry}

Carrier's Rate: ${carrier_rate if carrier_rate else 'Not mentioned'}
Your Budget: ${budget}

RULES:
- Study the similar negotiations above
- Respond EXACTLY like you did in those real examples
- Use same phrases and tone
- Keep it SHORT (4 lines max)

RESPOND AS DAN:"""
    
    print("🤖 Generating response with RAG context...")
    
    # Call Gemini
    headers = {"Content-Type": "application/json"}
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.6,
            "maxOutputTokens": 400,
        }
    }
    
    try:
        url = f"{GEMINI_API_URL}?key={GEMINI_API_KEY}"
        response = requests.post(url, json=payload, headers=headers, timeout=15)
        
        if response.status_code == 200:
            result = response.json()
            if 'candidates' in result:
                answer = result['candidates'][0]['content']['parts'][0]['text']
                print()
                print("=" * 80)
                print("DAN'S RESPONSE (RAG-Enhanced):")
                print("=" * 80)
                print(answer)
                print("=" * 80)
                return answer
    except Exception as e:
        print(f"❌ Error: {e}")
    
    return None

if __name__ == '__main__':
    # Test cu inquiry
    print()
    test_inquiry = "Hi Dan, I have a truck available for Portland to Hayden load. What rate?"
    
    negotiate_with_rag(test_inquiry, carrier_rate=800, budget=700)
    
    print()
    print("=" * 80)
    print("💡 RAG BENEFITS:")
    print("-" * 80)
    print("✅ Finds EXACTLY relevant negotiations from 10,000+ emails")
    print("✅ Uses real examples that match the current situation")
    print("✅ Much smarter than random 50 emails")
    print("✅ No model retraining needed - just embedding search")
    print("=" * 80)
