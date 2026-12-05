import json
import os

path = r"backend\debug_chunks\Project_Chimera_Protocol.pdf_chunks.json"

try:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    print(f"Doc: {data['doc_name']}")
    print(f"Total Chunks: {data['total_chunks']}\n")
    
    for i, chunk in enumerate(data['chunks']):
        print(f"--- Chunk {i} ---")
        print(chunk['text'])
        print("-" * 20)
        
except Exception as e:
    print(f"Error: {e}")
