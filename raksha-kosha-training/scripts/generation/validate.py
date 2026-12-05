import json
from pathlib import Path
from collections import Counter

def validate_dataset():
    processed_dir = Path("data/processed")
    
    for split in ["train", "val", "test"]:
        file = processed_dir / f"{split}.jsonl"
        
        print(f"\nValidating {split}.jsonl...")
        
        examples = []
        with open(file, 'r', encoding='utf-8') as f:
            for i, line in enumerate(f, 1):
                try:
                    ex = json.loads(line)
                    examples.append(ex)
                except:
                    print(f"  ERROR: Line {i} invalid JSON")
        
        print(f"  Total examples: {len(examples)}")
        
        tasks = Counter(ex.get("task", "unknown") for ex in examples)
        print(f"  Task distribution:")
        for task, count in tasks.most_common():
            print(f"    {task}: {count}")
        
        has_messages = sum(1 for ex in examples if "messages" in ex)
        print(f"  Examples with messages: {has_messages}/{len(examples)}")
        
        avg_messages = sum(len(ex.get("messages", [])) for ex in examples) / len(examples)
        print(f"  Avg messages per example: {avg_messages:.1f}")

if __name__ == "__main__":
    validate_dataset()
