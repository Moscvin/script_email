#!/usr/bin/env python3
"""
Vector Database Training - RAG (Retrieval Augmented Generation)
Creează bază de date vectorială din toate email-urile pentru căutare semantică
"""

import os
import json
import requests
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Configurație
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY2")
EMBEDDINGS_API = "https://generativelanguage.googleapis.com/v1beta/models/text-embedding-004:embedContent"
EMAILS_FOLDER = "emails_corpus"
VECTOR_DB_FILE = "email_vectors.json"

def get_embedding(text, api_key):
    """Obține embedding vector pentru text folosind Gemini"""
    headers = {"Content-Type": "application/json"}
    payload = {
        "model": "models/text-embedding-004",
        "content": {
            "parts": [{"text": text[:1000]}]  # Max 1000 chars
        }
    }
    
    try:
        url = f"{EMBEDDINGS_API}?key={api_key}"
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        
        if response.status_code == 200:
            result = response.json()
            return result['embedding']['values']
        else:
            print(f"Error: {response.status_code}")
            return None
    except Exception as e:
        print(f"Embedding error: {e}")
        return None

def train_vector_database():
    """Antrenează baza de date vectorială cu toate email-urile"""
    
    print("=" * 80)
    print("        VECTOR DATABASE TRAINING - RAG SYSTEM")
    print("=" * 80)
    print()
    
    if not os.path.exists(EMAILS_FOLDER):
        print(f"❌ Folder {EMAILS_FOLDER} not found!")
        return
    
    email_files = list(Path(EMAILS_FOLDER).glob("*.txt"))
    print(f"📧 Found {len(email_files)} emails to process")
    print()
    
    # Procesează email-urile în batch-uri
    batch_size = 100
    vector_database = []
    
    print("🔄 Converting emails to embeddings...")
    print("-" * 80)
    
    for i, email_file in enumerate(email_files[:1000], 1):  # Primele 1000 pentru test
        try:
            with open(email_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Extrage info importantă
            lines = content.split('\n')
            subject = next((l for l in lines if l.startswith('Subject:')), '')
            body = '\n'.join(lines[4:])[:500]  # Primele 500 chars din body
            
            # Creează text pentru embedding
            text_for_embedding = f"{subject}\n{body}"
            
            # Obține embedding
            embedding = get_embedding(text_for_embedding, GEMINI_API_KEY)
            
            if embedding:
                vector_database.append({
                    'file': email_file.name,
                    'subject': subject,
                    'content': body,
                    'embedding': embedding
                })
            
            if i % 10 == 0:
                print(f"  Processed {i}/{len(email_files[:1000])} emails...")
        
        except Exception as e:
            print(f"  ⚠️ Error processing {email_file.name}: {e}")
    
    print()
    print(f"✅ Successfully created {len(vector_database)} embeddings")
    
    # Salvează baza de date
    print()
    print("💾 Saving vector database...")
    with open(VECTOR_DB_FILE, 'w', encoding='utf-8') as f:
        json.dump(vector_database, f)
    
    print(f"✅ Vector database saved to {VECTOR_DB_FILE}")
    print(f"   Size: {os.path.getsize(VECTOR_DB_FILE) / 1024 / 1024:.2f} MB")
    print()
    print("=" * 80)
    print("✅ TRAINING COMPLETE!")
    print("=" * 80)
    print()
    print("Next step: Use vector_search.py to find similar emails")

if __name__ == '__main__':
    train_vector_database()
