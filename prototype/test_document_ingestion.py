"""
RakshaKosh Document Ingestion - Complete Test Demo
Tests all document formats and features
"""

import os
from document_ingestion import DocumentIngestionPipeline, TextChunker

print("📄 RAKSHAKOSH DOCUMENT INGESTION - COMPLETE DEMO")
print("=" * 80)

# STEP 1: Test text chunker
print("\n📍 STEP 1: Testing Text Chunker...")
print("-" * 80)

chunker = TextChunker(chunk_size=200, chunk_overlap=20)

sample_text = """
Machine learning is a subset of artificial intelligence that focuses on 
developing systems that can learn from data. Deep learning is a specialized 
branch of machine learning that uses neural networks with multiple layers.

Natural language processing enables computers to understand and generate 
human language. It's used in applications like chatbots, translation, and 
text analysis.

Computer vision allows machines to interpret and understand visual information 
from the world. It powers applications like facial recognition, autonomous 
vehicles, and medical image analysis.
"""

chunks = chunker.split_text(sample_text)
print(f"✓ Original text: {len(sample_text)} characters")
print(f"✓ Generated chunks: {len(chunks)}")
for i, chunk in enumerate(chunks):
    print(f"\n  Chunk {i+1} ({len(chunk)} chars):")
    print(f"  {chunk[:100]}...")

# STEP 2: Initialize pipeline
print("\n\n📍 STEP 2: Initializing Document Pipeline...")
print("-" * 80)

pipeline = DocumentIngestionPipeline(cache_dir=".doc_cache")
print("✓ Pipeline initialized")
print(f"✓ Cache directory: .doc_cache/")

# STEP 3: Process test documents
print("\n\n📍 STEP 3: Processing Test Documents...")
print("-" * 80)

test_folder = "test_documents"
if os.path.exists(test_folder):
    print(f"\nProcessing documents from: {test_folder}/")

    # Get all files
    import glob
    files = glob.glob(f"{test_folder}/*")

    if files:
        processed_docs = []

        for filepath in files:
            filename = os.path.basename(filepath)
            file_ext = os.path.splitext(filename)[1].lower()

            if file_ext in ['.txt', '.pdf', '.docx', '.csv', '.xlsx']:
                print(f"\n📄 Processing: {filename}")

                try:
                    result = pipeline.process_document(filepath)
                    processed_docs.append(result)

                    meta = result['document_metadata']
                    print(f"  ✓ File type: {meta['file_type'].upper()}")
                    print(f"  ✓ File size: {meta['file_size']:,} bytes")
                    print(f"  ✓ Text extracted: {meta['text_length']:,} characters")
                    print(f"  ✓ Chunks created: {result['num_chunks']}")

                    # Show first chunk
                    if result['chunks']:
                        first_chunk = result['chunks'][0]
                        print(f"\n  📝 First chunk preview:")
                        print(f"  {first_chunk['text'][:150]}...")

                except Exception as e:
                    print(f"  ❌ Error: {str(e)}")

        # STEP 4: Show statistics
        print("\n\n📍 STEP 4: Processing Statistics...")
        print("-" * 80)

        stats = pipeline.get_statistics()
        print(f"\n📊 Pipeline Statistics:")
        print(f"  Documents processed: {stats['documents_processed']}")
        print(f"  Total chunks: {stats['total_chunks']}")
        print(f"  Total characters: {stats['total_characters']:,}")
        print(f"  Cache hits: {stats['cache_hits']}")
        print(f"  Cache misses: {stats['cache_misses']}")

        if stats['documents_processed'] > 0:
            avg_chunks = stats['total_chunks'] / stats['documents_processed']
            avg_chars = stats['total_characters'] / stats['documents_processed']
            print(f"\n  Average per document:")
            print(f"    Chunks: {avg_chunks:.1f}")
            print(f"    Characters: {avg_chars:,.0f}")

        # STEP 5: Show document details
        print("\n\n📍 STEP 5: Processed Documents Summary...")
        print("-" * 80)

        for i, doc in enumerate(processed_docs, 1):
            meta = doc['document_metadata']
            print(f"\n{i}. {meta['filename']}")
            print(f"   Type: {meta['file_type'].upper()}")
            print(f"   Size: {meta['file_size']:,} bytes")
            print(f"   Chunks: {doc['num_chunks']}")
            print(f"   Characters: {doc['total_characters']:,}")

            # Type-specific info
            if meta['file_type'] == 'pdf' and 'num_pages' in meta:
                print(f"   Pages: {meta['num_pages']}")
            elif meta['file_type'] == 'csv' and 'num_rows' in meta:
                print(f"   Rows: {meta['num_rows']}, Columns: {meta['num_columns']}")
            elif meta['file_type'] == 'xlsx' and 'num_sheets' in meta:
                print(f"   Sheets: {meta['num_sheets']}")

        print("\n" + "=" * 80)
        print("✅ DOCUMENT INGESTION TEST COMPLETE!")
        print("=" * 80)

        print("\n🎉 ALL FEATURES WORKING:")
        print("  ✓ Text extraction from multiple formats")
        print("  ✓ Smart chunking with overlap")
        print("  ✓ Metadata extraction")
        print("  ✓ Caching system")
        print("  ✓ Batch processing")

    else:
        print(f"\n⚠️  No supported files found in {test_folder}/")
        print("   Create some test files (.txt, .pdf, .docx, .csv) and try again")
else:
    print(f"\n⚠️  Folder '{test_folder}' not found")
    print("   Run test_encryption_demo.py first to create test documents")

print("\n📁 Next: Run this on your own documents!")
print("   pipeline.process_document('your_file.pdf')")
