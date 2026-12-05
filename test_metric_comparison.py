
import sys
import os
import requests
import json
import time

API_URL = "http://127.0.0.1:8000/chat/stream"

def run_query(query, description):
    print(f"\n--- {description} ---")
    print(f"Query: {query}")
    
    payload = {
        "query": query,
        "user_id": "test_user",
        "stream": True,
        "mode": "raw" # Use raw mode to force retrieval pipeline without full LLM creativity if possible, but AgentController usually handles it.
    }
    
    response_text = ""
    try:
        with requests.post(API_URL, json=payload, stream=True) as r:
            if r.status_code != 200:
                print(f"Error: {r.status_code} - {r.text}")
                return
            
            for line in r.iter_lines():
                if line:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "token":
                            print(data["content"], end="", flush=True)
                            response_text += data["content"]
                        elif data.get("type") == "status":
                             # Optional: print status
                             pass 
                    except:
                        pass
        print("\n")
        return response_text
    except Exception as e:
        print(f"Request failed: {e}")
        return ""

if __name__ == "__main__":
    # Test 1: Lowest Similarity (Should be 0%)
    ans1 = run_query("Which pdf had the lowest overall similarity", "Finding Lowest Similarity")
    
    if "0%" in ans1 and "Team QuadCopters" in ans1:
        print("✅ TEST 1 PASSED: Found 0% and Team QuadCopters")
    else:
        print("❌ TEST 1 FAILED")

    # Test 2: Specific Lookup (LoadBalancer should be 4%)
    ans2 = run_query("What is the overall similarity of LoadBalancer", "Specific Lookup")
    if "4%" in ans2:
        print("✅ TEST 2 PASSED: Found 4%")
    else:
        print("❌ TEST 2 FAILED")

    # Test 3: Missing Metric (Negative Test)
    # Asking for 'voltage' in a document that doesn't have it (e.g. Integrity Audit)
    # Or just a nonsensical metric
    ans3 = run_query("Which pdf had the lowest wxyz_metric?", "Negative Test - Nonsense Metric")
    # This might fall back to LLM since 'wxyz_metric' is not in our known list?
    # Actually, IntentClassifier won't detect METRIC_COMPARISON because no metric term is present.
    # So it will be INFORMATION intent.
    
    # Test 4: Known Metric but Missing Data?
    # "Which pdf had the lowest flight time?" 
    # Only Quadcopter has flight time.
    ans4 = run_query("Which pdf had the lowest flight time?", "Flight Time Comparison")
    if "flight time" in ans4.lower():
        print("✅ TEST 4 PASSED: Discussed flight time")
    else:
        print("⚠️ TEST 4: Check output manually")

