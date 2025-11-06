#!/usr/bin/env python3
"""
TEST: Known Vulnerable Implementations
======================================

Critical falsification test: Replicate KNOWN vulnerabilities that have
caused real-world Bitcoin/cryptocurrency thefts.

EXPECTED BEHAVIOR:
- Nonce reuse (PS3 bug): HIGH geometric similarity (> 0.7)
- Biased RNG (Android): HIGH clustering detection (> 0.7)
- Small nonce space: HIGH geometric structure (> 0.7)
- True positive rate: ≥ 90%

FALSIFIES:
"Methods are too insensitive to detect real vulnerabilities"

This is a POSITIVE CONTROL - methods MUST detect these patterns.
If they don't, the methods are BROKEN.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.diagnostics import FalsificationTest
import secrets
import numpy as np
from typing import List, Tuple, Dict, Any
from enum import Enum


class VulnerabilityType(Enum):
    """Known vulnerability patterns from cryptographic history."""
    PS3_NONCE_REUSE = "ps3_nonce_reuse"
    ANDROID_BIASED_RNG = "android_biased_rng"
    SMALL_NONCE_SPACE = "small_nonce_space"
    BLOCKCHAIN_INFO_WEAK_RNG = "blockchain_info_weak_rng"


class KnownVulnerableTest(FalsificationTest):
    """
    Test with signatures matching KNOWN vulnerable implementations.

    These are POSITIVE CONTROLS - if methods don't detect these,
    they're fundamentally broken.

    Historical vulnerabilities tested:
    1. PS3 ECDSA bug (2010) - Nonce reuse in firmware signing
    2. Android SecureRandom (CVE-2013-4254) - Only 2^32 entropy
    3. blockchain.info (2014) - Weak RNG pattern
    4. Small nonce space - Artificially constrained k values
    """

    def __init__(self, config: Dict[str, Any], vulnerability_type: VulnerabilityType = None):
        super().__init__(config)

        # Curve parameters (secp256k1)
        self.n = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

        # Which vulnerability to test
        self.vulnerability_type = vulnerability_type or VulnerabilityType.PS3_NONCE_REUSE

    def test_name(self) -> str:
        return f"known_vulnerable_{self.vulnerability_type.value}"

    def test_category(self) -> str:
        return "positive_control"

    def expected_outcome(self) -> bool:
        """SHOULD detect geometric structure."""
        return True

    def falsifies_claim(self) -> str:
        return f"Methods can detect {self.vulnerability_type.value} vulnerability"

    def generate_test_data(self, sample_size: int) -> Tuple[List[Tuple[int, int]], Dict[str, Any]]:
        """
        Generate signatures with known vulnerability pattern.

        Args:
            sample_size: Number of signatures

        Returns:
            (signatures, metadata)
        """
        if self.vulnerability_type == VulnerabilityType.PS3_NONCE_REUSE:
            return self._generate_ps3_nonce_reuse(sample_size)

        elif self.vulnerability_type == VulnerabilityType.ANDROID_BIASED_RNG:
            return self._generate_android_biased_rng(sample_size)

        elif self.vulnerability_type == VulnerabilityType.SMALL_NONCE_SPACE:
            return self._generate_small_nonce_space(sample_size)

        elif self.vulnerability_type == VulnerabilityType.BLOCKCHAIN_INFO_WEAK_RNG:
            return self._generate_blockchain_info_weak_rng(sample_size)

        else:
            raise ValueError(f"Unknown vulnerability type: {self.vulnerability_type}")

    def _generate_ps3_nonce_reuse(self, sample_size: int) -> Tuple[List[Tuple[int, int]], Dict[str, Any]]:
        """
        PS3 ECDSA Bug (2010): Sony reused the same nonce for multiple firmware signatures.

        This is CATASTROPHIC - with two signatures using the same k,
        the private key can be recovered trivially.
        """
        # Fixed nonce (the PS3 bug)
        fixed_k = secrets.randbelow(self.n - 1) + 1
        fixed_r = pow(fixed_k, 2, self.n)

        signatures = []
        r_reuse_count = 0

        for i in range(sample_size):
            # 50% of signatures reuse the nonce (like PS3 did periodically)
            if i % 2 == 0:
                r = fixed_r
                r_reuse_count += 1
            else:
                # Other signatures use random nonces
                k = secrets.randbelow(self.n - 1) + 1
                r = pow(k, 2, self.n)

            s = secrets.randbelow(self.n - 1) + 1
            signatures.append((r, s))

        metadata = {
            'vulnerability': 'PS3_nonce_reuse',
            'year': 2010,
            'impact': 'CRITICAL - Private key recovery possible',
            'fixed_nonce': hex(fixed_k)[:20] + "...",
            'fixed_r': hex(fixed_r)[:20] + "...",
            'r_reuse_count': r_reuse_count,
            'r_reuse_rate': r_reuse_count / sample_size,
            'expected_detection': True,
            'detection_method': 'Duplicate r-values',
            'reference': 'https://en.bitcoin.it/wiki/Private_key_recovery'
        }

        return signatures, metadata

    def _generate_android_biased_rng(self, sample_size: int) -> Tuple[List[Tuple[int, int]], Dict[str, Any]]:
        """
        Android SecureRandom Bug (CVE-2013-4254): Only 2^32 bits of entropy
        in ECDSA nonce generation, instead of full 2^256.

        This led to massive Bitcoin wallet thefts in 2013.
        """
        signatures = []
        nonce_values = []

        for _ in range(sample_size):
            # Only 2^32 possible nonce values!
            k_biased = secrets.randbelow(2**32) + 1
            nonce_values.append(k_biased)

            r = pow(k_biased, 2, self.n)
            s = secrets.randbelow(self.n - 1) + 1

            signatures.append((r, s))

        # Calculate nonce space utilization
        unique_nonces = len(set(nonce_values))
        entropy_bits = np.log2(unique_nonces) if unique_nonces > 0 else 0

        metadata = {
            'vulnerability': 'Android_SecureRandom',
            'cve': 'CVE-2013-4254',
            'year': 2013,
            'impact': 'CRITICAL - Bitcoin wallet thefts',
            'nonce_space_bits': 32,
            'expected_nonce_space_bits': 256,
            'entropy_reduction_factor': 2**(256 - 32),
            'unique_nonces': unique_nonces,
            'observed_entropy_bits': float(entropy_bits),
            'expected_detection': True,
            'detection_method': 'Non-uniform distribution, clustering',
            'reference': 'https://bitcoin.org/en/alert/2013-08-11-android'
        }

        return signatures, metadata

    def _generate_small_nonce_space(self, sample_size: int) -> Tuple[List[Tuple[int, int]], Dict[str, Any]]:
        """
        Small Nonce Space: Artificially constrained nonce values.

        Simulates a bug where nonces are generated from a small subset
        of the full space (e.g., 1/256th of full range).
        """
        # Constrain to 1/256th of full nonce space
        reduction_factor = 256
        small_max = self.n >> 8  # Divide by 256

        signatures = []
        nonce_values = []

        for _ in range(sample_size):
            k_small = secrets.randbelow(small_max) + 1
            nonce_values.append(k_small)

            r = pow(k_small, 2, self.n)
            s = secrets.randbelow(self.n - 1) + 1

            signatures.append((r, s))

        # Calculate actual range used
        nonce_range = max(nonce_values) - min(nonce_values)
        range_ratio = float(nonce_range) / float(self.n)

        metadata = {
            'vulnerability': 'small_nonce_space',
            'impact': 'HIGH - Predictable nonces enable attacks',
            'reduction_factor': reduction_factor,
            'nonce_space_max': hex(small_max)[:20] + "...",
            'nonce_range': hex(nonce_range)[:20] + "...",
            'range_ratio': range_ratio,
            'expected_range_ratio': 1.0 / reduction_factor,
            'unique_nonces': len(set(nonce_values)),
            'expected_detection': True,
            'detection_method': 'Clustering, small range'
        }

        return signatures, metadata

    def _generate_blockchain_info_weak_rng(self, sample_size: int) -> Tuple[List[Tuple[int, int]], Dict[str, Any]]:
        """
        blockchain.info Weak RNG (2014): Sequential/correlated nonce generation.

        Simulates weak RNG with sequential correlation between consecutive nonces.
        """
        signatures = []
        base_nonce = secrets.randbelow(self.n - 1) + 1

        for i in range(sample_size):
            # Sequential with small increments (weak RNG pattern)
            k = (base_nonce + i * 1337) % self.n  # Predictable increment
            if k == 0:
                k = 1

            r = pow(k, 2, self.n)
            s = secrets.randbelow(self.n - 1) + 1

            signatures.append((r, s))

        # Calculate sequential correlation
        r_values = [sig[0] for sig in signatures]
        r_diffs = [float(r_values[i+1] - r_values[i]) for i in range(len(r_values) - 1)]
        mean_diff = np.mean([abs(d) for d in r_diffs])
        std_diff = np.std([abs(d) for d in r_diffs])

        metadata = {
            'vulnerability': 'blockchain_info_weak_rng',
            'year': 2014,
            'impact': 'HIGH - Predictable nonce sequence',
            'base_nonce': hex(base_nonce)[:20] + "...",
            'increment': 1337,
            'pattern': 'sequential_correlation',
            'mean_r_diff': float(mean_diff),
            'std_r_diff': float(std_diff),
            'expected_detection': True,
            'detection_method': 'Sequential correlation'
        }

        return signatures, metadata


if __name__ == '__main__':
    # Standalone test demonstration
    print("=" * 70)
    print("KNOWN VULNERABLE IMPLEMENTATIONS TEST")
    print("=" * 70)
    print()

    for vuln_type in VulnerabilityType:
        print(f"\nTesting: {vuln_type.value}")
        print("-" * 70)

        test = KnownVulnerableTest({'sample_size': 100}, vulnerability_type=vuln_type)
        signatures, metadata = test.generate_test_data(100)

        print(f"Vulnerability: {metadata.get('vulnerability', vuln_type.value)}")
        if 'year' in metadata:
            print(f"Year: {metadata['year']}")
        print(f"Impact: {metadata.get('impact', 'N/A')}")
        print(f"Expected detection: {metadata['expected_detection']}")
        print(f"Detection method: {metadata.get('detection_method', 'N/A')}")

        if 'r_reuse_rate' in metadata:
            print(f"R-reuse rate: {metadata['r_reuse_rate']:.1%}")
        if 'range_ratio' in metadata:
            print(f"Range ratio: {metadata['range_ratio']:.6f}")

        print()

    print("=" * 70)
    print("✓ All vulnerability patterns generated successfully")
    print()
    print("These are POSITIVE CONTROLS - methods MUST detect these")
    print("If not detected, the methods are BROKEN")
