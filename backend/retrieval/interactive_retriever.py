#!/usr/bin/env python3
"""
Interactive Retrieval System
Clean hybrid RAG-style retriever with:
- Vector + BM25 hybrid search
- Early reranking
- Metric hard-priority
- Document-aware sliding window (n±2)
"""

import time
import re
from typing import List, Dict
import numpy as np

from sentence_transformers import SentenceTransformer, CrossEncoder
from rank_bm25 import BM25Okapi
from qdrant_client import QdrantClient

from backend.utils.logger import RakshaLogger
from backend.utils.model_loader import get_model_path, get_device
from backend.utils.config_loader import CONFIG

from backend.retrieval.intent_classifier import IntentClassifier
from backend.ai_model.rag.llm_reranker import LLMReranker


# -------------------- BM25 TOKENIZER --------------------

def tokenize_for_bm25(text: str) -> List[str]:
    text = text.lower()
    # ❌ PREVIOUS FLAW: text = text.replace("_", " ") 
    # This broke code searches (e.g. MAX_REQUESTS)
    # ✅ FIX: Keep underscores intact for variable matching, but remove markdown asterisks
    text = re.sub(r'\*\*|\*|`', '', text)
    # Keep alphanumeric and underscores, replace everything else with space
    text = re.sub(r'[^\w\s]', ' ', text)
    return [t for t in text.split() if len(t) > 1]


# -------------------- RETRIEVER --------------------

class InteractiveRetriever:

    def __init__(
        self,
        collection_name=CONFIG["vector_db"]["collection_name"],
        embed_model=CONFIG["vector_db"]["embedding_model"],
        rerank_model=CONFIG["vector_db"]["rerank_model"],
        use_llm_reranker=False
    ):
        RakshaLogger.info("Retriever", f"Initializing retriever with collection: '{collection_name}'")
        self.collection = collection_name
        self.client = QdrantClient(url="http://localhost:6333")

        self.embedder = SentenceTransformer(
            get_model_path(embed_model),
            device=get_device()
        )

        self.use_llm_reranker = use_llm_reranker
        self.llm_reranker = LLMReranker() if use_llm_reranker else None

        self.cross_encoder = None
        if not use_llm_reranker:
            try:
                self.cross_encoder = CrossEncoder(get_model_path(rerank_model))
            except Exception as e:
                RakshaLogger.warning("Retriever", f"Reranker load failed: {e}")

        self.chunks = []
        self.chunk_lookup = {}
        self.bm25 = None

        self._load_corpus()

    # -------------------- CORPUS LOADING --------------------

    def _load_corpus(self):
        corpus = []
        self.chunks.clear()
        self.chunk_lookup.clear()

        try:
            points, _ = self.client.scroll(
                collection_name=self.collection,
                limit=10000,
                with_payload=True,
                with_vectors=False
            )

            for p in points:
                payload = p.payload.copy()
                payload["id"] = p.id
                self.chunks.append(payload)
                corpus.append(payload["text"])

                if payload.get("chunk_index") is not None:
                    self.chunk_lookup[
                        (payload["doc_name"], payload["chunk_index"])
                    ] = payload

            if corpus:
                self.bm25 = BM25Okapi(
                    [tokenize_for_bm25(t) for t in corpus]
                )

        except Exception as e:
            RakshaLogger.warning("Retriever", f"Corpus load failed: {e}")

        RakshaLogger.success(
            "Retriever", f"Loaded {len(self.chunks)} chunks"
        )

    def reload_corpus(self):
        """Hot-reload corpus after new document ingestion"""
        RakshaLogger.info("Retriever", "🔄 Hot-reloading corpus...")
        self._load_corpus()
        return True

    # -------------------- HYBRID SEARCH --------------------

    def hybrid_search(self, query: str, limit: int = 50, doc_filter=None):
        query_vec = self.embedder.encode(
            query, normalize_embeddings=True
        )

        search_args = {
            "collection_name": self.collection,
            "query": query_vec.tolist(),
            "limit": limit
        }

        if doc_filter:
            from qdrant_client.models import Filter, FieldCondition, MatchValue
            search_args["query_filter"] = Filter(
                must=[FieldCondition(
                    key="doc_name",
                    match=MatchValue(value=doc_filter)
                )]
            )

        vector_hits = self.client.query_points(**search_args).points

        bm25_scores = None
        if self.bm25:
            tokens = tokenize_for_bm25(query)
            bm25_scores = self.bm25.get_scores(tokens)

        fused = {}

        # vector contribution
        for rank, v in enumerate(vector_hits, 1):
            fused[v.id] = fused.get(v.id, 0) + 1 / (30 + rank)

        # bm25 contribution (lighter weight)
        if bm25_scores is not None:
            top_idx = np.argsort(bm25_scores)[::-1][:limit]
            for rank, i in enumerate(top_idx, 1):
                cid = self.chunks[i]["id"]
                if bm25_scores[i] > 0:
                    fused[cid] = fused.get(cid, 0) + 0.8 / (30 + rank)

        results = []
        for c in self.chunks:
            if c["id"] in fused:
                c_copy = c.copy()
                c_copy["score"] = fused[c["id"]]
                results.append(c_copy)

        return sorted(results, key=lambda x: x["score"], reverse=True)

    # -------------------- RERANK (EARLY) --------------------

    def rerank(self, query: str, candidates: List[Dict], k=10):
        if not candidates:
            return []

        final = []
        rerank_pool = []

        for c in candidates:
            if c.get("chunk_type") in ("metric", "metric_shadow"):
                c["rerank_score"] = 10.0
                final.append(c)
            else:
                rerank_pool.append(c)

        if rerank_pool and self.cross_encoder:
            pairs = [[query, c["text"]] for c in rerank_pool]
            scores = self.cross_encoder.predict(pairs)

            for c, s in zip(rerank_pool, scores):
                c["rerank_score"] = float(s)
                final.append(c)

        return sorted(final, key=lambda x: x["rerank_score"], reverse=True)[:k]

    # -------------------- SLIDING WINDOW --------------------

    def expand_window(self, matches: List[Dict], window=2):
        seen = set()
        primary = []
        context = []

        for m in matches:
            seen.add(m["id"])
            m["is_matched"] = True
            primary.append(m)

        for m in matches:
            idx = m.get("chunk_index")
            if idx is None:
                continue

            for off in range(-window, window + 1):
                if off == 0:
                    continue
                key = (m["doc_name"], idx + off)
                n = self.chunk_lookup.get(key)
                if n and n["id"] not in seen:
                    n["is_matched"] = False
                    context.append(n)
                    seen.add(n["id"])

        context.sort(key=lambda x: (x["doc_name"], x.get("chunk_index", 0)))
        return primary + context

    # -------------------- FULL PIPELINE --------------------

    def search(self, query: str, top_k=3, window=2, doc_filter=None):
        start = time.time()

        intent = IntentClassifier.classify(query)

        candidates = self.hybrid_search(query, limit=80, doc_filter=doc_filter)
        reranked = self.rerank(query, candidates, k=top_k)
        expanded = self.expand_window(reranked, window)

        # Parent-Child Context Expansion & Deduplication
        unique_contexts = []
        seen_context_hashes = set()

        for c in expanded:
            # Prefer Parent Text (Rich Context) over Child Text
            content = c.get("parent_text") or c.get("text", "")
            
            # Deduplicate based on content (avoid repeating same parent)
            c_hash = hash(content)
            if c_hash not in seen_context_hashes:
                unique_contexts.append(
                    f"[Doc: {c['doc_name']} | Page {c['page_start']}]\n{content}"
                )
                seen_context_hashes.add(c_hash)

        context = "\n\n".join(unique_contexts)

        return {
            "intent": intent,
            "matched_chunks": reranked,
            "expanded_chunks": expanded,
            "context": context,
            "time": time.time() - start
        }

    # -------------------- COMPATIBILITY WRAPPER --------------------

    def search_with_window(
        self,
        query: str,
        top_k: int = 3,
        window_size: int = 2,
        doc_filter: str = None,
        show_process: bool = False,
        skip_rerank: bool = False
    ):
        """
        Compatibility wrapper for legacy Agent/Retriever bridge.
        Preserves old API while using the new clean pipeline internally.
        """
        result = self.search(
            query=query,
            top_k=top_k,
            window=window_size,
            doc_filter=doc_filter
        )

        return {
            "matched_chunks": result["matched_chunks"],
            "expanded_chunks": result["expanded_chunks"],
            "context": result["context"],
            "intent": result["intent"],
            "num_matched": len(result["matched_chunks"]),
            "num_expanded": len(result["expanded_chunks"]),
            "time": result["time"]
        }

    # -------------------- INTERACTIVE MODE --------------------

    def interactive_mode(self):
        print("\nINTERACTIVE RETRIEVAL MODE\n")
        while True:
            q = input("🔍 Query (quit to exit): ").strip()
            if q.lower() in ("quit", "exit"):
                break

            doc = input("📄 Document filter (optional): ").strip() or None

            result = self.search(q, doc_filter=doc)

            print("\nTOP MATCHES:\n")
            for i, c in enumerate(result["matched_chunks"], 1):
                print(f"[{i}] {c['doc_name']} | Page {c['page_start']}")
                print(c["text"][:400])
                print("-" * 60)

            print(f"\n⏱ Time: {result['time']:.3f}s\n")


# -------------------- MAIN --------------------

def main():
    retriever = InteractiveRetriever()
    retriever.interactive_mode()


if __name__ == "__main__":
    main()
