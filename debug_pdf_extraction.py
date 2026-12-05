
import pymupdf
import pymupdf4llm
from backend.ingestion.fast_ingestion import EnhancedPDFIngestion
from backend.utils.config_loader import CONFIG

# Mock config if needed, or rely on imported CONFIG
# We want to see what 'ingest_for_retrieval' does or just the chunking part.

FILE_PATH = "C:/Users/Aryan/OneDrive/Desktop/RAKSHAKOSH_LOCAL/backend/test_docs/FELLOWSHIP AGREEMENT ON STIPEND AND EVALUATION PROCESS.pdf"

print(f"Analyzing: {FILE_PATH}")

doc = pymupdf.open(FILE_PATH)
extracted_pages = []

for page_num in range(len(doc)):
    page = doc[page_num]
    # Extract markdown for THIS page only
    single_page_doc = pymupdf.open()
    single_page_doc.insert_pdf(doc, from_page=page_num, to_page=page_num)
    md_text = pymupdf4llm.to_markdown(single_page_doc, write_images=False)
    single_page_doc.close()
    
    extracted_pages.append({"page_number": page_num + 1, "text": md_text})
    

    # Write to file instead of print
    with open("debug_output.txt", "w", encoding="utf-8") as f:
        f.write(f"--- PAGE {page_num+1} RAW MARKDOWN ---\n")
        f.write(md_text)
        f.write("\n--------------------------------------\n")

doc.close()

# Now try chunking
print("Initializing Ingestion Class...")
ingestion = EnhancedPDFIngestion(
    embed_model=CONFIG["vector_db"]["embedding_model"],
    qdrant_url=CONFIG["vector_db"]["host"],
    collection_name=CONFIG["vector_db"]["collection_name"]
)

print("Running Chunking Logic...")
chunks = ingestion.chunk_pages_enhanced(
    pages=extracted_pages,
    doc_id="test_doc_id",
    doc_name="FELLOWSHIP AGREEMENT.pdf",
    doc_version="v1",
    metadata={"section_path": "Test Doc"}
)

with open("debug_output.txt", "a", encoding="utf-8") as f:
    f.write(f"\nGenerared {len(chunks)} chunks.\n")
    f.write("Inspecting chunks containing '5,000' or 'Stipend'...\n")

    for chunk in chunks:
        txt = chunk["text"]
        if "5,000" in txt or "Stipend" in txt or "Thousand" in txt:
            f.write(f"\n[CHUNK {chunk['chunk_index']}] Type: {chunk['chunk_type']}\n")
            f.write(f"Heading: {chunk.get('section_heading', 'N/A')}\n")
            f.write(f"Content:\n{txt}\n")
            f.write("-" * 30 + "\n")
