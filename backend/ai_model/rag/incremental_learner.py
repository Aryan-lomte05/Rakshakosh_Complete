#!/usr/bin/env python3
"""
Incremental Learning System
===========================
Implements learning at the indexing and retrieval layers without model retraining.

Per ChatGPT analysis:
> "Incremental learning is implemented at the indexing and retrieval layers,
>  allowing the system to evolve its knowledge base dynamically without
>  retraining embeddings or models."

Three Layers:
    1. Incremental Index Growth - New docs → new chunks, existing untouched
    2. Incremental Retrieval Adaptation - BM25 hot-reload, no downtime
    3. Query Feedback Loop - Track successful chunks, boost priority
"""

import json
import os
from typing import Dict, List, Optional
from datetime import datetime
from dataclasses import dataclass, asdict
from collections import defaultdict


@dataclass
class QueryFeedback:
    """Tracks query → chunk selection for learning"""
    query: str
    selected_chunk_ids: List[str]
    was_successful: bool
    timestamp: str
    intent: str


class IncrementalLearner:
    """
    System-level learning without model retraining.
    
    This is NOT neural network learning.
    This is retrieval adaptation based on usage patterns.
    """
    
    def __init__(self, feedback_path: str = "data/query_feedback.json"):
        self.feedback_path = feedback_path
        self.chunk_boost_scores: Dict[str, float] = defaultdict(float)
        self.query_history: List[QueryFeedback] = []
        self._load_feedback()
    
    def _load_feedback(self):
        """Load historical feedback from disk"""
        if os.path.exists(self.feedback_path):
            try:
                with open(self.feedback_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.chunk_boost_scores = defaultdict(float, data.get("chunk_boosts", {}))
                    self.query_history = [
                        QueryFeedback(**q) for q in data.get("history", [])
                    ]
            except Exception as e:
                print(f"[IncrementalLearner] Warning: Could not load feedback: {e}")
    
    def _save_feedback(self):
        """Persist feedback to disk"""
        os.makedirs(os.path.dirname(self.feedback_path), exist_ok=True)
        data = {
            "chunk_boosts": dict(self.chunk_boost_scores),
            "history": [asdict(q) for q in self.query_history[-1000:]]  # Keep last 1000
        }
        with open(self.feedback_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
    
    # =========================================================================
    # Layer 1: Incremental Index Growth
    # =========================================================================
    
    def should_reindex_document(self, doc_id: str, doc_hash: str, 
                                 existing_hashes: Dict[str, str]) -> bool:
        """
        Check if document needs reindexing.
        
        Returns True only if:
        - Document is new (not in existing_hashes)
        - Document has changed (hash mismatch)
        
        Existing vectors are NEVER touched.
        """
        if doc_id not in existing_hashes:
            return True  # New document
        
        if existing_hashes[doc_id] != doc_hash:
            return True  # Changed document
        
        return False  # No change, skip
    
    # =========================================================================
    # Layer 2: Incremental Retrieval Adaptation
    # =========================================================================
    
    def get_boost_score(self, chunk_id: str) -> float:
        """
        Get priority boost for a chunk based on historical success.
        
        Used during retrieval to boost chunks that have been
        successfully used in past queries.
        """
        return self.chunk_boost_scores.get(chunk_id, 0.0)
    
    def apply_boosts_to_results(self, results: List[Dict], 
                                 boost_weight: float = 0.1) -> List[Dict]:
        """
        Apply learned boosts to retrieval results.
        
        Args:
            results: List of retrieval results with scores
            boost_weight: How much to weight historical success
            
        Returns:
            Results with adjusted scores
        """
        for result in results:
            chunk_id = result.get("chunk_id", result.get("id", ""))
            boost = self.get_boost_score(chunk_id)
            
            # Add boost to existing score
            original_score = result.get("score", 0)
            result["score"] = original_score + (boost * boost_weight)
            result["boost_applied"] = boost
        
        # Re-sort by adjusted score
        results.sort(key=lambda x: x.get("score", 0), reverse=True)
        return results
    
    # =========================================================================
    # Layer 3: Query Feedback Loop
    # =========================================================================
    
    def record_feedback(self, query: str, chunk_ids: List[str], 
                        was_successful: bool, intent: str):
        """
        Record query feedback for learning.
        
        Called after each query to track what worked.
        Successful chunks get boosted for future queries.
        """
        feedback = QueryFeedback(
            query=query,
            selected_chunk_ids=chunk_ids,
            was_successful=was_successful,
            timestamp=datetime.utcnow().isoformat(),
            intent=intent
        )
        
        self.query_history.append(feedback)
        
        # Update boost scores
        if was_successful:
            for chunk_id in chunk_ids:
                # Boost successful chunks
                self.chunk_boost_scores[chunk_id] += 0.1
        else:
            for chunk_id in chunk_ids:
                # Slightly penalize unsuccessful chunks
                self.chunk_boost_scores[chunk_id] -= 0.02
        
        # Clamp scores to reasonable range
        for chunk_id in list(self.chunk_boost_scores.keys()):
            self.chunk_boost_scores[chunk_id] = max(
                -1.0, 
                min(1.0, self.chunk_boost_scores[chunk_id])
            )
        
        # Persist periodically
        if len(self.query_history) % 10 == 0:
            self._save_feedback()
    
    def get_learning_stats(self) -> Dict:
        """Get statistics about the learning system"""
        successful = sum(1 for q in self.query_history if q.was_successful)
        total = len(self.query_history)
        
        return {
            "total_queries": total,
            "successful_queries": successful,
            "success_rate": successful / total if total > 0 else 0,
            "chunks_with_boosts": len(self.chunk_boost_scores),
            "average_boost": sum(self.chunk_boost_scores.values()) / len(self.chunk_boost_scores) if self.chunk_boost_scores else 0
        }
    
    # =========================================================================
    # Hot Reload Support
    # =========================================================================
    
    def on_new_documents_added(self, new_doc_ids: List[str]):
        """
        Called when new documents are added to the index.
        
        No restart required. BM25 corpus will be reloaded on next query.
        """
        print(f"[IncrementalLearner] {len(new_doc_ids)} new documents added")
        print(f"[IncrementalLearner] Retrieval index will hot-reload on next query")
        
        # New documents start with neutral boost
        # They'll naturally gain boost if they're useful
        return True


# Singleton instance
_learner_instance: Optional[IncrementalLearner] = None

def get_learner() -> IncrementalLearner:
    """Get or create the incremental learner singleton"""
    global _learner_instance
    if _learner_instance is None:
        _learner_instance = IncrementalLearner()
    return _learner_instance


# Export
__all__ = ['IncrementalLearner', 'QueryFeedback', 'get_learner']
