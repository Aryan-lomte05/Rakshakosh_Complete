import os
import glob
import hashlib
import pymupdf
try:
    import pymupdf4llm
    HAS_PYMUPDF4LLM = True
except ImportError:
    HAS_PYMUPDF4LLM = False
    print("⚠️ pymupdf4llm not found, falling back to standard text extraction")

from backend.ingestion.fast_ingestion import EnhancedPDFIngestion
from backend.utils.config_loader import CONFIG
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams

TEST_DOCS_DIR = r"backend\test_docs"

def ingest_all():
    print("🚀 STARTING BATCH INGESTION")
    
    collection_name = CONFIG["vector_db"]["collection_name"]
    vector_size = 768  # Standard for BGE-Base-EN-v1.5
    
    # 1. Recreate Collection (CRITICAL for clean state)
    print(f"♻️  Resetting collection '{collection_name}'...")
    client = QdrantClient(url=CONFIG["vector_db"]["host"])
    client.recreate_collection(
        collection_name=collection_name,
        vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE)
    )
    print("✅ Collection reset complete.")

    # 2. Initialize Ingestion
    ingestion = EnhancedPDFIngestion(
        embed_model=CONFIG["vector_db"]["embedding_model"],
        qdrant_url=CONFIG["vector_db"]["host"],
        collection_name=collection_name
    )
    
    # Get all PDFs
    pdf_files = glob.glob(os.path.join(TEST_DOCS_DIR, "*.pdf"))
    if not pdf_files:
        print("❌ No PDFs found in", TEST_DOCS_DIR)
        return

    print(f"found {len(pdf_files)} PDFs")
    
    for pdf_path in pdf_files:
        doc_name = os.path.basename(pdf_path)
        print(f"\nProcessing: {doc_name}...")
        
        try:
            doc = pymupdf.open(pdf_path)
            extracted_pages = []
            
            for page_num in range(len(doc)):
                page = doc[page_num]
                # Extract text (use markdown if available, else plain text)
                if HAS_PYMUPDF4LLM:
                    single_page_doc = pymupdf.open()
                    single_page_doc.insert_pdf(doc, from_page=page_num, to_page=page_num)
                    text_content = pymupdf4llm.to_markdown(single_page_doc, write_images=False)
                    single_page_doc.close()
                else:
                    text_content = page.get_text()
                
                extracted_pages.append({"page_number": page_num + 1, "text": text_content})
            
            doc.close()
            
            # Generate ID
            full_content = "\n".join(p["text"] for p in extracted_pages)
            doc_id = hashlib.sha256(full_content.encode('utf-8')).hexdigest()[:16]
            
            result = ingestion.ingest_for_retrieval(
                doc_id=doc_id,
                extracted_pages=extracted_pages,
                metadata={
                    "filename": doc_name,
                    "section_path": f"TestDocs > {doc_name}",
                    "pipeline_stage": "fast",
                    "text_storage": "plaintext"
                }
            )
            print(f"✅ Ingested {result['chunks_created']} chunks")
            
        except Exception as e:
            print(f"❌ Failed to ingest {doc_name}: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    ingest_all()
