import sys
import json
import logging
import os
from backend.ai_model.agent.agent_controller import AgentController

def test_memory():
    # Setup simple logging to capture our assertions
    logging.basicConfig(level=logging.INFO)
    print("🚀 Initializing Agent System (Loading 5-Layer Memory)...")
    agent = AgentController()

    queries = [
        "Hello! My name is Aryan and I am working on the RakshaKosh system revamp.",
        "What is the overall similarity of the loadbalancer.pdf report?",
        "Who am I and what project am I working on?",
    ]

    session = "test_memory_revamp_001"
    
    # Pre-clear episodic for a clean test
    safe_id = "".join(c for c in session if c.isalnum() or c in ('-', '_'))
    ep_file = os.path.join("backend/data/memory", f"{safe_id}_episodes.jsonl")
    if os.path.exists(ep_file):
        os.remove(ep_file)

    for q in queries:
        print(f"\n======================================")
        print(f"👤 USER: {q}")
        print(f"🤖 AGENT: ", end="")
        
        full_buffer = ""
        try:
            for chunk_str in agent.stream_query(session, q):
                try:
                    chunk = json.loads(chunk_str)
                    if chunk['type'] == 'token':
                        content = chunk['content']
                        sys.stdout.write(content)
                        sys.stdout.flush()
                        full_buffer += content
                except json.JSONDecodeError:
                    pass
        except Exception as e:
            print(f"\n[!] Error during stream: {e}")
            
        print("\n======================================\n")

if __name__ == "__main__":
    test_memory()
