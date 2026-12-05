"""
Generate synthetic dataset using AIMLAPI
Free tier: $5 credit (can get 5000-10000 requests depending on model)
"""

import requests
import json
import time
from pathlib import Path
from tqdm import tqdm
import os
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("AIMLAPI_KEY")
BASE_URL = "https://api.aimlapi.com/chat/completions"

PROMPTS_DIR = Path("data/synthetic")
OUTPUT_DIR = Path("data/synthetic")

TASKS = [
    {
        "name": "1_grounded_qa_text",
        "num_batches": 50,
        "examples_per_batch": 50
    },
    {
        "name": "3_flowchart_generation",
        "num_batches": 30,
        "examples_per_batch": 50
    }
]

def load_prompt(task_name):
    prompt_file = PROMPTS_DIR / task_name / "prompts.txt"
    if not prompt_file.exists():
        raise FileNotFoundError(f"Prompt file not found: {prompt_file}")
    
    with open(prompt_file, 'r', encoding='utf-8') as f:
        return f.read()

def generate_batch(prompt, batch_num):
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": "gpt-4o-mini",
        "messages": [
            {
                "role": "system",
                "content": "You are a precise dataset generator. Output only valid JSONL. One JSON object per line. No markdown."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        "temperature": 0.8,
        "max_tokens": 8000
    }
    
    try:
        response = requests.post(BASE_URL, headers=headers, json=payload, timeout=60)
        response.raise_for_status()
        
        result = response.json()
        return result["choices"][0]["message"]["content"]
    
    except Exception as e:
        print(f"\nError in batch {batch_num}: {e}")
        return None

def parse_jsonl(text):
    examples = []
    for line in text.strip().split('\n'):
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            examples.append(obj)
        except json.JSONDecodeError:
            continue
    return examples

def main():
    print("AIMLAPI GPT-4O-MINI - DATASET GENERATION")
    print("=" * 60)
    
    total_generated = 0
    
    for task in TASKS:
        task_name = task["name"]
        num_batches = task["num_batches"]
        
        print(f"\nTask: {task_name}")
        print(f"Generating {num_batches} batches...")
        
        prompt = load_prompt(task_name)
        
        output_dir = OUTPUT_DIR / task_name
        output_dir.mkdir(parents=True, exist_ok=True)
        output_file = output_dir / "aimlapi_output.jsonl"
        
        all_examples = []
        
        with open(output_file, 'w', encoding='utf-8') as f:
            for i in tqdm(range(num_batches), desc=f"  {task_name}"):
                batch_text = generate_batch(prompt, i)
                
                if batch_text:
                    examples = parse_jsonl(batch_text)
                    
                    if examples:
                        for ex in examples:
                            f.write(json.dumps(ex, ensure_ascii=False) + '\n')
                            all_examples.append(ex)
                    else:
                        print(f"\nBatch {i}: No valid examples parsed")
                
                time.sleep(1.5)
        
        print(f"Generated {len(all_examples)} examples")
        print(f"Saved to: {output_file}")
        
        total_generated += len(all_examples)
    
    print(f"\nCOMPLETE! Total generated: {total_generated} examples")
    print("=" * 60)

if __name__ == "__main__":
    main()
