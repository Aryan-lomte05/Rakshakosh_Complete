#!/usr/bin/env python3
"""Search corpus for Overall Similarity"""

import sys
sys.path.insert(0, '.')

from backend.retrieval.interactive_retriever import InteractiveRetriever

print("Initializing retriever...")
r = InteractiveRetriever()

print(f"\nSearching {len(r.chunks)} chunks for 'Overall Similarity'...\n")

found = []
for c in r.chunks:
    if 'overall similarity' in c['text'].lower():
        found.append(c)
        print(f"FOUND in: {c['doc_name']} | Page: {c['page_start']}")
        print(f"Text: {c['text'][:300]}...")
        print()

print(f"\n=== Total found: {len(found)} chunks with 'Overall Similarity' ===")
