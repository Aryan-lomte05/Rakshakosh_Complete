"""
Retriever Bridge - Enhanced with Smart Query Analysis
"""
from backend.retrieval.interactive_retriever import InteractiveRetriever
from backend.utils.logger import RakshaLogger

class RetrieverBridge:

    def __init__(self):
        self.retriever = InteractiveRetriever()
        # Query analyzer disabled - causing inconsistent results
        # self.query_analyzer = QueryAnalyzer()
        self._use_smart_expansion = False  # DISABLED for now

    def _detect_document_filter(self, query: str) -> str:
        """
        Simple document detection from query keywords
        Returns document name to filter by, or None
        """
        query_lower = query.lower()
        
        # Document keyword mappings (using ACTUAL filenames from database)
        doc_keywords = {
            "transformer": "NIPS-2017-attention-is-all-you-need-Paper.pdf",
            "attention": "NIPS-2017-attention-is-all-you-need-Paper.pdf",
            "bert": "NIPS-2017-attention-is-all-you-need-Paper.pdf",
            "encoder": "NIPS-2017-attention-is-all-you-need-Paper.pdf",
            "decoder": "NIPS-2017-attention-is-all-you-need-Paper.pdf",
            "multi-head": "NIPS-2017-attention-is-all-you-need-Paper.pdf",
            "fellowship": "FELLOWSHIP AGREEMENT ON STIPEND AND EVALUATION PROCESS.pdf",
            "stipend": "FELLOWSHIP AGREEMENT ON STIPEND AND EVALUATION PROCESS.pdf",
            "reporting manager": "FELLOWSHIP AGREEMENT ON STIPEND AND EVALUATION PROCESS.pdf",
            "loadbalancer": "loadbalancer.pdf",
            "load balancer": "loadbalancer.pdf",
        }
        
        for keyword, doc_name in doc_keywords.items():
            if keyword in query_lower:
                RakshaLogger.info("Retriever", f"🎯 Auto-detected document: {doc_name}")
                return doc_name
        
        return None  # No filter, search all docs

    def retrieve(self, query, conversation_history, intent, mode="raw"):
        """
        Enhanced retrieval with document detection
        """
        
        # Simple query expansion for short queries
        enriched_query = query
        if len(query.split()) <= 3:
            enriched_query = f"{query} definition explanation what is"
            print(f"[Query Expansion] Original: '{query}' → Expanded: '{enriched_query}'")
        
        # Detect document filter from query
        doc_filter = self._detect_document_filter(query)
        if doc_filter:
            print(f"[Retriever Bridge] 🎯 Will filter to document: '{doc_filter}'")
        else:
            print(f"[Retriever Bridge] ⚠️ No document filter detected, searching ALL documents")
        
        # Add conversation context for follow-ups
        if intent == "follow_up" and conversation_history:
            last_query = conversation_history[-1].get("user", "")
            enriched_query = f"{last_query} {enriched_query}"
        
        # Skip LLM Reranking for RAW mode (Speed Optimization)
        skip_rerank = (mode == "raw")

        results = self.retriever.search_with_window(
            query=enriched_query,
            top_k=5,  # Number of core matches
            window_size=5,  # Increased from 2 to 5 for better context coverage (±5 = 11 chunks total per match)
            show_process=False,
            skip_rerank=skip_rerank,
            doc_filter=doc_filter  # NEW: Filter by detected document
        )

        return results["expanded_chunks"]
