"""
Generate synthetic dataset using Google Gemini
Free tier: 15 requests/min, 1,500 requests/day
"""

import google.generativeai as genai
import json
import time
from pathlib import Path
from tqdm import tqdm
import os
from dotenv import load_dotenv

load_dotenv()

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

# Use the stable Gemini Pro model
model = genai.GenerativeModel('gemini-2.5-flash')

PROMPTS_DIR = Path("data/synthetic")
OUTPUT_DIR = Path("data/synthetic")

TASKS = [
    {
        "name": "1_grounded_qa_text",
        "num_batches": 200,  # Increased from 30 to 200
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
    try:
        response = model.generate_content(
            prompt,
            generation_config=genai.types.GenerationConfig(
                temperature=0.8,
                top_p=0.95,
                max_output_tokens=8192,
            )
        )
        return response.text
    except Exception as e:
        print(f"\nError in batch {batch_num}: {e}")
        time.sleep(10)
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
    print("GEMINI PRO - DATASET GENERATION")
    print("=" * 60)
    
    total_generated = 0
    
    for task in TASKS:
        if task["num_batches"] == 0:
            continue
        
        task_name = task["name"]
        num_batches = task["num_batches"]
        
        print(f"\nTask: {task_name}")
        print(f"Generating {num_batches} batches...")
        
        prompt = load_prompt(task_name)
        
        output_dir = OUTPUT_DIR / task_name
        output_dir.mkdir(parents=True, exist_ok=True)
        output_file = output_dir / "gemini_output.jsonl"
        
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
                
                time.sleep(4.5)
        
        print(f"Generated {len(all_examples)} examples")
        print(f"Saved to: {output_file}")
        
        total_generated += len(all_examples)
    
    print(f"\nCOMPLETE! Total generated: {total_generated} examples")
    print("=" * 60)

if __name__ == "__main__":
    main()
