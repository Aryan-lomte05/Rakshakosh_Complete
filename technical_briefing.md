# RAKSHAKOSH: Technical Deep Dive & Defense Briefing

## From "What is it?" to "How the Neural Engine Breathes"

This document prepares you to explain RakshaKosh at every level of technical scrutiny, from a general overview to a code-level defense.

---

## 🟢 LEVEL 1: The Pitch (Beginner / High Level)

### "What is RakshaKosh?"

> "RakshaKosh is an **Air-Gapped, AI-Powered Intelligence Vault**. It allows defense personnel to securely chat with their confidential documents (PDFs, reports) without *single byte* of data ever leaving the machine. It uses a custom Neural Engine to understand context, not just keywords, and encrypts everything with military-grade AES-256 when at rest."

### Key USPs to Mention

1. **100% Offline**: No internet required. Works in a bunker.
2. **GPU Accelerated**: Queries take milliseconds, not seconds.
3. **Zero-Trust Security**: Files are encrypted on disk; keys are managed locally.

---

## 🟡 LEVEL 2: The Architecture (Intermediate)

### "How does it work under the hood?"

The system follows a classic **RAG (Retrieval-Augmented Generation)** architecture, but hardened for local deployment.

### 1. The Frontend (React + TypeScript)

- **Visuals**: Built with "Security Theater" aesthetics using *Framer Motion* for smooth, futuristic animations.
- **Real-time Communication**: Uses **Server-Sent Events (SSE)** to stream the ingestion progress (that cool scrolling terminal log you see).
- **Smart Caching**: The interface caches chat history locally so you don't lose context.

### 2. The Backend (FastAPI + Python)

- **The Brain**: We run a localized **Phi-3** LLM (by Microsoft) via *Ollama*. It's small, fast, and smart enough for tactical queries.
- **The Memory**: We use **Qdrant** (Vector Database) running in-memory. It converts text into 384-dimensional vectors.
- **The Security**: A custom `DocumentCrypto` module wraps every file. Before a file touches the disk, it's locked with AES-GCM.

---

## 🔴 LEVEL 3: The Pipeline (Advanced)

### "Walk me through a query lifecycle."

### 1. Ingestion

- When you upload a PDF, we extract text using `PyMuPDF`.
- We strip metadata and generate **SHA-256 hashes** to detect duplicates.
- The text is chunked into 500-token segments.
- **Embedding**: Each chunk is passed through `BAAI/bge-base-en-v1.5` (running on CUDA GPU) to create a vector.
- **Encryption**: The original PDF is encrypted (`.enc`) and the plaintext is wiped.

### 2. Retrieval

- User asks: *"What is BERT?"*
- We convert the question into a vector.
- Qdrant finds the top 5 most similar chunks.
- **Reranking**: A specialized Cross-Encoder checks these 5 chunks to see which one *actually* answers the question (filtering out noise).

### 3. Generation

- The meaningful chunks + the user's question are sent to **Phi-3**.
- The Model generates an answer citing the specific documents.
- The Frontend renders these citations as interactive buttons.

---

## 🟣 LEVEL 4: The Optimizations (Expert)

### "Why is it so fast/robust?"

### 1. Dynamic Device Dispatch

- Code: `backend/utils/model_loader.py` -> `get_device()`
- The system auto-detects if you have an NVIDIA GPU. If yes, it loads PyTorch in `cuda` mode. If no, it falls back to CPU seamlessly.

### 2. Semantic Caching

- Code: `backend/retrieval/semantic_cache.py`
- If you ask "What is BERT?" and then later ask "Explain BERT", the system doesn't run the full RAG pipeline. It recognizes the semantic similarity (Cosine Similarity > 0.85) and serves the cached answer instantly.

### 3. Interactive Feedback Loop

- Code: `backend/ai_model/agent/raksha_agent.py`
- User feedback (Thumbs Up/Down) is saved. This data can be used to fine-tune the embeddings later (RLHF - Reinforcement Learning from Human Feedback).

---

## ⚫ LEVEL 5: The "God Mode" Code (Extreme Pro)

### "Show me the specific implementation details."

### 1. The Security Layer (`document_crypto.py`)

We implemented **AES-256-GCM** (Galois/Counter Mode).

- **Why GCM?** It provides *Authenticated Encryption*. It proves the ciphertext hasn't been tampered with.
- **Key Management**: The Master Key is generated cryptographically using `os.urandom(32)` and stored in `backend/security/master.key`.
- **Runtime Decryption**: Files are **never** decrypted to disk. They are decrypted directly into RAM buffers (`io.BytesIO`) and streamed to the browser. This prevents "data remanence" attacks on the hard drive.

### 2. The Agentic Dispatch (`agent_api.py`)

We don't just "search". We detect **Intents**.

- The query is analyzed: Is it a greeting? A factual question? A summarization request?
- Based on intent, we swap prompts (`rag_prompt.py`).
  - *Natural Mode*: Uses a "Technical Consultant" persona.
  - *Exam Mode*: Forces numbered lists and strict brevity.
  - *Debug Mode*: Leaks internal confidence scores for developer review.

### 3. The Offline Bundle (`env/`)

- We bypassed the standard global Python installation.
- We created a portable `env` folder containing the **CPU and CUDA binaries**.
- This means you can copy the folder to a flash drive, plug it into a clean PC, and it runs immediately. No `pip install`, no internet.

---

## 🧪 DEMO CHEAT SHEET (For Presentation)

### Scenario 1: The Integrity Test

- **Action**: Upload `ML_Book.pdf`.
- **Show**: The terminal log scrolling through "Hashing", "Embedding", "Encrypting".
- **Explanation**: "Notice how it encrypts immediately. If I pull the power plug now, the data on disk is unreadable."

### Scenario 2: The Speed Test

- **Action**: Ask "What is backpropagation?"
- **Show**: The instant response and the citations.
- **Explanation**: "That speed is the semantic cache + GPU acceleration working in tandem."

### Scenario 3: The Security Theater

- **Action**: Click the "Security" tab (Lock icon) or show the "Secure Uplink" status.
- **Explanation**: "The UI gives operators confidence that protocols are active and monitoring for anomalies."
