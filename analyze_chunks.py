import json

# Read the chunk file
chunk_file = "backend/debug_chunks/loadbalancer.pdf_chunks.json"

with open(chunk_file, "r", encoding="utf-8") as f:
    data = json.load(f)

output = []
output.append(f"=== CHUNK ANALYSIS ===")
output.append(f"Document: {data['doc_name']}")
output.append(f"Total Chunks: {data['total_chunks']}")
output.append("")

# Analyze each chunk
for i, chunk in enumerate(data['chunks']):
    output.append(f"=== CHUNK {i} ===")
    output.append(f"Page: {chunk.get('page_start')}")
    output.append(f"Type: {chunk.get('chunk_type')}")
    text = chunk.get('text', '')
    output.append(f"Length: {len(text)} chars")
    # Show first 500 chars cleaned
    preview = text[:500].replace('\n', ' ').strip()
    output.append(f"TEXT: {preview}")
    output.append("-" * 80)
    output.append("")

# Write to file
with open("chunk_full_analysis.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(output))

print("Analysis written to chunk_full_analysis.txt")

