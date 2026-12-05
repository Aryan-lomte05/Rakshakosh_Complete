#!/usr/bin/env python3
"""Test key query: Overall Similarity of Technical Report Team quadcopters"""

import sys
sys.path.insert(0, '.')

from backend.retrieval.interactive_retriever import InteractiveRetriever

print("Initializing retriever...")
r = InteractiveRetriever()

query = "What is the overall similarity of Technical Report Team quadcopters"
print(f"\nQuery: {query}\n")

result = r.search_with_window(query, top_k=3, show_process=True)

print("\n=== TOP MATCHED CHUNKS ===")
for i, c in enumerate(result['matched_chunks'], 1):
    print(f"\n--- Chunk {i} ---")
    print(f"Doc: {c['doc_name']}")
    print(f"Page: {c['page_start']}")
    print(f"Text: {c['text'][:300]}...")

print(f"\n=== INTENT: {result.get('intent', 'N/A')} ===")
print(f"=== NOT FOUND: {result.get('not_found', False)} ===")

# Save to file for inspection
with open('key_query_result.txt', 'w', encoding='utf-8') as f:
    f.write(f"Query: {query}\n\n")
    f.write(f"Intent: {result.get('intent', 'N/A')}\n")
    f.write(f"Not Found: {result.get('not_found', False)}\n\n")
    for i, c in enumerate(result['matched_chunks'], 1):
        f.write(f"--- Chunk {i} ---\n")
        f.write(f"Doc: {c['doc_name']}\n")
        f.write(f"Page: {c['page_start']}\n")
        f.write(f"Text: {c['text']}\n\n")
    print("Results saved to key_query_result.txt")
