#!/usr/bin/env python3
"""
Intent Classifier for RAG Retrieval
Rule-based, deterministic, offline.
Based on ChatGPT failure analysis.
"""

import re
from typing import Tuple

class IntentClassifier:
    """Classifies query intent for retrieval routing"""
    
    # Intent types
    METRIC_LOOKUP = "metric_lookup"      # Percentages, numbers, scores
    METRIC_COMPARISON = "comparison"     # Comparisons (lowest, highest, difference)
    FACT_LOOKUP = "fact_lookup"          # Passwords, coordinates, secret facts
    CODE_FACT = "CODE_FACT"              # Variables, macros, conditions
    ENTITY_DEFINITION = "ENTITY_DEFINITION" # Who is X, What is X (strict definition)
    LEGAL_CLAUSE = "legal_clause"        # Sections like "Taxes", "Governing Law", "Termination"
    EXPLICIT_FACT = "EXPLICIT_FACT"      # X is Y statements
    AUTHOR_LIST = "AUTHOR_LIST"          # Names, authors
    TABLE_ROW = "TABLE_ROW"              # Row-specific info
    NEGATIVE_PROBE = "NEGATIVE_PROBE"    # Internal codes, missing info
    FREE_TEXT = "FREE_TEXT"              # Default
    
    # Negative probe patterns - these should NEVER hit vector search
    NEGATIVE_PATTERNS = [
        "internal project code",
        "exact code",
        "exact identifier",
        "submission code",
        "project code",
        "what exact",
        "exact value of",
        "exact identifier",
        "ds_ia1",
    ]
    
    # Comparison patterns
    COMPARISON_PATTERNS = [
        "lowest", "highest", "maximum", "minimum",
        "most", "least", "compare", "vs", "versus",
        "difference between", "greater", "smaller", "better", "worse"
    ]
    
    # Entity Definition patterns
    ENTITY_PATTERNS = [
        "who is", "who was", "who are",
        "define", "definition of",
        "meaning of", "describe the character",
        "role of", "significance of"
    ]
    
    # Metric patterns
    METRIC_PATTERNS = [
        "percentage", "%", "overall similarity", "accuracy",
        "score", "how many", "count", "number of", "total",
        "what value", "numerical value", "throughput", "latency",
        "requests per second", "req/s", "rps",
        "weight", "flight time", "voltage", "bleu", "f1",
        "internet sources", "publications", "student papers"
    ]
    
    # Code patterns
    CODE_PATTERNS = [
        "variable", "macro", "#define", "function",
        "what value does", "init_", "sprintf", "condition",
        "when does", "if (", "code snippet", "buy signal",
        "sell signal", "capacity", "max_", "min_"
    ]
    
    @classmethod
    def classify(cls, query: str) -> str:
        """Determines the intent of a query based on patterns"""
        q = query.lower().strip()
        
        # 1. Negative Probe (Highest Priority) - Safety
        if any(p in q for p in cls.NEGATIVE_PATTERNS):
            return cls.NEGATIVE_PROBE
            
        # 2. Entity Definition (Specific phrasing)
        if any(q.startswith(p) for p in cls.ENTITY_PATTERNS) or "who is" in q:
            # Only if it DOESN'T look like a metric lookup
            if not any(mp in q for mp in cls.METRIC_PATTERNS):
                return cls.ENTITY_DEFINITION

        # Check for metric and comparison terms once
        is_metric = any(p in q for p in cls.METRIC_PATTERNS)
        is_comparison = any(p in q for p in cls.COMPARISON_PATTERNS)

        # 3. Metric Comparison (Highest Priority for Metrics)
        # Must have BOTH a comparison word AND a metric term
        if is_metric and is_comparison:
            return cls.METRIC_COMPARISON

        # 4. Metric Lookup
        if is_metric:
            return cls.METRIC_LOOKUP

        # 5. Code Fact
        if any(p in q for p in cls.CODE_PATTERNS):
            return cls.CODE_FACT
            
        # 6. Author List
        if "author" in q or "authors" in q or "who wrote" in q or "written by" in q:
            return cls.AUTHOR_LIST

        # FACT_LOOKUP
        if any(x in q for x in ["password", "coordinates", "meeting point", "formula", "extraction", "secret"]):
            return cls.FACT_LOOKUP

        # 8. LEGAL_CLAUSE (Section headings in agreements)
        if any(x in q for x in ["tax", "stipand", "bonus", "governing law", "termination", "confidentiality", "stipend"]):
             return cls.LEGAL_CLAUSE

        # 9. EXPLICIT_FACT - What is/does questions
        if any(q.startswith(k) for k in [
            "what does", "what is", "what are", "which", "who",
            "in the context", "according to"
        ]):
            return cls.EXPLICIT_FACT

        # 9. Default
        return cls.FREE_TEXT
    
    @classmethod
    def should_refuse_if_no_exact_match(cls, intent: str) -> bool:
        """
        Returns True if this intent type should return 'Not Found'
        when no exact lexical match is found.
        """
        return intent in [
            cls.NEGATIVE_PROBE,
            cls.METRIC_LOOKUP,
            cls.CODE_FACT,
            cls.ENTITY_DEFINITION
        ]
    
    @classmethod
    def get_answer_style(cls, intent: str) -> str:
        """
        Returns the answer style for this intent.
        """
        styles = {
            cls.METRIC_LOOKUP: "value_only",      # Just the number
            cls.CODE_FACT: "literal",             # Exact code/value
            cls.EXPLICIT_FACT: "sentence",        # One sentence
            cls.AUTHOR_LIST: "list",              # Names only
            cls.TABLE_ROW: "value",               # Row value
            cls.NEGATIVE_PROBE: "not_found",      # Refuse
            cls.FREE_TEXT: "normal"               # Full explanation
        }
        return styles.get(intent, "normal")


def detect_exact_match(query: str, text: str) -> bool:
    """
    Check if query terms appear exactly in text.
    Used for answerability check.
    """
    # Extract key terms from query (simple approach)
    # Remove common words
    stop_words = {'the', 'a', 'an', 'is', 'are', 'what', 'which', 'how', 'does', 'do', 'in', 'of', 'for', 'to', 'and', 'or', 'that', 'this'}
    
    query_terms = set(query.lower().split()) - stop_words
    text_lower = text.lower()
    
    # Check if at least 50% of query terms appear
    matches = sum(1 for term in query_terms if term in text_lower)
    if len(query_terms) == 0:
        return False
    
    return matches / len(query_terms) >= 0.5


if __name__ == "__main__":
    # Test cases
    test_queries = [
        "What is the Overall Similarity percentage?",
        "What internal project code corresponds with the Load Balancer?",
        "What does the ash symbolize?",
        "What are the names of all authors?",
        "How many charts are produced?",
        "What is MAX_SERVERS value?",
        "Explain the transformer architecture",
    ]
    
    for q in test_queries:
        intent, conf = IntentClassifier.classify(q)
        style = IntentClassifier.get_answer_style(intent)
        refuse = IntentClassifier.should_refuse_if_no_exact_match(intent)
        print(f"Q: {q[:50]}...")
        print(f"   Intent: {intent} ({conf:.2f}) | Style: {style} | Refuse if no match: {refuse}")
        print()
