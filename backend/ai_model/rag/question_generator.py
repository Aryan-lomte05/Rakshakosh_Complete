"""
Question Generator - Auto-generates sample questions per document (NotebookLM-style)
USP: Document Explorer with Pre-Made Questions
"""
import json
import os
from langchain_ollama import OllamaLLM
from backend.utils.logger import RakshaLogger

class QuestionGenerator:
    """
    Generates sample questions from document chunks using Local LLM.
    Questions are generated on-demand when user clicks a document.
    """
    
    def __init__(self, model_name="phi3"):
        self.llm = OllamaLLM(model=model_name)
        self.cache_dir = "backend/data/questions_cache"
        os.makedirs(self.cache_dir, exist_ok=True)
    
    def generate_questions(self, doc_name: str, sample_text: str, num_questions: int = 5) -> list[str]:
        """
        Generate sample questions based on document content.
        """
        cache_path = os.path.join(self.cache_dir, f"{doc_name.replace('.', '_')}_questions.json")
        
        # Check cache first
        if os.path.exists(cache_path):
            try:
                with open(cache_path, "r", encoding="utf-8") as f:
                    cached = json.load(f)
                    RakshaLogger.info("Questions", f"📋 Loaded {len(cached)} cached questions for {doc_name}")
                    return cached
            except:
                pass
        
        # Generate new questions
        prompt = f"""Based on the following document content, generate {num_questions} insightful questions a student might ask.
        
RULES:
1. Questions should be specific to the content, not generic
2. Include a mix of factual, conceptual, and analytical questions
3. Output ONLY the questions, one per line, numbered 1-{num_questions}
4. No explanations or answers

DOCUMENT EXCERPT:
{sample_text[:3000]}

QUESTIONS:"""
        
        try:
            response = self.llm.invoke(prompt)
            questions = []
            for line in response.split('\n'):
                line = line.strip()
                if line and (line[0].isdigit() or line.startswith('-')):
                    # Clean up numbering
                    clean_q = line.lstrip('0123456789.-) ').strip()
                    if clean_q and len(clean_q) > 10:
                        questions.append(clean_q)
            
            questions = questions[:num_questions]
            
            # Cache the questions
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(questions, f)
            
            RakshaLogger.success("Questions", f"✨ Generated {len(questions)} questions for {doc_name}")
            return questions
            
        except Exception as e:
            RakshaLogger.error("Questions", f"Generation failed: {e}")
            return ["What are the main concepts in this document?", 
                    "Can you summarize the key points?",
                    "What conclusions can be drawn from this content?"]

    def get_cached_questions(self, doc_name: str) -> list[str] | None:
        """
        Get questions from cache without regenerating.
        """
        cache_path = os.path.join(self.cache_dir, f"{doc_name.replace('.', '_')}_questions.json")
        if os.path.exists(cache_path):
            with open(cache_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return None
