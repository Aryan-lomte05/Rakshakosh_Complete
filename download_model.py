import shutil
import os
from sentence_transformers import SentenceTransformer

# Define paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(BASE_DIR, "backend", "models")
MODEL_NAME = "BAAI/bge-base-en-v1.5"
TARGET_PATH = os.path.join(MODELS_DIR, "bge-base-en-v1.5")

def download_model():
    print(f"🚀 Starting Reliable Model Download...")
    print(f"Target: {TARGET_PATH}")
    
    # Clean up failed git clone if exists
    if os.path.exists(TARGET_PATH):
        try:
            # Check if it's a valid model to avoid redownloading
            if os.path.exists(os.path.join(TARGET_PATH, "config.json")) and \
               (os.path.exists(os.path.join(TARGET_PATH, "model.safetensors")) or \
                os.path.exists(os.path.join(TARGET_PATH, "pytorch_model.bin"))):
                print("✅ Valid model already exists. Skipping download.")
                return
            
            print("⚠️ Cleaning up incomplete/corrupt model folder...")
            shutil.rmtree(TARGET_PATH)
        except Exception as e:
            print(f"❌ Error cleaning up: {e}")
            print("Please manually delete the folder 'backend/models/bge-base-en-v1.5'")
            return

    os.makedirs(MODELS_DIR, exist_ok=True)

    try:
        print(f"⬇️ Downloading '{MODEL_NAME}' via SentenceTransformers (this may take a minute)...")
        # This automatically handles downloading from HF Hub and saving correctly
        model = SentenceTransformer(MODEL_NAME)
        model.save(TARGET_PATH)
        print(f"✅ Success! Model saved to: {TARGET_PATH}")
        print("You can now go Air-Gapped.")
        
    except Exception as e:
        print(f"❌ Download Failed: {e}")

if __name__ == "__main__":
    download_model()
