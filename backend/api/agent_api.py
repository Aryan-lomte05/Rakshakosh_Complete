from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional

from backend.ai_model.agent.agent_controller import AgentController

router = APIRouter()

agent = AgentController()


class ChatRequest(BaseModel):
    query: str
    session_id: str = "default_session"
    mode: str = "raw"  # Answer mode: raw, structured, exam, study, debug

class ModelConfigRequest(BaseModel):
    model_name: str # "phi3" or "llama3.1:8b"

@router.post("/config/model")
def set_model(req: ModelConfigRequest):
    """Switch the active AI model (Phi-3 vs Llama 3)"""
    new_model = agent.set_model(req.model_name)
    return {"status": "success", "current_model": new_model}

@router.get("/config/model")
def get_model():
    """Get the currently active AI model"""
    return {"current_model": agent.current_model}


@router.post("/chat/stream")
def chat_stream(req: ChatRequest):
    return StreamingResponse(
        agent.stream_query(req.session_id, req.query, "demo_user", mode=req.mode), 
        media_type="application/x-ndjson"
    )

@router.get("/documents")
def get_documents():
    """List all documents currently indexed."""
    try:
        docs = agent.retriever.retriever.get_unique_documents()
        return {"documents": docs, "count": len(docs)}
    except Exception as e:
        return {"error": str(e), "documents": []}

from backend.ai_model.rag.feedback_manager import FeedbackManager

feedback_manager = FeedbackManager()

class FeedbackRequest(BaseModel):
    session_id: str
    query: str
    response: str
    score: int # 1 or -1
    comment: Optional[str] = ""

@router.post("/feedback")
def submit_feedback(req: FeedbackRequest):
    """
    Submit user feedback (Thumbs Up/Down) for RLHF.
    """
    feedback_manager.log_feedback(
        req.session_id, 
        req.query, 
        req.response, 
        req.score, 
        req.comment
    )
    return {"status": "success", "message": "Feedback logged"}

# --- Document Explorer with Pre-Generated Questions (NotebookLM-style) ---
from backend.ai_model.rag.question_generator import QuestionGenerator

question_gen = QuestionGenerator()

class QuestionRequest(BaseModel):
    doc_name: str
    sample_text: Optional[str] = ""

@router.post("/documents/questions")
def generate_questions(req: QuestionRequest):
    """
    Generate sample questions for a document (NotebookLM-style).
    Questions help users explore the document's content.
    """
    # Try cache first
    cached = question_gen.get_cached_questions(req.doc_name)
    if cached:
        return {"questions": cached, "source": "cache", "doc_name": req.doc_name}
    
    # Generate new questions
    if not req.sample_text:
        # Get sample text from retriever
        try:
            chunks = agent.retriever.retriever.search(req.doc_name, limit=3)
            req.sample_text = " ".join([c.get("text", "") for c in chunks])
        except:
            req.sample_text = "General document content"
    
    questions = question_gen.generate_questions(req.doc_name, req.sample_text)
    return {"questions": questions, "source": "generated", "doc_name": req.doc_name}

@router.get("/documents/{doc_name}/questions") 
def get_document_questions(doc_name: str):
    """Quick endpoint to get cached questions for a document."""
    cached = question_gen.get_cached_questions(doc_name)
    if cached:
        return {"questions": cached, "doc_name": doc_name}
    return {"questions": [], "doc_name": doc_name, "message": "No cached questions. POST to generate."}

# --- Register Routers ---
# Note: In a real app, this would be in main.py, but for this structure we are importing here or expecting main.py to import this.
# Let's check where `app` is defined. It seems missing here, so I will just leave the router definition and ensure `run_rakshakosh.bat` points to the right entrypoint.
# Wait, looking at `api_server.py`, it imports `APIRouter`.
# I should probably update `api_server.py` to be the entrypoint or check if there is a `main.py`.
# Let's check directory first.
