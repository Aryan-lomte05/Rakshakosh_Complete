"""
RakshaKosha Synthetic Dataset Generator
OLLAMA ONLY — WITH LOGGER & DEBUGGER

Purpose:
- Understand EXACTLY what Ollama is returning
- Never silently drop data
- Make failures obvious
"""

import ollama
import json
import time
import logging
from pathlib import Path
from tqdm import tqdm

# =====================================================
# CONFIG
# =====================================================

MODEL = "llama3.1:8b-instruct-q4_K_M"

PROMPTS_DIR = Path("data/synthetic")
OUTPUT_DIR = Path("data/synthetic")

DEBUG_MODE = True            # <<< TURN OFF once stable
SAVE_RAW_OUTPUT = True       # <<< KEEP TRUE while debugging

TASKS = [
    {
        "name": "1_grounded_qa_text",
        "num_batches": 40,
        "expected_per_batch": 25
    }
]

# =====================================================
# LOGGER SETUP
# =====================================================

def setup_logger(log_file):
    logger = logging.getLogger("ollama_dataset")
    logger.setLevel(logging.DEBUG)

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(message)s"
    )

    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(formatter)

    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(formatter)

    logger.addHandler(fh)
    logger.addHandler(ch)

    return logger

# =====================================================
# UTILITIES
# =====================================================

def load_prompt(task_name):
    path = PROMPTS_DIR / task_name / "prompts.txt"
    if not path.exists():
        raise FileNotFoundError(f"Prompt file missing: {path}")
    return path.read_text(encoding="utf-8")


def generate_batch(prompt, logger):
    """
    Stream Ollama output fully.
    """
    logger.debug("Starting Ollama generation")
    chunks = []

    stream = ollama.chat(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a strict synthetic dataset generator.\n"
                    "Generate structured examples as instructed.\n"
                    "Do NOT explain your output."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        options={
            "temperature": 0.7,
            "num_ctx": 8192,
            "num_predict": 4096
        },
        stream=True
    )

    for part in stream:
        if "message" in part and "content" in part["message"]:
            chunks.append(part["message"]["content"])

    full_text = "".join(chunks).strip()
    logger.debug(f"Generated {len(full_text)} characters")

    return full_text


def extract_json_objects(text, logger):
    """
    Nuclear-grade JSON extractor.
    Does NOT trust the model at all.
    """
    logger.debug("Starting JSON object extraction")

    if not text:
        logger.warning("Empty model output")
        return []

    objects = []
    buffer = ""
    brace_count = 0
    in_object = False

    for ch in text:
        if ch == "{":
            brace_count += 1
            in_object = True

        if in_object:
            buffer += ch

        if ch == "}":
            brace_count -= 1
            if in_object and brace_count == 0:
                try:
                    obj = json.loads(buffer)
                    if isinstance(obj, dict):
                        objects.append(obj)
                        logger.debug("Extracted valid JSON object")
                except json.JSONDecodeError as e:
                    logger.warning(f"JSON decode error: {e}")
                buffer = ""
                in_object = False

    logger.info(f"Extracted {len(objects)} JSON objects")
    return objects

# =====================================================
# MAIN
# =====================================================

def main():
    print("\nOLLAMA LOCAL — DATASET GENERATION (DEBUG MODE)")
    print("=" * 70)
    print(f"Model: {MODEL}")
    print("Logger + Raw Output Capture ENABLED")
    print("=" * 70)

    for task in TASKS:
        task_name = task["name"]
        batches = task["num_batches"]
        expected = task["expected_per_batch"]

        task_dir = OUTPUT_DIR / task_name
        debug_dir = task_dir / "debug"
        task_dir.mkdir(parents=True, exist_ok=True)
        debug_dir.mkdir(parents=True, exist_ok=True)

        log_file = task_dir / "ollama_debug.log"
        logger = setup_logger(log_file)

        logger.info(f"Starting task: {task_name}")
        logger.info(f"Batches: {batches}, Expected per batch: {expected}")

        prompt = load_prompt(task_name)
        output_file = task_dir / "ollama_output.jsonl"

        total = 0

        with open(output_file, "a", encoding="utf-8") as out:
            for i in tqdm(range(batches), desc=f"  {task_name}"):
                logger.info(f"Batch {i} started")

                text = generate_batch(prompt, logger)

                if SAVE_RAW_OUTPUT:
                    raw_path = debug_dir / f"batch_{i:03d}_raw.txt"
                    raw_path.write_text(text, encoding="utf-8")
                    logger.debug(f"Saved raw output to {raw_path}")

                examples = extract_json_objects(text, logger)

                if len(examples) != expected:
                    logger.warning(
                        f"Batch {i}: expected {expected}, got {len(examples)}"
                    )

                for ex in examples:
                    out.write(json.dumps(ex, ensure_ascii=False) + "\n")

                total += len(examples)
                out.flush()

                logger.info(f"Batch {i} complete")

        logger.info(f"Task complete. Total examples: {total}")
        print(f"\nTask {task_name} complete. Generated: {total}")

    print("\nDEBUG RUN COMPLETE")
    print("Check:")
    print(" - ollama_debug.log")
    print(" - debug/batch_XXX_raw.txt")

# =====================================================
# ENTRY
# =====================================================

if __name__ == "__main__":
    main()
