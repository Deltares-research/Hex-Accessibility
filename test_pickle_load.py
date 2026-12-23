#!/usr/bin/env python3
"""
Diagnostic script to test pickle file loading with detailed error reporting.
"""
import pickle
import os
from pathlib import Path

batch01 = r"P:\11212759-001-brs\002-Kaartverhal_KEA\90mm_fmaps\Run_ver02\checkpoint_batches\batch_01\static\output_graph\base_graph_hazard.checkpoint.p"

print("=" * 80)
print("PICKLE FILE DIAGNOSTICS")
print("=" * 80)

batch01_path = Path(batch01)

# Check file existence and size
print(f"\n1. File Information:")
print(f"   Path: {batch01_path}")
print(f"   Exists: {batch01_path.exists()}")

if batch01_path.exists():
    file_size = batch01_path.stat().st_size
    print(f"   Size: {file_size / (1024**3):.2f} GB ({file_size:,} bytes)")
    
    # Try to read first few bytes
    print(f"\n2. File Content (first 100 bytes):")
    try:
        with open(batch01_path, 'rb') as f:
            first_bytes = f.read(100)
            print(f"   Raw bytes: {first_bytes[:50]}")
            print(f"   ASCII preview: {first_bytes[:50]}")
    except Exception as e:
        print(f"   Error reading: {e}")
    
    # Try pickle with error handling
    print(f"\n3. Pickle Loading Attempts:")
    
    # Attempt 1: Standard load
    print(f"\n   Attempt 1: pickle.load() with 'rb'")
    try:
        with open(batch01_path, 'rb') as f:
            data = pickle.load(f)
        print(f"   ✓ Success! Data type: {type(data)}")
    except pickle.UnpicklingError as e:
        print(f"   ✗ UnpicklingError: {e}")
    except OSError as e:
        print(f"   ✗ OSError: {e}")
        print(f"   This suggests file access or corruption issues")
    except Exception as e:
        print(f"   ✗ {type(e).__name__}: {e}")
    
    # Attempt 2: Try with different pickle protocols
    print(f"\n   Attempt 2: Check pickle protocol version")
    try:
        with open(batch01_path, 'rb') as f:
            # Read the protocol marker
            protocol_byte = f.read(1)
            if protocol_byte:
                print(f"   Protocol byte: {protocol_byte.hex()}")
                if protocol_byte == b'\x80':  # Pickle 3+
                    protocol_version = int.from_bytes(f.read(1), 'little')
                    print(f"   Protocol version: {protocol_version}")
            f.seek(0)
            # Try loading with different methods
            try:
                data = pickle.load(f, encoding='latin-1')
                print(f"   ✓ Loaded with encoding='latin-1'")
            except:
                data = pickle.load(f)
    except Exception as e:
        print(f"   Error: {e}")
    
    # Attempt 3: Check if file is still being written
    print(f"\n   Attempt 3: Check file locking")
    try:
        # Try to open for writing (would fail if locked)
        with open(batch01_path, 'r+b') as f:
            print(f"   ✓ File is writable (not locked)")
    except OSError as e:
        print(f"   ! File appears to be locked: {e}")
    
    print(f"\n" + "=" * 80)
    print("RECOMMENDATIONS:")
    print("=" * 80)
    print("""
1. If OSError [Errno 22] persists:
   - File might be corrupted
   - Try re-generating the checkpoint file
   - Check if file transfer was incomplete
   
2. If file is locked:
   - Close any other processes using the file
   - Restart Jupyter kernel
   
3. If encoding issue:
   - Try different pickle protocols
   - Regenerate checkpoint with compatible protocol
    """)
else:
    print(f"   ✗ File not found!")
    print(f"   Make sure P: drive is mounted and path is correct")
