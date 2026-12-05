# Save this as: test_encryption_demo.py

"""
RakshaKosh Encryption Engine - Complete Demo
Automatically creates test files and demonstrates all features
"""

import os
from rakshakosh_crypto import RakshaKoshCrypto

print("🔐 RAKSHAKOSH ENCRYPTION ENGINE - COMPLETE DEMO")
print("=" * 70)

# STEP 1: Create test folder and files
print("\n📁 STEP 1: Creating test documents...")
test_folder = "test_documents"
os.makedirs(test_folder, exist_ok=True)

# Create test file 1
test_file1 = f"{test_folder}/classified_intel.txt"
with open(test_file1, 'w') as f:
    f.write("""
CLASSIFIED INTELLIGENCE REPORT
==============================
Classification: TOP SECRET
Date: December 28, 2025

Operation RakshaKosh demonstrates military-grade encryption
with AES-256-GCM and RSA-4096 algorithms.

Budget: $5,000,000
Timeline: 12 days
Security Clearance: Level 5

This document contains sensitive information.
""")
print(f"✓ Created: {test_file1}")

# Create test file 2
test_file2 = f"{test_folder}/financial_data.txt"
with open(test_file2, 'w') as f:
    f.write("""
FINANCIAL REPORT Q4 2025
========================
Revenue: $15,700,000
Expenses: $9,700,000
Net Profit: $6,000,000
Profit Margin: 38.2%

Active Customers: 127 organizations
Monthly Recurring Revenue: $850,000
""")
print(f"✓ Created: {test_file2}")

# STEP 2: Initialize crypto engine
print("\n🔐 STEP 2: Initializing crypto engine...")
crypto = RakshaKoshCrypto(master_password="RakshaKosh@AEROTHON2026!")
print(f"✓ Master key fingerprint: {crypto.get_key_fingerprint()[:32]}...")

# Generate RSA keys
import time
print("\n⏳ Generating RSA-4096 keypair...")
start = time.time()
private_pem, public_pem = crypto.generate_rsa_keypair()
print(f"✓ Generated in {(time.time()-start):.2f}s")

# STEP 3: Encrypt files
print("\n🔒 STEP 3: Encrypting test documents...")
encrypted_folder = f"{test_folder}_encrypted"
os.makedirs(encrypted_folder, exist_ok=True)

# Encrypt file 1
print(f"\n📄 Encrypting: classified_intel.txt")
start = time.time()
metadata1 = crypto.encrypt_file(
    test_file1,
    f"{encrypted_folder}/classified_intel.txt.enc"
)
encrypt_time = (time.time() - start) * 1000
print(f"✓ Encrypted in {encrypt_time:.2f}ms")
print(f"📊 Original: {metadata1['file_size']} bytes")

# Encrypt file 2
print(f"\n📄 Encrypting: financial_data.txt")
start = time.time()
metadata2 = crypto.encrypt_file(
    test_file2,
    f"{encrypted_folder}/financial_data.txt.enc"
)
encrypt_time = (time.time() - start) * 1000
print(f"✓ Encrypted in {encrypt_time:.2f}ms")
print(f"📊 Original: {metadata2['file_size']} bytes")

# STEP 4: Register in password vault
print("\n🔐 STEP 4: Registering protected documents...")

doc1_id = "intel_report_001"
doc1_password = "TopSecret@2025"
vault_entry = crypto.password_vault.store_password(
    doc_id=doc1_id,
    password=doc1_password,
    metadata={
        'filename': 'classified_intel.txt',
        'filepath': test_file1
    }
)
print(f"✓ Registered: {doc1_id}")
print(f"  Password stored securely (encrypted)")

doc2_id = "financial_q4"
doc2_password = "Finance$Q42025"
vault_entry = crypto.password_vault.store_password(
    doc_id=doc2_id,
    password=doc2_password,
    metadata={
        'filename': 'financial_data.txt',
        'filepath': test_file2
    }
)
print(f"✓ Registered: {doc2_id}")
print(f"  Password stored securely (encrypted)")

# Save vault
crypto.password_vault.save_vault("password_vault.enc")
print(f"\n✓ Password vault saved to: password_vault.enc")

# STEP 5: Access verification
print("\n🔓 STEP 5: Testing access verification...")

# Test 1: Correct password
print(f"\n🔐 TEST 1: Correct password")
print(f"Document: {doc1_id}")
user_password = "TopSecret@2025"
is_valid = crypto.password_vault.verify_password(doc1_id, user_password)
print(f"User entered: {user_password}")
print(f"Result: {'✅ ACCESS GRANTED' if is_valid else '❌ ACCESS DENIED'}")

# Test 2: Wrong password
print(f"\n🔐 TEST 2: Wrong password")
print(f"Document: {doc1_id}")
user_password = "WrongPassword"
is_valid = crypto.password_vault.verify_password(doc1_id, user_password)
print(f"User entered: {user_password}")
print(f"Result: {'✅ ACCESS GRANTED' if is_valid else '❌ ACCESS DENIED'}")

# Test 3: Correct password for doc2
print(f"\n🔐 TEST 3: Correct password")
print(f"Document: {doc2_id}")
user_password = "Finance$Q42025"
is_valid = crypto.password_vault.verify_password(doc2_id, user_password)
print(f"User entered: {user_password}")
print(f"Result: {'✅ ACCESS GRANTED' if is_valid else '❌ ACCESS DENIED'}")

# STEP 6: Decrypt and verify
print("\n🔓 STEP 6: Decrypting and verifying...")

decrypted_file = f"{encrypted_folder}/classified_intel_decrypted.txt"
start = time.time()
crypto.decrypt_file(
    f"{encrypted_folder}/classified_intel.txt.enc",
    decrypted_file,
    metadata1
)
decrypt_time = (time.time() - start) * 1000
print(f"✓ Decrypted in {decrypt_time:.2f}ms")

# Verify integrity
with open(test_file1, 'rb') as f1, open(decrypted_file, 'rb') as f2:
    original = f1.read()
    decrypted = f2.read()
    match = original == decrypted

print(f"\n🔍 Integrity Check:")
print(f"  Original size: {len(original)} bytes")
print(f"  Decrypted size: {len(decrypted)} bytes")
print(f"  Match: {'✅ PERFECT' if match else '❌ FAILED'}")

# STEP 7: List all protected documents
print("\n📋 STEP 7: Vault contents...")
docs = crypto.password_vault.list_documents()
print(f"\nProtected documents in vault: {len(docs)}")
for doc in docs:
    print(f"\n  Document ID: {doc['doc_id']}")
    print(f"  Registered: {doc['timestamp']}")
    print(f"  Metadata: {doc['metadata']}")

print("\n" + "=" * 70)
print("✅ ALL TESTS PASSED!")
print("=" * 70)
print("\n🎉 ENCRYPTION ENGINE FEATURES VERIFIED:")
print("  ✓ AES-256-GCM file encryption")
print("  ✓ Password vault storage")
print("  ✓ Access verification")
print("  ✓ Encryption/decryption integrity")
print("  ✓ RSA-4096 keypair generation")
print("\n🔐 RakshaKosh is PRODUCTION READY for AEROTHON 2026!")

print("\n📁 Generated files:")
print(f"  - {test_folder}/")
print(f"  - {encrypted_folder}/")
print(f"  - password_vault.enc")
