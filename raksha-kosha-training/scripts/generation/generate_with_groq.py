"""
Generate synthetic dataset using Groq
FINAL VERSION — aligned with Groq token limits
"""

from groq import Groq
import json
import time
from pathlib import Path
from tqdm import tqdm
import os
from dotenv import load_dotenv
import re

# =====================================================
# ENV & CLIENT
# =====================================================

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# =====================================================
# PATHS & CONFIG
# =====================================================

PROMPTS_DIR = Path("data/synthetic")
OUTPUT_DIR = Path("data/synthetic")

MODEL = "llama-3.1-8b-instant"

# 🔴 GROQ SAFE LIMITS → 10 EXAMPLES PER BATCH
TASKS = [
    {
        "name": "1_grounded_qa_text",
        "num_batches": 100,      # 100 × 10 = 1000 examples
        "examples_per_batch": 10
    },
    {
        "name": "3_flowchart_generation",
        "num_batches": 50,
        "examples_per_batch": 10
    },
    {
        "name": "5_style_control",
        "num_batches": 30,
        "examples_per_batch": 10
    },
    {
        "name": "6_negative_cases",
        "num_batches": 40,
        "examples_per_batch": 10
    }
]

# =====================================================
# HELPERS
# =====================================================

def load_prompt(task_name):
    prompt_file = PROMPTS_DIR / task_name / "prompts.txt"
    if not prompt_file.exists():
        raise FileNotFoundError(f"Prompt file not found: {prompt_file}")
    return prompt_file.read_text(encoding="utf-8")


def parse_wait_time(msg):
    match = re.search(r"try again in (\d+)m(\d+(?:\.\d+)?)s", msg)
    if match:
        return int(int(match.group(1)) * 60 + float(match.group(2)) + 10)
    return 300


def generate_batch(prompt):
    completion = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a strict dataset generator.\n"
                    "Output ONLY valid JSON objects.\n"
                    "ONE object per line.\n"
                    "No markdown, no explanations, no extra text."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.7,
        top_p=0.9,
        max_tokens=4000
    )
    return completion.choices[0].message.content


def parse_jsonl(text):
    """
    Groq-tolerant JSONL parser
    """
    examples = []
    if not text:
        return examples

    text = text.replace("```jsonl", "").replace("```json", "").replace("```", "")
    text = text.replace("},", "}\n")

    buffer = ""
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue

        buffer += line

        if buffer.startswith("{") and buffer.count("{") == buffer.count("}"):
            try:
                examples.append(json.loads(buffer))
            except json.JSONDecodeError:
                pass
            buffer = ""

    return examples

# =====================================================
# MAIN
# =====================================================

def main():
    print("\nGROQ — DATASET GENERATION")
    print("=" * 60)
    print(f"Model: {MODEL}")
    print("Groq-safe batch size: 10")
    print("=" * 60)

    total_generated = 0

    for task in TASKS:
        task_name = task["name"]
        batches = task["num_batches"]
        expected = task["examples_per_batch"]

        print(f"\nTask: {task_name}")
        print(f"Batches: {batches} | Expected per batch: {expected}")

        prompt = load_prompt(task_name)

        out_dir = OUTPUT_DIR / task_name
        out_dir.mkdir(parents=True, exist_ok=True)
        out_file = out_dir / "groq_output.jsonl"

        with open(out_file, "a", encoding="utf-8") as f:
            for i in tqdm(range(batches), desc=f"  {task_name}"):
                try:
                    text = generate_batch(prompt)
                except Exception as e:
                    msg = str(e)
                    if "429" in msg or "rate_limit" in msg:
                        wait = parse_wait_time(msg)
                        print(f"\nRate limit hit. Sleeping {wait}s...")
                        time.sleep(wait)
                        continue
                    else:
                        print(f"\nError in batch {i}: {e}")
                        continue

                examples = parse_jsonl(text)

                if len(examples) != expected:
                    print(f"⚠ Batch {i}: expected {expected}, got {len(examples)}")

                for ex in examples:
                    f.write(json.dumps(ex, ensure_ascii=False) + "\n")

                total_generated += len(examples)
                f.flush()
                time.sleep(2)

    print("\nCOMPLETE")
    print(f"Total generated: {total_generated}")
    print("=" * 60)


if __name__ == "__main__":
    main()
