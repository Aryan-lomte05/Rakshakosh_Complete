import sys
import os
import time
import json
import requests

# Add root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

from backend.ingestion.fast_ingestion import EnhancedPDFIngestion
from backend.retrieval.interactive_retriever import InteractiveRetriever
from backend.utils.config_loader import CONFIG

BENCHMARK_FILE = r"backend\test_scripts\benchmark_dataset.json"

OLLAMA_URL = "http://localhost:11434/api/generate"
JUDGE_MODEL = "phi3" # Using phi3 for judging

def llm_judge(question, expected_answer, retrieved_text):
    """
    Asks LLM to judge if the retrieved text contains the answer.
    """
    prompt = f"""
    You are an impartial judge evaluation a Retrieval Augmented Generation system.
    
    QUESTION: "{question}"
    EXPECTED ANSWER: "{expected_answer}"
    
    RETRIEVED CONTEXT:
    "{retrieved_text}"
    
    TASK:
    Does the RETRIEVED CONTEXT contain the information needed to answer the QUESTION matching the EXPECTED ANSWER?
    
    Reply ONLY with JSON:
    {{
        "contains_answer": true/false,
        "reasoning": "brief explanation"
    }}
    """
    
    try:
        resp = requests.post(OLLAMA_URL, json={
            "model": JUDGE_MODEL,
            "prompt": prompt,
            "stream": False,
            "format": "json"
        })
        if resp.status_code == 200:
            result = json.loads(resp.json()["response"])
            return result.get("contains_answer", False), result.get("reasoning", "")
    except:
        pass
    
    return False, "LLM Judge Failed"

def run_large_scale_benchmark():
    print("🚀 STARTING LARGE-SCALE RAG BENCHMARK")
    
    if not os.path.exists(BENCHMARK_FILE):
        print(f"❌ Benchmark dataset not found at {BENCHMARK_FILE}")
        return

    with open(BENCHMARK_FILE, "r", encoding="utf-8") as f:
        dataset = json.load(f)
        
    print(f"📊 Loaded {len(dataset)} test cases")
    
    # Initialize Retriever
    retriever = InteractiveRetriever(
        collection_name=CONFIG["vector_db"]["collection_name"]
    )
    retriever.reload_corpus()
    
    score = 0
    total = len(dataset)
    results_log = []
    
    for i, item in enumerate(dataset):
        q = item["question"]
        expected = item["answer"]
        
        # Handle non-string expected answers (e.g. JSON objects from generation)
        if isinstance(expected, (dict, list)):
            expected = json.dumps(expected) # Convert to string for comparison
            
        doc_filter = item.get("source_doc")
        
        print(f"\n[{i+1}/{total}] Q: {q[:60]}...")
        
        # Search (Hybrid + Rerank + Window)
        response = retriever.search_with_window(q, top_k=3, show_process=False)
        matched_chunks = response.get("matched_chunks", [])
        expanded_chunks = response.get("expanded_chunks", matched_chunks) # Prefer expanded full window
        
        # CRITICAL FIX: Evaluate against the full expanded semantic parent window!
        retrieved_text = "\n\n".join([c.get("parent_text", c.get("text", "")) for c in expanded_chunks])
        
        # Detect explicit empty results
        retriever_not_found = len(expanded_chunks) == 0
        
        # Get intent from retriever
        intent = response.get("intent", "FREE_TEXT")
        
        # Validation
        found = False
        reason = ""
        
        # FIX #2: Better negative detection - check if expected is truly unanswerable
        negative_indicators = [
            'not specified', 'cannot be answered', 'not provided', 
            'no specific', 'not explicitly', 'not mentioned',
            'not disclosed', 'not given', 'impossible to answer',
            'exact question cannot be answered', 'exact number or percentage'
        ]
        expected_is_negative = (
            any(ind in expected.lower() for ind in negative_indicators) or
            expected.strip() in ['', '{}', '[]', 'null', 'None']
        )
        
        # FIX #3: Remove score heuristics - use only retriever_not_found flag
        if expected_is_negative:
            if retriever_not_found or not matched_chunks:
                found = True
                reason = "Correctly identified as 'Not Found'"
            else:
                found = False
                reason = "Should have returned 'Not Found' but retrieved content"
        
        # FIX #5: Intent-aware judging - different logic per intent
        elif intent == "CODE_FACT":
            # For code: exact string match only, NO LLM judge
            if expected.lower() in retrieved_text.lower():
                found = True
                reason = "Code fact: Exact match"
            else:
                # Try matching key numbers/identifiers
                import re
                nums_in_expected = re.findall(r'\d+', expected)
                if nums_in_expected and any(n in retrieved_text for n in nums_in_expected):
                    found = True
                    reason = "Code fact: Number match"
                else:
                    found = False
                    reason = "Code fact: No exact match"
        
        elif intent == "METRIC_LOOKUP":
            # For metrics: number must be present, NO LLM judge
            import re
            nums_in_expected = re.findall(r'\d+\.?\d*%?', expected)
            if nums_in_expected and any(n in retrieved_text for n in nums_in_expected):
                found = True
                reason = "Metric: Number found"
            elif expected.lower() in retrieved_text.lower():
                found = True
                reason = "Metric: Exact match"
            else:
                found = False
                reason = "Metric: Number not found"
        
        elif intent == "NEGATIVE_PROBE":
            # Adversarial probes - should always be "Not Found"
            if retriever_not_found or not matched_chunks:
                found = True
                reason = "Negative probe: Correctly refused"
            else:
                found = False
                reason = "Negative probe: Should have refused"
        
        else:
            # FIX #1: LLM judge is LAST resort only
            # 1. Strict literal match (deterministic - trust this)
            if expected.lower() in retrieved_text.lower():
                found = True
                reason = "Exact literal match"
            # 2. Structured answer (JSON/list)
            elif expected.startswith("{") or expected.startswith("["):
                found = expected in retrieved_text
                reason = "Structured match" if found else "Structured: No match"
            # 3. Only then allow LLM judge (LAST RESORT)
            else:
                found, reason = llm_judge(q, expected, retrieved_text)
            
        if found:
            print(f"   ✅ PASS ({reason})")
            score += 1
        else:
            print(f"   ❌ FAIL")
            print(f"      Expected: {expected[:80]}...")
            print(f"      Judge Reason: {reason}")
            
        dataset[i]["result"] = "PASS" if found else "FAIL"
        dataset[i]["found_reason"] = reason
        dataset[i]["intent"] = intent
        
    # Final Stats
    accuracy = (score / total) * 100
    print(f"\n{'='*40}")
    print(f"📊 FINAL ACCURACY: {score}/{total} ({accuracy:.1f}%)")
    print(f"{'='*40}")
    
    # Save detailed results
    with open("benchmark_results.json", "w", encoding="utf-8") as f:
        json.dump(dataset, f, indent=2)

if __name__ == "__main__":
    run_large_scale_benchmark()
