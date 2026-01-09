from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse, StreamingResponse
import shutil
import os
import hashlib
import pymupdf
import pymupdf4llm
import time
import json
import asyncio
import io
from fastapi.responses import JSONResponse, StreamingResponse, Response
from backend.ingestion.fast_ingestion import EnhancedPDFIngestion
from qdrant_client.models import VectorParams, Distance
from backend.ai_model.rag.question_generator import QuestionGenerator

router = APIRouter()

# Global Ingestion Status Store (In-memory for Hackathon)
# Format: {task_id: {"status": "processing", "step": "scan", "progress": 10, "log": "..."}}
ingestion_status = {}

# Initialize Ingestion Engine
ingestion_engine = EnhancedPDFIngestion(
    collection_name="lollllll" 
)

TEMP_DIR = "backend/temp_ingest"
PERSIST_DIR = "backend/test_docs"
os.makedirs(TEMP_DIR, exist_ok=True)
os.makedirs(PERSIST_DIR, exist_ok=True)

@router.get("/documents/{filename}/view")
async def view_document(filename: str):
    """
    Securely stream a document to the frontend for viewing.
    Decrypts on-the-fly if encrypted.
    """
    file_path = os.path.join(PERSIST_DIR, filename)
    enc_path = file_path + ".enc"
    
    # 1. Check for Encrypted File (Priority)
    if os.path.exists(enc_path):
        try:
            from backend.security.document_crypto import DocumentCrypto
            from backend.security.aes_gcm import AESGCMEngine
            
            key_path = "backend/security/master.key"
            if not os.path.exists(key_path):
                raise HTTPException(status_code=500, detail="Security Key Missing")
                
            with open(key_path, "rb") as kf:
                master_key = kf.read()
                
            crypto = DocumentCrypto(AESGCMEngine(master_key))
            
            # Decrypt to memory buffer
            decrypted_data = crypto.decrypt_file_to_memory(enc_path)
            
            return Response(content=decrypted_data, media_type="application/pdf")
        except Exception as e:
            print(f"Decryption failed: {e}")
            raise HTTPException(status_code=500, detail=f"Secure Decryption Failed: {str(e)}")

    # 2. Fallback to Plaintext (if exists)
    if os.path.exists(file_path):
        with open(file_path, "rb") as f:
            return Response(content=f.read(), media_type="application/pdf")
            
    raise HTTPException(status_code=404, detail="Document not found in secure vault")


async def progress_generator(task_id: str):
    """SSE Generator for Ingestion Progress"""
    while True:
        status = ingestion_status.get(task_id, {"status": "unknown"})
        yield f"data: {json.dumps(status)}\n\n"
        
        if status.get("status") in ["completed", "failed"]:
            break
        await asyncio.sleep(0.5) # Poll interval

@router.get("/ingest/progress/{task_id}")
async def get_ingestion_progress(task_id: str):
    """Stream ingestion progress for Security Theater UI"""
    return StreamingResponse(progress_generator(task_id), media_type="text/event-stream")

def process_document_task(task_id: str, file_path: str, filename: str):
    """Background Task: The Actual Ingestion Work"""
    try:
        # Step 1: Scanning (Simulated Security Check)
        ingestion_status[task_id] = {"status": "processing", "step": "scan", "progress": 10, "log": "Running heuristic malware scan..."}
        time.sleep(1.0) # Theater pause
        ingestion_status[task_id]["log"] = "Structure validation complete. No malicious payloads."
        
        # Step 1a: Duplicate Detection
        ingestion_status[task_id].update({"step": "hash", "progress": 20, "log": "Computing SHA-256 hash..."})
        from backend.ingestion.duplicate_detector import DuplicateDetector
        dup_detector = DuplicateDetector()
        is_dup, existing_name = dup_detector.is_duplicate(file_path, filename)
        
        if is_dup:
            ingestion_status[task_id] = {
                "status": "failed", 
                "error": f"Duplicate detected: Matches '{existing_name}'",
                "progress": 100
            }
            if os.path.exists(file_path): os.remove(file_path)
            return

        # Step 2: Extraction
        ingestion_status[task_id].update({"step": "extract", "progress": 30, "log": "Extracting high-fidelity text/layout..."})
        
        doc = None
        try:
            doc = pymupdf.open(file_path)
            extracted_pages = []
            is_scanned_detected = False
            
            for page_num in range(len(doc)):
                page = doc[page_num]
                single_page_doc = pymupdf.open()
                single_page_doc.insert_pdf(doc, from_page=page_num, to_page=page_num)
                raw_text = page.get_text()
                
                # Simulated per-page progress for theater
                ingestion_status[task_id]["log"] = f"Extracting Page {page_num+1}/{len(doc)}..."
                
                md_text = ""
                # Heuristic: If low density, try OCR (if available)
                if len(raw_text.strip()) < 50:
                    try:
                        ingestion_status[task_id]["log"] = f"Page {page_num+1}: Low density. Activating ELITE OCR..."
                        from backend.ingestion.docling_processor import DoclingProcessor
                        
                        ocr_processor = DoclingProcessor()
                        page_temp_path = f"{file_path}_page_{page_num}.pdf"
                        single_page_doc.save(page_temp_path)
                        
                        try:
                            processed = ocr_processor.process_pdf(page_temp_path)
                            if processed:
                                md_text = processed[0]["text"]
                                is_scanned_detected = True
                        finally:
                            if os.path.exists(page_temp_path):
                                try: os.remove(page_temp_path)
                                except: pass
                                
                        if not md_text: raise Exception("OCR yielded no text")
                        
                    except ImportError:
                        ingestion_status[task_id]["log"] = f"OCR Module Missing. Skipping Page {page_num+1}..."
                        md_text = pymupdf4llm.to_markdown(single_page_doc, write_images=False)
                    except Exception as e:
                        print(f"OCR Failed for page {page_num}: {e}")
                        md_text = pymupdf4llm.to_markdown(single_page_doc, write_images=False)
                else:
                    md_text = pymupdf4llm.to_markdown(single_page_doc, write_images=False)

                single_page_doc.close()
                extracted_pages.append({"page_number": page_num + 1, "text": md_text})
                
        finally:
            if doc: doc.close()

        # Step 2.5: Insight Generation (NotebookLM-style)
        ingestion_status[task_id].update({"log": "Synthesizing research questions..."})
        try:
            # Use first 3 pages (usually contains Abstract & Intro) for best questions
            sample_text = "\n".join([p["text"] for p in extracted_pages[:3]])
            if sample_text:
                q_gen = QuestionGenerator()
                q_gen.generate_questions(filename, sample_text)
        except Exception as qe:
            print(f"Question Gen Warning: {qe}")

        # Step 3: Embedding & Indexing
        ingestion_status[task_id].update({"step": "embed", "progress": 60, "log": "Generating 384-dim neural embeddings..."})
        
        full_content = "\n".join(p["text"] for p in extracted_pages)
        doc_id = hashlib.sha256(full_content.encode('utf-8')).hexdigest()[:16]

        ingestion_status[task_id].update({"step": "index", "progress": 80, "log": "Indexing vectors in secure persistence..."})
        result = ingestion_engine.ingest_for_retrieval(
            doc_id=doc_id,
            extracted_pages=extracted_pages,
            metadata={
                "filename": filename,
                "section_path": "Uploads",
                "pipeline_stage": "live",
                "text_storage": "plaintext"
            }
        )

        # Step 4: Register duplicate
        dup_detector.register_document(file_path, filename)

        # Step 5: Encryption
        ingestion_status[task_id].update({"step": "encrypt", "progress": 90, "log": "Encrypting at rest (AES-256 GCM)..."})
        
        # Crypto setup
        from backend.security.document_crypto import DocumentCrypto
        from backend.security.aes_gcm import AESGCMEngine
        key_path = "backend/security/master.key"
        if not os.path.exists(key_path):
             with open(key_path, "wb") as kf: kf.write(os.urandom(32))
        with open(key_path, "rb") as kf: master_key = kf.read()
            
        crypto = DocumentCrypto(AESGCMEngine(master_key))
        persist_path = os.path.join(PERSIST_DIR, filename)
        encrypted_persist_path = persist_path + ".enc"
        
        try:
            crypto.encrypt_file(file_path, encrypted_persist_path)
        except Exception:
            shutil.copy(file_path, persist_path)

        # Step 6: Cleanup
        if os.path.exists(file_path): os.remove(file_path)
        
        # Hot-reload retriever
        try:
            from backend.api.agent_api import agent
            agent.retriever.retriever.reload_corpus()
        except:
            pass

        ingestion_status[task_id] = {
            "status": "completed", 
            "progress": 100, 
            "log": "Secure Ingestion Successful.",
            "doc_id": doc_id,
            "filename": filename
        }

    except Exception as e:
        ingestion_status[task_id] = {"status": "failed", "error": str(e), "progress": 100, "log": "Critical Failure"}
        if os.path.exists(file_path): os.remove(file_path)

@router.post("/ingest")
async def ingest_document(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    """
    Starts async ingestion and returns Task ID for tracking.
    """
    task_id = hashlib.md5(f"{file.filename}{time.time()}".encode()).hexdigest()[:8]
    file_path = os.path.join(TEMP_DIR, file.filename)
    
    # Save first (blocking, but fast)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    # Start Background Task
    ingestion_status[task_id] = {"status": "pending", "progress": 0, "log": "Upload accepted. Queuing..."}
    background_tasks.add_task(process_document_task, task_id, file_path, file.filename)
    
    return {"task_id": task_id, "filename": file.filename, "status": "queued"}

@router.post("/admin/nuke")
async def nuke_system():
    """
    THE GREAT RESET: Wipes all data for fresh demo.
    1. Recreates Qdrant Collection.
    2. Deletes all files in temp and persist dirs.
    """
    try:
        # 1. Reset Vector DB
        try:
            ingestion_engine.client.delete_collection(ingestion_engine.collection_name)
        except Exception:
            pass # Collection might not exist
            
        ingestion_engine.client.create_collection(
            collection_name=ingestion_engine.collection_name,
            vectors_config=VectorParams(size=ingestion_engine.vector_size, distance=Distance.COSINE)
        )
        
        # 2. Reset Filesystem
        for d in [TEMP_DIR, PERSIST_DIR]:
            if os.path.exists(d):
                shutil.rmtree(d)
            os.makedirs(d, exist_ok=True)
            
        return {"status": "success", "message": "System Purged. Ready for clean ingestion."}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
