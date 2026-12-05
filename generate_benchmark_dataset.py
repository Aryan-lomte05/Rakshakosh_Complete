import json
import glob
import os
import random
import requests
from backend.utils.config_loader import CONFIG

DEBUG_CHUNKS_DIR = r"backend\debug_chunks"
OUTPUT_FILE = r"backend\test_scripts\benchmark_dataset.json"

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "phi3" # Using phi3 as it's the default model

PROMPT_TEMPLATE = """
You are a research auditor verifying data integrity.
Your goal is to create a "needle-in-a-haystack" test question based on the provided text.

The question MUST:
1. Be extremely specific and answerable ONLY using this exact text snippet.
2. Target esoteric details like exact numerical values, specific variable names, internal project codes, unique phrases, or experimental results.
3. BE IMPOSSIBLE to answer from general knowledge or outside context. Avoid generic questions like "What does the author conclude?".

TEXT:
"{text}"

OUTPUT FORMAT (JSON only):
{{
    "question": "your specific question here",
    "answer": "exact answer from text",
    "reasoning": "why this is unique to this text"
}}
"""

def generate_dataset():
    files = glob.glob(os.path.join(DEBUG_CHUNKS_DIR, "*_chunks.json"))
    dataset = []
    
    print(f"🚀 Generating Q&A from {len(files)} files found in {DEBUG_CHUNKS_DIR}")
    
    for file_path in files:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            
        doc_name = data.get("doc_name", os.path.basename(file_path))
        chunks = data.get("chunks", [])
        
        # Filter chunks that are too short (likely headers/footers)
        valid_chunks = [c for c in chunks if len(c.get("text", "")) > 100]
        
        # Sample chunks (e.g. 5-10 per doc)
        num_to_sample = min(10, len(valid_chunks))
        selected_chunks = random.sample(valid_chunks, num_to_sample)
        
        print(f"\n📄 {doc_name}: Generating {num_to_sample} Q&A pairs...")
        
        for chunk in selected_chunks:
            text = chunk["text"]
            chunk_id = chunk["chunk_id"]
            
            # Call Ollama
            prompt = PROMPT_TEMPLATE.format(text=text)
            
            try:
                resp = requests.post(OLLAMA_URL, json={
                    "model": MODEL_NAME,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json" 
                })
                
                if resp.status_code == 200:
                    result = resp.json()["response"]
                    qa = json.loads(result)
                    
                    qa["chunk_id"] = chunk_id
                    qa["source_doc"] = doc_name
                    qa["source_text"] = text # Keep source text for strict validation if needed
                    
                    dataset.append(qa)
                    print(f"  ✅ Generated: {qa['question'][:50]}...")
                else:
                    print(f"  ❌ Ollama Error: {resp.status_code}")
                    
            except Exception as e:
                print(f"  ❌ Failed: {e}")
                
    # Save dataset
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(dataset, f, indent=2)
        
    print(f"\n✨ Generated {len(dataset)} Q&A pairs. Saved to {OUTPUT_FILE}")

if __name__ == "__main__":
    generate_dataset()
