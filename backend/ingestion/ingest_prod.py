#!/usr/bin/env python3
"""
PROD INGESTION - Wipes DB and ingests from backend/prod_docs
"""

import os
import glob
import hashlib
import pymupdf
import pymupdf4llm
from backend.ingestion.fast_ingestion import EnhancedPDFIngestion
from backend.utils.config_loader import CONFIG

def main():
    print("\n" + "="*70)
    print("🚀 PROD INGESTION - STARTING FROM SCRATCH")
    print("="*70 + "\n")
    
    # 1. Initialize
    ingestion = EnhancedPDFIngestion(
        embed_model=CONFIG["vector_db"]["embedding_model"],
        qdrant_url=CONFIG["vector_db"]["host"],
        collection_name=CONFIG["vector_db"]["collection_name"]
    )
    
    # 2. WIPE DATABASE
    print("⚠️  WIPING COLLECTION to start fresh...")
    ingestion.create_collection(recreate=True)
    print("✅ Collection recreated and empty.\n")
    
    # 3. Find Docs
    prod_docs_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "prod_docs")
    pdf_paths = glob.glob(os.path.join(prod_docs_dir, "*.pdf"))
    
    if not pdf_paths:
        print(f"❌ No PDFs found in {prod_docs_dir}")
        return

    print(f"found {len(pdf_paths)} PDFs in {prod_docs_dir}")
    
    # 4. Ingest Loop
    for pdf_path in pdf_paths:
        doc_name = os.path.basename(pdf_path)
        print(f"\n📄 Processing: {doc_name}")
        print("-" * 70)
        
        try:
            # Extract pages
            print("Extracting...")
            doc = pymupdf.open(pdf_path)
            extracted_pages = []
            
            for page_num in range(len(doc)):
                page = doc[page_num]
                single_page_doc = pymupdf.open()
                single_page_doc.insert_pdf(doc, from_page=page_num, to_page=page_num)
                md_text = pymupdf4llm.to_markdown(single_page_doc, write_images=False)
                single_page_doc.close()
                extracted_pages.append({"page_number": page_num + 1, "text": md_text})
            
            doc.close()
            
            # Generate ID
            full_content = "\n".join(p["text"] for p in extracted_pages)
            doc_id = hashlib.sha256(full_content.encode('utf-8')).hexdigest()[:16]
            
            # Ingest
            result = ingestion.ingest_for_retrieval(
                doc_id=doc_id,
                extracted_pages=extracted_pages,
                metadata={
                    "filename": doc_name,
                    "section_path": f"Prod Docs > {doc_name}",
                    "pipeline_stage": "production",
                    "text_storage": "plaintext"
                }
            )
            print(f"✅ Success: {result}")
            
        except Exception as e:
            print(f"❌ Failed to ingest {doc_name}: {e}")

    print("\n" + "="*70)
    print("✅ PROD INGESTION COMPLETE")
    print("="*70 + "\n")

if __name__ == "__main__":
    main()
