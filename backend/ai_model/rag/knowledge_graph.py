
import json
import networkx as nx
from langchain_ollama import OllamaLLM
from backend.utils.logger import RakshaLogger
from backend.utils.config_loader import CONFIG

class KnowledgeGraphBuilder:
    """
    Builds a semantic knowledge graph from documents using Local LLM (Phi3).
    USP: Visualizing connections between Air-Gapped documents.
    """
    
    def __init__(self):
        self.llm = OllamaLLM(model=CONFIG["llm"]["default_model"])
        self.graph = nx.DiGraph()
        self.save_path = "backend/data/knowledge_graph.json"

    def extract_relations(self, text_chunk: str):
        """
        Uses Phi3 to extract (Entity, Relation, Entity) triples.
        """
        prompt = f"""
        Extract knowledge triples from the text below.
        Format: Subject|Predicate|Object
        Output ONLY the triples, one per line. No extra text.
        
        Text: {text_chunk[:1000]}
        """
        
        try:
            response = self.llm.invoke(prompt)
            triples = []
            for line in response.split('\n'):
                if '|' in line:
                    parts = line.split('|')
                    if len(parts) == 3:
                        s, p, o = parts[0].strip(), parts[1].strip(), parts[2].strip()
                        triples.append((s, p, o))
                        self.graph.add_edge(s, o, relation=p)
            
            RakshaLogger.info("Graph", f"🕸️ Extracted {len(triples)} relations from chunk.")
            return triples
        except Exception as e:
            RakshaLogger.warning("Graph", f"Extraction failed: {e}")
            return []

    def save_graph(self):
        data = nx.node_link_data(self.graph)
        with open(self.save_path, "w") as f:
            json.dump(data, f)
        RakshaLogger.success("Graph", "🕸️ Knowledge Graph saved locally.")

    def get_related_entities(self, entity: str, depth=1):
        """
        Finds entities related to the query term.
        """
        if entity not in self.graph:
            return []
        
        return list(self.graph.neighbors(entity))
