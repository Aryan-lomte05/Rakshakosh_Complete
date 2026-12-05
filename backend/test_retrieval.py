import sys
from qdrant_client import QdrantClient
from backend.utils.config_loader import CONFIG

def main():
    print(f"Connecting to Qdrant...")
    client = QdrantClient(url=CONFIG["vector_db"]["host"])
    collection_name = CONFIG["vector_db"]["collection_name"]
    
    print(f"Checking collection: {collection_name}")
    
    # Get count
    count = client.count(collection_name).count
    print(f"Total points: {count}")
    
    if count == 0:
        print("❌ Collection is empty!")
        return

    # Scroll to see some data
    print("\nScanning for 'Taxes' in payloads via scroll...")
    points, _ = client.scroll(
        collection_name=collection_name,
        limit=100,
        with_payload=True
    )
    
    found = False
    for point in points:
        text = point.payload.get("text", "")
        if "Taxes" in text:
            print(f"\n✅ FOUND SUBSTRING 'Taxes':")
            print(f"ID: {point.id}")
            print(f"Heading: {point.payload.get('section_heading')}")
            print(f"Text Snippet: {text[:100]}...")
            found = True
            
    if not found:
        print("❌ 'Taxes' literal string not found in the first 100 docs (might need to scroll more if unlucky).")

if __name__ == "__main__":
    main()
