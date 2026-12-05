import json
data = json.load(open('benchmark_results.json'))

print("=== PERCENTAGE QUESTIONS ===")
for d in data:
    if 'percentage' in d['question'].lower():
        print(f"{d['result']} | {d.get('intent','?')} | {d['question'][:50]}")
        print(f"   Reason: {d.get('found_reason','?')[:60]}")
        print()

print("\n=== KEY DOCS (ds_ia2, loadbalancer) ===")  
for d in data:
    src = d.get('source_doc', '')
    if 'ds_ia2' in src.lower() or 'loadbalancer' in src.lower():
        print(f"{d['result']} | {d.get('intent','?')} | {d['question'][:45]}")
