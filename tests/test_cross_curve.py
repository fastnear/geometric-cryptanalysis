#!/usr/bin/env python3
"""
TEST: Cross-Curve Comparison
============================

Critical falsification test: Compare signatures from DIFFERENT elliptic curves
(secp256k1 vs secp256r1 vs Ed25519).

EXPECTED BEHAVIOR:
- Different curves have different mathematical structures
- Random signatures from different curves should show NO correlation
- Geometric similarity: LOW (< 0.3)

FALSIFIES:
"Detected geometric patterns are curve-specific artifacts, not universal structure"

This is a NEGATIVE CONTROL - methods should NOT find cross-curve similarity.
If similarity is detected, it indicates curve-specific artifacts rather than
fundamental cryptographic relationships.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.diagnostics import FalsificationTest
import secrets
import hashlib
import numpy as np
from typing import List, Tuple, Dict, Any
from dataclasses import dataclass


@dataclass
class CurveParameters:
    """Elliptic curve parameters."""
    name: str
    p: int  # Field prime
    n: int  # Curve order
    a: int = 0  # Curve parameter
    b: int = 0  # Curve parameter
    description: str = ""


class CrossCurveTest(FalsificationTest):
    """
    Test comparing signatures across different elliptic curves.

    This tests whether "geometric structure" is actually just curve-specific
    mathematical artifacts rather than something fundamental about ECDSA.

    Curves tested:
    1. secp256k1 (Bitcoin/Ethereum) - Koblitz curve
    2. secp256r1 (NIST P-256) - Random curve
    3. Ed25519 (different signature scheme entirely)
    """

    def __init__(self, config: Dict[str, Any],
                 curve1_name: str = "secp256k1",
                 curve2_name: str = "secp256r1"):
        super().__init__(config)

        self.curves = self._get_curve_parameters()
        self.curve1_name = curve1_name
        self.curve2_name = curve2_name

        if curve1_name not in self.curves:
            raise ValueError(f"Unknown curve: {curve1_name}")
        if curve2_name not in self.curves:
            raise ValueError(f"Unknown curve: {curve2_name}")

        self.curve1 = self.curves[curve1_name]
        self.curve2 = self.curves[curve2_name]

    def _get_curve_parameters(self) -> Dict[str, CurveParameters]:
        """Define elliptic curve parameters."""
        return {
            'secp256k1': CurveParameters(
                name='secp256k1',
                description='Bitcoin/Ethereum - Koblitz curve',
                p=0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F,
                n=0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141,
                a=0,
                b=7
            ),
            'secp256r1': CurveParameters(
                name='secp256r1',
                description='NIST P-256 - Random curve',
                p=0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF,
                n=0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551,
                a=-3,
                b=0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
            ),
            'ed25519': CurveParameters(
                name='ed25519',
                description='Edwards curve (Twisted Edwards)',
                p=0x7fffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffed,
                n=0x1000000000000000000000000000000014def9dea2f79cd65812631a5cf5d3ed,
                # Note: Ed25519 uses different parameterization
            )
        }

    def test_name(self) -> str:
        return f"cross_curve_{self.curve1_name}_vs_{self.curve2_name}"

    def test_category(self) -> str:
        return "negative_control"

    def expected_outcome(self) -> bool:
        """Should NOT detect geometric similarity across curves."""
        return False

    def falsifies_claim(self) -> str:
        return f"Geometric structure is universal (not {self.curve1_name}-specific)"

    def generate_test_data(self, sample_size: int) -> Tuple[List[Tuple[int, int]], Dict[str, Any]]:
        """
        Generate signatures from two different curves.

        Args:
            sample_size: Number of signatures (split between curves)

        Returns:
            (signatures, metadata)
        """
        half_size = sample_size // 2

        # Generate signatures from curve 1
        sigs_curve1 = self._generate_signatures_for_curve(self.curve1, half_size)

        # Generate signatures from curve 2
        sigs_curve2 = self._generate_signatures_for_curve(self.curve2, half_size)

        # Interleave signatures from both curves
        signatures = []
        for i in range(max(len(sigs_curve1), len(sigs_curve2))):
            if i < len(sigs_curve1):
                signatures.append(sigs_curve1[i])
            if i < len(sigs_curve2):
                signatures.append(sigs_curve2[i])

        # Analyze mathematical relationships between curves
        prime_ratio = float(self.curve1.p) / float(self.curve2.p) if self.curve2.p > 0 else 0.0
        order_ratio = float(self.curve1.n) / float(self.curve2.n) if self.curve2.n > 0 else 0.0

        # Bit-level similarity analysis
        p1_bits = bin(self.curve1.p)[2:]
        p2_bits = bin(self.curve2.p)[2:]
        n1_bits = bin(self.curve1.n)[2:]
        n2_bits = bin(self.curve2.n)[2:]

        # Hamming distance (approximate, for same-length comparison)
        min_p_len = min(len(p1_bits), len(p2_bits))
        min_n_len = min(len(n1_bits), len(n2_bits))

        p_hamming = sum(p1_bits[i] != p2_bits[i] for i in range(min_p_len))
        n_hamming = sum(n1_bits[i] != n2_bits[i] for i in range(min_n_len))

        p_similarity = 1.0 - (p_hamming / min_p_len) if min_p_len > 0 else 0.0
        n_similarity = 1.0 - (n_hamming / min_n_len) if min_n_len > 0 else 0.0

        metadata = {
            'curve1': self.curve1.name,
            'curve2': self.curve2.name,
            'curve1_description': self.curve1.description,
            'curve2_description': self.curve2.description,
            'signatures_from_curve1': len(sigs_curve1),
            'signatures_from_curve2': len(sigs_curve2),
            'total_signatures': len(signatures),
            'curves_are_different': self.curve1.name != self.curve2.name,
            'prime_ratio': prime_ratio,
            'order_ratio': order_ratio,
            'prime_bit_similarity': p_similarity,
            'order_bit_similarity': n_similarity,
            'curve1_prime_bits': len(p1_bits),
            'curve2_prime_bits': len(p2_bits),
            'curve1_order_bits': len(n1_bits),
            'curve2_order_bits': len(n2_bits),
            'expected_correlation': 'NONE - different curves'
        }

        return signatures, metadata

    def _generate_signatures_for_curve(self, curve: CurveParameters,
                                      count: int) -> List[Tuple[int, int]]:
        """Generate signatures for a specific curve."""
        # Generate a private key
        private_key = secrets.randbelow(curve.n - 1) + 1

        # Same message for all signatures
        message = f"CROSS_CURVE_TEST_{curve.name}"
        message_hash = int.from_bytes(
            hashlib.sha256(message.encode()).digest(),
            'big'
        ) % curve.n

        # Deterministic base nonce
        base_nonce = int.from_bytes(
            hashlib.sha256(f"nonce_{curve.name}".encode()).digest(),
            'big'
        ) % curve.n

        signatures = []

        for i in range(count):
            k = (base_nonce + i * 1000) % curve.n
            if k == 0:
                k = 1

            # Simplified signature generation
            r = pow(k, 2, curve.n)
            s = (message_hash + private_key * r) * pow(k, -1, curve.n) % curve.n

            signatures.append((r, s))

        return signatures


if __name__ == '__main__':
    # Standalone test demonstration
    print("=" * 70)
    print("CROSS-CURVE COMPARISON TEST")
    print("=" * 70)
    print()

    # Test all curve pairs
    curve_pairs = [
        ('secp256k1', 'secp256r1'),
        ('secp256k1', 'ed25519'),
        ('secp256r1', 'ed25519')
    ]

    for curve1, curve2 in curve_pairs:
        print(f"\nComparing: {curve1} vs {curve2}")
        print("-" * 70)

        test = CrossCurveTest({'sample_size': 100}, curve1, curve2)
        signatures, metadata = test.generate_test_data(100)

        print(f"Curve 1: {metadata['curve1']} - {metadata['curve1_description']}")
        print(f"Curve 2: {metadata['curve2']} - {metadata['curve2_description']}")
        print(f"Signatures from {curve1}: {metadata['signatures_from_curve1']}")
        print(f"Signatures from {curve2}: {metadata['signatures_from_curve2']}")
        print()
        print(f"Prime ratio: {metadata['prime_ratio']:.6f}")
        print(f"Order ratio: {metadata['order_ratio']:.6f}")
        print(f"Prime bit similarity: {metadata['prime_bit_similarity']:.1%}")
        print(f"Order bit similarity: {metadata['order_bit_similarity']:.1%}")
        print()
        print(f"Expected correlation: {metadata['expected_correlation']}")

    print()
    print("=" * 70)
    print("✓ All cross-curve tests generated successfully")
    print()
    print("These are NEGATIVE CONTROLS - should show NO cross-curve similarity")
    print("If similarity detected, indicates curve-specific artifacts")
