import sys
import os
import json

# Add root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../")))

from backend.retrieval.interactive_retriever import InteractiveRetriever
from backend.utils.config_loader import CONFIG
from backend.utils.logger import RakshaLogger

def test_legal_retrieval():
    RakshaLogger.section("⚖️ LEGAL RAG VERIFICATION TEST")
    
    retriever = InteractiveRetriever()
    retriever.reload_corpus()
    
    query = "Taxes & Statutory Deductions details"
    
    # 1. Test hybrid search with heading boost
    RakshaLogger.info("Test", f"🔍 Searching for: '{query}'")
    results = retriever.search_with_window(query, top_k=5, show_process=True)
    
    matched = results["matched_chunks"]
    
    found_tax_clause = False
    for i, chunk in enumerate(matched):
        heading = chunk.get("section_heading", "N/A")
        print(f"[{i+1}] Score: {chunk['score']:.4f} | Heading: {heading}")
        if "Tax" in heading:
            found_tax_clause = True
            RakshaLogger.success("Test", f"✅ Found Tax clause at rank {i+1} with heading '{heading}'")
    
    if not found_tax_clause:
        RakshaLogger.error("Test", "❌ Failed to prioritize Tax clause in top results.")
    
    # 2. Test Answering (Mocking AgentController logic)
    context = results["context"]
    intent = results["intent"]
    
    RakshaLogger.info("Test", f"🧠 Context length: {len(context)} | Intent: {intent}")
    
    if intent == "legal_clause":
        RakshaLogger.success("Test", "✅ Intent correctly identified as 'legal_clause'")
    else:
        RakshaLogger.warning("Test", f"⚠️ Intent was {intent}, expected 'legal_clause'")

if __name__ == "__main__":
    test_legal_retrieval()
