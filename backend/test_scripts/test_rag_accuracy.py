
import sys
import os
import time
import json

# Add root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

from backend.ingestion.fast_ingestion import EnhancedPDFIngestion
from backend.retrieval.interactive_retriever import InteractiveRetriever
from backend.utils.config_loader import CONFIG

# Test Data: A fake "Secret Report" with very specific, minute phrases
TEST_DOC_NAME = "Project_Chimera_Protocol.pdf"
TEST_CONTENT = """
TOP SECRET / EYES ONLY

Project Chimera Protocol - Phase 1 Overview

1. The activation code for the backup generator is "Alpha-Nine-Tango-Zulu". 
   Operators must whisper this into the voice module.
   
2. In the event of a containment breach, the secondary hatch located at Sector 7G 
   must be manually sealed using the "Red-Handled Wrench #42".
   
3. The chemical formula for the catalyst is C24H30N4O5, also known as "Viper's Nectar".
   It reacts violently if exposed to temperatures above 45.5 degrees Celsius.
   
4. Meeting point for extraction is exactly at coordinates 34.0522 N, 118.2437 W. 
   Look for a man wearing a "Neon Green Tie" holding a copy of "Dune".

5. The system root password is "Tr0ub4dor&3". Do not write this down.
"""

QUERIES = [
    ("What is the generator activation code?", "Alpha-Nine-Tango-Zulu"),
    ("Which tool closes the hatch in Sector 7G?", "Red-Handled Wrench #42"),
    ("What is the catalyst formula?", "C24H30N4O5"),
    ("Who should I look for at the extraction point?", "Neon Green Tie"),
    ("What triggers the catalyst reaction?", "45.5 degrees Celsius"),
    ("System root password?", "Tr0ub4dor&3")
]

def generate_test_pdf():
    """Create a dummy PDF for ingestion testing"""
    import pymupdf
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 50), TEST_CONTENT)
    
    test_docs_dir = os.path.join(os.path.dirname(__file__), "../../backend/test_docs")
    os.makedirs(test_docs_dir, exist_ok=True)
    path = os.path.join(test_docs_dir, TEST_DOC_NAME)
    doc.save(path)
    return path

def run_test():
    print("🚀 STARTING E2E RAG BENCHMARK")
    
    # 1. Create Test Doc
    pdf_path = generate_test_pdf()
    print(f"📄 Created test document: {TEST_DOC_NAME}")
    
    # 2. Ingest
    print("\n🔄 Ingesting Document...")
    ingestor = EnhancedPDFIngestion(
        collection_name=CONFIG["vector_db"]["collection_name"]
    )
    
    # Extract page manually to mimic flow
    import hashlib
    doc_id = hashlib.md5(TEST_CONTENT.encode()).hexdigest()[:8]
    
    ingestor.ingest_for_retrieval(
        doc_id=doc_id,
        extracted_pages=[{"page_number": 1, "text": TEST_CONTENT}],
        metadata={"filename": TEST_DOC_NAME}
    )
    print("✅ Ingestion Complete")
    
    # 3. Initialize Retriever
    print("\n🔍 Initializing Retriever...")
    retriever = InteractiveRetriever(
        collection_name=CONFIG["vector_db"]["collection_name"]
    )
    # Force reload to pick up new doc
    retriever.reload_corpus()
    
    # 4. Run Queries
    print("\n🧪 Running Accuracy Tests...")
    score = 0
    total = len(QUERIES)
    
    for q, expected in QUERIES:
        print(f"\n❓ Query: {q}")
        print(f"   Target: '{expected}'")
        
        # Test HYBRID search first (Broad)
        results = retriever.search_with_window(q, top_k=3, show_process=False)
        matched_chunks = results["matched_chunks"]
        
        found = False
        retrieved_text = ""
        
        # Check if any top-3 chunk contains the keyword
        for i, chunk in enumerate(matched_chunks):
            if expected.lower() in chunk["text"].lower():
                found = True
                retrieved_text = chunk["text"]
                print(f"   ✅ Found in Rank {i+1} (Score: {chunk.get('rerank_score', 0):.4f})")
                break
        
        if not found:
            print(f"   ❌ FAILED to retrieve. Top result:")
            if matched_chunks:
                top_text = matched_chunks[0]['text']
                print(f"      Top Chunk ID: {matched_chunks[0].get('id', 'unknown')}")
                print(f"      Full Text: {repr(top_text)}")
                print(f"      Expected: {repr(expected)}")
                print(f"      In text? {expected.lower() in top_text.lower()}")
        else:
            score += 1
            
    # 5. Summary
    accuracy = (score / total) * 100
    print(f"\n📊 FINAL SCORE: {score}/{total} ({accuracy:.1f}%)")
    
    if accuracy < 100:
        print("⚠️  Recommendation: Adjust chunk overlap or BMS25/Hybrid weights.")
    else:
        print("✨ System is optimized for fine-grained retrieval.")

if __name__ == "__main__":
    run_test()
