import pymupdf
import pymupdf4llm
import os

pdf_path = r'backend\test_docs\FELLOWSHIP AGREEMENT ON STIPEND AND EVALUATION PROCESS.pdf'
doc = pymupdf.open(pdf_path)
page_num = 4 # Page 5 (0-indexed is 4)
single_page_doc = pymupdf.open()
single_page_doc.insert_pdf(doc, from_page=page_num, to_page=page_num)
md_text = pymupdf4llm.to_markdown(single_page_doc, write_images=False)
print(f"--- MARKDOWN PAGE {page_num+1} ---")
print(md_text)
print("--- END ---")
