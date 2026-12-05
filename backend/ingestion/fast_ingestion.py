#!/usr/bin/env python3
"""
SIMPLE TEST - Just run this file
Ingests your 3 PDFs into Qdrant Docker
"""

import hashlib
import uuid
from datetime import datetime
from typing import List, Dict, Any
import re

import pymupdf
import pymupdf4llm
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from backend.utils.model_loader import get_model_path, get_device
from backend.utils.config_loader import CONFIG


class EnhancedPDFIngestion:
    """Enhanced PDF Ingestion"""
    
    def __init__(self,
                 embed_model: str = CONFIG["vector_db"]["embedding_model"],
                 qdrant_url: str = CONFIG["vector_db"]["host"],
                 collection_name: str = CONFIG["vector_db"]["collection_name"]):
        
        self.embed_model_name = embed_model
        self.qdrant_url = qdrant_url
        self.collection_name = collection_name
        
        print(f"Loading embedding model on GPU (if available)...")
        self.embed_model = SentenceTransformer(get_model_path(embed_model), device=get_device())
        self.vector_size = self.embed_model.get_sentence_embedding_dimension()
        
        print(f"Connecting to Qdrant...")
        self.client = QdrantClient(url=qdrant_url)
        
        # Smart separators: Don't split on decimal numbers (4.5%), abbreviations (Fig. 2), codes
        # Order matters: try paragraph breaks first, then sentences ending with period+space+capital
        # 
        # PRIORITY 4: DUAL CHUNK STRATEGY (Compliance RAG)
        # - Metric chunks: Atomic (handled separately in chunk_pages_enhanced via regex extraction)
        # - Prose chunks: Large (1000 chars) for maximum semantic context
        prose_chunk_size = CONFIG.get("rag", {}).get("prose_chunk_size", 1000)  # Increased from 600
        prose_chunk_overlap = CONFIG.get("rag", {}).get("prose_chunk_overlap", 200)  # Increased from 100
        
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=prose_chunk_size,  # Larger for prose (metrics are extracted separately)
            chunk_overlap=prose_chunk_overlap,
            separators=[
                "\n\n\n",     # Triple newline (strong break)
                "\n\n",       # Double newline (paragraph)
                "\n",         # Single newline
                ". ",         # Sentence end (will be refined below)
                " ",          # Word
                ""            # Character (last resort)
            ],
            length_function=len
        )
        print(f"✅ Ready! (Prose chunks: {prose_chunk_size} chars, Metrics: Atomic)")

    def _generate_chunk_id(self, doc_id: str, chunk_index: int) -> str:
        # Generate deterministic UUID based on content-derived doc_id
        return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{doc_id}_chunk_{chunk_index:04d}"))
    
    def _extract_metrics(self, text: str) -> List[Dict[str, str]]:
        """Extract key-value metrics like 'Overall Similarity: 4%', 'Score: 85'"""
        metrics = []
        # Pattern: Label (with optional spaces) : Value (percentage, number, or short text)
        pattern = r'([A-Za-z][A-Za-z\s]{2,30})\s*[:\-]\s*(\d+\.?\d*\s*%?|\d+)'
        matches = re.findall(pattern, text)
        for key, value in matches:
            key = key.strip()
            value = value.strip()
            # Filter out noise (too short keys, common false positives)
            if len(key) > 3 and key.lower() not in ['page', 'line', 'file', 'date']:
                metrics.append({"key": key, "value": value})
        return metrics
    
    def _is_table(self, text: str) -> bool:
        lines = text.strip().split('\n')
        has_pipes = sum(1 for line in lines if '|' in line and line.count('|') >= 2)
        has_separator = any('|---' in line or '| ---' in line for line in lines)
        return has_pipes >= 2 and has_separator
    
    
    def _is_valid_heading(self, text: str) -> bool:
        """Validate if a string is likely a section heading."""
        # 1. Length Check
        if not (3 < len(text) < 60):
            return False
            
        # 2. Parenthesis Balance Check
        # Rejects "Thousand Only)" or "(Clause 4" - headings should be self-contained
        if text.count('(') != text.count(')'):
            return False
        
        # 3. REJECT DATE PATTERNS (Critical fix for "15, 2026" being detected as heading)
        # Matches: "15, 2026", "January 15", "2026-01-10", etc.
        date_patterns = [
            r'^\d{1,2},?\s*\d{4}$',           # "15, 2026" or "15 2026"
            r'^\d{4}[-/]\d{2}[-/]\d{2}',       # "2026-01-10"
            r'^(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d',  # "May 15"
            r'^\d{1,2}\s+(January|February|March|April|May|June|July|August|September|October|November|December)',  # "15 May"
        ]
        for dp in date_patterns:
            if re.match(dp, text, re.IGNORECASE):
                return False
        
        # 4. REJECT SHORT FRAGMENTS (e.g., "of 5 months", "each month", "days")
        # Headings must contain at least 2 letters and not start with lowercase
        letter_count = sum(1 for c in text if c.isalpha())
        if letter_count < 4:
            return False
        
        # 5. REJECT if it starts with a preposition/article (likely sentence fragment)
        fragment_starters = ['of ', 'and ', 'the ', 'in ', 'to ', 'for ', 'with ', 'by ', 'at ']
        if any(text.lower().startswith(fs) for fs in fragment_starters):
            return False
        
        # 6. REJECT if it's a common non-heading word
        non_headings = {'within', 'between', 'above', 'below', 'during', 'after', 'before', 'each', 'days', 'months', 'years'}
        if text.lower().strip() in non_headings:
            return False
            
        return True

    def chunk_pages_enhanced(self, 
                            pages: List[Dict[str, Any]], 
                            doc_id: str,
                            doc_name: str,
                            doc_version: str,
                            metadata: dict) -> List[Dict[str, Any]]:
        
        all_chunks = []
        chunk_index = 0
        char_offset = 0
        ingested_at = datetime.utcnow().isoformat() + "Z"
        
        # PERSISTENT STATE: Track heading across pages (Sticky Header)
        # Initialize with metadata default, then update dynamically
        active_heading = metadata.get("section_path", "General Content")
        
        for page in pages:
            # Get raw text for metric extraction (before whitespace normalization)
            raw_text = page["text"]
            page_num = page.get("page_number", page.get("page_num", 1))

            # DEBUG: Trace Page 5 content
            if page_num == 5:
                print("\n\n=== DEBUG PAGE 5 CONTENT START ===")
                print(raw_text)
                print("=== DEBUG PAGE 5 CONTENT END ===\n\n")
            
            # --- PHASE 1: IDENTIFY HEADINGS ON THIS PAGE ---
            # We explicitly scan for all headings first to build a "Heading Map" for the page
            
            patterns = [
                r'^#+\s*(.*)$',                          # Markdown headers
                r'^(\d+\.?\s*[A-Z][A-Za-z\s&,\-\(\):]{3,60})', # Numbered: 4. Taxes... (Relaxed)
                r'^\*\*\s*(.*?)\s*\*\*',                 # Bolded titles: **Annexure A**
                r'^([A-Z][A-Z\s&]{3,40})$',              # ALL CAPS TITLES
                r'(Taxes\s*&\s*Statutory\s*Deductions)'  # FALLBACK: Explicit match for problematic section
            ]
            
            page_headings = []
            for pattern in patterns:
                for match in re.finditer(pattern, raw_text, re.MULTILINE):
                    clean_title = match.group(1).strip()
                    if self._is_valid_heading(clean_title):
                        page_headings.append({
                            "start": match.start(),
                            "end": match.end(),
                            "title": clean_title,
                            "original": match.group(0)
                        })
            
            # Sort headings by position
            page_headings.sort(key=lambda x: x["start"])
            
            # Filter Overlaps (keep longest if overlap)
            # Simple heuristic: if start is close to previous, skip
            if len(page_headings) > 1:
                filtered = [page_headings[0]]
                for idx in range(1, len(page_headings)):
                    if page_headings[idx]["start"] > filtered[-1]["end"]:
                        filtered.append(page_headings[idx])
                page_headings = filtered

            # --- PHASE 2: METRIC EXTRACTION ---
            # METRIC CHUNK ISOLATION: Generalized Extraction
            # This ensures metrics (throughput, latency, similarity) are standalone and never buried in prose
            GENERAL_METRIC_PATTERNS = [
                # --- SYSTEM PERFORMANCE ---
                {
                    "key": "throughput",
                    "pattern": r'(?:throughput.*?of\s*(?:\*\*)?\s*(\d{1,6}(?:,\d{3})*)\s*(?:\*\*)?\s*(requests per second|req/s|rps))',
                    "unit": "req/s"
                },
                {
                    "key": "latency",
                    "pattern": r'latency.*?(?:\*\*)?\s*(\d+\.?\d*)\s*(?:\*\*)?\s*(milliseconds|ms)',
                    "unit": "ms"
                },
                # --- COMPLIANCE / TURNITIN ---
                {
                    "key": "similarity",
                    # Support "Overall Similarity: 11%" and "11% Overall Similarity" AND "Similarity Index: 11%"
                    "pattern": r'(?:Overall Similarity|Similarity Index|Similarity).*?[:\-]?\s*(?:\*\*)?\s*(\d+\.?\d*)\s*(?:\*\*)?\s*%|(\d+\.?\d*)\s*(?:\*\*)?\s*%\s*(?:Overall\s*)?Similarity',
                    "unit": "%"
                },
                {
                    "key": "internet_sources",
                    "pattern": r'(?:Internet sources\s*[:\-]?\s*(?:\*\*)?\s*(\d+\.?\d*)\s*(?:\*\*)?\s*%)|(?:(?:\*\*)?(\d+\.?\d*)\s*(?:\*\*)?\s*%\s*Internet sources)',
                    "unit": "%"
                },
                {
                    "key": "publications",
                    "pattern": r'(?:Publications\s*[:\-]?\s*(?:\*\*)?\s*(\d+\.?\d*)\s*(?:\*\*)?\s*%)|(?:(?:\*\*)?(\d+\.?\d*)\s*(?:\*\*)?\s*%\s*Publications)',
                    "unit": "%"
                },
                {
                    "key": "student_papers",
                    "pattern": r'(?:Submitted works|Student Papers).*?[:\-]?\s*(?:\*\*)?\s*(\d+\.?\d*)\s*(?:\*\*)?\s*%|(?:(?:\*\*)?(\d+\.?\d*)\s*(?:\*\*)?\s*%\s*Submitted works)',
                    "unit": "%"
                },
                # --- ML / ACADEMIC METRICS ---
                {
                    "key": "accuracy",
                    "pattern": r'(?:Accuracy\s*[:=]?\s*(?:\*\*)?\s*(\d+\.?\d*)\s*(?:\*\*)?\s*%)|(?:(?:\*\*)?(\d+\.?\d*)\s*(?:\*\*)?\s*%\s*Accuracy)',
                    "unit": "%"
                },
                {
                    "key": "f1_score",
                    "pattern": r'(?:F1[- ]Score\s*[:=]?\s*(?:\*\*)?\s*(\d+\.?\d*))',
                    "unit": "score"
                },
                {
                    "key": "bleu_score",
                    "pattern": r'(?:BLEU\s*[:=]?\s*(?:\*\*)?\s*(\d+\.?\d*))',
                    "unit": "score"
                },
                # --- ENGINEERING / PHYSICS (QuadCopters) ---
                {
                    "key": "weight",
                    "pattern": r'(?:Weight\s*[:=]?\s*(?:\*\*)?\s*(\d+\.?\d*)\s*(?:\*\*)?\s*(kg|g|lbs))',
                    "unit": "mass"
                },
                {
                    "key": "flight_time",
                    "pattern": r'(?:Flight Time\s*[:=]?\s*(?:\*\*)?\s*(\d+\.?\d*)\s*(?:\*\*)?\s*(minutes|mins|seconds|secs))',
                    "unit": "time"
                },
                {
                    "key": "voltage",
                    "pattern": r'(?:Voltage\s*[:=]?\s*(?:\*\*)?\s*(\d+\.?\d*)\s*(?:\*\*)?\s*(V|volts))',
                    "unit": "voltage"
                }
            ]
            
            for metric in GENERAL_METRIC_PATTERNS:
                # Find ALL occurrences in the raw page text (using finditer)
                for match in re.finditer(metric["pattern"], raw_text, re.IGNORECASE):
                    # Handle multiple groups due to OR regex patterns (e.g. Similarity)
                    metric_value_num = next((g for g in match.groups() if g is not None), None)
                    if not metric_value_num: continue
                    full_match_text = match.group(0)
                    
                    # Determining the heading for THIS metric
                    # It belongs to the immediately preceding heading on this page, or active_heading if none
                    local_heading = active_heading
                    for h in page_headings:
                        if h["start"] < match.start():
                            local_heading = h["title"]
                        else:
                            break

                    metric_id = self._generate_chunk_id(doc_id, chunk_index)
                    
                    metric_chunk = {
                        "doc_id": doc_id,
                        "doc_name": doc_name,
                        "doc_version": doc_version,
                        "chunk_id": metric_id,
                        "chunk_index": chunk_index,
                        "prev_chunk_id": None,
                        "next_chunk_id": None,
                        "page_start": page_num,
                        "page_end": page_num,
                        "section_path": local_heading, # Inferred from context
                        "char_start": match.start(),
                        "char_end": match.end(),
                        "chunk_type": "metric",  # CRITICAL: standalone metric
                        "metric_key": metric["key"],
                        "metric_value": f"{metric_value_num} {metric['unit']}",
                        # Inject DocName so LLM knows which document this metric belongs to (Critical for Entity Gate)
                        "text": f"Document: {doc_name}. {metric['key'].capitalize()}: {metric_value_num} {metric['unit']}. Context: {full_match_text}",
                        "element_id": f"{doc_id}_metric_{metric['key']}_{chunk_index}",
                        "caption_text": None,
                        "linked_chunk_ids": [],
                        "token_count": len(full_match_text.split()),
                        "embedding_model": self.embed_model_name,
                        "vector_dim": self.vector_size,
                        "extraction_engine": "regex-raw",
                        "ingested_at": ingested_at,
                        "pipeline_stage": "metric_extraction",
                        "text_storage": "plaintext",
                        "priority": "critical",
                        "exclude_from_window": True 
                    }
                    
                    all_chunks.append(metric_chunk)
                    chunk_index += 1
            
            # --- PHASE 3: PROSE & STRUCTURE CHUNKING (WITH STICKY HEADERS) ---
            
            # Check if content is structured (table or code block)
            is_structured = self._is_table(raw_text) or "```" in raw_text or raw_text.count("|") > 3
            
            # SPLIT PAGE INTO SECTIONS BASED ON HEADINGS
            sections = []
            last_pos = 0
            
            # Note: active_heading is CARRIED OVER from previous page/loop iteration
            
            for h in page_headings:
                # Content before this heading belongs to the previous active_heading
                content = raw_text[last_pos:h["start"]].strip()
                if content:
                    sections.append({"heading": active_heading, "content": content})
                
                # Update active_heading for the NEXT block (and subsequent pages if this is last)
                active_heading = h["title"]
                last_pos = h["end"]
            
            # Remaining content belongs to the LAST heading found (or carried over)
            content = raw_text[last_pos:].strip()
            if content:
                sections.append({"heading": active_heading, "content": content})
                
            # Now chunk each section independently
            for section in sections:
                sect_heading = section["heading"]
                sect_content = section["content"]
                
                # Cleanup
                clean_content = sect_content.replace('\n', ' ').replace('\r', '').strip()
                clean_content = re.sub(r'\s+', ' ', clean_content)
                
                if not clean_content: continue
                
                if is_structured:
                    # Don't split tables heavily
                    text_chunks = [clean_content] 
                else:
                    text_chunks = self.text_splitter.split_text(clean_content)
                
                # --- PARENT-CHILD CHUNKING STRATEGY ---
                # 1. Split page into large "Parent" chunks (Context)
                parent_splitter = RecursiveCharacterTextSplitter(
                    chunk_size=1200,
                    chunk_overlap=100,
                    separators=["\n\n", "\n", ". ", " ", ""]
                )
                
                # 2. Split parents into small "Child" chunks (Vector Search Targets)
                child_splitter = RecursiveCharacterTextSplitter(
                    chunk_size=400,
                    chunk_overlap=50,
                    separators=["\n\n", "\n", ". ", " ", ""]
                )

                parent_chunks = parent_splitter.split_text(clean_content) # Use clean_content for parent splitting
                
                for p_idx, parent_text in enumerate(parent_chunks):
                    child_chunks = child_splitter.split_text(parent_text)
                    
                    for c_idx, chunk_text in enumerate(child_chunks):
                        chunk_id = self._generate_chunk_id(doc_id, chunk_index) # Use existing chunk_id generation
                        
                        # INJECT SECTION HEADING: Prepend to text for "Vector Anchoring"
                        anchored_text = chunk_text
                        if sect_heading and sect_heading.lower() not in chunk_text.lower():
                            anchored_text = f"Section: {sect_heading}. {chunk_text}"

                        # Store PARENT context in payload, but vector index CHILD text
                        chunk = {
                            "doc_id": doc_id,
                            "doc_name": doc_name,
                            "doc_version": doc_version, # Use existing doc_version
                            "chunk_id": chunk_id,
                            "chunk_index": chunk_index,
                            "prev_chunk_id": self._generate_chunk_id(doc_id, chunk_index - 1) if chunk_index > 0 else None,
                            "next_chunk_id": None,
                            "page_start": page_num,
                            "page_end": page_num,
                            "section_path": metadata.get("section_path", ""), # Use existing metadata
                            "section_heading": sect_heading, # PERSISTED HEADING
                            "char_start": char_offset, # This will need adjustment if char_offset is per-page
                            "char_end": char_offset + len(chunk_text),
                            "chunk_type": "table" if is_structured else "prose",
                            "text": anchored_text,         # CHILD TEXT (for search)
                            "parent_text": parent_text, # PARENT TEXT (for generation)
                            "element_id": None,
                            "caption_text": None,
                            "linked_chunk_ids": [],
                            "token_count": len(anchored_text.split()),
                            "embedding_model": self.embed_model_name,
                            "vector_dim": self.vector_size,
                            "extraction_engine": "pymupdf4llm-heading-aware",
                            "ingested_at": ingested_at,
                            "pipeline_stage": metadata.get("pipeline_stage", "fast"),
                            "text_storage": metadata.get("text_storage", "plaintext"),
                        }
                        
                        all_chunks.append(chunk)
                        char_offset += len(chunk_text) + 2 # Adjust char_offset
                        chunk_index += 1
            
        
        for i in range(len(all_chunks) - 1):
            all_chunks[i]["next_chunk_id"] = all_chunks[i + 1]["chunk_id"]
        
        return all_chunks
    
    def add_contextual_prefix(self, chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        for chunk in chunks:
            chunk["contextual_text"] = (
                f"[Doc: {chunk['doc_name']}][Page: {chunk['page_start']}]\n"
                f"{chunk['text']}"
            )
        return chunks
    
    def embed_chunks(self, chunks: List[Dict[str, Any]], batch_size: int = 32) -> List[Dict[str, Any]]:
        print(f"Embedding {len(chunks)} chunks...")
        texts = [chunk["contextual_text"] for chunk in chunks]
        embeddings = []
        
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i+batch_size]
            batch_embeddings = self.embed_model.encode(
                batch,
                show_progress_bar=False,
                normalize_embeddings=True
            )
            embeddings.extend(batch_embeddings.tolist())
        
        for chunk, embedding in zip(chunks, embeddings):
            chunk["embedding"] = embedding
        
        return chunks
    
    def create_collection(self, recreate: bool = False):
        collections = self.client.get_collections().collections
        exists = any(c.name == self.collection_name for c in collections)
        
        if exists and not recreate:
            return
        
        if exists and recreate:
            self.client.delete_collection(self.collection_name)
        
        self.client.create_collection(
            collection_name=self.collection_name,
            vectors_config=VectorParams(
                size=self.vector_size,
                distance=Distance.COSINE
            )
        )
    
    def upload_to_qdrant(self, chunks: List[Dict[str, Any]], batch_size: int = 100):
        print(f"Uploading to Qdrant...")
        points = []
        
        for chunk in chunks:
            payload = {k: v for k, v in chunk.items() if k != "embedding"}
            
            point = PointStruct(
                id=chunk["chunk_id"],
                vector=chunk["embedding"],
                payload=payload
            )
            points.append(point)
        
        for i in range(0, len(points), batch_size):
            batch = points[i:i+batch_size]
            self.client.upsert(
                collection_name=self.collection_name,
                points=batch
            )
    
    def ingest_for_retrieval(self,
                            doc_id: str,
                            extracted_pages: List[Dict],
                            metadata: Dict) -> Dict:
        """
        Fast ingestion path
        """
        doc_name = metadata.get("filename", metadata.get("doc_name", "unknown"))
        
        full_text = "\n".join(p["text"] for p in extracted_pages if p.get("text"))
        doc_version = hashlib.sha256(full_text.encode('utf-8')).hexdigest()[:16]
        
        chunks = self.chunk_pages_enhanced(
            pages=extracted_pages,
            doc_id=doc_id,
            doc_name=doc_name,
            doc_version=doc_version,
            metadata=metadata
        )
        
        chunks = self.add_contextual_prefix(chunks)
        chunks = self.embed_chunks(chunks)
        
        self.create_collection(recreate=False)
        self.upload_to_qdrant(chunks)
        
        # DEBUG: Save chunks to JSON for inspection
        self._save_debug_chunks(doc_name, chunks)
        
        return {
            "doc_id": doc_id,
            "chunks_created": len(chunks),
            "collection": self.collection_name,
            "mode": "fast"
        }
    
    def _save_debug_chunks(self, doc_name: str, chunks: List[Dict[str, Any]]):
        """Save chunks to debug directory for inspection (excludes embeddings for readability)."""
        import json
        import os
        
        debug_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "debug_chunks")
        os.makedirs(debug_dir, exist_ok=True)
        
        # Clean filename for JSON
        safe_name = "".join(c if c.isalnum() or c in "._-" else "_" for c in doc_name)
        debug_path = os.path.join(debug_dir, f"{safe_name}_chunks.json")
        
        # Remove embeddings for readability (they're huge arrays)
        export_chunks = []
        for chunk in chunks:
            c = {k: v for k, v in chunk.items() if k != "embedding"}
            c["embedding_preview"] = chunk.get("embedding", [])[:5]  # Just first 5 dims
            export_chunks.append(c)
        
        with open(debug_path, "w", encoding="utf-8") as f:
            json.dump({
                "doc_name": doc_name,
                "total_chunks": len(chunks),
                "chunks": export_chunks
            }, f, indent=2, ensure_ascii=False)
        
        print(f"📂 Debug chunks saved: {debug_path}")


# ============================================================================
# SIMPLE TEST - JUST RUN THIS
# ============================================================================

if __name__ == "__main__":
    print("\n" + "="*70)
    print("🚀 SIMPLE INGESTION TEST")
    print("="*70 + "\n")
    
    # 1. Initialize
    ingestion = EnhancedPDFIngestion(
        embed_model=CONFIG["vector_db"]["embedding_model"],
        qdrant_url=CONFIG["vector_db"]["host"],
        collection_name=CONFIG["vector_db"]["collection_name"]
    )
    
    # 2. Your PDF paths - FRESH DIRECTORY (Dynamic Glob)
    import glob
    import os
    base_path = "C:/Users/Aryan/OneDrive/Desktop/RAKSHAKOSH_LOCAL/backend/uploads_fresh"
    pdf_paths = glob.glob(os.path.join(base_path, "*.pdf"))
    
    doc_names = [os.path.basename(p) for p in pdf_paths]
    
    print(f"📂 Found {len(pdf_paths)} documents in {base_path}")
    
    # 3. Process each PDF
    for pdf_path, doc_name in zip(pdf_paths, doc_names):
        print(f"\n📄 Processing: {doc_name}")
        print("-" * 70)
        
        # Extract pages
        print("Extracting...")
        doc = pymupdf.open(pdf_path)
        extracted_pages = []
        
        for page_num in range(len(doc)):
            page = doc[page_num]
            # Extract markdown for THIS page only by creating single-page doc
            single_page_doc = pymupdf.open()
            single_page_doc.insert_pdf(doc, from_page=page_num, to_page=page_num)
            md_text = pymupdf4llm.to_markdown(single_page_doc, write_images=False)
            single_page_doc.close()
            
            extracted_pages.append({"page_number": page_num + 1, "text": md_text})
        
        doc.close()
        print(f"✅ Extracted {len(extracted_pages)} pages")
        
        # Generate doc_id
        full_content = "\n".join(p["text"] for p in extracted_pages)
        doc_id = hashlib.sha256(full_content.encode('utf-8')).hexdigest()[:16]
        
        # Ingest
        result = ingestion.ingest_for_retrieval(
            doc_id=doc_id,
            extracted_pages=extracted_pages,
            metadata={
                "filename": f"{doc_name}.pdf",
                "section_path": f"Papers > {doc_name}",
                "pipeline_stage": "fast",
                "text_storage": "plaintext"
            }
        )
        
        print(f"✅ Result: {result}\n")
    
    print("="*70)
    print("✅ ALL DONE!")
    print("🎯 Check Qdrant: http://localhost:6333/dashboard")
    print("="*70 + "\n")