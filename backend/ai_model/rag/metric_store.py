#!/usr/bin/env python3
"""
MetricStore - Hard Routing for Deterministic Metric Lookup

Priority 1 Implementation (Compliance RAG):
- Bypasses vector search (no semantic drift)
- Bypasses reranker (no type confusion)  
- Bypasses LLM (no hallucination)

Direct Qdrant query by chunk_type="metric" + metric_key match.
Returns atomic, auditable facts.
"""

from typing import Optional, Dict, List, Tuple
from dataclasses import dataclass
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue
from backend.utils.config_loader import CONFIG
from backend.utils.logger import RakshaLogger
import re


@dataclass
class MetricResult:
    """Structured result from metric lookup"""
    found: bool
    value: str
    unit: str
    doc_name: str
    page: int
    metric_key: str
    raw_text: str
    confidence: float = 1.0  # Always 1.0 for deterministic lookups


class MetricStore:
    """
    Hard-Routed Metric Lookup Engine.
    
    Design Philosophy:
    - Metric queries MUST return atomic facts, not synthesized prose
    - Zero vector search: Direct DB filter by chunk_type="metric"
    - Zero LLM: Pattern matching on metric_key field
    - Full auditability: Returns exact source and page
    
    Usage:
        store = MetricStore()
        result = store.lookup("What is the overall similarity?")
        if result.found:
            return f"{result.value} ({result.doc_name}, Page {result.page})"
    """
    
    # Mapping from query keywords to metric_key values in the database
    METRIC_KEYWORDS = {
        "similarity": ["similarity", "overall_similarity"],
        "overall similarity": ["similarity", "overall_similarity"],
        "internet sources": ["internet_sources"],
        "publications": ["publications"],
        "student papers": ["student_papers"],
        "accuracy": ["accuracy"],
        "throughput": ["throughput"],
        "latency": ["latency"],
        "f1": ["f1_score"],
        "f1 score": ["f1_score"],
        "bleu": ["bleu_score"],
        "precision": ["precision"],
        "recall": ["recall"],
        "weight": ["weight"],
        "flight time": ["flight_time"],
        "voltage": ["voltage"],
    }
    
    # Comparison keywords for routing
    COMPARISON_KEYWORDS = [
        "lowest", "highest", "minimum", "maximum", 
        "least", "most", "compare", "vs", "versus",
        "greater", "smaller", "better", "worse"
    ]
    
    def __init__(self):
        self.client = QdrantClient(url=CONFIG["vector_db"]["host"])
        self.collection_name = CONFIG["vector_db"]["collection_name"]
        RakshaLogger.info("MetricStore", "🎯 MetricStore initialized (Hard Routing Mode)")
    
    def _detect_metric_key(self, query: str) -> Optional[List[str]]:
        """
        Extract the target metric key from query.
        Returns list of possible metric_key values to search for.
        """
        q = query.lower()
        
        for keyword, keys in self.METRIC_KEYWORDS.items():
            if keyword in q:
                return keys
        
        return None
    
    def _detect_doc_filter(self, query: str, available_docs: List[str]) -> Optional[str]:
        """
        Detect if query mentions a specific document name.
        Returns the doc_name if found, None otherwise.
        """
        q = query.lower()
        
        for doc in available_docs:
            # Match on document name fragments (without extension)
            doc_base = doc.lower().replace(".pdf", "").replace("_", " ").replace("-", " ")
            doc_parts = doc_base.split()
            
            # If any significant part (>3 chars) appears in query
            for part in doc_parts:
                if len(part) > 3 and part in q:
                    return doc
        
        return None
    
    def _is_comparison(self, query: str) -> bool:
        """Check if this is a comparison query (lowest/highest)"""
        q = query.lower()
        return any(kw in q for kw in self.COMPARISON_KEYWORDS)
    
    def lookup(self, query: str, doc_filter: Optional[str] = None) -> MetricResult:
        """
        Main entry point: Deterministic metric lookup.
        
        Args:
            query: User's question (e.g., "What is the overall similarity?")
            doc_filter: Optional specific document to search
            
        Returns:
            MetricResult with found=True if metric exists, False otherwise
        """
        RakshaLogger.info("MetricStore", f"🔍 Hard Lookup: '{query[:50]}...'")
        
        # Step 1: Detect target metric key
        target_keys = self._detect_metric_key(query)
        if not target_keys:
            RakshaLogger.warning("MetricStore", "⚠️ No metric keyword detected in query")
            return MetricResult(
                found=False, value="", unit="", doc_name="", page=0,
                metric_key="", raw_text="No metric keyword found in query"
            )
        
        # Step 2: Build Qdrant filter
        # Filter: chunk_type="metric" AND metric_key IN target_keys
        filter_conditions = [
            FieldCondition(key="chunk_type", match=MatchValue(value="metric"))
        ]
        
        if doc_filter:
            filter_conditions.append(
                FieldCondition(key="doc_name", match=MatchValue(value=doc_filter))
            )
        
        # Step 3: Direct DB query (NO VECTOR SEARCH)
        try:
            results = []
            for target_key in target_keys:
                key_filter = filter_conditions + [
                    FieldCondition(key="metric_key", match=MatchValue(value=target_key))
                ]
                
                points, _ = self.client.scroll(
                    collection_name=self.collection_name,
                    scroll_filter=Filter(must=key_filter),
                    limit=100,  # Get all matching metrics
                    with_payload=True,
                    with_vectors=False
                )
                
                for p in points:
                    results.append(p.payload)
            
            RakshaLogger.info("MetricStore", f"📊 Found {len(results)} metric chunks")
            
        except Exception as e:
            RakshaLogger.error("MetricStore", f"❌ Qdrant query failed: {e}")
            return MetricResult(
                found=False, value="", unit="", doc_name="", page=0,
                metric_key="", raw_text=f"Database error: {e}"
            )
        
        if not results:
            return MetricResult(
                found=False, value="", unit="", doc_name="", page=0,
                metric_key=target_keys[0], raw_text="Metric not found in documents"
            )
        
        # Step 4: Document disambiguation (if no explicit filter)
        if not doc_filter and len(results) > 1:
            # Try to match doc name from query
            all_docs = list(set(r.get("doc_name", "") for r in results))
            detected_doc = self._detect_doc_filter(query, all_docs)
            
            if detected_doc:
                results = [r for r in results if r.get("doc_name") == detected_doc]
                RakshaLogger.info("MetricStore", f"📄 Doc disambiguated: {detected_doc}")
        
        # Step 5: Return first match (or handle multiple)
        if len(results) == 1 or not self._is_comparison(query):
            # Single lookup - return first
            r = results[0]
            return MetricResult(
                found=True,
                value=r.get("metric_value", ""),
                unit=r.get("metric_value", "").split()[-1] if r.get("metric_value") else "",
                doc_name=r.get("doc_name", ""),
                page=r.get("page_start", 0),
                metric_key=r.get("metric_key", ""),
                raw_text=r.get("text", "")
            )
        
        # Multiple results without comparison = ambiguous
        return MetricResult(
            found=False, value="", unit="", doc_name="", page=0,
            metric_key=target_keys[0],
            raw_text=f"Ambiguous: Found {len(results)} metrics across multiple documents. Please specify the document."
        )
    
    def compare(self, query: str) -> MetricResult:
        """
        Deterministic metric comparison (lowest/highest).
        No LLM, pure math.
        """
        RakshaLogger.info("MetricStore", f"📊 Hard Compare: '{query[:50]}...'")
        
        # Detect comparison direction
        q = query.lower()
        is_min = any(w in q for w in ["lowest", "minimum", "least", "smaller", "worse"])
        is_max = any(w in q for w in ["highest", "maximum", "most", "greater", "better", "top"])
        
        if not is_min and not is_max:
            return MetricResult(
                found=False, value="", unit="", doc_name="", page=0,
                metric_key="", raw_text="Could not determine comparison direction (lowest/highest)"
            )
        
        # Get target metric key
        target_keys = self._detect_metric_key(query)
        if not target_keys:
            return MetricResult(
                found=False, value="", unit="", doc_name="", page=0,
                metric_key="", raw_text="No metric keyword detected"
            )
        
        # Query all matching metrics
        filter_conditions = [
            FieldCondition(key="chunk_type", match=MatchValue(value="metric"))
        ]
        
        try:
            all_metrics = []
            for target_key in target_keys:
                key_filter = filter_conditions + [
                    FieldCondition(key="metric_key", match=MatchValue(value=target_key))
                ]
                
                points, _ = self.client.scroll(
                    collection_name=self.collection_name,
                    scroll_filter=Filter(must=key_filter),
                    limit=100,
                    with_payload=True,
                    with_vectors=False
                )
                
                for p in points:
                    all_metrics.append(p.payload)
                    
        except Exception as e:
            return MetricResult(
                found=False, value="", unit="", doc_name="", page=0,
                metric_key="", raw_text=f"Database error: {e}"
            )
        
        if len(all_metrics) < 2:
            return MetricResult(
                found=False, value="", unit="", doc_name="", page=0,
                metric_key=target_keys[0],
                raw_text=f"Need at least 2 documents to compare. Found {len(all_metrics)}."
            )
        
        # Parse numeric values
        parsed = []
        for m in all_metrics:
            try:
                raw_val = m.get("metric_value", "0")
                # Extract number: "11 %" -> 11.0
                num_str = re.sub(r'[^\d.]', '', raw_val)
                if num_str:
                    parsed.append({
                        "value": float(num_str),
                        "raw": raw_val,
                        "doc": m.get("doc_name", "Unknown"),
                        "page": m.get("page_start", 0),
                        "key": m.get("metric_key", "")
                    })
            except ValueError:
                continue
        
        if not parsed:
            return MetricResult(
                found=False, value="", unit="", doc_name="", page=0,
                metric_key=target_keys[0], raw_text="Could not parse metric values"
            )
        
        # Find winner
        if is_min:
            winner = min(parsed, key=lambda x: x["value"])
            direction = "lowest"
        else:
            winner = max(parsed, key=lambda x: x["value"])
            direction = "highest"
        
        # Build response
        key_pretty = winner["key"].replace("_", " ").title()
        
        return MetricResult(
            found=True,
            value=f"**{winner['doc']}** has the {direction} {key_pretty} at **{winner['raw']}** (Page {winner['page']})",
            unit="",
            doc_name=winner["doc"],
            page=winner["page"],
            metric_key=winner["key"],
            raw_text=f"Comparison of {len(parsed)} documents"
        )
    
    def route(self, query: str, intent: str) -> Optional[MetricResult]:
        """
        Main router: Decides whether to use hard routing.
        
        Returns:
            MetricResult if handled, None to fall back to vector pipeline
        """
        # Only handle metric intents
        if intent not in ["METRIC_LOOKUP", "metric_lookup", "COMPARISON", "comparison"]:
            return None
        
        if self._is_comparison(query):
            return self.compare(query)
        else:
            return self.lookup(query)


# Export
__all__ = ["MetricStore", "MetricResult"]
