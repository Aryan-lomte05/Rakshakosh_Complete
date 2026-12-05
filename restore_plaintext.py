import os
import sys

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from backend.security.document_crypto import DocumentCrypto
from backend.security.aes_gcm import AESGCMEngine

PERSIST_DIR = "backend/test_docs"
KEY_PATH = "backend/security/master.key"

def restore():
    print(f"🔓 Starting Plaintext Restoration in {PERSIST_DIR}...")
    
    if not os.path.exists(KEY_PATH):
        print("❌ Master Key missing! Cannot decrypt.")
        return

    with open(KEY_PATH, "rb") as kf:
        master_key = kf.read()
    
    crypto = DocumentCrypto(AESGCMEngine(master_key))
    
    count = 0
    if not os.path.exists(PERSIST_DIR):
        print(f"Directory {PERSIST_DIR} does not exist.")
        return

    for filename in os.listdir(PERSIST_DIR):
        if filename.endswith(".enc"):
            enc_path = os.path.join(PERSIST_DIR, filename)
            # Remove .enc
            original_name = filename[:-4]
            out_path = os.path.join(PERSIST_DIR, original_name)
            
            # Skip if plaintext already exists (avoid overwrite or double work)
            if os.path.exists(out_path):
                print(f"ℹ️  Plaintext already exists for {original_name}. Skipping.")
                continue

            try:
                print(f"Decrypting {filename} -> {original_name}...")
                decrypted_bytes = crypto.decrypt_file_to_memory(enc_path)
                
                with open(out_path, "wb") as f:
                    f.write(decrypted_bytes)
                count += 1
                print("✅ Success")
            except Exception as e:
                print(f"❌ Failed to decrypt {filename}: {e}")
                
    print(f"\n🎉 Restored {count} files to plaintext.")

if __name__ == "__main__":
    restore()
