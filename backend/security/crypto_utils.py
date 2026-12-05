import base64
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives import serialization

class RSAEngine:
    """
    Military-Grade RSA-4096 Encryption Engine
    Used for securing API payloads in transit (e.g. Auth Tokens, Search Queries).
    """

    def __init__(self):
        self.private_key = None
        self.public_key = None
        self._generate_keys()

    def _generate_keys(self):
        """Generate a fresh 4096-bit RSA keypair on startup for PFS (Perfect Forward Secrecy) emulation."""
        self.private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=4096,
        )
        self.public_key = self.private_key.public_key()
        print("[Security] 🛡️ RSA-4096 Keypair Generated for API Transit.")

    def get_public_key_pem(self) -> str:
        """Export public key to share with the frontend."""
        pem = self.public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )
        return pem.decode('utf-8')

    def encrypt(self, message: str, public_key_pem: bytes = None) -> str:
        """Encrypt a message (Used primarily by clients, but available here for internal service-to-service)."""
        pub_key = self.public_key
        if public_key_pem:
            pub_key = serialization.load_pem_public_key(public_key_pem)
            
        ciphertext = pub_key.encrypt(
            message.encode('utf-8'),
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None
            )
        )
        return base64.b64encode(ciphertext).decode('utf-8')

    def decrypt(self, b64_ciphertext: str) -> str:
        """Decrypt incoming API payloads using the backend's private key."""
        ciphertext = base64.b64decode(b64_ciphertext)
        plaintext = self.private_key.decrypt(
            ciphertext,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None
            )
        )
        return plaintext.decode('utf-8')

# Global Instance for FastAPI middleware
rsa_engine = RSAEngine()
