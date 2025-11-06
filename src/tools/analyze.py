#!/usr/bin/env python3
"""
Demonstration of the Self-Falsifying Framework
==============================================

This script demonstrates the complete end-to-end workflow:

1. Load all falsification tests (negative and positive controls)
2. Run a simple "dummy technique" through all tests
3. Calculate FPR, FNR, TPR, statistical power
4. Generate verdict on whether technique survives falsification
5. Visualize results

The dummy technique is intentionally simple to show how the framework works.
"""

import sys
from pathlib import Path
from typing import List, Tuple, Dict, Any
import numpy as np
from dataclasses import dataclass

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from src.diagnostics import (
    FalsificationFramework,
    FalsificationTest,
    TestResult,
    VerdictType
)
from tests.test_same_nonce import SameNonceDifferentKeysTest
from tests.test_random_baseline import PureRandomBaselineTest
from tests.test_known_vulnerable import KnownVulnerableTest, VulnerabilityType
from tests.test_cross_curve import CrossCurveTest
from tests.test_injected_clustering import InjectedClusteringTest


class DummyGeometricTechnique:
    """
    A simple dummy technique for demonstration purposes.

    This technique simply checks if there are any duplicate r-values
    (nonce reuse detection) and calculates a basic clustering metric.

    It's intentionally simple to show:
    - What a "technique analyzer" interface should look like
    - How the framework evaluates any technique
    - What verdicts different performance levels produce
    """

    def __init__(self, name: str = "Dummy Technique v1.0"):
        self.name = name
        self.n = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

    def analyze_signatures(self, signatures: List[Tuple[int, int]]) -> Dict[str, Any]:
        """
        Analyze a set of signatures and return detection results.

        Args:
            signatures: List of (r, s) tuples

        Returns:
            Dictionary with:
                - detected_structure: bool (True if structure detected)
                - similarity_score: float (0.0 - 1.0)
                - p_value: float (statistical significance)
                - effect_size: float (Cohen's d)
                - details: Additional analysis info
        """
        if not signatures:
            return {
                'detected_structure': False,
                'similarity_score': 0.0,
                'p_value': 1.0,
                'effect_size': 0.0,
                'details': {}
            }

        r_values = [sig[0] for sig in signatures]
        s_values = [sig[1] for sig in signatures]

        # Detection 1: Nonce reuse (duplicate r-values)
        unique_r = len(set(r_values))
        reuse_rate = 1.0 - (unique_r / len(r_values))
        nonce_reuse_detected = reuse_rate > 0.1  # 10% threshold

        # Detection 2: Simple clustering metric (coefficient of variation)
        r_normalized = np.array([float(r) / float(self.n) for r in r_values])
        s_normalized = np.array([float(s) / float(self.n) for s in s_values])

        cv_r = np.std(r_normalized) / np.mean(r_normalized) if np.mean(r_normalized) > 0 else 1.0
        cv_s = np.std(s_normalized) / np.mean(s_normalized) if np.mean(s_normalized) > 0 else 1.0

        # Low CV indicates clustering (values bunched together)
        clustering_detected = (cv_r < 0.5) or (cv_s < 0.5)

        # Overall detection
        detected = nonce_reuse_detected or clustering_detected

        # Similarity score (0.0 = no structure, 1.0 = high structure)
        similarity_score = 0.0
        if nonce_reuse_detected:
            similarity_score = max(similarity_score, reuse_rate)
        if clustering_detected:
            clustering_score = 1.0 - min(cv_r, cv_s)
            similarity_score = max(similarity_score, clustering_score)

        # Simplified p-value calculation (for demonstration)
        # In real implementation, use proper statistical tests
        p_value = 1.0 - similarity_score if detected else 0.5

        # Simplified effect size (Cohen's d)
        effect_size = similarity_score * 2.0  # Scale to typical effect size range

        return {
            'detected_structure': detected,
            'similarity_score': float(similarity_score),
            'p_value': float(p_value),
            'effect_size': float(effect_size),
            'details': {
                'nonce_reuse_rate': float(reuse_rate),
                'nonce_reuse_detected': nonce_reuse_detected,
                'cv_r': float(cv_r),
                'cv_s': float(cv_s),
                'clustering_detected': clustering_detected,
                'unique_r_values': unique_r,
                'total_signatures': len(signatures)
            }
        }


def print_banner(text: str, char: str = "="):
    """Print a banner with text."""
    print()
    print(char * 70)
    print(text)
    print(char * 70)
    print()


def print_test_results(results: Dict[str, List[TestResult]]):
    """Print detailed test results."""
    print_banner("TEST RESULTS", "-")

    for category, test_list in results.items():
        print(f"\n{category.upper().replace('_', ' ')}")
        print("-" * 70)

        for test_result in test_list:
            status = "✓" if test_result.is_correct else "✗"

            print(f"\n{status} {test_result.test_name}")
            print(f"   Expected: {test_result.expected_structure}")
            print(f"   Detected: {test_result.detected_structure}")
            print(f"   Similarity: {test_result.similarity_score:.3f}")
            print(f"   P-value: {test_result.p_value:.3e}")
            print(f"   Effect size: {test_result.effect_size:.3f}")

            if test_result.is_false_positive:
                print(f"   ⚠️  FALSE POSITIVE")
            elif test_result.is_false_negative:
                print(f"   ⚠️  FALSE NEGATIVE")


def print_verdict(verdict):
    """Print the final verdict with color-coded results."""
    print_banner("FALSIFICATION VERDICT")

    # Verdict type with emoji
    verdict_emoji = {
        VerdictType.FALSIFIED: "❌",
        VerdictType.UNDERPOWERED: "⚡",
        VerdictType.WEAK_EFFECT: "📉",
        VerdictType.SUPPORTED: "✅",
        VerdictType.INCONCLUSIVE: "❓"
    }

    emoji = verdict_emoji.get(verdict.verdict_type, "❓")
    print(f"{emoji} {verdict.verdict_type.value}")
    print()

    # Statistical summary
    print("STATISTICAL SUMMARY:")
    print(f"  False Positive Rate: {verdict.false_positive_rate:.1%} (max: 5%)")
    print(f"  False Negative Rate: {verdict.false_negative_rate:.1%}")
    print(f"  True Positive Rate:  {verdict.true_positive_rate:.1%} (min: 90%)")
    print(f"  Statistical Power:   {verdict.statistical_power:.1%} (min: 80%)")
    print()

    # Pass/fail criteria
    print("CRITERIA:")
    fpr_pass = "✓" if verdict.false_positive_rate <= 0.05 else "✗"
    tpr_pass = "✓" if verdict.true_positive_rate >= 0.90 else "✗"
    power_pass = "✓" if verdict.statistical_power >= 0.80 else "✗"

    print(f"  {fpr_pass} False Positive Rate ≤ 5%")
    print(f"  {tpr_pass} True Positive Rate ≥ 90%")
    print(f"  {power_pass} Statistical Power ≥ 80%")
    print()

    # Detailed breakdown
    print("DETAILED BREAKDOWN:")
    print(f"  Total tests: {verdict.total_tests}")
    print(f"  True positives: {verdict.true_positives}")
    print(f"  False positives: {verdict.false_positives}")
    print(f"  True negatives: {verdict.true_negatives}")
    print(f"  False negatives: {verdict.false_negatives}")
    print()

    # Sample size adequacy
    print(f"Sample size adequate: {'Yes' if verdict.sample_size_adequate else 'No'}")
    print()

    # Recommendations
    if verdict.recommendations:
        print("RECOMMENDATIONS:")
        for rec in verdict.recommendations:
            print(f"  • {rec}")


def main():
    """Run the complete falsification demonstration."""
    print_banner("SELF-FALSIFYING FRAMEWORK DEMONSTRATION")

    print("This demonstration shows how to:")
    print("  1. Define a technique to be tested")
    print("  2. Run it through negative controls (should NOT detect structure)")
    print("  3. Run it through positive controls (MUST detect structure)")
    print("  4. Calculate FPR, FNR, TPR, statistical power")
    print("  5. Get a verdict on whether the technique survives falsification")
    print()
    print("Press Enter to continue...")
    input()

    # Initialize framework
    config = {
        'sample_size': 50,  # Small for demo speed
        'alpha': 0.05,
        'power': 0.80,
        'iterations': 10
    }

    framework = FalsificationFramework(config)

    # Register all tests
    print_banner("REGISTERING TESTS")

    print("Negative Controls (should NOT detect structure):")
    print("  • Same Nonce, Different Keys")
    print("  • Pure Random Baseline")
    print("  • Cross-Curve Comparison (secp256k1 vs secp256r1)")

    framework.register_test(SameNonceDifferentKeysTest(config))
    framework.register_test(PureRandomBaselineTest(config))
    framework.register_test(CrossCurveTest(config, 'secp256k1', 'secp256r1'))

    print()
    print("Positive Controls (MUST detect structure):")
    print("  • Known Vulnerable: PS3 Nonce Reuse")
    print("  • Known Vulnerable: Android Biased RNG")
    print("  • Injected Clustering (4 clusters)")

    framework.register_test(
        KnownVulnerableTest(config, VulnerabilityType.PS3_NONCE_REUSE)
    )
    framework.register_test(
        KnownVulnerableTest(config, VulnerabilityType.ANDROID_BIASED_RNG)
    )
    framework.register_test(InjectedClusteringTest(config, num_clusters=4))

    print()
    print(f"✓ Registered {len(framework.tests)} tests")
    print()
    print("Press Enter to run tests...")
    input()

    # Create dummy technique
    technique = DummyGeometricTechnique()

    print_banner("RUNNING TESTS")
    print(f"Testing technique: {technique.name}")
    print("This will take a moment...")
    print()

    # Run all tests (pass the analyze method)
    results = framework.run_all_tests(technique.analyze_signatures)

    # Print results
    print_test_results(results)

    print()
    print("Press Enter to see final verdict...")
    input()

    # Evaluate technique
    verdict = framework.evaluate_technique(results, technique.name)

    # Print verdict
    print_verdict(verdict)

    print_banner("DEMONSTRATION COMPLETE")

    print("The framework has:")
    print("  ✓ Run the technique through all falsification tests")
    print("  ✓ Calculated statistical metrics (FPR, FNR, TPR)")
    print("  ✓ Generated a verdict with recommendations")
    print()
    print("Next steps:")
    print("  • Implement real geometric techniques (PCA, t-SNE, UMAP)")
    print("  • Add 3D visualization of signature space")
    print("  • Create autonomous iteration engine")
    print("  • Build statistical evaluator for deeper analysis")
    print()


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nDemo interrupted by user.")
        sys.exit(0)
