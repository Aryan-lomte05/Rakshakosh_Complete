from langchain_text_splitters import RecursiveCharacterTextSplitter

TEST_CONTENT = """
TOP SECRET / EYES ONLY

Project Chimera Protocol - Phase 1 Overview

1. The activation code for the backup generator is "Alpha-Nine-Tango-Zulu". 
   Operators must whisper this into the voice module.
   
2. In the event of a containment breach, the secondary hatch located at Sector 7G 
   must be manually sealed using the "Red-Handled Wrench #42".
   
3. The chemical formula for the catalyst is C24H30N4O5, also known as "Viper's Nectar".
   It reacts violently if exposed to temperatures above 45.5 degrees Celsius.
   
4. Meeting point for extraction is exactly at coordinates 34.0522 N, 118.2437 W. 
   Look for a man wearing a "Neon Green Tie" holding a copy of "Dune".

5. The system root password is "Tr0ub4dor&3". Do not write this down.
"""

def test_split():
    # INCREASED CHUNK SIZE TO 500
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50,
        separators=["\n\n\n", "\n\n", "\n", ". ", " ", ""],
        length_function=len
    )
    
    chunks = splitter.split_text(TEST_CONTENT)
    
    print(f"Total chunks: {len(chunks)}")
    for i, chunk in enumerate(chunks):
        print(f"--- Chunk {i} ---")
        print(chunk)
        print("-" * 20)

if __name__ == "__main__":
    test_split()
