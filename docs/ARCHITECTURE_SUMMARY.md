# RakshaKosh RAG Architecture Summary

## One-Paragraph Summary

> The system implements a fully offline Retrieval-Augmented Generation pipeline. Documents are incrementally ingested, embedded, and indexed into a local vector database. A hybrid retriever combines semantic search, keyword matching, and reranking to ensure high recall and precision. Retrieved context is expanded using sliding-window techniques and passed to a constrained generator that synthesizes answers strictly from document content, ensuring privacy, auditability, and zero hallucination. Incremental learning is achieved through dynamic index updates and retrieval adaptation without model retraining.

---

## Architecture Components

```
┌─────────────────────────────────────────────────────────────────┐
│                        USER QUERY                                │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                   INTENT CLASSIFIER                              │
│   METRIC_LOOKUP │ CODE_FACT │ NEGATIVE_PROBE │ PROSE            │
└─────────────────────────────────────────────────────────────────┘
                                │
            ┌───────────────────┼───────────────────┐
            ▼                   ▼                   ▼
    ┌───────────────┐  ┌───────────────┐  ┌───────────────┐
    │ METRIC        │  │ NEGATIVE      │  │ HYBRID        │
    │ SHORT-CIRCUIT │  │ GATE          │  │ RETRIEVAL     │
    │               │  │               │  │               │
    │ Exact keyword │  │ Refuse if no  │  │ Vector + BM25 │
    │ + Doc disamb. │  │ exact match   │  │ + RRF Fusion  │
    └───────────────┘  └───────────────┘  └───────────────┘
            │                   │                   │
            └───────────────────┼───────────────────┘
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                    CROSS-ENCODER RERANKING                       │
│                    (ms-marco-MiniLM-L-6-v2)                      │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                  SLIDING WINDOW EXPANSION (n±2)                  │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│               DOCUMENT-GROUNDED GENERATOR                        │
│                                                                  │
│   Constraints:                                                   │
│   • No external knowledge                                        │
│   • No internet calls                                            │
│   • No answer beyond provided context                            │
│                                                                  │
│   Answer Styles:                                                 │
│   • value_only (metrics)                                         │
│   • sentence (facts)                                             │
│   • prose (explanations)                                         │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                    CITED RESPONSE                                │
│                                                                  │
│   Answer: 0% Overall Similarity                                  │
│   Source: Team QuadCopters Technical Report, Page 2              │
└─────────────────────────────────────────────────────────────────┘
```

---

## Key Differentiators

### 1. Intent-Gated Routing
Different question types → Different retrieval pipelines
- Metrics: Exact match, no reranking
- Code: Literal extraction
- Prose: Full hybrid + window expansion

### 2. Document Disambiguation
When query mentions a document name → Filter results to that document only

### 3. Zero Hallucination
Generator is **constrained** to document-grounded synthesis:
> "Our Generator is intentionally constrained to document-grounded synthesis rather than free-form text generation."

### 4. Incremental Learning (Three Layers)

| Layer | What It Does | Already Implemented |
|-------|--------------|---------------------|
| Index Growth | New docs → new chunks, existing untouched | ✅ |
| Retrieval Adaptation | BM25 hot-reload, no downtime | ✅ |
| Query Feedback | Boost successful chunks | ✅ |

> "Incremental learning is implemented at the indexing and retrieval layers, allowing the system to evolve its knowledge base dynamically without retraining embeddings or models."

---

## Offline Compliance

| Component | Online Required? |
|-----------|-----------------|
| Embeddings (BGE-base) | ❌ Local |
| Reranker (MiniLM) | ❌ Local |
| Vector DB (Qdrant) | ❌ Local |
| Generator (Phi-3) | ❌ Local |
| BM25 | ❌ Local |

**100% Air-Gapped Operation**

---

## What This System Is

❌ Not a chatbot  
❌ Not a demo RAG  
✅ **A document intelligence system** with:
- Deterministic behavior
- Strict correctness
- Graceful conversational escalation

> *"Metrics are treated as answers; explanations are treated as conversations."*

This is the architecture used in legal search, audit tools, and defense documentation systems.
