#!/usr/bin/env python3
"""
Vector Search - Caută cele mai similare email-uri pentru un inquiry
"""

import os
import json
import requests
import numpy as np
from dotenv import load_dotenv

load_dotenv()

# Configurație
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY2")
EMBEDDINGS_API = "https://generativelanguage.googleapis.com/v1beta/models/text-embedding-004:embedContent"
VECTOR_DB_FILE = "email_vectors.json"

def get_embedding(text, api_key):
    """Obține embedding pentru query"""
    headers = {"Content-Type": "application/json"}
    payload = {
        "model": "models/text-embedding-004",
        "content": {
            "parts": [{"text": text[:1000]}]
        }
    }
    
    try:
        url = f"{EMBEDDINGS_API}?key={api_key}"
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        
        if response.status_code == 200:
            result = response.json()
            return result['embedding']['values']
        return None
    except Exception as e:
        print(f"Error: {e}")
        return None

def cosine_similarity(vec1, vec2):
    """Calculează similaritatea cosinus între 2 vectori"""
    vec1 = np.array(vec1)
    vec2 = np.array(vec2)
    return np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2))

def search_similar_emails(query, top_k=5):
    """Caută cele mai similare email-uri pentru query"""
    
    print("=" * 80)
    print("        SEMANTIC SEARCH - Finding Similar Emails")
    print("=" * 80)
    print()
    
    # Încarcă baza de date
    if not os.path.exists(VECTOR_DB_FILE):
        print(f"❌ Vector database not found! Run vector_training.py first")
        return []
    
    print(f"📚 Loading vector database from {VECTOR_DB_FILE}...")
    with open(VECTOR_DB_FILE, 'r', encoding='utf-8') as f:
        vector_db = json.load(f)
    
    print(f"✅ Loaded {len(vector_db)} email embeddings")
    print()
    
    # Obține embedding pentru query
    print(f"🔍 Searching for: '{query}'")
    print()
    
    query_embedding = get_embedding(query, GEMINI_API_KEY)
    
    if not query_embedding:
        print("❌ Failed to create query embedding")
        return []
    
    # Calculează similarități
    print("📊 Computing similarities...")
    similarities = []
    
    for email in vector_db:
        similarity = cosine_similarity(query_embedding, email['embedding'])
        similarities.append({
            'file': email['file'],
            'subject': email['subject'],
            'content': email['content'],
            'similarity': similarity
        })
    
    # Sortează după similaritate
    similarities.sort(key=lambda x: x['similarity'], reverse=True)
    
    # Returnează top K
    print()
    print(f"🎯 Top {top_k} most similar emails:")
    print("-" * 80)
    
    for i, result in enumerate(similarities[:top_k], 1):
        print(f"{i}. Similarity: {result['similarity']:.4f}")
        print(f"   {result['subject']}")
        print(f"   Content preview: {result['content'][:100]}...")
        print()
    
    return similarities[:top_k]

if __name__ == '__main__':
    # Test searches
    test_queries = [
        "Portland to Hayden negotiation",
        "Rate inquiry from carrier",
        "HOT load urgent"
    ]
    
    for query in test_queries:
        results = search_similar_emails(query, top_k=3)
        print()
        print("=" * 80)
        print()
