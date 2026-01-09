"""
Duplicate Detection for Document Ingestion (USP 2.4)
Prevents re-ingesting the same document using content hash and embedding similarity.
"""
import hashlib
import os
import json
from backend.utils.logger import RakshaLogger


class DuplicateDetector:
    """
    Detects duplicate documents during ingestion.
    Uses:
    1. Content Hash (SHA-256) for exact matches
    2. Embedding similarity for near-duplicates (future)
    """
    
    def __init__(self, hash_store_path="backend/data/document_hashes.json"):
        self.hash_store_path = hash_store_path
        self.hashes = self._load_hashes()
    
    def _load_hashes(self) -> dict:
        """Load existing document hashes."""
        if os.path.exists(self.hash_store_path):
            try:
                with open(self.hash_store_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except:
                return {}
        return {}
    
    def _save_hashes(self):
        """Persist hash store."""
        os.makedirs(os.path.dirname(self.hash_store_path), exist_ok=True)
        with open(self.hash_store_path, "w", encoding="utf-8") as f:
            json.dump(self.hashes, f, indent=2)
    
    def compute_hash(self, file_path: str) -> str:
        """Compute SHA-256 hash of file content."""
        hasher = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                hasher.update(chunk)
        return hasher.hexdigest()
    
    def is_duplicate(self, file_path: str, filename: str) -> tuple[bool, str | None]:
        """
        Check if document is a duplicate.
        
        Returns:
            (is_duplicate, existing_filename_if_duplicate)
        """
        file_hash = self.compute_hash(file_path)
        
        # Check for exact hash match
        if file_hash in self.hashes:
            existing_name = self.hashes[file_hash]
            RakshaLogger.warning("Ingestion", f"⚠️ Duplicate Detected: '{filename}' matches '{existing_name}'")
            return True, existing_name
        
        return False, None
    
    def register_document(self, file_path: str, filename: str):
        """Register a new document's hash."""
        file_hash = self.compute_hash(file_path)
        self.hashes[file_hash] = filename
        self._save_hashes()
        RakshaLogger.info("Ingestion", f"📋 Registered hash for: {filename}")
    
    def get_all_registered(self) -> list[str]:
        """Get list of all registered document names."""
        return list(self.hashes.values())
