#!/usr/bin/env python3
"""
TEST: Pure Random Baseline
==========================

Critical falsification test: Uniformly random (r, s) values with no structure.

EXPECTED BEHAVIOR:
- r values: Uniformly random from [1, n)
- s values: Uniformly random from [1, n)
- Geometric similarity: RANDOM NOISE (mean ~0.0-0.2)
- False positive rate: ≤ 5%

FALSIFIES:
"Any detected geometric structure is real (not spurious)"

This is a NEGATIVE CONTROL - methods should find ZERO structure.
This test establishes the baseline false positive rate.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.diagnostics import FalsificationTest
import secrets
import numpy as np
from typing import List, Tuple, Dict, Any
from scipy import stats


class PureRandomBaselineTest(FalsificationTest):
    """
    Test with completely random (r, s) values - no cryptographic structure at all.

    This establishes the NULL HYPOTHESIS baseline. Any "patterns" detected here
    are purely statistical artifacts. This test measures the FALSE POSITIVE RATE
    of geometric analysis methods.
    """

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)

        # Curve parameters (secp256k1)
        self.n = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

    def test_name(self) -> str:
        return "pure_random_baseline"

    def test_category(self) -> str:
        return "negative_control"

    def expected_outcome(self) -> bool:
        """Should NOT detect any geometric structure."""
        return False

    def falsifies_claim(self) -> str:
        return "Any detected pattern is real (not noise)"

    def generate_test_data(self, sample_size: int) -> Tuple[List[Tuple[int, int]], Dict[str, Any]]:
        """
        Generate uniformly random (r, s) values.

        Args:
            sample_size: Number of random signatures

        Returns:
            (signatures, metadata)
        """
        signatures = []
        r_values = []
        s_values = []

        for _ in range(sample_size):
            # Cryptographically secure random values
            r = secrets.randbelow(self.n - 1) + 1
            s = secrets.randbelow(self.n - 1) + 1

            signatures.append((r, s))
            r_values.append(r)
            s_values.append(s)

        # Statistical tests for uniformity
        r_normalized = np.array([float(r) / float(self.n) for r in r_values])
        s_normalized = np.array([float(s) / float(self.n) for s in s_values])

        # Kolmogorov-Smirnov test (H0: uniform distribution)
        ks_r = stats.kstest(r_normalized, 'uniform', args=(0, 1))
        ks_s = stats.kstest(s_normalized, 'uniform', args=(0, 1))

        # Chi-squared test
        n_bins = 20
        r_hist, _ = np.histogram(r_normalized, bins=n_bins, range=(0, 1))
        s_hist, _ = np.histogram(s_normalized, bins=n_bins, range=(0, 1))

        expected = len(r_values) / n_bins
        chi2_r = np.sum((r_hist - expected)**2 / expected)
        chi2_s = np.sum((s_hist - expected)**2 / expected)

        metadata = {
            'total_signatures': sample_size,
            'source': 'cryptographic_rng',
            'expected_distribution': 'uniform',
            'r_ks_statistic': float(ks_r.statistic),
            'r_ks_pvalue': float(ks_r.pvalue),
            's_ks_statistic': float(ks_s.statistic),
            's_ks_pvalue': float(ks_s.pvalue),
            'r_chi2': float(chi2_r),
            's_chi2': float(chi2_s),
            'r_uniform': bool(ks_r.pvalue > 0.05 and chi2_r < n_bins * 1.5),
            's_uniform': bool(ks_s.pvalue > 0.05 and chi2_s < n_bins * 1.5),
            'both_uniform': bool(ks_r.pvalue > 0.05 and ks_s.pvalue > 0.05)
        }

        return signatures, metadata


if __name__ == '__main__':
    # Standalone test demonstration
    print("=" * 70)
    print("PURE RANDOM BASELINE TEST")
    print("=" * 70)
    print()

    test = PureRandomBaselineTest({'sample_size': 100})

    signatures, metadata = test.generate_test_data(100)

    print(f"Generated {len(signatures)} random signatures")
    print(f"Source: {metadata['source']}")
    print()
    print("Kolmogorov-Smirnov Test (H0: uniform):")
    print(f"  r values: D={metadata['r_ks_statistic']:.4f}, p={metadata['r_ks_pvalue']:.4e}")
    print(f"  s values: D={metadata['s_ks_statistic']:.4f}, p={metadata['s_ks_pvalue']:.4e}")
    print()
    print("Chi-squared Test:")
    print(f"  r values: χ²={metadata['r_chi2']:.2f}")
    print(f"  s values: χ²={metadata['s_chi2']:.2f}")
    print()
    print(f"Distributions uniform: r={metadata['r_uniform']}, s={metadata['s_uniform']}")
    print()
    print(f"Expected outcome: {'Structure' if test.expected_outcome() else 'No structure'}")
    print(f"Falsifies: {test.falsifies_claim()}")
    print()
    print("✓ Test data generated successfully")
    print()
    print("This test establishes the FALSE POSITIVE RATE baseline")
    print("Any 'patterns' detected here are spurious")
