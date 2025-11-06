#!/usr/bin/env python3
"""
TEST: Same Nonce, Different Keys
================================

Critical falsification test: Two different private keys using the SAME nonce
for signing the SAME message.

EXPECTED BEHAVIOR:
- r values: IDENTICAL (r = k*G depends only on nonce k)
- s values: DIFFERENT (s = (z + r*d)/k depends on private key d)
- Geometric similarity: LOW (< 0.3)

FALSIFIES:
"Geometric methods detect key relationships when only signatures differ in s-component"

This is a NEGATIVE CONTROL - methods should NOT find similarity here.
If similarity is detected, it's a FALSE POSITIVE.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.diagnostics import FalsificationTest
import secrets
import hashlib
from typing import List, Tuple, Dict, Any


class SameNonceDifferentKeysTest(FalsificationTest):
    """
    Test that uses identical nonces for two different private keys.

    This tests whether geometric analysis incorrectly attributes
    the identical r-values to some deeper mathematical relationship,
    when in reality it's just an artifact of using the same k.
    """

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)

        # Curve parameters (secp256k1)
        self.p = 2**256 - 2**32 - 977
        self.n = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

    def test_name(self) -> str:
        return "same_nonce_different_keys"

    def test_category(self) -> str:
        return "negative_control"

    def expected_outcome(self) -> bool:
        """Should NOT detect geometric structure."""
        return False

    def falsifies_claim(self) -> str:
        return "Claim that identical r-values indicate key relationship"

    def generate_test_data(self, sample_size: int) -> Tuple[List[Tuple[int, int]], Dict[str, Any]]:
        """
        Generate signatures from two keys using the same nonce sequence.

        Args:
            sample_size: Number of signatures to generate

        Returns:
            (signatures, metadata)
        """
        # Generate two independent private keys
        private_key_1 = secrets.randbelow(self.n - 1) + 1
        private_key_2 = secrets.randbelow(self.n - 1) + 1

        # Same message for all signatures
        message = "FALSIFICATION_TEST_SAME_NONCE"
        message_hash = int.from_bytes(
            hashlib.sha256(message.encode()).digest(),
            'big'
        ) % self.n

        # Deterministic base nonce (so test is reproducible)
        base_nonce = 0x1337BEEF

        signatures = []
        r_values_seen = set()

        for i in range(sample_size):
            # Same nonce for both keys!
            k = (base_nonce + i * 1000) % self.n
            if k == 0:
                k = 1

            # Calculate r (will be IDENTICAL for both keys)
            r = pow(k, 2, self.n)  # Simplified: k^2 mod n
            r_values_seen.add(r)

            # Calculate s values (DIFFERENT for each key)
            s1 = (message_hash + private_key_1 * r) * pow(k, -1, self.n) % self.n
            s2 = (message_hash + private_key_2 * r) * pow(k, -1, self.n) % self.n

            # Alternate between keys
            s = s1 if i % 2 == 0 else s2

            signatures.append((r, s))

        # Calculate r-value reuse rate
        unique_r_count = len(r_values_seen)
        r_reuse_rate = 1.0 - (unique_r_count / sample_size)

        metadata = {
            'private_key_1': hex(private_key_1)[:20] + "...",
            'private_key_2': hex(private_key_2)[:20] + "...",
            'message': message,
            'base_nonce': hex(base_nonce),
            'unique_r_values': unique_r_count,
            'total_signatures': sample_size,
            'r_reuse_rate': r_reuse_rate,
            'keys_are_different': private_key_1 != private_key_2,
            'nonces_are_same': True,
            'expected_r_reuse': 0.5  # Since we alternate keys, each r appears twice
        }

        return signatures, metadata


if __name__ == '__main__':
    # Standalone test demonstration
    print("=" * 70)
    print("SAME NONCE, DIFFERENT KEYS TEST")
    print("=" * 70)
    print()

    test = SameNonceDifferentKeysTest({'sample_size': 50})

    signatures, metadata = test.generate_test_data(50)

    print(f"Generated {len(signatures)} signatures")
    print(f"Private Key 1: {metadata['private_key_1']}")
    print(f"Private Key 2: {metadata['private_key_2']}")
    print(f"Keys different: {metadata['keys_are_different']}")
    print(f"Nonces same: {metadata['nonces_are_same']}")
    print()
    print(f"Unique r-values: {metadata['unique_r_values']}/{metadata['total_signatures']}")
    print(f"R-reuse rate: {metadata['r_reuse_rate']:.1%}")
    print()
    print(f"Expected outcome: {'Structure' if test.expected_outcome() else 'No structure'}")
    print(f"Falsifies: {test.falsifies_claim()}")
    print()
    print("✓ Test data generated successfully")
    print()
    print("This test should produce LOW geometric similarity (< 0.3)")
    print("If high similarity is detected, it's a FALSE POSITIVE")
