"""
Combine all generated JSONL files and split into train/val/test
"""

import json
from pathlib import Path
import random
from collections import defaultdict

INPUT_DIR = Path("data/synthetic")
OUTPUT_DIR = Path("data/processed")

def combine_datasets():
    print("COMBINING ALL DATASETS")
    print("=" * 60)
    
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    all_examples = []
    task_counts = defaultdict(int)
    
    for task_dir in INPUT_DIR.glob("[0-9]*"):
        task_name = task_dir.name
        print(f"\nProcessing: {task_name}")
        
        task_examples = []
        
        for jsonl_file in task_dir.glob("*_output.jsonl"):
            print(f"  Reading: {jsonl_file.name}")
            
            with open(jsonl_file, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        ex = json.loads(line)
                        task_examples.append(ex)
                    except json.JSONDecodeError:
                        continue
        
        print(f"  Total examples: {len(task_examples)}")
        task_counts[task_name] = len(task_examples)
        all_examples.extend(task_examples)
    
    print(f"\n\nTOTAL EXAMPLES: {len(all_examples)}")
    print("\nBreakdown by task:")
    for task, count in sorted(task_counts.items()):
        print(f"  {task}: {count}")
    
    random.shuffle(all_examples)
    
    train_size = int(0.8 * len(all_examples))
    val_size = int(0.1 * len(all_examples))
    
    train = all_examples[:train_size]
    val = all_examples[train_size:train_size + val_size]
    test = all_examples[train_size + val_size:]
    
    print(f"\nSplit:")
    print(f"  Train: {len(train)} (80%)")
    print(f"  Val:   {len(val)} (10%)")
    print(f"  Test:  {len(test)} (10%)")
    
    with open(OUTPUT_DIR / "train.jsonl", 'w', encoding='utf-8') as f:
        for ex in train:
            f.write(json.dumps(ex, ensure_ascii=False) + '\n')
    
    with open(OUTPUT_DIR / "val.jsonl", 'w', encoding='utf-8') as f:
        for ex in val:
            f.write(json.dumps(ex, ensure_ascii=False) + '\n')
    
    with open(OUTPUT_DIR / "test.jsonl", 'w', encoding='utf-8') as f:
        for ex in test:
            f.write(json.dumps(ex, ensure_ascii=False) + '\n')
    
    stats = {
        "total_examples": len(all_examples),
        "train_examples": len(train),
        "val_examples": len(val),
        "test_examples": len(test),
        "task_breakdown": dict(task_counts)
    }
    
    with open(OUTPUT_DIR / "statistics.json", 'w') as f:
        json.dump(stats, f, indent=2)
    
    print(f"\nSaved to:")
    print(f"  {OUTPUT_DIR / 'train.jsonl'}")
    print(f"  {OUTPUT_DIR / 'val.jsonl'}")
    print(f"  {OUTPUT_DIR / 'test.jsonl'}")
    print(f"  {OUTPUT_DIR / 'statistics.json'}")
    print("\n" + "=" * 60)

if __name__ == "__main__":
    combine_datasets()
