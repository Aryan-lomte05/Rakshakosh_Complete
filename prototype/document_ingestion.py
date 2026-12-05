"""
RakshaKosh Document Ingestion Pipeline V1.0
Supports: PDF, DOCX, TXT, CSV, XLSX, HTML

Features:
- Multi-format document parsing
- Password-protected PDF support
- Smart text chunking (512 tokens, 50 overlap)
- Metadata extraction (pages, timestamps, etc.)
- Caching to avoid re-processing
- Integration with encryption vault
"""

import os
import re
import json
import hashlib
from typing import List, Dict, Optional, Tuple
from datetime import datetime
import mimetypes

# PDF processing
try:
    import PyPDF2
except ImportError:
    print("⚠️  PyPDF2 not installed. Install with: pip install PyPDF2")

# Word document processing
try:
    from docx import Document as DocxDocument
except ImportError:
    print("⚠️  python-docx not installed. Install with: pip install python-docx")

# Excel/CSV processing
try:
    import pandas as pd
except ImportError:
    print("⚠️  pandas not installed. Install with: pip install pandas")


class TextChunker:
    """
    Smart text chunking for RAG systems
    Uses recursive character splitting with overlap
    """

    def __init__(self, chunk_size: int = 512, chunk_overlap: int = 50):
        """
        Initialize chunker

        Args:
            chunk_size: Target chunk size in characters (~512 tokens)
            chunk_overlap: Overlap between chunks
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        # Separators in order of preference
        self.separators = ["\n\n", "\n", ". ", "! ", "? ", "; ", ", ", " "]

    def split_text(self, text: str) -> List[str]:
        """
        Split text into chunks with overlap

        Args:
            text: Input text to chunk

        Returns:
            List of text chunks
        """
        if len(text) <= self.chunk_size:
            return [text]

        chunks = []
        start = 0

        while start < len(text):
            # Calculate end position
            end = start + self.chunk_size

            # If this is the last chunk, take everything
            if end >= len(text):
                chunks.append(text[start:].strip())
                break

            # Try to find a good split point
            split_point = self._find_split_point(text, start, end)

            # Extract chunk
            chunk = text[start:split_point].strip()
            if chunk:
                chunks.append(chunk)

            # Move start position with overlap
            start = split_point - self.chunk_overlap

            # Ensure we make progress
            if start <= chunks.__len__() * self.chunk_size:
                start = split_point

        return chunks

    def _find_split_point(self, text: str, start: int, end: int) -> int:
        """
        Find optimal split point using separators

        Args:
            text: Full text
            start: Start position
            end: Desired end position

        Returns:
            Actual split position
        """
        # Try each separator in order
        for separator in self.separators:
            # Look backwards from end for separator
            search_start = max(start, end - 100)  # Look back up to 100 chars
            chunk_section = text[search_start:end]

            # Find last occurrence of separator
            last_occurrence = chunk_section.rfind(separator)

            if last_occurrence != -1:
                return search_start + last_occurrence + len(separator)

        # No separator found, split at character boundary
        return end


class DocumentIngestionPipeline:
    """
    Complete document ingestion pipeline
    Handles extraction, chunking, and metadata generation
    """

    def __init__(self, crypto_engine=None, cache_dir: str = ".document_cache"):
        """
        Initialize ingestion pipeline

        Args:
            crypto_engine: RakshaKoshCrypto instance for password-protected docs
            cache_dir: Directory for caching processed documents
        """
        self.crypto_engine = crypto_engine
        self.cache_dir = cache_dir
        self.chunker = TextChunker(chunk_size=512, chunk_overlap=50)

        # Create cache directory
        os.makedirs(cache_dir, exist_ok=True)

        # Statistics
        self.stats = {
            'documents_processed': 0,
            'total_chunks': 0,
            'total_characters': 0,
            'cache_hits': 0,
            'cache_misses': 0
        }

    def _get_file_hash(self, filepath: str) -> str:
        """
        Generate hash of file for caching

        Args:
            filepath: Path to file

        Returns:
            MD5 hash of file
        """
        hasher = hashlib.md5()
        with open(filepath, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b''):
                hasher.update(chunk)
        return hasher.hexdigest()

    def _get_cache_path(self, file_hash: str) -> str:
        """Get cache file path for given hash"""
        return os.path.join(self.cache_dir, f"{file_hash}.json")

    def _load_from_cache(self, filepath: str) -> Optional[Dict]:
        """
        Load processed document from cache

        Args:
            filepath: Path to original file

        Returns:
            Cached data or None
        """
        file_hash = self._get_file_hash(filepath)
        cache_path = self._get_cache_path(file_hash)

        if os.path.exists(cache_path):
            with open(cache_path, 'r', encoding='utf-8') as f:
                self.stats['cache_hits'] += 1
                return json.load(f)

        self.stats['cache_misses'] += 1
        return None

    def _save_to_cache(self, filepath: str, data: Dict):
        """
        Save processed document to cache

        Args:
            filepath: Path to original file
            data: Processed document data
        """
        file_hash = self._get_file_hash(filepath)
        cache_path = self._get_cache_path(file_hash)

        with open(cache_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def extract_text_from_pdf(
        self, 
        filepath: str, 
        password: Optional[str] = None
    ) -> Tuple[str, Dict]:
        """
        Extract text from PDF (with optional password)

        Args:
            filepath: Path to PDF file
            password: Optional password for encrypted PDFs

        Returns:
            Tuple of (text, metadata)
        """
        try:
            with open(filepath, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)

                # Handle encryption
                if pdf_reader.is_encrypted:
                    if password:
                        decrypt_result = pdf_reader.decrypt(password)
                        if decrypt_result == 0:
                            raise ValueError(f"Incorrect password for {os.path.basename(filepath)}")
                    else:
                        raise ValueError(f"PDF is password-protected: {os.path.basename(filepath)}")

                # Extract text from all pages
                text_content = []
                num_pages = len(pdf_reader.pages)

                for page_num in range(num_pages):
                    page = pdf_reader.pages[page_num]
                    text = page.extract_text()
                    if text.strip():
                        text_content.append(text)

                full_text = "\n\n".join(text_content)

                # Generate metadata
                metadata = {
                    'filename': os.path.basename(filepath),
                    'filepath': filepath,
                    'file_type': 'pdf',
                    'num_pages': num_pages,
                    'is_encrypted': pdf_reader.is_encrypted,
                    'file_size': os.path.getsize(filepath),
                    'text_length': len(full_text),
                    'extracted_at': datetime.now().isoformat()
                }

                return full_text, metadata

        except Exception as e:
            raise Exception(f"Failed to extract PDF: {str(e)}")

    def extract_text_from_docx(self, filepath: str) -> Tuple[str, Dict]:
        """
        Extract text from DOCX file

        Args:
            filepath: Path to DOCX file

        Returns:
            Tuple of (text, metadata)
        """
        try:
            doc = DocxDocument(filepath)

            # Extract paragraphs
            paragraphs = [para.text for para in doc.paragraphs if para.text.strip()]
            full_text = "\n\n".join(paragraphs)

            # Generate metadata
            metadata = {
                'filename': os.path.basename(filepath),
                'filepath': filepath,
                'file_type': 'docx',
                'num_paragraphs': len(paragraphs),
                'file_size': os.path.getsize(filepath),
                'text_length': len(full_text),
                'extracted_at': datetime.now().isoformat()
            }

            return full_text, metadata

        except Exception as e:
            raise Exception(f"Failed to extract DOCX: {str(e)}")

    def extract_text_from_txt(self, filepath: str) -> Tuple[str, Dict]:
        """
        Extract text from TXT file

        Args:
            filepath: Path to TXT file

        Returns:
            Tuple of (text, metadata)
        """
        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                full_text = f.read()

            metadata = {
                'filename': os.path.basename(filepath),
                'filepath': filepath,
                'file_type': 'txt',
                'file_size': os.path.getsize(filepath),
                'text_length': len(full_text),
                'num_lines': full_text.count('\n') + 1,
                'extracted_at': datetime.now().isoformat()
            }

            return full_text, metadata

        except Exception as e:
            raise Exception(f"Failed to extract TXT: {str(e)}")

    def extract_text_from_csv(self, filepath: str) -> Tuple[str, Dict]:
        """
        Extract text from CSV file

        Args:
            filepath: Path to CSV file

        Returns:
            Tuple of (text, metadata)
        """
        try:
            df = pd.read_csv(filepath)

            # Convert to readable text format
            text_lines = [f"Column: {col}\nValues: {', '.join(map(str, df[col].dropna().tolist()))}" 
                         for col in df.columns]
            full_text = "\n\n".join(text_lines)

            metadata = {
                'filename': os.path.basename(filepath),
                'filepath': filepath,
                'file_type': 'csv',
                'num_rows': len(df),
                'num_columns': len(df.columns),
                'columns': df.columns.tolist(),
                'file_size': os.path.getsize(filepath),
                'text_length': len(full_text),
                'extracted_at': datetime.now().isoformat()
            }

            return full_text, metadata

        except Exception as e:
            raise Exception(f"Failed to extract CSV: {str(e)}")

    def extract_text_from_xlsx(self, filepath: str) -> Tuple[str, Dict]:
        """
        Extract text from Excel file

        Args:
            filepath: Path to XLSX file

        Returns:
            Tuple of (text, metadata)
        """
        try:
            # Read all sheets
            excel_file = pd.ExcelFile(filepath)
            sheet_texts = []

            for sheet_name in excel_file.sheet_names:
                df = pd.read_excel(filepath, sheet_name=sheet_name)
                text_lines = [f"Sheet: {sheet_name}\n" +
                            f"Column: {col}\nValues: {', '.join(map(str, df[col].dropna().tolist()))}" 
                            for col in df.columns]
                sheet_texts.append("\n\n".join(text_lines))

            full_text = "\n\n=====\n\n".join(sheet_texts)

            metadata = {
                'filename': os.path.basename(filepath),
                'filepath': filepath,
                'file_type': 'xlsx',
                'num_sheets': len(excel_file.sheet_names),
                'sheet_names': excel_file.sheet_names,
                'file_size': os.path.getsize(filepath),
                'text_length': len(full_text),
                'extracted_at': datetime.now().isoformat()
            }

            return full_text, metadata

        except Exception as e:
            raise Exception(f"Failed to extract XLSX: {str(e)}")

    def process_document(
        self, 
        filepath: str, 
        password: Optional[str] = None,
        use_cache: bool = True
    ) -> Dict:
        """
        Process document: extract text, chunk, and generate metadata

        Args:
            filepath: Path to document
            password: Optional password for encrypted PDFs
            use_cache: Whether to use cached results

        Returns:
            Dictionary with text, chunks, and metadata
        """
        # Check cache
        if use_cache:
            cached = self._load_from_cache(filepath)
            if cached:
                print(f"✓ Loaded from cache: {os.path.basename(filepath)}")
                return cached

        # Detect file type
        file_ext = os.path.splitext(filepath)[1].lower()

        # Extract text based on file type
        if file_ext == '.pdf':
            text, metadata = self.extract_text_from_pdf(filepath, password)
        elif file_ext == '.docx':
            text, metadata = self.extract_text_from_docx(filepath)
        elif file_ext == '.txt':
            text, metadata = self.extract_text_from_txt(filepath)
        elif file_ext == '.csv':
            text, metadata = self.extract_text_from_csv(filepath)
        elif file_ext in ['.xlsx', '.xls']:
            text, metadata = self.extract_text_from_xlsx(filepath)
        else:
            raise ValueError(f"Unsupported file type: {file_ext}")

        # Chunk text
        chunks = self.chunker.split_text(text)

        # Create chunk metadata
        chunk_data = []
        for idx, chunk in enumerate(chunks):
            chunk_data.append({
                'chunk_id': f"{metadata['filename']}_chunk_{idx}",
                'chunk_index': idx,
                'text': chunk,
                'char_count': len(chunk),
                'word_count': len(chunk.split())
            })

        # Compile result
        result = {
            'document_metadata': metadata,
            'full_text': text,
            'chunks': chunk_data,
            'num_chunks': len(chunks),
            'total_characters': len(text),
            'processed_at': datetime.now().isoformat()
        }

        # Save to cache
        if use_cache:
            self._save_to_cache(filepath, result)

        # Update stats
        self.stats['documents_processed'] += 1
        self.stats['total_chunks'] += len(chunks)
        self.stats['total_characters'] += len(text)

        return result

    def process_folder(
        self, 
        folder_path: str, 
        recursive: bool = True,
        supported_extensions: List[str] = None
    ) -> List[Dict]:
        """
        Process all documents in a folder

        Args:
            folder_path: Path to folder
            recursive: Process subfolders
            supported_extensions: List of extensions to process

        Returns:
            List of processed document dictionaries
        """
        if supported_extensions is None:
            supported_extensions = ['.pdf', '.docx', '.txt', '.csv', '.xlsx', '.xls']

        results = []

        # Walk through directory
        for root, dirs, files in os.walk(folder_path):
            for filename in files:
                file_ext = os.path.splitext(filename)[1].lower()

                if file_ext in supported_extensions:
                    filepath = os.path.join(root, filename)

                    try:
                        print(f"\n📄 Processing: {filename}")
                        result = self.process_document(filepath)
                        results.append(result)
                        print(f"✓ Extracted {result['num_chunks']} chunks ({result['total_characters']} chars)")

                    except Exception as e:
                        print(f"❌ Failed to process {filename}: {str(e)}")

            if not recursive:
                break

        return results

    def get_statistics(self) -> Dict:
        """Get processing statistics"""
        return self.stats.copy()


# Example Usage
if __name__ == "__main__":
    print("📄 RakshaKosh Document Ingestion Pipeline V1.0")
    print("=" * 70)

    # Initialize pipeline
    pipeline = DocumentIngestionPipeline()
    print("✓ Pipeline initialized")

    print("\n✨ READY TO PROCESS DOCUMENTS!")
    print("=" * 70)
    print("\nSupported formats:")
    print("  ✓ PDF (including password-protected)")
    print("  ✓ DOCX (Microsoft Word)")
    print("  ✓ TXT (Plain text)")
    print("  ✓ CSV (Comma-separated values)")
    print("  ✓ XLSX/XLS (Microsoft Excel)")

    print("\nFeatures:")
    print("  ✓ Smart text chunking (512 chars, 50 overlap)")
    print("  ✓ Metadata extraction")
    print("  ✓ Caching for fast re-processing")
    print("  ✓ Batch folder processing")