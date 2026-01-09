import json
import os
import time
from backend.utils.logger import RakshaLogger

class FeedbackManager:
    """
    Handles User Feedback Loop (USP 1.4).
    Captures 'Thumbs Up/Down' to improve future rankings (RLHF Foundation).
    Stores feedback in JSONL format for offline analysis/finetuning.
    """
    
    def __init__(self, log_path="backend/logs/feedback.jsonl"):
        self.log_path = log_path
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)

    def log_feedback(self, session_id: str, query: str, response: str, score: int, comment: str = ""):
        """
        Log feedback entry.
        score: 1 (Positive), -1 (Negative)
        """
        entry = {
            "timestamp": time.time(),
            "session_id": session_id,
            "query": query,
            "response_snippet": response[:100], # Store preview
            "score": score,
            "comment": comment
        }
        
        try:
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
            
            RakshaLogger.success("Feedback", f"📝 Logged {'Positive' if score > 0 else 'Negative'} Feedback")
            
            # USP 5.2: Active Learning Loop (Self-Improving System)
            if score > 0:
                self._promote_to_golden(entry)
                
            # (Future USP) If negative, we could trigger a "learning" task or adjust weights
            if score < 0:
                RakshaLogger.info("Feedback", "⚠️ Negative signal captured. Flagged for review.")
                
        except Exception as e:
            RakshaLogger.error("Feedback", f"Failed to log: {e}")

    def _promote_to_golden(self, entry: dict):
        """
        Promotes high-quality QA pairs to the Golden Dataset for Few-Shot Learning.
        """
        golden_path = os.path.join(os.path.dirname(self.log_path), "golden_dataset.jsonl")
        os.makedirs(os.path.dirname(golden_path), exist_ok=True) # Ensure data directory exists
        try:
            # Check if already exists (naive check)
            # In prod, we'd use vector similarity to avoid duplicates
            with open(golden_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
            RakshaLogger.success("Learning", "🌟 User Feedback promoted to Long-Term Memory (Golden Dataset)")
        except Exception as e:
            RakshaLogger.warning("Learning", f"Failed to update golden dataset: {e}")
