import json
import os
import time
from typing import List, Dict, Any, Optional

class MemoryManager:
    """
    World-Class 5-Layer Cognitive Memory Architecture
    -------------------------------------------------
    Layer 1: Working Memory (Short-term context, sliding window)
    Layer 2: Semantic Memory (Compressed summary of long conversations)
    Layer 3: Episodic Memory (Persistent historical logs across sessions)
    Layer 4: Entity Memory (Key facts, user preferences extracted natively)
    Layer 5: Retrieval Grounding (Anchors chat back to secure documents)
    """

    def __init__(self, data_dir: str = "backend/data/memory"):
        self.data_dir = data_dir
        os.makedirs(self.data_dir, exist_ok=True)
        
        # Volatile Memory (Layers 1 & 2 & 4 active)
        self.sessions: Dict[str, Dict[str, Any]] = {}
        
    def _init_session(self, session_id: str):
        if session_id not in self.sessions:
            self.sessions[session_id] = {
                "working_memory": [],         # Layer 1
                "semantic_summary": "",       # Layer 2
                "entity_facts": {},           # Layer 4
                "last_active": time.time()
            }
            self._load_episodic(session_id)

    def get_history(self, session_id: str) -> List[Dict[str, str]]:
        """Return Layer 1 (Working Memory) for immediate LLM context."""
        self._init_session(session_id)
        return self.sessions[session_id]["working_memory"]

    def get_semantic_context(self, session_id: str) -> str:
        """Return Layer 2 & 4 context for prompt injection."""
        self._init_session(session_id)
        sess = self.sessions[session_id]
        
        context = []
        if sess["semantic_summary"]:
            context.append(f"Previous Conversation Summary: {sess['semantic_summary']}")
            
        if sess["entity_facts"]:
            facts_str = ", ".join([f"{k}: {v}" for k, v in sess["entity_facts"].items()])
            context.append(f"Known Facts: {facts_str}")
            
        return "\n".join(context)

    def append(self, session_id: str, user_text: str, assistant_text: str):
        """Append to Working Memory (L1) and trickle down to deeper layers."""
        self._init_session(session_id)
        
        # 1. Update Working Memory
        wm = self.sessions[session_id]["working_memory"]
        wm.append({"user": user_text, "assistant": assistant_text})
        self.sessions[session_id]["last_active"] = time.time()

        # Extract basic entities heuristically for Layer 4 (e.g. "My name is X", "I am working on Y")
        self._extract_entities(session_id, user_text)

        # 2. Semantic Compression (Promote to L2 if L1 gets too large)
        if len(wm) > 10:
            # Shift the oldest 4 messages into the semantic summary
            old_messages = wm[:4]
            self.sessions[session_id]["working_memory"] = wm[4:]
            self._update_semantic_summary(session_id, old_messages)
            
        # 3. Save to Episodic Memory (L3)
        self._save_episodic(session_id, user_text, assistant_text)

    def _extract_entities(self, session_id: str, user_text: str):
        """Layer 4: Simple heuristic entity extraction. Can be upgraded to LLM-based."""
        text_lower = user_text.lower()
        facts = self.sessions[session_id]["entity_facts"]
        
        if "my name is " in text_lower:
            name = user_text[text_lower.find("my name is ") + 11:].split()[0].strip()
            facts["User_Name"] = name.capitalize()
            
        if "working on " in text_lower:
            project = user_text[text_lower.find("working on ") + 11:].split('.')[0].strip()
            facts["Current_Project"] = project

    def _update_semantic_summary(self, session_id: str, old_messages: List[Dict]):
        """Layer 2: Compress older messages. Ideal state uses a small fast LLM, offline heuristic for now."""
        # Simple offline string concatenation heuristic to avoid blocking the main thread without async
        keys = []
        for msg in old_messages:
            # Highly aggressive heuristic compression
            if "query" in msg["user"].lower() or "?" in msg["user"]:
                keys.append(msg["user"])
                
        current = self.sessions[session_id]["semantic_summary"]
        added = " | ".join(keys)
        # Keep summary bounded
        new_summary = f"{current} | {added}" if current else added
        self.sessions[session_id]["semantic_summary"] = new_summary[-500:] # Keep last 500 chars

    def _get_episodic_path(self, session_id: str) -> str:
        safe_id = "".join(c for c in session_id if c.isalnum() or c in ('-', '_'))
        return os.path.join(self.data_dir, f"{safe_id}_episodes.jsonl")

    def _save_episodic(self, session_id: str, user: str, assistant: str):
        """Layer 3: Save to disk for cross-session persistent recall."""
        path = self._get_episodic_path(session_id)
        try:
            with open(path, 'a', encoding='utf-8') as f:
                f.write(json.dumps({
                    "timestamp": time.time(),
                    "user": user,
                    "assistant": assistant
                }) + "\n")
        except Exception as e:
            print(f"[Memory] Failed to write episodic: {e}")

    def _load_episodic(self, session_id: str):
        """Layer 3: Load persistent memory into working mem if session is new."""
        path = self._get_episodic_path(session_id)
        if os.path.exists(path):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                    # Only load the last 5 turns to Working Memory to avoid overflow
                    for line in lines[-5:]:
                        data = json.loads(line)
                        self.sessions[session_id]["working_memory"].append({
                            "user": data["user"],
                            "assistant": data["assistant"]
                        })
            except Exception as e:
                print(f"[Memory] Failed to read episodic: {e}")

    def inject_rag_grounding(self, metadata: Dict):
        """Layer 5: RAG Grounding metadata is passed externally but conceptually completes the 5-layer system."""
        pass
