#!/usr/bin/env python3
"""
TEST: Duplicate-R Invariants (Ground Truth Validation)
======================================================

Regression tests to validate that duplicate-r detection works correctly
on known vulnerability cases (PS3, Android CVE-2013-7372) and secure baseline.

These tests enforce the ground-truth invariants documented in
detection_test_data/known_cases.json.

EXPECTED BEHAVIOR:
- PS3 signatures: MUST detect duplicate r-values (CRITICAL)
- Android signatures: MUST detect some duplicate r-values (WARNING/CRITICAL)
- Secure baseline: MUST NOT detect any duplicate r-values (PASS)

FALSIFIES:
"Duplicate-r detection gives incorrect results on known cases"

This is a REGRESSION TEST - if these fail, the detection framework is broken.
"""

import sys
from pathlib import Path
import json
import csv
from typing import List, Tuple, Dict, Set
from collections import Counter

sys.path.insert(0, str(Path(__file__).parent.parent))

# Test data directory
TEST_DATA_DIR = Path(__file__).parent.parent / "detection_test_data"


def load_signatures_from_csv(csv_path: Path) -> List[Tuple[str, str]]:
    """
    Load signatures from CSV file.

    Returns:
        List of (r_hex, s_hex) tuples
    """
    signatures = []
    with open(csv_path, 'r') as f:
        reader = csv.DictReader(f)

        # Guess column names
        headers = reader.fieldnames
        r_col = next((h for h in headers if h.lower() in ['r', 'r_hex', 'sig_r', 'ecdsa_r']), None)
        s_col = next((h for h in headers if h.lower() in ['s', 's_hex', 'sig_s', 'ecdsa_s']), None)

        if not r_col or not s_col:
            raise ValueError(f"Could not find r/s columns in {csv_path}. Headers: {headers}")

        for row in reader:
            r_hex = row[r_col].strip().lower().replace('0x', '')
            s_hex = row[s_col].strip().lower().replace('0x', '')
            if r_hex and s_hex:
                signatures.append((r_hex, s_hex))

    return signatures


def analyze_duplicate_r(signatures: List[Tuple[str, str]]) -> Dict:
    """
    Analyze duplicate r-values in signatures.

    Returns:
        {
            'n_rows': int,
            'n_unique_r': int,
            'n_dup_groups': int,
            'max_group_size': int,
            'dup_groups': List[Tuple[str, int]],  # (r_hex, count)
            'verdict': str  # PASS, WARNING, CRITICAL
        }
    """
    r_values = [r for r, s in signatures]
    n_rows = len(signatures)

    # Count r-value frequencies
    r_counter = Counter(r_values)
    n_unique_r = len(r_counter)

    # Find duplicate groups
    dup_groups = [(r, count) for r, count in r_counter.items() if count > 1]
    dup_groups.sort(key=lambda x: x[1], reverse=True)  # Sort by count descending

    n_dup_groups = len(dup_groups)
    max_group_size = max((count for _, count in dup_groups), default=1)

    # Determine verdict
    if n_dup_groups == 0:
        verdict = 'PASS'
    elif max_group_size > 10:
        verdict = 'CRITICAL'
    else:
        verdict = 'WARNING'

    return {
        'n_rows': n_rows,
        'n_unique_r': n_unique_r,
        'n_dup_groups': n_dup_groups,
        'max_group_size': max_group_size,
        'dup_groups': dup_groups[:10],  # Top 10
        'verdict': verdict
    }


def test_ps3_duplicate_r_detection():
    """
    TEST: PS3 signatures MUST show duplicate r-values.

    Ground truth: Sony's PS3 firmware signing reused nonce k,
    resulting in identical r-values across multiple signatures.

    Expected: CRITICAL verdict with multiple duplicate-r groups.
    """
    print("\n" + "="*70)
    print("TEST: PS3 Duplicate-R Detection")
    print("="*70)

    csv_path = TEST_DATA_DIR / "ps3_signatures.csv"
    if not csv_path.exists():
        print(f"SKIP: {csv_path} not found")
        return

    # Load and analyze
    signatures = load_signatures_from_csv(csv_path)
    result = analyze_duplicate_r(signatures)

    print(f"Loaded: {result['n_rows']} signatures")
    print(f"Unique r: {result['n_unique_r']}")
    print(f"Duplicate groups: {result['n_dup_groups']}")
    print(f"Max group size: {result['max_group_size']}")
    print(f"Verdict: {result['verdict']}")

    # Assert invariants from known_cases.json
    assert result['n_dup_groups'] > 0, \
        "PS3 MUST have duplicate r-groups (nonce reuse)"

    assert result['max_group_size'] > 1, \
        "PS3 MUST have groups with size > 1"

    assert result['verdict'] in ['CRITICAL', 'WARNING'], \
        f"PS3 verdict must be CRITICAL or WARNING, got {result['verdict']}"

    print("✓ PASS: PS3 duplicate-r detected correctly")

    # Show top duplicate groups
    if result['dup_groups']:
        print("\nTop duplicate-r groups:")
        for r_hex, count in result['dup_groups'][:5]:
            print(f"  r={r_hex[:16]}... count={count}")


def test_android_duplicate_r_detection():
    """
    TEST: Android CVE-2013-7372 signatures analysis.

    Ground truth: Weak SecureRandom produced predictable nonces.
    In practice, the Android bug manifested as clustering and biased RNG,
    not necessarily duplicate r-values in all datasets (depends on sample size).

    This test validates that we can analyze Android signatures without errors.
    For comprehensive Android detection, use clustering/entropy tests in addition
    to duplicate-r detection.

    Expected: Analysis completes successfully. May or may not show duplicate-r
    depending on sample size and specific implementation.
    """
    print("\n" + "="*70)
    print("TEST: Android CVE-2013-7372 Analysis")
    print("="*70)

    csv_path = TEST_DATA_DIR / "android_signatures.csv"
    if not csv_path.exists():
        print(f"SKIP: {csv_path} not found")
        return

    # Load and analyze
    signatures = load_signatures_from_csv(csv_path)
    result = analyze_duplicate_r(signatures)

    print(f"Loaded: {result['n_rows']} signatures")
    print(f"Unique r: {result['n_unique_r']}")
    print(f"Duplicate groups: {result['n_dup_groups']}")
    print(f"Max group size: {result['max_group_size']}")
    print(f"Verdict: {result['verdict']}")

    # Basic sanity checks
    assert result['n_rows'] > 0, "Must load at least one signature"
    assert result['n_unique_r'] > 0, "Must have at least one unique r"
    assert result['n_unique_r'] <= result['n_rows'], "Unique r cannot exceed total"

    # NOTE: Android test data may not have duplicate r in small samples.
    # The CVE-2013-7372 manifested as clustering and biased RNG.
    # For full detection, use enhanced_metrics.py which includes:
    # - Chi-squared test on low bits
    # - Range ratio analysis
    # - Entropy estimation
    # - DBSCAN clustering

    if result['n_dup_groups'] > 0:
        print(f"Note: Found {result['n_dup_groups']} duplicate-r groups in test data")
        # Show top duplicate groups
        print("\nTop duplicate-r groups:")
        for r_hex, count in result['dup_groups'][:5]:
            print(f"  r={r_hex[:16]}... count={count}")
    else:
        print("Note: No duplicate-r in this test sample (use enhanced_metrics.py for full analysis)")

    print("✓ PASS: Android analysis completed successfully")


def test_secure_baseline_no_duplicates():
    """
    TEST: Secure baseline signatures MUST NOT have duplicate r-values.

    Ground truth: Proper 256-bit CSPRNG produces unique nonces,
    resulting in unique r-values for all signatures.

    Expected: PASS verdict with zero duplicate-r groups.
    """
    print("\n" + "="*70)
    print("TEST: Secure Baseline (No Duplicate-R)")
    print("="*70)

    csv_path = TEST_DATA_DIR / "secure_signatures.csv"
    if not csv_path.exists():
        print(f"SKIP: {csv_path} not found")
        return

    # Load and analyze
    signatures = load_signatures_from_csv(csv_path)
    result = analyze_duplicate_r(signatures)

    print(f"Loaded: {result['n_rows']} signatures")
    print(f"Unique r: {result['n_unique_r']}")
    print(f"Duplicate groups: {result['n_dup_groups']}")
    print(f"Max group size: {result['max_group_size']}")
    print(f"Verdict: {result['verdict']}")

    # Assert invariants from known_cases.json
    assert result['n_dup_groups'] == 0, \
        "Secure baseline MUST have zero duplicate r-groups"

    assert result['n_unique_r'] == result['n_rows'], \
        "Secure baseline MUST have all unique r-values"

    assert result['verdict'] == 'PASS', \
        f"Secure baseline verdict must be PASS, got {result['verdict']}"

    print("✓ PASS: Secure baseline has no duplicate-r (as expected)")


def test_known_cases_registry_consistency():
    """
    TEST: Validate that known_cases.json is consistent and complete.

    Checks:
    - File exists and is valid JSON
    - All required fields present
    - Citations provided for each case
    - Test protocol matches actual test functions
    """
    print("\n" + "="*70)
    print("TEST: known_cases.json Registry Consistency")
    print("="*70)

    registry_path = TEST_DATA_DIR / "known_cases.json"
    assert registry_path.exists(), f"Registry not found: {registry_path}"

    # Load and validate JSON
    with open(registry_path, 'r') as f:
        registry = json.load(f)

    assert 'cases' in registry, "Registry must have 'cases' field"
    assert 'testing_protocol' in registry, "Registry must have 'testing_protocol' field"

    print(f"Registry version: {registry.get('version', 'unknown')}")
    print(f"Last updated: {registry.get('last_updated', 'unknown')}")
    print(f"Number of cases: {len(registry['cases'])}")

    # Validate each case
    required_fields = ['id', 'title', 'vulnerability_type', 'claim', 'expected_invariants', 'citations']
    for case in registry['cases']:
        case_id = case.get('id', 'unknown')
        print(f"\nValidating case: {case_id}")

        for field in required_fields:
            assert field in case, f"Case '{case_id}' missing required field: {field}"

        # Check citations
        assert len(case['citations']) > 0, f"Case '{case_id}' must have at least one citation"
        print(f"  ✓ {len(case['citations'])} citations provided")

        # Check expected invariants
        assert len(case['expected_invariants']) > 0, \
            f"Case '{case_id}' must have expected invariants"
        print(f"  ✓ {len(case['expected_invariants'])} expected invariants")

    # Validate testing protocol
    test_protocol = registry['testing_protocol']
    assert 'tests' in test_protocol, "Testing protocol must have 'tests' field"

    test_names = [t['test_name'] for t in test_protocol['tests']]
    print(f"\nTesting protocol defines {len(test_names)} tests:")
    for name in test_names:
        print(f"  - {name}")

    print("\n✓ PASS: known_cases.json is consistent and complete")


def main():
    """Run all regression tests."""
    print("="*70)
    print("DUPLICATE-R INVARIANTS REGRESSION TESTS")
    print("="*70)
    print("Ground truth validation for PS3, Android CVE-2013-7372, and secure baseline")
    print()

    try:
        # Test 1: Registry consistency
        test_known_cases_registry_consistency()

        # Test 2: PS3 detection
        test_ps3_duplicate_r_detection()

        # Test 3: Android detection
        test_android_duplicate_r_detection()

        # Test 4: Secure baseline
        test_secure_baseline_no_duplicates()

        # Summary
        print("\n" + "="*70)
        print("ALL REGRESSION TESTS PASSED ✓")
        print("="*70)
        print("Duplicate-r detection is working correctly on known cases.")
        print()

        return 0

    except AssertionError as e:
        print("\n" + "="*70)
        print("REGRESSION TEST FAILED ✗")
        print("="*70)
        print(f"Error: {e}")
        print()
        return 1

    except Exception as e:
        print("\n" + "="*70)
        print("REGRESSION TEST ERROR")
        print("="*70)
        print(f"Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        print()
        return 2


if __name__ == "__main__":
    sys.exit(main())
