"""
RakshaKosh PDF Password Handler
Handles password-protected PDFs with two-stage security

WORKFLOW:
1. SETUP: User provides password once, PDF is decrypted and indexed
2. QUERY: System searches indexed content (no password needed)
3. VIEW: User must re-enter password to view original PDF
"""

import os
import PyPDF2
from typing import Optional, Dict, Tuple
from io import BytesIO


class PDFPasswordHandler:
    """
    Handle password-protected PDFs with two-stage security
    """

    def __init__(self, crypto_engine):
        """
        Initialize PDF handler

        Args:
            crypto_engine: RakshaKoshCrypto instance
        """
        self.crypto = crypto_engine
        self.pdf_cache = {}

    def extract_text_from_protected_pdf(
        self, 
        pdf_path: str, 
        password: str, 
        doc_id: Optional[str] = None
    ) -> Tuple[str, Dict]:
        """
        Extract text from password-protected PDF
        Stores password in vault for later verification

        Args:
            pdf_path: Path to PDF file
            password: PDF password
            doc_id: Optional document ID (generated if not provided)

        Returns:
            Tuple of (extracted_text, metadata)

        Raises:
            Exception if password incorrect or PDF corrupted
        """
        # Generate doc_id if not provided
        if not doc_id:
            import hashlib
            doc_id = hashlib.md5(pdf_path.encode()).hexdigest()

        try:
            # Open PDF
            with open(pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)

                # Check if encrypted
                if pdf_reader.is_encrypted:
                    # Try to decrypt
                    decrypt_result = pdf_reader.decrypt(password)

                    if decrypt_result == 0:
                        raise ValueError(f"Incorrect password for {os.path.basename(pdf_path)}")

                    print(f"✓ Successfully decrypted: {os.path.basename(pdf_path)}")

                    # Store password in vault
                    self.crypto.register_protected_document(
                        doc_id=doc_id,
                        password=password,
                        filepath=pdf_path
                    )
                    print(f"✓ Password stored securely in vault for doc_id: {doc_id}")

                # Extract text from all pages
                text_content = []
                num_pages = len(pdf_reader.pages)

                for page_num in range(num_pages):
                    page = pdf_reader.pages[page_num]
                    text = page.extract_text()
                    text_content.append(text)

                full_text = "\n\n".join(text_content)

                # Generate metadata
                metadata = {
                    'doc_id': doc_id,
                    'filename': os.path.basename(pdf_path),
                    'filepath': pdf_path,
                    'num_pages': num_pages,
                    'is_encrypted': pdf_reader.is_encrypted,
                    'password_protected': True,
                    'text_length': len(full_text),
                    'extraction_status': 'success'
                }

                # Cache for quick access
                self.pdf_cache[doc_id] = {
                    'text': full_text,
                    'metadata': metadata
                }

                return full_text, metadata

        except Exception as e:
            raise Exception(f"Failed to extract text from PDF: {str(e)}")

    def verify_and_open_pdf(self, doc_id: str, user_password: str) -> Tuple[bool, Optional[str]]:
        """
        Verify user password and provide access to PDF

        Args:
            doc_id: Document identifier
            user_password: Password entered by user

        Returns:
            Tuple of (access_granted: bool, message: str)
        """
        # Verify password against vault
        is_valid = self.crypto.verify_document_access(doc_id, user_password)

        if is_valid:
            # Get document metadata
            vault_docs = self.crypto.password_vault.list_documents()
            doc_meta = next((d for d in vault_docs if d['doc_id'] == doc_id), None)

            if doc_meta:
                filepath = doc_meta['metadata'].get('filepath')
                return True, f"Access granted. PDF location: {filepath}"
            else:
                return False, "Document not found in vault"
        else:
            return False, "❌ ACCESS DENIED: Incorrect password"

    def extract_text_from_regular_pdf(self, pdf_path: str, doc_id: Optional[str] = None) -> Tuple[str, Dict]:
        """
        Extract text from non-protected PDF

        Args:
            pdf_path: Path to PDF file
            doc_id: Optional document ID

        Returns:
            Tuple of (extracted_text, metadata)
        """
        if not doc_id:
            import hashlib
            doc_id = hashlib.md5(pdf_path.encode()).hexdigest()

        try:
            with open(pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)

                # Check if encrypted
                if pdf_reader.is_encrypted:
                    raise ValueError("PDF is password-protected. Use extract_text_from_protected_pdf() instead.")

                # Extract text
                text_content = []
                num_pages = len(pdf_reader.pages)

                for page_num in range(num_pages):
                    page = pdf_reader.pages[page_num]
                    text = page.extract_text()
                    text_content.append(text)

                full_text = "\n\n".join(text_content)

                metadata = {
                    'doc_id': doc_id,
                    'filename': os.path.basename(pdf_path),
                    'filepath': pdf_path,
                    'num_pages': num_pages,
                    'is_encrypted': False,
                    'password_protected': False,
                    'text_length': len(full_text),
                    'extraction_status': 'success'
                }

                return full_text, metadata

        except Exception as e:
            raise Exception(f"Failed to extract text from PDF: {str(e)}")

    def process_pdf_auto(self, pdf_path: str, password: Optional[str] = None, doc_id: Optional[str] = None) -> Tuple[str, Dict]:
        """
        Automatically detect and process PDF (protected or regular)

        Args:
            pdf_path: Path to PDF file
            password: Password if known (will prompt if encrypted and not provided)
            doc_id: Optional document ID

        Returns:
            Tuple of (extracted_text, metadata)
        """
        try:
            with open(pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)

                if pdf_reader.is_encrypted:
                    if password:
                        return self.extract_text_from_protected_pdf(pdf_path, password, doc_id)
                    else:
                        raise ValueError(f"PDF is password-protected but no password provided: {os.path.basename(pdf_path)}")
                else:
                    return self.extract_text_from_regular_pdf(pdf_path, doc_id)

        except Exception as e:
            raise Exception(f"Failed to process PDF: {str(e)}")


# Example Usage
if __name__ == "__main__":
    from rakshakosh_crypto import RakshaKoshCrypto

    print("📄 RakshaKosh PDF Password Handler")
    print("=" * 70)

    # Initialize crypto engine
    crypto = RakshaKoshCrypto(master_password="RakshaKosh@Secure2025!")
    print("✓ Initialized crypto engine")

    # Initialize PDF handler
    pdf_handler = PDFPasswordHandler(crypto)
    print("✓ Initialized PDF handler")

    print("\n" + "=" * 70)
    print("READY TO PROCESS PASSWORD-PROTECTED PDFs!")
    print("=" * 70)
    print("\nFeatures:")
    print("  ✓ Extract text from protected PDFs")
    print("  ✓ Store passwords securely in vault")
    print("  ✓ Verify access on document viewing")
    print("  ✓ Auto-detect protected vs regular PDFs")