#!/usr/bin/env python3
"""
GENERATE TEST CORPORA FOR DETECTION PROBE
==========================================

Generates CSV files with ECDSA signatures from three sources:
1. PS3 nonce reuse (k=4 for all signatures) - TRIVIAL to detect
2. Android weak RNG (only 2^32 entropy) - Should show clustering
3. Secure implementation (full entropy) - Should show no pattern

Output format: CSV with columns r,s,h,origin
Compatible with geo_ecdsa_probe.mjs
"""

import hashlib
import secrets
import csv
from pathlib import Path

# secp256k1 parameters
SECP256K1_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
SECP256K1_P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
SECP256K1_GX = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798

def generate_ps3_signatures(n: int, output_file: Path):
    """Generate PS3-style signatures with fixed k=4."""
    print(f"🎮 Generating {n} PS3 signatures (fixed nonce)...")

    # PS3 bug: fixed k value
    k = 4

    # Compute r = (k*G).x mod n
    # For simplicity, use a fixed r value (in reality would compute point multiplication)
    r = pow(k * SECP256K1_GX, 1, SECP256K1_N)  # Simplified

    with open(output_file, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['r', 's', 'h', 'origin'])

        for i in range(n):
            # Message hash varies
            message = f"PS3_MESSAGE_{i}".encode()
            h = int(hashlib.sha256(message).hexdigest(), 16) % SECP256K1_N

            # Fake private key for demonstration
            privkey = 0xDEADBEEF

            # s = k^-1 * (h + r*privkey) mod n
            k_inv = pow(k, -1, SECP256K1_N)
            s = (k_inv * (h + r * privkey)) % SECP256K1_N

            writer.writerow([hex(r), hex(s), hex(h), 'ps3'])

    print(f"  [DONE] Wrote {output_file}")

def generate_android_signatures(n: int, output_file: Path):
    """Generate Android-style signatures with weak RNG (32-bit entropy)."""
    print(f"[GENERATING] Generating {n} Android signatures (weak RNG)...")

    with open(output_file, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['r', 's', 'h', 'origin'])

        for i in range(n):
            # Android bug: k has only 32 bits of entropy
            # Use Python's random with fixed seed for reproducibility
            import random
            random.seed(i)
            k_weak = random.randint(1, 2**32 - 1)  # Only 32 bits!

            # Expand to proper size but preserve weak structure
            k = k_weak % SECP256K1_N

            # Compute r (simplified - in reality would be point multiplication)
            r = pow(k * SECP256K1_GX, 1, SECP256K1_N) % SECP256K1_N

            # Message hash
            message = f"ANDROID_MESSAGE_{i}".encode()
            h = int(hashlib.sha256(message).hexdigest(), 16) % SECP256K1_N

            # Fake private key
            privkey = 0xCAFEBABE

            # s = k^-1 * (h + r*privkey) mod n
            if k == 0:
                k = 1  # Avoid division by zero
            k_inv = pow(k, -1, SECP256K1_N)
            s = (k_inv * (h + r * privkey)) % SECP256K1_N

            writer.writerow([hex(r), hex(s), hex(h), 'android'])

    print(f"  [DONE] Wrote {output_file}")

def generate_secure_signatures(n: int, output_file: Path):
    """Generate secure signatures with full entropy."""
    print(f"[GENERATING] Generating {n} secure signatures (full entropy)...")

    with open(output_file, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['r', 's', 'h', 'origin'])

        for i in range(n):
            # Proper random nonce with full 256 bits
            k = secrets.randbelow(SECP256K1_N - 1) + 1

            # Compute r (simplified)
            r = pow(k * SECP256K1_GX, 1, SECP256K1_N) % SECP256K1_N

            # Message hash
            message = f"SECURE_MESSAGE_{i}".encode()
            h = int(hashlib.sha256(message).hexdigest(), 16) % SECP256K1_N

            # Fake private key
            privkey = 0xDEADC0DE

            # s = k^-1 * (h + r*privkey) mod n
            k_inv = pow(k, -1, SECP256K1_N)
            s = (k_inv * (h + r * privkey)) % SECP256K1_N

            writer.writerow([hex(r), hex(s), hex(h), 'secure'])

    print(f"  [DONE] Wrote {output_file}")

def generate_mixed_corpus(n_each: int, output_file: Path):
    """Generate mixed corpus with all three types."""
    print(f"🔀 Generating mixed corpus ({n_each} of each type)...")

    # Generate to temp files first
    output_dir = output_file.parent
    ps3_temp = output_dir / "temp_ps3.csv"
    android_temp = output_dir / "temp_android.csv"
    secure_temp = output_dir / "temp_secure.csv"

    generate_ps3_signatures(n_each, ps3_temp)
    generate_android_signatures(n_each, android_temp)
    generate_secure_signatures(n_each, secure_temp)

    # Merge into single file
    with open(output_file, 'w', newline='') as out:
        writer = csv.writer(out)
        writer.writerow(['r', 's', 'h', 'origin'])

        # Read and write all three
        for temp_file in [ps3_temp, android_temp, secure_temp]:
            with open(temp_file, 'r') as f:
                reader = csv.reader(f)
                next(reader)  # Skip header
                for row in reader:
                    writer.writerow(row)
            temp_file.unlink()  # Delete temp file

    print(f"  ✓ Wrote {output_file} with {n_each * 3} total signatures")

if __name__ == '__main__':
    print("="*70)
    print("GENERATING TEST CORPORA FOR DETECTION")
    print("="*70)
    print()

    output_dir = Path("./detection_test_data")
    output_dir.mkdir(exist_ok=True)

    # Generate individual corpora (100 each for quick tests)
    generate_ps3_signatures(100, output_dir / "ps3_signatures.csv")
    generate_android_signatures(100, output_dir / "android_signatures.csv")
    generate_secure_signatures(100, output_dir / "secure_signatures.csv")

    print()

    # Generate larger mixed corpus for classification testing (H4)
    generate_mixed_corpus(500, output_dir / "mixed_corpus_1500.csv")

    print()
    print("="*70)
    print("✓ TEST CORPORA GENERATION COMPLETE")
    print("="*70)
    print()
    print("Generated files:")
    print(f"  - {output_dir / 'ps3_signatures.csv'} (100 signatures, nonce reuse)")
    print(f"  - {output_dir / 'android_signatures.csv'} (100 signatures, weak RNG)")
    print(f"  - {output_dir / 'secure_signatures.csv'} (100 signatures, full entropy)")
    print(f"  - {output_dir / 'mixed_corpus_1500.csv'} (1500 signatures, mixed)")
    print()
    print("Next step: Run geo_ecdsa_probe.mjs on these files")
    print()
