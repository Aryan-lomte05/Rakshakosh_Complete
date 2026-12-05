import sys
import os

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from qdrant_client import QdrantClient
from backend.utils.config_loader import CONFIG

def reset_db():
    collection_name = CONFIG["vector_db"]["collection_name"]
    print(f"Connecting to Qdrant to reset collection: {collection_name}...")
    
    client = QdrantClient(url=CONFIG["vector_db"]["host"])
    
    if client.collection_exists(collection_name):
        print(f"Deleting collection '{collection_name}'...")
        client.delete_collection(collection_name)
        print("Collection deleted.")
    else:
        print(f"Collection '{collection_name}' does not exist.")
        
    print("Database reset complete.")

if __name__ == "__main__":
    reset_db()
