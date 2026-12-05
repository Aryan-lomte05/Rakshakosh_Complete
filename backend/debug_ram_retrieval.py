from backend.retrieval.interactive_retriever import InteractiveRetriever
from backend.utils.config_loader import CONFIG
import time

def debug_retrieval():
    print("="*60)
    print("🔍 DEBUG: Testing Retrieval from 'ram' collection")
    print("="*60)
    
    # Force the collection name to be sure
    CONFIG["vector_db"]["collection_name"] = "ram"
    
    retriever = InteractiveRetriever()
    
    # Test queries that define the user's problem
    queries = [
        "What is the throughput?",
        "What is the stipend amount?",
        "Who is the Fellow?"
    ]
    
    for q in queries:
        print(f"\n❓ Query: {q}")
        start = time.time()
        results = retriever.search_with_window(q, top_k=5, show_process=True)
        elapsed = time.time() - start
        
        print(f"⏱️ Time: {elapsed:.3f}s")
        print(f"🎯 Matched Chunks: {len(results['matched_chunks'])}")
        
        if not results['matched_chunks']:
            print("❌ NO MATCHES FOUND!")
        else:
            for i, c in enumerate(results['matched_chunks']):
                print(f"   [{i+1}] Score: {c.get('score')} | Type: {c.get('chunk_type')} | Doc: {c.get('doc_name')}")
                print(f"       Preview: {c.get('text')[:100]}...")

if __name__ == "__main__":
    debug_retrieval()
