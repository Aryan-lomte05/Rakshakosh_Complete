"""
Smart Query Analyzer - LLM-Powered Query Expansion
Uses local Phi-3 model to intelligently rewrite queries for better retrieval accuracy.
"""

from langchain_ollama import OllamaLLM
from backend.utils.logger import RakshaLogger
from backend.utils.config_loader import CONFIG


class QueryAnalyzer:
    """
    LLM-based Query Intelligence System
    - Fixes typos and grammar
    - Extracts key entities and terms
    - Generates semantic variations
    - Expands acronyms and shorthand
    """
    
    def __init__(self, model_name: str = None):
        self.model_name = model_name or CONFIG["llm"]["default_model"]
        self.llm = OllamaLLM(model=self.model_name, temperature=0.1)
        RakshaLogger.info("QueryAnalyzer", f"🔍 Initialized with model: {self.model_name}")
    
    def analyze_and_expand(self, query: str, doc_context: str = None) -> dict:
        """
        Analyzes query and returns expansion metadata
        
        Returns:
        {
            "corrected_query": "...",  # Typo-fixed version
            "key_terms": [...],         # Important search terms
            "semantic_variations": [...], # Alternative phrasings
            "final_query": "..."        # Best query for retrieval
        }
        """
        
        prompt = f"""You are a search query optimizer for a legal document retrieval system.

TASK: Analyze this user query and improve it for precise document search.

USER QUERY: "{query}"

INSTRUCTIONS:
1. Fix any typos or grammar issues
2. Extract the key entities and important terms
3. Generate 2-3 semantic variations of the query
4. Create the best final query for keyword + semantic search

OUTPUT FORMAT (JSON-like, no extra commentary):
{{
    "corrected_query": "...",
    "key_terms": ["term1", "term2", "term3"],
    "semantic_variations": ["variation1", "variation2"],
    "final_query": "..."
}}

EXAMPLE:
Query: "report manager review call when"
Output:
{{
    "corrected_query": "When will the Reporting Manager schedule a review call",
    "key_terms": ["Reporting Manager", "review call", "schedule", "timeline"],
    "semantic_variations": ["review call timeline", "when is review call scheduled"],
    "final_query": "Reporting Manager schedule review call within days"
}}

NOW ANALYZE:"""

        try:
            response = self.llm.invoke(prompt).strip()
            
            # Parse LLM response (handle both JSON and text)
            result = self._parse_llm_response(response, query)
            
            RakshaLogger.info("QueryAnalyzer", 
                f"📝 Original: '{query}' → Optimized: '{result['final_query']}'")
            
            return result
            
        except Exception as e:
            RakshaLogger.warning("QueryAnalyzer", f"⚠️ Analysis failed: {e}, using original query")
            # Fallback to original query
            return {
                "corrected_query": query,
                "key_terms": query.split(),
                "semantic_variations": [query],
                "final_query": query
            }
    
    def _parse_llm_response(self, response: str, original_query: str) -> dict:
        """Parse LLM response, handling both JSON and free text"""
        
        import json
        import re
        
        # Try JSON parsing first
        try:
            # Extract JSON from code blocks if present
            json_match = re.search(r'\{[^}]+\}', response, re.DOTALL)
            if json_match:
                parsed = json.loads(json_match.group(0))
                return parsed
        except:
            pass
        
        # Fallback: Extract fields manually
        result = {
            "corrected_query": original_query,
            "key_terms": [],
            "semantic_variations": [],
            "final_query": original_query
        }
        
        # Extract corrected query
        corrected_match = re.search(r'"corrected_query":\s*"([^"]+)"', response)
        if corrected_match:
            result["corrected_query"] = corrected_match.group(1)
        
        # Extract key terms
        terms_match = re.search(r'"key_terms":\s*\[(.*?)\]', response, re.DOTALL)
        if terms_match:
            terms_str = terms_match.group(1)
            result["key_terms"] = [t.strip(' "') for t in terms_str.split(',')]
        
        # Extract final query
        final_match = re.search(r'"final_query":\s*"([^"]+)"', response)
        if final_match:
            result["final_query"] = final_match.group(1)
        
        return result
    
    def get_search_terms(self, query: str) -> list:
        """
        Quick extraction of search terms for BM25 boosting
        Returns list of high-value terms to prioritize
        """
        analysis = self.analyze_and_expand(query)
        return analysis.get("key_terms", query.split())
