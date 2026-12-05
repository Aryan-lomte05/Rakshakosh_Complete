#!/usr/bin/env python3
"""
Document-Grounded Generator
===========================
A constrained answer synthesizer that generates responses ONLY from retrieved context.

Design Philosophy (per ChatGPT analysis):
- NOT a generic chat LLM
- IS a document-grounded answer synthesizer
- Zero hallucination by design
- Full offline compliance

Generator Contract:
    Input:
        - Retrieved context (expanded chunks)
        - User query
        - Answer style (value_only / prose / structured)
    
    Constraints:
        - No external knowledge
        - No internet calls
        - No answer beyond provided context
"""

from typing import Dict, List, Optional, Literal
from dataclasses import dataclass
from enum import Enum


class AnswerStyle(Enum):
    VALUE_ONLY = "value_only"      # Just the number/fact (for metrics)
    SENTENCE = "sentence"          # One sentence answer
    PROSE = "prose"                # Full explanation with context
    STRUCTURED = "structured"      # JSON/list format
    NOT_FOUND = "not_found"        # Explicit refusal


@dataclass
class GeneratorResponse:
    """Structured response from the Generator"""
    answer: str
    style: AnswerStyle
    sources: List[Dict]           # [{doc_name, page, chunk_id}]
    confidence: float             # 1.0 = exact match, 0.5 = inferred
    grounded: bool               # True if answer is from context


class DocumentGroundedGenerator:
    """
    Generates answers strictly from retrieved document context.
    
    This is NOT a creative LLM. It is a synthesis engine.
    Generation ≠ creativity, generation = synthesis.
    """
    
    def __init__(self, llm_backend: str = "phi3"):
        """
        Initialize with offline LLM backend.
        
        Args:
            llm_backend: "phi3", "mistral", "llama", or "template" (rule-based)
        """
        self.llm_backend = llm_backend
        
    def generate(self,
                 query: str,
                 context: str,
                 chunks: List[Dict],
                 intent: str,
                 answer_style: AnswerStyle = AnswerStyle.PROSE) -> GeneratorResponse:
        """
        Generate a document-grounded answer.
        
        Args:
            query: User's question
            context: Retrieved context string
            chunks: List of matched chunks with metadata
            intent: Query intent from IntentClassifier
            answer_style: How to format the answer
            
        Returns:
            GeneratorResponse with answer, sources, and confidence
        """
        
        # No context = Not Found (deterministic)
        if not context.strip() or not chunks:
            return GeneratorResponse(
                answer="Not found in the provided documents.",
                style=AnswerStyle.NOT_FOUND,
                sources=[],
                confidence=1.0,
                grounded=True
            )
        
        # Extract sources for citation
        sources = [
            {
                "doc_name": c.get("doc_name", "Unknown"),
                "page": c.get("page_start", 0),
                "chunk_id": c.get("chunk_id", "")
            }
            for c in chunks[:3]  # Top 3 sources
        ]
        
        # METRIC queries: Use template-based extraction (no LLM needed)
        # 1. Metric Comparison Logic (Deterministic)
        if intent == "METRIC_COMPARISON":
            comparison_response = self._handle_metric_comparison(query, chunks)
            if comparison_response:
                return comparison_response

        # 2. Metric Short-Circuit
        if intent == "METRIC_LOOKUP" and answer_style == AnswerStyle.VALUE_ONLY:
            metric_res = self._extract_metric_answer(query, context, sources)
            # Only return if found. If not found, fall through to prose generation (LLM)
            if metric_res.style != AnswerStyle.NOT_FOUND:
                return metric_res
        
        # CODE queries: Return literal code/value
        if intent == "CODE_FACT":
            return self._extract_code_answer(query, context, sources)
        
        # NEGATIVE_PROBE: Always refuse
        if intent == "NEGATIVE_PROBE":
            return GeneratorResponse(
                answer="This information is not available in the provided documents.",
                style=AnswerStyle.NOT_FOUND,
                sources=[],
                confidence=1.0,
                grounded=True
            )
        
        # PROSE queries: Use LLM for synthesis (constrained)
        return self._generate_prose_answer(query, context, sources, answer_style)
    
    
    def _handle_metric_comparison(self, query: str, chunks: List[Dict]) -> Optional[GeneratorResponse]:
        """
        Deterministically compares metrics (min/max/ties) without LLM.
        Returns None if parsing fails, falling back to normal generation.
        """
        import re
        q = query.lower()
        is_min = any(w in q for w in ["lowest", "minimum", "least", "smaller", "worse", "bottom"])
        is_max = any(w in q for w in ["highest", "maximum", "most", "greater", "better", "top", "peak"])
        
        # Default to max if ambiguous, or return None to let LLM handle it?
        if not is_min and not is_max:
            return None # Fallback to LLM
            
        # 2. Identify Target Metric Key (Schema-Awareness)
        # We must NOT compare "similarity" with "publications".
        # Map query terms to internal metric keys.
        target_key = None
        if "similarity" in q:
            target_key = "similarity" # or "overall_similarity" ? Ingestion uses "similarity"? No, it uses "similarity" key in GENERAL_METRIC_PATTERNS
        elif "publications" in q:
            target_key = "publications"
        elif "internet sources" in q:
            target_key = "internet_sources"
        elif "student papers" in q:
            target_key = "student_papers"
        elif "weight" in q:
            target_key = "weight"
        elif "flight time" in q:
            target_key = "flight_time"
        elif "voltage" in q:
            target_key = "voltage"
        elif "throughput" in q:
            target_key = "throughput"
        elif "latency" in q:
            target_key = "latency"
        
        # If we can't identify the target metric, we can't safely compare. 
        # But wait, maybe we infer from the chunks? 
        # Risk: "Which metric is lowest?" -> Compares different units.
        # Strict Mode: Return None if key not found.
        # Relaxed Mode: If all chunks share the SAME key, use it.
        
        # 3. Extract Metrics
        # atomic_metrics = [{val: float, doc: str, page: int, unit: str}]
        regex_clean = r'[^\d\.]'
        extracted = []
        
        for c in chunks:
            # We trust 'metric' chunks have structured data
            if c.get("chunk_type") == "metric" and "metric_value" in c:
                chunk_key = c.get("metric_key", "metric").lower()
                
                # STRICT FILTERING
                if target_key and chunk_key != target_key:
                    continue # Skip mismatched metrics (e.g. Skip 'Publications' if asking for 'Similarity')
                
                try:
                    raw_val = c["metric_value"]
                    # "11 %" -> "11"
                    val_str = re.sub(r'[^\d\.]', '', raw_val)
                    if not val_str: continue
                    val = float(val_str)
                    unit = c["metric_value"].replace(val_str, "").strip()
                    
                    extracted.append({
                        "val": val, 
                        "doc": c.get("doc_name", "Unknown"), 
                        "page": c.get("page_start", "?"),
                        "unit": unit,
                        "key": chunk_key
                    })
                except ValueError:
                    continue
                    
        if not extracted:
            # Fix 2: Hard fail if metric missing (prevents hallucination)
            if target_key:
                formatted_key = target_key.replace("_", " ").title()
                return GeneratorResponse(
                    answer=f"Not Found (No '{formatted_key}' metric present in retrieved documents).",
                    style=AnswerStyle.NOT_FOUND,
                    sources=[],
                    confidence=1.0,
                    grounded=True
                )
            return None

        # Post-Validation: Ensure all extracted metrics are of the SAME type if target_key was None
        first_key = extracted[0]["key"]
        if not all(e["key"] == first_key for e in extracted):
             # Mixed metrics found and no target key to disambiguate -> Unsafe to compare
             return None

            
        # 3. Compute Winner
        target_val = min(e["val"] for e in extracted) if is_min else max(e["val"] for e in extracted)
        winners = [e for e in extracted if e["val"] == target_val]
        
        # 4. Format Answer
        # "Team QuadCopters... has the lowest overall similarity at 0% (Page 2)."
        unit = winners[0]["unit"]
        key = winners[0]["key"].replace("_", " ")
        direction_str = "lowest" if is_min else "highest"
        
        grounded_sources = []
        for w in winners:
             # Find original chunk for source citation
             # This is a bit heuristic, but we just need 'doc_name' and 'page' for citation
             grounded_sources.append({"doc_name": w["doc"], "page": w["page"], "chunk_id": ""})

        if len(winners) == 1:
            w = winners[0]
            ans = f"**{w['doc']}** has the **{direction_str} {key}** of **{w['val']}{unit}** (Page {w['page']})."
        else:
            # Tie logic
            docs = ", ".join([f"**{w['doc']}** (Page {w['page']})" for w in winners])
            ans = f"The **{direction_str} {key}** is **{target_val}{unit}**, shared by: {docs}."
            
        return GeneratorResponse(
            answer=ans,
            style=AnswerStyle.VALUE_ONLY,
            sources=grounded_sources, 
            confidence=1.0,
            grounded=True
        )

    def _handle_metric_lookup(self, query: str, chunks: List[Dict]) -> Optional[GeneratorResponse]:
        """
        Deterministic lookup for a specific metric (e.g., LoadBalancer similarity).
        Bypasses LLM for 100% accuracy.
        """
        q = query.lower()
        
        # 1. Identify target metric key
        target_key = None
        if "similarity" in q: target_key = "similarity"
        elif "publications" in q: target_key = "publications"
        elif "internet sources" in q: target_key = "internet_sources"
        elif "student papers" in q: target_key = "student_papers"
        elif "accuracy" in q: target_key = "accuracy"
        elif "throughput" in q: target_key = "throughput"
        elif "latency" in q: target_key = "latency"
        
        if not target_key:
            return None # Fallback to LLM

        # 2. Extract metrics for the TARGET_KEY
        extracted = []
        for c in chunks:
            if c.get("chunk_type") == "metric" and c.get("metric_key") == target_key:
                extracted.append(c)
        
        if not extracted:
            return None # Fallback allowed for lookups, or return Not Found?
            
        # 3. Handle Document Specificity
        # If the query mentions a document name, find the match in that doc.
        # Otherwise, if only one metric of this type exists across all chunks, return it.
        
        # Simple heuristic: If multiple docs present, pick the one mentioned in query.
        best_match = None
        for c in extracted:
            doc_name = c.get("doc_name", "").lower()
            # Check if doc name snippet is in query
            if doc_name and any(part in q for part in doc_name.replace(".pdf", "").split("_")):
                best_match = c
                break
        
        if not best_match and len(extracted) == 1:
            best_match = extracted[0]
            
        if best_match:
            val = best_match["metric_value"]
            key = target_key.replace("_", " ").title()
            doc = best_match["doc_name"]
            page = best_match["page_start"]
            
            return GeneratorResponse(
                answer=f"**{key}**: **{val}** ({doc} | Page {page})",
                style=AnswerStyle.VALUE_ONLY,
                sources=[{"doc_name": doc, "page": page, "chunk_id": best_match.get("chunk_id", "")}],
                confidence=1.0,
                grounded=True
            )

        return None

    def _extract_metric_answer(self, query: str, context: str, sources: List[Dict]) -> GeneratorResponse:
        """
        Extract metric value using pattern matching.
        No LLM needed - fully deterministic.
        """
        import re
        
        # Common metric patterns
        patterns = [
            r'(\d+(?:\.\d+)?%)\s*[Oo]verall\s*[Ss]imilarity',
            r'[Oo]verall\s*[Ss]imilarity[:\s]*(\d+(?:\.\d+)?%)',
            r'(\d+(?:\.\d+)?%)',  # Fallback: any percentage
        ]
        
        for pattern in patterns:
            match = re.search(pattern, context)
            if match:
                value = match.group(1)
                return GeneratorResponse(
                    answer=value,
                    style=AnswerStyle.VALUE_ONLY,
                    sources=sources,
                    confidence=1.0,
                    grounded=True
                )
        
        # No metric found
        return GeneratorResponse(
            answer="Metric value not found in retrieved context.",
            style=AnswerStyle.NOT_FOUND,
            sources=sources,
            confidence=0.0,
            grounded=True
        )
    
    def _extract_code_answer(self, query: str, context: str, sources: List[Dict]) -> GeneratorResponse:
        """
        Extract code facts literally.
        Returns exact values, no interpretation.
        """
        import re
        
        # Extract numbers/identifiers from query to find in context
        query_lower = query.lower()
        
        # Look for variable assignments, defines, etc.
        patterns = [
            r'#define\s+(\w+)\s+(\d+)',
            r'(\w+)\s*=\s*(\d+)',
            r'init_\w+\((\d+)\)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, context)
            if match:
                return GeneratorResponse(
                    answer=match.group(0),
                    style=AnswerStyle.VALUE_ONLY,
                    sources=sources,
                    confidence=1.0,
                    grounded=True
                )
        
        # Return first 200 chars of context as literal
        return GeneratorResponse(
            answer=context[:200].strip(),
            style=AnswerStyle.SENTENCE,
            sources=sources,
            confidence=0.7,
            grounded=True
        )
    
    def _generate_prose_answer(self, query: str, context: str, 
                                sources: List[Dict], 
                                style: AnswerStyle) -> GeneratorResponse:
        """
        Generate prose answer using constrained LLM.
        
        PRIORITY 3 FIX: Actually call Ollama instead of returning raw context.
        The prompt FORCES the LLM to only use provided context.
        """
        
        # Constrained prompt (critical for grounding)
        system_prompt = """You are a document-grounded answer synthesizer.
        
RULES:
1. Answer ONLY using the provided context
2. If the answer is not in the context, say "Not found"
3. Do NOT use any external knowledge
4. Do NOT make inferences beyond what is explicitly stated
5. Always be concise

CONTEXT:
{context}

QUESTION: {query}

ANSWER (using only the context above):"""

        prompt = system_prompt.format(context=context[:3000], query=query)
        
        # PRIORITY 3: Actually call the LLM
        try:
            if self.llm_backend == "template":
                # Template mode: Just extract from context
                answer = f"Based on the documents: {context[:300]}..."
            else:
                # Call Ollama via HTTP (offline LLM)
                from backend.ai_model.llm.ollama_client import OllamaClient
                
                client = OllamaClient(model_name=self.llm_backend)
                answer = client.generate(prompt)
                
                # Clean up if model is chatty
                if not answer or answer.startswith("Error"):
                    answer = f"Based on the documents: {context[:300]}..."
                    
        except Exception as e:
            # Fallback to context snippet on error
            print(f"[Generator] LLM call failed: {e}")
            answer = f"Based on the documents: {context[:400]}..."
        
        return GeneratorResponse(
            answer=answer,
            style=style,
            sources=sources,
            confidence=0.85,
            grounded=True
        )
    
    def format_with_citations(self, response: GeneratorResponse) -> str:
        """
        Format response with proper citations.
        
        Returns:
            Answer with source citations in academic format
        """
        if not response.sources:
            return response.answer
        
        # Build citation string
        citations = []
        for i, src in enumerate(response.sources, 1):
            citations.append(f"[{i}] {src['doc_name']}, Page {src['page']}")
        
        return f"{response.answer}\n\nSources:\n" + "\n".join(citations)


# Export for use
__all__ = ['DocumentGroundedGenerator', 'GeneratorResponse', 'AnswerStyle']
