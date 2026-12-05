"""
RAG Prompt Builder - Optimized for Accuracy
All prompts focus on EXTRACTION, not generation
"""

# ============================================================================
# MODE: RAW - Fast, Direct Extraction
# ============================================================================
RAW_PROMPT = """Find the answer in the table below.

INSTRUCTIONS:
1. Look for the person's name in the table
2. Find their row: |Name|...|...|...|...|...|...|...|FINAL_CA_MARKS|
3. The FINAL CA MARKS is the 9th column (second-to-last number before ||)
4. Extract ONLY that number

DOCUMENTS:
{context}

QUESTION: {query}

ANSWER (just the number):"""

# ============================================================================
# MODE: STRUCTURED - Clear Organization
# ============================================================================
STRUCTURED_PROMPT = """Provide a structured answer using ONLY the documents below.

FORMAT:

## Definition
[Extract definition from context with citation]

## Explanation
[Explain based on context only]

## Key Points
- Point 1 (DocName, Page X)
- Point 2 (DocName, Page Y)

## Summary
[Brief summary]

CONTEXT:
{context}

QUERY: {query}

ANSWER:"""

# ============================================================================
# MODE: EXAM - Numbered Points for Study
# ============================================================================
EXAM_PROMPT = """Create 5-7 numbered study points from the context below.

RULES:
- Extract key facts, formulas, or concepts
- Include specific details (numbers, names, etc.)
- Sound helpful, not robotic
- ONLY use information from the context

CONTEXT:
{context}

QUESTION: {query}

STUDY POINTS:"""

# ============================================================================
# MODE: LEGAL - Exact Extraction
# ============================================================================
LEGAL_PROMPT = """Extract the exact legal text that answers the question.

RULES:
1. Quote exact wording from the document
2. Do not paraphrase or interpret
3. Use bullet points for sub-clauses
4. If a section heading matches, extract that section

DOCUMENTS:
{context}

QUESTION: {query}

EXTRACTED TEXT:"""

# ============================================================================
# MODE: NATURAL - Conversational
# ============================================================================
NATURAL_PROMPT = """Answer the question conversationally using the documents below.

RULES:
- Be professional but friendly
- Extract information from context only
- Cite sources: (DocName, Page X)
- If not in context, say so clearly

DOCUMENTS:
{context}

QUESTION: {query}

ANSWER:"""

# ============================================================================
# MODE: DEBUG - Developer View
# ============================================================================
DEBUG_PROMPT = """[DEBUG MODE]

QUERY: {query}
CONTEXT LENGTH: {context_length} chars
CHUNKS: {chunk_count}

CONTEXT:
{context}

ANALYSIS:
1. Relevance: Are the right chunks retrieved?
2. Noise: Any irrelevant chunks?
3. Answer: What's the best answer from these chunks?
"""


def build_rag_prompt(query: str, context: str, intent: str, history: list, 
                     mode: str = "raw", chunk_count: int = 0) -> str:
    """Build prompt based on mode"""
    
    if intent == "legal_clause" or mode == "legal":
        return LEGAL_PROMPT.format(context=context, query=query)
    
    if mode == "raw":
        return RAW_PROMPT.format(context=context, query=query)
    
    elif mode == "structured":
        return STRUCTURED_PROMPT.format(context=context, query=query)
    
    elif mode == "natural":
        return NATURAL_PROMPT.format(context=context, query=query)
    
    elif mode == "exam":
        return EXAM_PROMPT.format(context=context, query=query)
    
    elif mode == "debug":
        return DEBUG_PROMPT.format(
            context=context, 
            query=query, 
            context_length=len(context),
            chunk_count=chunk_count
        )
    
    else:
        return RAW_PROMPT.format(context=context, query=query)


def get_query_guidance(query: str) -> str:
    """Query type detection (unused in simplified prompts)"""
    return ""


def _format_history(history: list) -> str:
    """Format chat history (unused in simplified prompts)"""
    return ""
