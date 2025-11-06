#!/usr/bin/env python3
"""
Integration Test Suite - End-to-End Pipeline Validation
========================================================

Tests the complete workflow:
1. Generate test corpus → 2. Run detection tools → 3. Verify output

Tests all major components:
- generate_test_corpora.py
- secp256k1_geometric_analyzer.py
- geo_ecdsa_probe.mjs (via subprocess)
- falsification_framework.py
- data_converter.py
- generate_embedding_report.py
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))


class TestDataPipeline(unittest.TestCase):
    """Test data format conversions and schema compliance."""

    @classmethod
    def setUpClass(cls):
        cls.test_dir = Path(tempfile.mkdtemp(prefix="integration_test_"))
        print(f"\nTest directory: {cls.test_dir}")

    def test_01_corpus_generation(self):
        """Test: generate_test_corpora.py creates valid CSV files."""
        print("\n[1/7] Testing corpus generation...")

        result = subprocess.run(
            [sys.executable, "generate_test_corpora.py"],
            cwd=Path(__file__).parent.parent,
            capture_output=True,
            text=True,
        )

        self.assertEqual(
            result.returncode, 0, f"Corpus generation failed:\n{result.stderr}"
        )

        # Check that files were created
        data_dir = Path(__file__).parent.parent / "detection_test_data"
        self.assertTrue(
            (data_dir / "ps3_signatures.csv").exists(), "PS3 corpus not created"
        )
        self.assertTrue(
            (data_dir / "android_signatures.csv").exists(),
            "Android corpus not created",
        )
        self.assertTrue(
            (data_dir / "secure_signatures.csv").exists(),
            "Secure corpus not created",
        )

        print("  ✓ All corpora generated")

    def test_02_data_converter(self):
        """Test: data_converter.py handles CSV ↔ JSON ↔ JSONL."""
        print("\n[2/7] Testing data converter...")

        from data_converter import convert

        input_csv = Path(__file__).parent.parent / "detection_test_data" / "ps3_signatures.csv"
        self.assertTrue(input_csv.exists(), "PS3 corpus not found")

        # CSV → JSONL
        jsonl_path = self.test_dir / "ps3_test.jsonl"
        convert(input_csv, jsonl_path)
        self.assertTrue(jsonl_path.exists(), "JSONL conversion failed")

        # JSONL → JSON
        json_path = self.test_dir / "ps3_test.json"
        convert(jsonl_path, json_path)
        self.assertTrue(json_path.exists(), "JSON conversion failed")

        # JSON → CSV
        csv_roundtrip = self.test_dir / "ps3_roundtrip.csv"
        convert(json_path, csv_roundtrip)
        self.assertTrue(csv_roundtrip.exists(), "CSV roundtrip failed")

        # Verify content integrity (count lines)
        with open(input_csv) as f:
            orig_lines = len(f.readlines()) - 1  # -1 for header
        with open(csv_roundtrip) as f:
            rt_lines = len(f.readlines()) - 1

        self.assertEqual(
            orig_lines, rt_lines, "Roundtrip lost data (line count mismatch)"
        )

        print(f"  ✓ Converted {orig_lines} signatures through 3 formats")

    def test_03_secp256k1_analyzer(self):
        """Test: secp256k1_geometric_analyzer.py runs and produces output."""
        print("\n[3/7] Testing secp256k1 analyzer...")

        from secp256k1_geometric_analyzer import SECP256K1Analyzer

        analyzer = SECP256K1Analyzer(output_dir=str(self.test_dir / "analysis"))

        # Load PS3 corpus (known nonce reuse)
        csv_path = (
            Path(__file__).parent.parent / "detection_test_data" / "ps3_signatures.csv"
        )
        analyzer.load_signatures_from_file(str(csv_path))

        # Run analysis (returns None, writes to JSON)
        analyzer.run_full_analysis()

        # Load report from JSON
        report_path = self.test_dir / "analysis" / "security_report.json"
        self.assertTrue(report_path.exists(), "Security report JSON not created")

        with open(report_path) as f:
            report = json.load(f)

        # Verify report structure
        self.assertIn("nonce_reuse", report, "Nonce reuse test missing")
        self.assertIn("duplicates_found", report["nonce_reuse"])

        # PS3 corpus should have duplicate r-values
        n_duplicates = report["nonce_reuse"]["duplicates_found"]
        self.assertGreater(
            n_duplicates, 0, "PS3 corpus should have duplicate r-values"
        )

        print(f"  ✓ Detected {n_duplicates} duplicate r-values in PS3 corpus")

    def test_04_geo_ecdsa_probe(self):
        """Test: geo_ecdsa_probe.mjs runs and produces JSON report."""
        print("\n[4/7] Testing geo_ecdsa_probe.mjs...")

        csv_path = (
            Path(__file__).parent.parent / "detection_test_data" / "android_signatures.csv"
        )
        output_path = self.test_dir / "android_probe_report.json"

        result = subprocess.run(
            [
                "node",
                "geo_ecdsa_probe.mjs",
                "--in",
                str(csv_path),
                "--curve",
                "secp256k1",
                "--out",
                str(output_path),
            ],
            cwd=Path(__file__).parent.parent,
            capture_output=True,
            text=True,
        )

        self.assertEqual(
            result.returncode, 0, f"geo_ecdsa_probe failed:\n{result.stderr}"
        )
        self.assertTrue(output_path.exists(), "Probe report not created")

        # Verify report structure
        with open(output_path) as f:
            report = json.load(f)

        self.assertIn("n_signatures", report)
        self.assertIn("lsb_uniformity", report)
        self.assertIn("prime_residue_uniformity", report)
        self.assertIn("u_space", report)
        self.assertIn("wht_spectral", report, "WHT section missing")

        # Verify WHT has coefficients
        wht = report["wht_spectral"]
        self.assertIn("top_coefficients", wht)
        self.assertIsInstance(wht["top_coefficients"], list)
        self.assertGreater(len(wht["top_coefficients"]), 0, "No WHT coefficients")

        print(f"  ✓ Processed {report['n_signatures']} signatures")
        print(f"  ✓ WHT: {len(wht['top_coefficients'])} coefficients extracted")

    def test_05_embedding_report(self):
        """Test: generate_embedding_report.py produces visualizations."""
        print("\n[5/7] Testing embedding report generator...")

        csv_path = (
            Path(__file__).parent.parent / "detection_test_data" / "secure_signatures.csv"
        )
        output_dir = self.test_dir / "embedding_test"

        result = subprocess.run(
            [
                sys.executable,
                "generate_embedding_report.py",
                "--in",
                str(csv_path),
                "--out",
                str(output_dir),
                "--method",
                "pca",
            ],
            cwd=Path(__file__).parent.parent,
            capture_output=True,
            text=True,
        )

        # Accept either success or warnings (UMAP not installed is OK)
        if result.returncode != 0:
            self.assertIn(
                "UMAP", result.stderr, f"Unexpected error:\n{result.stderr}"
            )

        # Check outputs
        self.assertTrue(
            (output_dir / "embedding_2d.png").exists(), "Embedding plot not created"
        )
        self.assertTrue(
            (output_dir / "embedding_report.json").exists(), "Report JSON not created"
        )

        # Verify report
        with open(output_dir / "embedding_report.json") as f:
            report = json.load(f)

        self.assertIn("clustering", report)
        self.assertIn("n_clusters", report["clustering"])

        print(
            f"  ✓ Generated embedding with {report['clustering']['n_clusters']} clusters"
        )

    def test_06_falsification_negative_control(self):
        """Test: Negative control (random baseline) does not falsify."""
        print("\n[6/7] Testing falsification negative control...")

        result = subprocess.run(
            [sys.executable, "tests/test_random_baseline.py"],
            cwd=Path(__file__).parent.parent,
            capture_output=True,
            text=True,
            timeout=60,
        )

        self.assertEqual(
            result.returncode, 0, f"Random baseline test failed:\n{result.stderr}"
        )

        # Should not contain FALSIFIED
        self.assertNotIn(
            "FALSIFIED",
            result.stdout,
            "Random baseline incorrectly falsified (FPR too high)",
        )

        print("  ✓ Negative control passed (no spurious detection)")

    def test_07_falsification_positive_control(self):
        """Test: Positive control (known vulnerable) detects issues."""
        print("\n[7/7] Testing falsification positive control...")

        result = subprocess.run(
            [sys.executable, "tests/test_known_vulnerable.py"],
            cwd=Path(__file__).parent.parent,
            capture_output=True,
            text=True,
            timeout=60,
        )

        self.assertEqual(
            result.returncode, 0, f"Known vulnerable test failed:\n{result.stderr}"
        )

        # Should detect PS3 or Android
        detected = "detected" in result.stdout.lower()
        self.assertTrue(
            detected, "Positive control did not detect known vulnerabilities (TPR too low)"
        )

        print("  ✓ Positive control passed (detected known bugs)")


class TestInterfaceStability(unittest.TestCase):
    """Test that tool interfaces remain stable (no breaking changes)."""

    def test_falsification_framework_interface(self):
        """Test: falsification_framework.py API is stable."""
        from falsification_framework import (
            FalsificationFramework,
            FalsificationTest,
            VerdictType,
        )

        # Verify key classes exist
        self.assertTrue(callable(FalsificationFramework))
        self.assertTrue(callable(FalsificationTest))

        # Verify verdict enum members exist (values are descriptive strings)
        self.assertTrue(hasattr(VerdictType, "SUPPORTED"))
        self.assertTrue(hasattr(VerdictType, "FALSIFIED"))
        self.assertTrue(hasattr(VerdictType, "UNDERPOWERED"))
        self.assertTrue(hasattr(VerdictType, "WEAK_EFFECT"))

        # Verify values are non-empty strings
        self.assertIsInstance(VerdictType.SUPPORTED.value, str)
        self.assertGreater(len(VerdictType.SUPPORTED.value), 0)

    def test_data_converter_interface(self):
        """Test: data_converter.py API is stable."""
        from data_converter import SignatureRecord, convert, validate

        # Verify key functions exist
        self.assertTrue(callable(convert))
        self.assertTrue(callable(validate))

        # Verify SignatureRecord constructor
        rec = SignatureRecord(
            r="0x123",
            s="0x456",
            h="0x789",
            origin="test",
        )
        self.assertEqual(rec.origin, "test")


def main():
    """Run integration test suite."""
    # Configure verbosity
    verbosity = 2 if "-v" in sys.argv else 1

    # Create test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    # Add test classes in order
    suite.addTests(loader.loadTestsFromTestCase(TestDataPipeline))
    suite.addTests(loader.loadTestsFromTestCase(TestInterfaceStability))

    # Run tests
    runner = unittest.TextTestRunner(verbosity=verbosity)
    result = runner.run(suite)

    # Exit with appropriate code
    sys.exit(0 if result.wasSuccessful() else 1)


if __name__ == "__main__":
    main()
