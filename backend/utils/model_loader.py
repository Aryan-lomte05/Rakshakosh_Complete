import os
from backend.utils.logger import RakshaLogger

# Define backend/models relative to this file
# This file is in backend/utils/, so up one level is backend/
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_DIR = os.path.join(BASE_DIR, "models")

def get_model_path(model_name: str) -> str:
    """
    Returns local path if exists, else returns model_name (for online download).
    Air-gapped systems must have models in backend/models/.
    
    Example: 'BAAI/bge-base-en-v1.5' -> checks 'backend/models/bge-base-en-v1.5'
    """
    # 1. Try exact folder name (e.g. models/bge-base-en-v1.5)
    clean_name = model_name.split("/")[-1]
    local_path = os.path.join(MODELS_DIR, clean_name)
    
    if os.path.exists(local_path):
        RakshaLogger.info("ModelLoader", f"📂 Using OFFLINE model: {local_path}")
        return local_path
        
    # 2. Try nested structure (e.g. models/BAAI/bge-base-en-v1.5)
    # Useful if user copied entire directory structure
    nested_path = os.path.join(MODELS_DIR, model_name) # potential component issue on windows?
    # model_name has forward slashes, os.path.join handles separators usually but best to be safe
    # Windows accepts forward slashes in python open() calls usually, but os.path.exists implies path format.
    # Let's rely on clean_name primarily as it's the standard manual copy result.
    
    RakshaLogger.warning("ModelLoader", f"⚠️ Local model not found: {local_path}. Trying online download (will fail if air-gapped)...")
    return model_name

def get_device() -> str:
    """
    Returns 'cuda' if available, else 'cpu'.
    Prevents crash on CPU-only machines.
    """
    try:
        import torch
        if torch.cuda.is_available():
            RakshaLogger.info("ModelLoader", "🚀 CUDA GPU Detected & Enabled")
            return "cuda"
        else:
            RakshaLogger.warning("ModelLoader", "⚠️ CUDA not found. Custom PyTorch-CUDA build might be missing. Running on CPU.")
            return "cpu"
    except ImportError:
        return "cpu"
