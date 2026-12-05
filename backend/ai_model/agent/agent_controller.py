import json
import difflib
import time
from typing import Generator, List, Dict, Any
from typing import Generator, List, Dict, Any
from backend.utils.logger import RakshaLogger
from backend.utils.config_loader import CONFIG

from backend.ai_model.agent.intent_classifier import IntentClassifier
from backend.ai_model.agent.agent_types import AgentIntent
from backend.ai_model.agent.refusal_guard import RefusalGuard
from backend.ai_model.rag.retriever_bridge import RetrieverBridge
from backend.ai_model.rag.context_builder import ContextBuilder
from backend.ai_model.rag.rag_prompt import build_rag_prompt
from backend.ai_model.rag.generator import DocumentGroundedGenerator
from backend.ai_model.rag.metric_store import MetricStore  # Priority 1: Hard Routing
from backend.ai_model.llm.ollama_client import OllamaClient
# from backend.ai_model.rag.llm_reranker import LLMReranker # REMOVED: Using CrossEncoder only
from langchain_ollama import OllamaLLM
from backend.ai_model.conversation.memory_manager import MemoryManager

try:
    from langdetect import detect as detect_lang
except ImportError:
    detect_lang = lambda x: "en"

# PII Redaction Patterns (USP: Security Hardening)
import re
import os
PII_PATTERNS = [
    (r'\b\d{4}[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b', '[REDACTED-CARD]'),  # Credit Card
    (r'\b\d{3}[-.]?\d{2}[-.]?\d{4}\b', '[REDACTED-SSN]'),  # SSN
    (r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '[REDACTED-EMAIL]'),  # Email
    (r'\b(?:\+91[\-\s]?)?[789]\d{9}\b', '[REDACTED-PHONE]'),  # Indian Mobile
    (r'\b\d{12}\b', '[REDACTED-AADHAAR]'),  # Aadhaar Number
]

def redact_pii(text: str) -> str:
    """Remove sensitive PII from text before logging."""
    for pattern, replacement in PII_PATTERNS:
        text = re.sub(pattern, replacement, text)
    return text

class AgentController:
    """
    The 'Brain' of RakshaKosh.
    Orchestrates the 14-step RAG pipeline:
    Intent -> Retrieve -> RBAC -> Rerank -> Prompt -> Stream -> Audit.
    """
    
    def _get_golden_examples(self, query: str) -> list[str]:
        """
        Retrieves relevant past successful Q&A pairs (Active Learning).
        Uses Jaccard similarity for speed (Offline/Airgapped friendly).
        """
        golden_path = "backend/data/golden_dataset.jsonl" # Relative path might need adjustment
        if not os.path.exists(golden_path):
            return []
            
        examples = []
        query_words = set(query.lower().split())
        
        try:
            with open(golden_path, "r", encoding="utf-8") as f:
                for line in f:
                    entry = json.loads(line)
                    cached_q_words = set(entry["query"].lower().split())
                    
                    # Jaccard Sim
                    intersection = len(query_words.intersection(cached_q_words))
                    union = len(query_words.union(cached_q_words))
                    score = intersection / union if union else 0
                    
                    if score > 0.3: # Threshold for relevance
                        examples.append(f"Q: {entry['query']}\nA: {entry['response_snippet']}...")
                        
            return examples[:2] # Return top 2
        except:
            return []

    def __init__(self):
        RakshaLogger.info("Agent", "Initializing RakshaAgent Controller...")
        self.retriever = RetrieverBridge()
        
        self.intent_classifier = IntentClassifier()
        self.context_builder = ContextBuilder()
        self.refusal_guard = RefusalGuard()
        self.memory = MemoryManager()
        self.metric_generator = DocumentGroundedGenerator() # Deterministic Logic Engine
        self.metric_store = MetricStore()  # Priority 1: Hard Routing for Metrics
        
        # Advanced Modules (USP 1.1, 1.3)
        from backend.retrieval.semantic_cache import SemanticCache
        from backend.ai_model.rag.query_decomposer import QueryDecomposer
        
        self.cache = SemanticCache()
        self.decomposer = QueryDecomposer()
        
        # Initialize Model (Robust Fallback Sequence)
        # We try to load the "Best" model first, then degrade gracefully.
        candidate_models = [CONFIG["llm"]["default_model"]] + CONFIG["llm"]["fallback_models"]
        
        model_loaded = False
        for model in candidate_models:
            try:
                self.set_model(model)
                model_loaded = True
                break
            except Exception as e:
                RakshaLogger.warning("Agent", f"⚠️ Failed to load '{model}': {e}")
        
        if not model_loaded:
             RakshaLogger.critical("Agent", "🔥 SYSTEM FAILURE: No usable AI models found (checked Llama3.1/Phi3).")

    def set_model(self, model_name: str):
        """
        Dynamically switch the underlying LLM model.
        """
        RakshaLogger.info("Agent", f"🔄 Switching Model to: {model_name}...")
        
        try:
            # Initialize
            self.llm = OllamaLLM(model=model_name)
            # self.reranker = LLMReranker(model_name=model_name) # REMOVED: Standardized on MiniLM
            self.current_model = model_name
            
            # Validation PING (Quick check)
            self.llm.invoke("hi") 
            
            RakshaLogger.success("Agent", f"✅ Model Switched to: {model_name}")
            return self.current_model
            
        except Exception as e:
            RakshaLogger.error("Agent", f"❌ Failed to switch to {model_name}: {e}")
            raise e


    def stream_query(self, session_id: str, user_query: str, user_id: str = "demo_user", mode: str = "raw") -> Generator[str, None, None]:
        """
        Main entry point for "PROCESS 3".
        Yields JSON strings:
        - {"type": "token", "content": "..."}
        - {"type": "metadata", ...}
        """

        start_time = time.time()
        RakshaLogger.section(f"QUERY: {redact_pii(user_query)}")  # PII SAFE
        
        # Step 1: Language Detection (USP 3.1)
        try:
            detected_lang = detect_lang(user_query)
        except:
            detected_lang = "en"
        
        
        # Step 2: Intent & Enhancement (USP 1.3, 1.4)
        yield json.dumps({"type": "status", "content": "🧠 Accessing Memory..."}) + "\n"
        
        # --- USP 1.3: SEMANTIC CACHE (Hyper-Fast Retrieval) ---
        # "God Mode": If we've seen this exact thought before, recall it instantly (O(1)).
        cached_response = None # self.cache.lookup(user_query)
        if cached_response and mode != "debug": # Skip cache if debugging
             RakshaLogger.success("Agent", "⚡ Semantic Cache HIT - Returning Instant Response")
             yield json.dumps({"type": "status", "content": "⚡ Recalling from long-term memory..."}) + "\n"
             yield json.dumps({"type": "token", "content": cached_response["content"]}) + "\n"
             yield json.dumps(cached_response["metadata"]) + "\n"
             return

        history = self.memory.get_history(session_id)
        intent = self.intent_classifier.classify(user_query, has_history=bool(history))
        RakshaLogger.info("Agent", f"🧠 Intent Detected: {intent}")
        
        # --- USP 1.1: QUERY DECOMPOSITION (Deep Reasoning) ---
        # If query is complex (COMPARISON or REASONING), break it down.
        sub_queries = [user_query]
        if intent in [AgentIntent.COMPARISON, AgentIntent.REASONING] and mode == "deep":
             RakshaLogger.info("Agent", "🧩 Complex Query Detected. Decomposing...")
             yield json.dumps({"type": "status", "content": "🧩 Decomposing complex thought..."}) + "\n"
             sub_queries = self.decomposer.decompose(user_query)
        
        # Basic enhancement (e.g. synonym expansion could go here)
        # For now, we rely on Retrieval Bridge's internal enrichment.

        # ============================================================
        # PRIORITY 1: HARD ROUTING FOR METRICS (Compliance RAG)
        # REMOVED: Causing false negatives for narrative metrics.
        # We now rely on InteractiveRetriever's hybrid boosting.
        # ============================================================
        # if intent in [AgentIntent.METRIC_LOOKUP, AgentIntent.COMPARISON]:
        #    ... (Logic removed to allow fallback to retrieval) ...

        # --- USP: Conversational Personality ---
        # If greeting or chitchat, bypass RAG and answer directly with persona
        if intent in [AgentIntent.GREETING, AgentIntent.CHITCHAT]:
            RakshaLogger.info("Agent", f"💬 Conversational Intent: {intent} - Bypassing RAG")
            
            persona_prompt = f"""You are RakshaKosh, a defense-grade offline AI agent designed for secure document analysis.
You are professional, highly intelligent, and focused on data sovereignty.
You were built to operate in air-gapped environments.

User says: "{user_query}"

Respond conversationally but maintain your professional 'defense AI' persona.
Keep it brief and helpful.
Do not make up facts about the documents, as you haven't looked at them for this query.
"""
            # Stream response directly
            for chunk in self.llm.stream(persona_prompt):
                yield json.dumps({"type": "token", "content": chunk}) + "\n"
                
            # Yield empty metadata to complete stream
            yield json.dumps({
                "type": "metadata",
                "confidence": 1.0,
                "citations": [],
                "sources": [],
                "language": detected_lang
            }) + "\n"
            
            # Save to memory and exit
            # (In real app, we'd capture the full response to save, but for stream we skip for now or accumulate)
            return

        # Step 3: Cross-Lingual Translation & Hinglish Normalization (USP 3.2, 3.3)
        # We use the Local LLM itself for translation to ensure zero internet usage.
        
        detected_lang = "en"
        query_for_retrieval = user_query
        
        # Heuristics for Hinglish/Hindi
        is_devanagari = any(ord(c) > 127 for c in user_query)
        hinglish_keywords = ["kya", "hai", "kaise", "batao", "fark", "aur", "mai", "nahi", "hota"]
        is_hinglish = any(kw in user_query.lower().split() for kw in hinglish_keywords)
        
        if is_devanagari or is_hinglish:
            try:
                RakshaLogger.info("Agent", f"🌏 {'Devanagari' if is_devanagari else 'Hinglish'} Input Detected. Normalizing (Offline)...")
                yield json.dumps({"type": "status", "content": "🔄 Decrypting Language (Offline)..."}) + "\n"
                
                # Use the Local LLM to translate (Airgapped)
                # Prompt optimized for Phi3
                translation_prompt = f"Translate to English. Output ONLY the translation.\n\nText: {user_query}"
                query_for_retrieval = self.llm.invoke(translation_prompt).content.strip()
                
                # Clean up if model is chatty
                if "Translation:" in query_for_retrieval:
                    query_for_retrieval = query_for_retrieval.split("Translation:")[-1].strip()
                
                detected_lang = "hi" # Set context to Hindi for final response
                
                RakshaLogger.success("Agent", f"Translated (Offline): '{user_query}' -> '{query_for_retrieval}'")
            except Exception as e:
                RakshaLogger.warning("Agent", f"Offline Translation failed: {e}")

        # Step 3-4: Retrieval (Hybrid Pipeline + Multi-Hop)
        yield json.dumps({"type": "status", "content": "🔍 Scanning secure documents..."}) + "\n"
        
        all_retrieved_chunks = []
        
        for sub_q in sub_queries:
            # Handle Translation for each sub-query if needed (Offline)
            final_sub_q = sub_q
            if detected_lang != "en":
                 # Simplify: We rely on the initial translation instruction logic or re-translate
                 # For now, let's assume sub-queries triggered from English decomposition are English.
                 # If user query was Hindi -> Translated -> Decomposed in English -> OK.
                 final_sub_q = sub_q

            RakshaLogger.info("Agent", f"🔍 Retrieving for sub-query: '{final_sub_q}'")
            
            chunks = self.retriever.retrieve(
                query=final_sub_q, # Use Decomposed Sub-Query
                conversation_history=history,
                intent=intent,
                mode=mode
            )
            all_retrieved_chunks.extend(chunks)

        # Deduplicate chunks based on unique ID
        unique_chunks = {c.get('id', hash(c.get('text', ''))): c for c in all_retrieved_chunks}.values()
        retrieved_chunks = list(unique_chunks)
        
        RakshaLogger.info("Agent", f"🔍 Total Retrieved {len(retrieved_chunks)} raw chunks from {len(sub_queries)} sub-queries")

        # Step 5: RBAC Filtering (USP 4.1)
        allowed_chunks = self._filter_rbac(user_id, retrieved_chunks)
        
        # Step 6: Reranking & Filtering
        if mode != "raw":
             yield json.dumps({"type": "status", "content": f"🧠 Neural Reranking ({len(allowed_chunks)} chunks)..."}) + "\n"
        
        # NOTE: If mode="raw", 'score' might be from BM25/Vector, not LLM. Adjust threshold?
        # Lowered from 0.3 to 0.15 to avoid filtering out legal sections that may score lower in RRF
        final_chunks = [c for c in allowed_chunks if c.get('score', 0.5) > 0.15]
        
        # Rerank again if we have too many chunks from multi-hop (Use MiniLM)
        if len(final_chunks) > 10 and mode != "raw":
             # Use the underlying retriever's reranker (MiniLM) for final consolidation
             final_chunks = self.retriever.retriever.rerank(user_query, final_chunks, top_k=5)
        
        RakshaLogger.info("Agent", f"📉 After Rerank/Filter: {len(final_chunks)} chunks")

        # Step 9: Context & Prompt (USP 2.2)
        yield json.dumps({"type": "status", "content": "📝 Synthesizing answer..."}) + "\n"
        context_text, citations_metadata = self.context_builder.build(final_chunks)
        
        # Append Language Instruction to context or prompt
        lang_instruction = ""
        if detected_lang != "en":
            lang_instruction = f"\n\nIMPORTANT: The user asked in {detected_lang} (Hindi/Regional). You MUST answer in {detected_lang} (Devanagari script if Hindi). Maintain professional tone."
        
        # USP 5.1: Self-Improving System (Few-Shot Injection)
        golden_examples = self._get_golden_examples(user_query)
        few_shot_context = ""
        if golden_examples:
            RakshaLogger.info("Agent", f"🌟 Learning from {len(golden_examples)} past successful interactions")
            few_shot_context = "\n\n=== LEARNED PATTERNS (PAST SUCCESS) ===\n" + "\n".join(golden_examples)
        
        # Auto-detect legal documents and force legal mode for better extraction
        legal_doc_keywords = ["fellowship", "agreement", "contract", "policy", "terms"]
        is_legal_doc = any(keyword in final_chunks[0].get("doc_name", "").lower() 
                          for keyword in legal_doc_keywords) if final_chunks else False
        
        # Force legal mode for legal documents unless user explicitly chose a mode
        if is_legal_doc and mode == "raw":
            mode = "legal"
            RakshaLogger.info("Agent", "📜 Legal document detected -> Switching to LEGAL extraction mode")
        
        prompt = build_rag_prompt(
            query=user_query, # Keep original query for intent/nuance
            context=context_text + lang_instruction + few_shot_context, # Inject instruction + Learning
            intent=intent,
            history=history,
            mode=mode,
            chunk_count=len(final_chunks)
        )
        
        RakshaLogger.info("Agent", f"📝 Context Length: {len(context_text)} chars")
        RakshaLogger.debug("Agent", f"Context Preview: {context_text[:200]}...")
        
        # USP: 5-Layer Deep Memory Semantic Injection
        semantic_context = self.memory.get_semantic_context(session_id)
        if semantic_context:
            prompt = f"=== USER PROFILE & LONG-TERM MEMORY ===\n{semantic_context}\n=================================\n\n" + prompt
            RakshaLogger.info("Agent", f"🧠 Injected Semantic Profile Memory.")

        # Step 10: Generation (Streaming) (USP 2.6)
        
        # 10a. Deterministic Metric Comparator Check (The "Math Fix")
        if intent == AgentIntent.COMPARISON:
             forced_response = self.metric_generator._handle_metric_comparison(user_query, final_chunks)
             if forced_response:
                  RakshaLogger.success("Agent", "🧠 Using Deterministic Metric Comparator (Bypassing LLM)")
                  yield json.dumps({"type": "token", "content": forced_response.answer}) + "\n"
                  yield json.dumps({"type": "stop"}) + "\n" # Ensure Stream ends
                  return
             else:
                  # HARD GATE: If comparison intent detected but not handleable, do not hallucinate
                  yield json.dumps({"type": "token", "content": "Not Found (No comparable metrics found in retrieved context)."}) + "\n"
                  yield json.dumps({"type": "stop"}) + "\n"
                  return
        
        # 10c. Deterministic Metric Lookup (The "Similarity Fix")
        if intent == AgentIntent.METRIC_LOOKUP:
             forced_response = self.metric_generator._handle_metric_lookup(user_query, final_chunks)
             if forced_response:
                  RakshaLogger.success("Agent", "🧠 Using Deterministic Metric Lookup (Bypassing LLM)")
                  yield json.dumps({"type": "token", "content": forced_response.answer}) + "\n"
                  yield json.dumps({"type": "stop"}) + "\n" # Ensure Stream ends
                  return
             else:
                  # Fallback to LLM if deterministic lookup fails (e.g. Metric is in prose)
                  RakshaLogger.info("Agent", "⚠️ Structured metric not found - Falling back to LLM synthesis")
                  pass 

        # Step 10b: "Sub-2-second Response" -> We start yielding immediately.
        full_response_buffer = ""
        
        try:
            # Stream tokens from Ollama
            # Logic: We use 'stream' which yields chunks.
            for token in self.llm.stream(prompt):
                if token:
                   full_response_buffer += token
                   yield json.dumps({"type": "token", "content": token}) + "\n"
                   
            # Step 11: Finalize & Cache (USP 1.3)
            # CACHE DISABLED: Was poisoning results with wrong answers
            # if full_response_buffer and mode != "debug":
            #      # Calculate confidence (Mock/Heuristic based on retrieval score)
            #      confidence_score = 0.9 if len(final_chunks) > 0 else 0.5
            #      
            #      # Cache High-Confidence Responses (USP 1.3)
            #      if confidence_score > 0.8:
            #          try:
            #              cache_payload = {
            #                  "content": full_response_buffer,
            #                  "metadata": {
            #                      "type": "metadata",
            #                      "confidence": confidence_score,
            #                      "citations": citations_metadata,
            #                      "sources": [c["doc_name"] for c in final_chunks],
            #                      "language": detected_lang
            #                  }
            #              }
            #              self.cache.store(user_query, cache_payload)
            #              RakshaLogger.success("Agent", "💾 High-Confidence Response Cached")
            #          except Exception as cache_err:
            #             RakshaLogger.warning("Agent", f"Cache Store Failed: {cache_err}")
            pass  # Cache disabled until retrieval accuracy improves

            RakshaLogger.success("Agent", f"✅ Query Complete ({time.time() - start_time:.2f}s)")
            
            # Final Metadata
            yield json.dumps({
                "type": "metadata",
                "confidence": 0.9 if len(final_chunks) > 0 else 0.5,
                "citations": citations_metadata, 
                "sources": [c["doc_name"] for c in final_chunks],
                "language": detected_lang
            }) + "\n"

        except GeneratorExit:
             RakshaLogger.info("Agent", "🛑 Generation stopped by user (GeneratorExit)")
             return

        except Exception as gen_err:
             RakshaLogger.error("Agent", f"Model Generation Failed: {gen_err}")
             # DEBUG: Expose error to User to see what's wrong
             yield json.dumps({"type": "token", "content": f"\n\n[System Error: {str(gen_err)}]\nAttempting graceful degradation..."}) + "\n"
             full_response_buffer = "[Error]"

        # Step 11: Confidence Calculation (USP 2.4)
        
        # 🔍 RETRIEVAL DEBUG LOGGING (User Request)
        print(f"\n{'='*60}")
        print(f"🧐 RAG DEBUG: RETRIEVED {len(final_chunks)} CHUNKS FOR QUERY: '{user_query}'")
        print(f"{'='*60}")
        
        for i, chunk in enumerate(final_chunks):
            # Check for direct section heading match
            heading = chunk.get("section_heading", "").lower()
            q_lower = user_query.lower()
            if heading and any(word in heading for word in q_lower.split() if len(word) > 3):
                chunk["heading_match"] = True
                RakshaLogger.info("Agent", f"🏛️ Legal Anchor Found: Section '{chunk['section_heading']}' aligns with query.")
            
            print(f"\n[RETRIEVED CHUNK #{i+1}] | Doc: {chunk.get('doc_name')} | Page: {chunk.get('page_start')} | Score: {chunk.get('rerank_score', chunk.get('score', 0)):.4f}")
            print(f"--- TEXT CONTENT START ---")
            print(chunk.get("text", "")[:500] + "..." if len(chunk.get("text", "")) > 500 else chunk.get("text", ""))
            print(f"--- TEXT CONTENT END ---")
        
        print(f"{'='*60}\n")
        
        confidence_score = self._calculate_confidence(final_chunks, full_response_buffer, citations_metadata)

        # Step 13: Audit/Memory
        self.memory.append(session_id, user_query, full_response_buffer)
        
        # --- USP 1.3: CACHE WRITE ---
        # DISABLED: Cache was poisoning results
        # if confidence_score > 0.8 and mode != "debug":
        #      try:
        #          cache_payload = {
        #              "content": full_response_buffer,
        #              "metadata": {
        #                 "type": "metadata",
        #                 "confidence": confidence_score,
        #                 "citations": citations_metadata,
        #                 "sources": [{"doc_name": c["doc_name"], "page": c["page_start"]} for c in final_chunks[:5]],
        #                 "language": detected_lang,
        #                 "processing_time": 0.05 # Artificial "Fast" time for cache hits
        #              }
        #          }
        #          self.cache.store(user_query, cache_payload)
        #          RakshaLogger.success("Agent", "💾 High-Confidence Response Cached")
        #      except Exception as cache_err:
        #          RakshaLogger.warning("Agent", f"Cache Store Failed: {cache_err}")
        pass  # Cache disabled

        # Step 13b: Audit Logging (USP 5.3)
        proc_time = round(time.time() - start_time, 2)
        RakshaLogger.log_audit(
            event_type="QUERY_GENERATED",
            user_id="demo_user", # In prod: request.user.id
            details={
                "query": user_query,
                "intent": intent.value if hasattr(intent, 'value') else str(intent),
                "mode": mode,
                "latency_sec": proc_time,
                "doc_count": len(final_chunks),
                "confidence": confidence_score,
                "top_doc": final_chunks[0].get("doc_name") if final_chunks else None
            }
        )

        
        # Step 14: Final Metadata
        yield json.dumps({
            "type": "metadata",
            "confidence": confidence_score,
            "citations": citations_metadata,
            "sources": [
                {
                    "doc_name": c["doc_name"], 
                    "page": c["page_start"],
                    "relevance_score": c.get("relevance_score", 0.0), # USP 2.1 Heatmap
                    "match_type": "hybrid_semantic" # e.g. "exact", "semantic"
                } 
                for c in final_chunks[:5] # Top 5 for heatmap
            ],
            "language": detected_lang,
            "processing_time": proc_time
        }) + "\n"

    def _filter_rbac(self, user_id: str, chunks: List[Dict]) -> List[Dict]:
        """
        Step 5: Enterprise RBAC (USP 4.1)
        Document-level access control. Users can only see documents they're permitted to access.
        """
        try:
            from backend.rbac.tier_config import can_access_file
        except ImportError:
            RakshaLogger.warning("RBAC", "⚠️ RBAC module not found. Defaulting to allow-all.")
            return chunks

        # Resolve Tier Level from User_ID mock
        tier_level = 1 # Default Intern
        if isinstance(user_id, int) or (isinstance(user_id, str) and user_id.isdigit()):
            tier_level = int(user_id)
        elif user_id == "admin" or user_id == "demo_user":
            tier_level = 4
        elif user_id == "manager":
            tier_level = 3
        elif user_id == "analyst":
            tier_level = 2
            
        filtered = []
        for chunk in chunks:
            doc_name = chunk.get("doc_name", "")
            # Filter chunk out if their tier does not allow access to the source doc
            if can_access_file(tier_level, doc_name):
                filtered.append(chunk)
        
        if len(filtered) < len(chunks):
            RakshaLogger.info("RBAC", f"🔒 Filtered {len(chunks) - len(filtered)} chunks (Tier: {tier_level})")
        
        return filtered

    def _calculate_confidence(self, chunks: List[Dict], response: str, citations: List[Dict]) -> float:
        """
        Step 11: Confidence Score Formula (USP 2.4)
        Confidence = 0.4*Retrieval + 0.4*Overlap + 0.2*Citations
        """
        if not chunks:
            return 0.0

        # 1. Retrieval Score (0-1)
        # Extract scores from chunks. If missing, assume 0.7 (decent retrieval)
        scores = [c.get('score', 0.7) for c in chunks]
        avg_retrieval = sum(scores) / len(scores) if scores else 0.0

        # 2. Response Overlap (0-1) - Jaccard Similarity as lightweight proxy for Cosine
        # (USP 11 says Cosine, but we start with Jaccard for speed/deps)
        context_text = " ".join([c['text'] for c in chunks])
        overlap_score = self._jaccard_similarity(response, context_text)
        
        # 3. Citation Count (0-1)
        # Cap at 5 citations = 1.0
        citation_score = min(len(citations) / 5.0, 1.0)
        
        # 4. SECTION HEADING BOOST (Legal Anchor)
        # If any chunk had a heading match, we give a massive floor to confidence
        heading_boost = 0.0
        if any(c.get("heading_match") for c in chunks):
            heading_boost = 0.5 # High floor for explicit clause matches
            RakshaLogger.info("Agent", "⚖️ Confidence Floor Raised: Explicit section heading match found.")

        # Final Weighted Formula
        confidence = (0.4 * avg_retrieval) + (0.4 * overlap_score) + (0.2 * citation_score)
        return max(round(confidence, 2), heading_boost)

    def _jaccard_similarity(self, str1: str, str2: str) -> float:
        a = set(str1.lower().split())
        b = set(str2.lower().split())
        if not a or not b: return 0.0
        c = a.intersection(b)
        return float(len(c)) / (len(a) + len(b) - len(c))
