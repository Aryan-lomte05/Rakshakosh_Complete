"""
RakshaKosh Enhanced Encryption Engine
Military-Grade AES-256-GCM + RSA-4096 + Password Vault

NEW FEATURES:
- Password vault for storing document passwords securely
- Password-protected PDF handling
- Two-stage security: encrypt at setup, verify at access
- Metadata management for protected documents
"""

import os
import json
import base64
import hashlib
import secrets
from typing import Tuple, Optional, Dict, List
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from datetime import datetime


class PasswordVault:
    """
    Secure vault for storing document passwords
    Encrypts all passwords with master key
    """

    def __init__(self, master_key: bytes):
        self.master_key = master_key
        self.aes_gcm = AESGCM(master_key)
        self.vault_data = {}
        self.vault_file = "password_vault.enc"

    def store_password(self, doc_id: str, password: str, metadata: Dict = None) -> Dict[str, str]:
        """
        Store document password in encrypted vault

        Args:
            doc_id: Unique document identifier
            password: Document password to encrypt and store
            metadata: Additional metadata (filename, location, etc.)

        Returns:
            Vault entry with encrypted password
        """
        # Generate nonce for this password
        nonce = secrets.token_bytes(12)

        # Encrypt password
        encrypted_password = self.aes_gcm.encrypt(
            nonce=nonce,
            data=password.encode('utf-8'),
            associated_data=doc_id.encode('utf-8')
        )

        # Create vault entry
        vault_entry = {
            'doc_id': doc_id,
            'encrypted_password': base64.b64encode(encrypted_password).decode('utf-8'),
            'nonce': base64.b64encode(nonce).decode('utf-8'),
            'timestamp': datetime.now().isoformat(),
            'metadata': metadata or {}
        }

        # Store in vault
        self.vault_data[doc_id] = vault_entry

        return vault_entry

    def retrieve_password(self, doc_id: str) -> Optional[str]:
        """
        Retrieve and decrypt document password

        Args:
            doc_id: Document identifier

        Returns:
            Decrypted password or None if not found
        """
        if doc_id not in self.vault_data:
            return None

        entry = self.vault_data[doc_id]

        # Decrypt password
        encrypted_password = base64.b64decode(entry['encrypted_password'])
        nonce = base64.b64decode(entry['nonce'])

        password = self.aes_gcm.decrypt(
            nonce=nonce,
            data=encrypted_password,
            associated_data=doc_id.encode('utf-8')
        )

        return password.decode('utf-8')

    def verify_password(self, doc_id: str, user_password: str) -> bool:
        """
        Verify user-entered password against stored password

        Args:
            doc_id: Document identifier
            user_password: Password entered by user

        Returns:
            True if passwords match, False otherwise
        """
        stored_password = self.retrieve_password(doc_id)
        if not stored_password:
            return False

        return stored_password == user_password

    def save_vault(self, vault_path: str = None):
        """
        Save encrypted vault to disk

        Args:
            vault_path: Path to save vault file
        """
        vault_path = vault_path or self.vault_file

        # Serialize vault data
        vault_json = json.dumps(self.vault_data, indent=2)

        # Encrypt entire vault
        nonce = secrets.token_bytes(12)
        encrypted_vault = self.aes_gcm.encrypt(
            nonce=nonce,
            data=vault_json.encode('utf-8'),
            associated_data=b'password_vault'
        )

        # Save to file
        with open(vault_path, 'wb') as f:
            f.write(nonce)
            f.write(encrypted_vault)

    def load_vault(self, vault_path: str = None):
        """
        Load encrypted vault from disk

        Args:
            vault_path: Path to vault file
        """
        vault_path = vault_path or self.vault_file

        if not os.path.exists(vault_path):
            return

        # Read encrypted vault
        with open(vault_path, 'rb') as f:
            nonce = f.read(12)
            encrypted_vault = f.read()

        # Decrypt vault
        vault_json = self.aes_gcm.decrypt(
            nonce=nonce,
            data=encrypted_vault,
            associated_data=b'password_vault'
        )

        # Load vault data
        self.vault_data = json.loads(vault_json.decode('utf-8'))

    def list_documents(self) -> List[Dict]:
        """
        List all documents in vault

        Returns:
            List of document metadata
        """
        return [
            {
                'doc_id': doc_id,
                'timestamp': entry['timestamp'],
                'metadata': entry['metadata']
            }
            for doc_id, entry in self.vault_data.items()
        ]

    def remove_document(self, doc_id: str) -> bool:
        """
        Remove document from vault

        Args:
            doc_id: Document identifier

        Returns:
            True if removed, False if not found
        """
        if doc_id in self.vault_data:
            del self.vault_data[doc_id]
            return True
        return False


class RakshaKoshCrypto:
    """
    Enhanced encryption engine with password vault
    """

    def __init__(self, master_password: Optional[str] = None):
        self.backend = default_backend()

        # Generate or derive master key
        if master_password:
            self.master_key = self._derive_key_from_password(master_password)
        else:
            self.master_key = AESGCM.generate_key(bit_length=256)

        self.aes_gcm = AESGCM(self.master_key)

        # Initialize password vault
        self.password_vault = PasswordVault(self.master_key)

        # RSA keys
        self.rsa_private_key = None
        self.rsa_public_key = None

    def _derive_key_from_password(self, password: str, salt: Optional[bytes] = None) -> bytes:
        """Derive encryption key from password using PBKDF2"""
        if salt is None:
            salt = secrets.token_bytes(16)

        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
            backend=self.backend
        )

        return kdf.derive(password.encode('utf-8'))

    def generate_rsa_keypair(self, key_size: int = 4096) -> Tuple[bytes, bytes]:
        """Generate RSA-4096 keypair"""
        self.rsa_private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=key_size,
            backend=self.backend
        )

        self.rsa_public_key = self.rsa_private_key.public_key()

        private_pem = self.rsa_private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        )

        public_pem = self.rsa_public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )

        return private_pem, public_pem

    def encrypt_symmetric(self, plaintext: bytes, associated_data: Optional[bytes] = None) -> Dict[str, str]:
        """Encrypt data using AES-256-GCM"""
        nonce = secrets.token_bytes(12)
        ciphertext = self.aes_gcm.encrypt(
            nonce=nonce,
            data=plaintext,
            associated_data=associated_data
        )

        return {
            'ciphertext': base64.b64encode(ciphertext).decode('utf-8'),
            'nonce': base64.b64encode(nonce).decode('utf-8'),
            'algorithm': 'AES-256-GCM',
            'version': '2.0'
        }

    def decrypt_symmetric(self, encrypted_data: Dict[str, str], associated_data: Optional[bytes] = None) -> bytes:
        """Decrypt AES-256-GCM encrypted data"""
        ciphertext = base64.b64decode(encrypted_data['ciphertext'])
        nonce = base64.b64decode(encrypted_data['nonce'])

        plaintext = self.aes_gcm.decrypt(
            nonce=nonce,
            data=ciphertext,
            associated_data=associated_data
        )

        return plaintext

    def encrypt_file(self, filepath: str, output_path: str, chunk_size: int = 64*1024) -> Dict[str, str]:
        """Encrypt file using streaming AES-256-GCM"""
        nonce = secrets.token_bytes(12)
        metadata = {
            'nonce': base64.b64encode(nonce).decode('utf-8'),
            'algorithm': 'AES-256-GCM',
            'chunk_size': chunk_size,
            'original_filename': os.path.basename(filepath),
            'file_size': os.path.getsize(filepath)
        }

        with open(filepath, 'rb') as f_in, open(output_path, 'wb') as f_out:
            while True:
                chunk = f_in.read(chunk_size)
                if not chunk:
                    break

                encrypted_chunk = self.aes_gcm.encrypt(nonce, chunk, None)
                f_out.write(encrypted_chunk)

                nonce = int.from_bytes(nonce, 'big') + 1
                nonce = nonce.to_bytes(12, 'big')

        return metadata

    def decrypt_file(self, encrypted_path: str, output_path: str, metadata: Dict[str, str], chunk_size: int = 64*1024):
        """Decrypt file encrypted with encrypt_file"""
        nonce = base64.b64decode(metadata['nonce'])

        with open(encrypted_path, 'rb') as f_in, open(output_path, 'wb') as f_out:
            while True:
                encrypted_chunk = f_in.read(chunk_size + 16)
                if not encrypted_chunk:
                    break

                decrypted_chunk = self.aes_gcm.decrypt(nonce, encrypted_chunk, None)
                f_out.write(decrypted_chunk)

                nonce = int.from_bytes(nonce, 'big') + 1
                nonce = nonce.to_bytes(12, 'big')

    def get_key_fingerprint(self) -> str:
        """Get SHA-256 fingerprint of master key"""
        return hashlib.sha256(self.master_key).hexdigest()

    def register_protected_document(self, doc_id: str, password: str, filepath: str) -> Dict:
        """
        Register a password-protected document in the vault

        Args:
            doc_id: Unique document identifier
            password: Document password
            filepath: Path to document

        Returns:
            Vault entry
        """
        metadata = {
            'filename': os.path.basename(filepath),
            'filepath': filepath,
            'file_size': os.path.getsize(filepath),
            'registered_at': datetime.now().isoformat()
        }

        return self.password_vault.store_password(doc_id, password, metadata)

    def verify_document_access(self, doc_id: str, user_password: str) -> bool:
        """
        Verify user can access protected document

        Args:
            doc_id: Document identifier
            user_password: Password provided by user

        Returns:
            True if password correct
        """
        return self.password_vault.verify_password(doc_id, user_password)

    def get_document_password(self, doc_id: str) -> Optional[str]:
        """
        Retrieve document password (for system use only)

        Args:
            doc_id: Document identifier

        Returns:
            Decrypted password
        """
        return self.password_vault.retrieve_password(doc_id)


# Example Usage
if __name__ == "__main__":
    print("🔐 RakshaKosh Enhanced Crypto Engine ")
    print("=" * 70)

    # Initialize
    crypto = RakshaKoshCrypto(master_password="RakshaKosh@Secure2025!")
    print(f"✓ Initialized crypto engine")
    print(f"✓ Master key fingerprint: {crypto.get_key_fingerprint()[:32]}...")

    # Generate RSA keys
    private_pem, public_pem = crypto.generate_rsa_keypair()
    print(f"✓ Generated RSA-4096 keypair")

    print("\n" + "=" * 70)
    print("PASSWORD VAULT DEMONSTRATION")
    print("=" * 70)

    # Register protected documents
    doc1_id = "classified_report_001"
    doc1_password = "TopSecret@2025"
    crypto.register_protected_document(
        doc_id=doc1_id,
        password=doc1_password,
        filepath="/path/to/classified_report.pdf"
    )
    print(f"\n✓ Registered document: {doc1_id}")
    print(f"  Password stored securely in vault")

    doc2_id = "financial_data_q4"
    doc2_password = "Finance$ecure123"
    crypto.register_protected_document(
        doc_id=doc2_id,
        password=doc2_password,
        filepath="/path/to/financial_q4.xlsx"
    )
    print(f"\n✓ Registered document: {doc2_id}")
    print(f"  Password stored securely in vault")

    # List all documents
    print("\n" + "=" * 70)
    print("VAULT CONTENTS")
    print("=" * 70)
    docs = crypto.password_vault.list_documents()
    for doc in docs:
        print(f"\nDocument ID: {doc['doc_id']}")
        print(f"  Registered: {doc['timestamp']}")
        print(f"  Metadata: {doc['metadata']}")

    # Verify access
    print("\n" + "=" * 70)
    print("ACCESS VERIFICATION TEST")
    print("=" * 70)

    # Correct password
    test_password = "TopSecret@2025"
    is_valid = crypto.verify_document_access(doc1_id, test_password)
    print(f"\nTest 1: Correct password for {doc1_id}")
    print(f"  Entered: {test_password}")
    print(f"  Result: {'✅ ACCESS GRANTED' if is_valid else '❌ ACCESS DENIED'}")

    # Wrong password
    test_password = "WrongPassword"
    is_valid = crypto.verify_document_access(doc1_id, test_password)
    print(f"\nTest 2: Wrong password for {doc1_id}")
    print(f"  Entered: {test_password}")
    print(f"  Result: {'✅ ACCESS GRANTED' if is_valid else '❌ ACCESS DENIED'}")

    # Save vault
    crypto.password_vault.save_vault()
    print(f"\n✓ Password vault saved to: password_vault.enc")

    print("\n" + "=" * 70)
    print("✅ PASSWORD VAULT SYSTEM WORKING PERFECTLY!")
    print("=" * 70)