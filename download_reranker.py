import os
from sentence_transformers import CrossEncoder

# Define output path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(BASE_DIR, "backend", "models")
MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"
OUTPUT_PATH = os.path.join(MODELS_DIR, "ms-marco-MiniLM-L-6-v2")

def download_model():
    print(f"🚀 Downloading {MODEL_NAME} to {OUTPUT_PATH}...")
    
    # Ensure directory exists
    os.makedirs(OUTPUT_PATH, exist_ok=True)
    
    # Download and save
    model = CrossEncoder(MODEL_NAME)
    model.save(OUTPUT_PATH)
    
    print(f"✅ Model saved successfully to: {OUTPUT_PATH}")

if __name__ == "__main__":
    download_model()
