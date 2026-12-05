"""
LLM-Based Reranker using Ollama (Phi3) - OPTIMIZED BATCH VERSION
Uses a single LLM call to rank all chunks at once.
Target: < 5 seconds for reranking.
"""
import re
from typing import List, Dict
from backend.ai_model.llm.ollama_client import OllamaClient
from backend.utils.logger import RakshaLogger


class LLMReranker:
    """
    Reranks retrieval results using LLM-based relevance scoring.
    OPTIMIZED: Single LLM call for all chunks (batch ranking).
    """
    
    def __init__(self, model_name: str = "phi3"):
        self.llm = OllamaClient(model_name=model_name)
        RakshaLogger.info("LLMReranker", f"🎯 Initialized LLM Reranker (Batch Mode)")
    
    def rerank(self, query: str, chunks: List[Dict], top_k: int = 5) -> List[Dict]:
        """
        Rerank chunks using a SINGLE batched LLM call with strict output format.
        """
        if not chunks:
            return []
        
        # Candidate pool: Top 30 for Phi-3 speed/context balance
        candidates = chunks[:30]
        
        RakshaLogger.info("LLMReranker", f"🔄 Batch reranking {len(candidates)} chunks...")
        
        # Build batch prompt
        chunk_list = ""
        for i, chunk in enumerate(candidates):
            text_preview = chunk["text"][:250].replace("\n", " ").strip()
            chunk_list += f"PASSAGE_{i+1}: {text_preview}\n\n"
        
        prompt = f"""You are a High-Precision Reranker. Rank the passages below by their direct relevance to the user query.

QUERY: {query}

RANKING CRITERIA:
1. Direct answers/definitions (Highest Priority)
2. Detailed explanations or specific values/metrics
3. Related context or side-discussions (Lower Priority)
4. Irrelevant text (Lowest Priority/Omit)

PASSAGES:
{chunk_list}

INSTRUCTION: Provide the rank order as a comma-separated list of PASSAGE NUMBERS within <RANKING> tags.
Example: <RANKING>3, 1, 5, 2</RANKING>
Do NOT provide explanations. Do NOT mention 'Governing Law' unless it is in the query.

OUTPUT:"""
        
        try:
            RakshaLogger.debug("LLMReranker", "🧠 Sending batch to LLM...")
            response = self.llm.generate(prompt)
            
            # Robust extraction: Look for content within <RANKING> tags
            ranking_match = re.search(r'<RANKING>(.*?)</RANKING>', response, re.DOTALL)
            if ranking_match:
                sequence = ranking_match.group(1)
            else:
                # Fallback to the first line with numbers if tags are missing
                first_line = response.strip().split("\n")[0]
                sequence = first_line

            print(f"[LLM Ranking Response]: {sequence.strip()}")
            
            # Parse ranking from extracted sequence
            numbers = re.findall(r'\d+', sequence)
            ranking = []
            for num_str in numbers:
                idx = int(num_str) - 1  # Convert to 0-indexed
                if 0 <= idx < len(candidates) and idx not in ranking:
                    ranking.append(idx)
            
            # Build reranked list
            reranked = []
            for rank, idx in enumerate(ranking[:top_k]):
                chunk = candidates[idx].copy()
                chunk["llm_score"] = 1.0 - (rank * 0.05)  # Slight decay
                chunk["rerank_score"] = chunk["llm_score"]
                reranked.append(chunk)
            
            # Fallback if parsing failed completely or yielded no results
            if not reranked:
                RakshaLogger.warning("LLMReranker", "⚠️ Ranking extracted but yielded no valid indices. Falling back.")
                for i, chunk in enumerate(candidates[:top_k]):
                    chunk["rerank_score"] = chunk.get("score", 0.5)
                    reranked.append(chunk)
            
            top_idx = ranking[0]+1 if ranking else 'N/A'
            RakshaLogger.success("LLMReranker", f"✅ Batch rerank complete! Top chunk idx: {top_idx}")
            return reranked
            
        except Exception as e:
            RakshaLogger.warning("LLMReranker", f"⚠️ Reranking failed: {e}")
            return candidates[:top_k]


# Quick test
if __name__ == "__main__":
    reranker = LLMReranker()
    
    test_query = "What is the hook mechanism?"
    test_chunks = [
        {"text": "ReadSector() and WriteSector() are API functions for disk operations.", "doc_name": "test", "page_start": 1, "id": "1"},
        {"text": "The hook mechanism permits us to intercept and alter the flow of messages in the OS.", "doc_name": "test", "page_start": 2, "id": "2"},
        {"text": "Windows hooks can be put to many good uses.", "doc_name": "test", "page_start": 3, "id": "3"},
    ]
    
    results = reranker.rerank(test_query, test_chunks)
    print("\nResults:")
    for i, r in enumerate(results):
        print(f"{i+1}. [Score: {r.get('llm_score', 0):.2f}] {r['text'][:50]}...")
