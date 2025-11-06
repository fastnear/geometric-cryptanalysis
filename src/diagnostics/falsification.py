#!/usr/bin/env python3
"""
SELF-FALSIFYING GEOMETRIC CRYPTANALYSIS FRAMEWORK
=================================================

Core framework for autonomous testing and refinement of geometric
cryptanalysis techniques. This framework:

1. Steel-mans geometric analysis (assumes methods CAN work)
2. Systematically tries to falsify assumptions
3. Only keeps techniques that survive rigorous testing
4. Lets data decide which approaches are valid

Philosophy: "Assume everything is broken until proven otherwise"
"""

import numpy as np
import yaml
import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field, asdict
from enum import Enum
from abc import ABC, abstractmethod
import hashlib
import secrets

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class VerdictType(Enum):
    """Possible verdicts from falsification testing."""
    FALSIFIED = "Hypothesis falsified (high false positive rate)"
    UNDERPOWERED = "Test lacks statistical power"
    WEAK_EFFECT = "Effect size too small to be meaningful"
    SUPPORTED = "Passes all falsification tests"
    INCONCLUSIVE = "Insufficient data to reach verdict"


@dataclass
class TestResult:
    """Structured result from a single falsification test."""

    test_name: str
    test_category: str

    # Expected vs actual outcomes
    expected_structure: bool  # Should geometric structure be detected?
    detected_structure: bool  # Was geometric structure actually detected?

    # Quantitative measures
    similarity_score: float
    p_value: float
    effect_size: float

    # Test metadata
    sample_size: int
    technique_name: str
    configuration: Dict[str, Any] = field(default_factory=dict)

    # Timing
    execution_time_seconds: float = 0.0

    @property
    def is_correct(self) -> bool:
        """Did the test produce the expected result?"""
        return self.expected_structure == self.detected_structure

    @property
    def is_false_positive(self) -> bool:
        """False positive: detected structure when none expected."""
        return (not self.expected_structure) and self.detected_structure

    @property
    def is_false_negative(self) -> bool:
        """False negative: failed to detect expected structure."""
        return self.expected_structure and (not self.detected_structure)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'test_name': self.test_name,
            'test_category': self.test_category,
            'expected_structure': self.expected_structure,
            'detected_structure': self.detected_structure,
            'similarity_score': float(self.similarity_score),
            'p_value': float(self.p_value),
            'effect_size': float(self.effect_size),
            'sample_size': self.sample_size,
            'technique_name': self.technique_name,
            'is_correct': self.is_correct,
            'is_false_positive': self.is_false_positive,
            'is_false_negative': self.is_false_negative,
            'execution_time_seconds': self.execution_time_seconds,
            'configuration': self.configuration
        }


@dataclass
class FalsificationVerdict:
    """Statistical verdict on a technique's performance."""

    technique_name: str
    verdict_type: VerdictType

    # Error rates
    false_positive_rate: float
    false_negative_rate: float
    true_positive_rate: float  # Sensitivity
    true_negative_rate: float  # Specificity

    # Statistical measures
    statistical_power: float
    effect_size: float

    # Supporting data
    total_tests: int
    passed_tests: int
    reason: str = ""

    @property
    def accuracy(self) -> float:
        """Overall accuracy."""
        return self.passed_tests / self.total_tests if self.total_tests > 0 else 0.0

    @property
    def passed(self) -> bool:
        """Did the technique pass falsification?"""
        return self.verdict_type == VerdictType.SUPPORTED

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'technique_name': self.technique_name,
            'verdict': self.verdict_type.value,
            'passed': self.passed,
            'false_positive_rate': float(self.false_positive_rate),
            'false_negative_rate': float(self.false_negative_rate),
            'true_positive_rate': float(self.true_positive_rate),
            'true_negative_rate': float(self.true_negative_rate),
            'statistical_power': float(self.statistical_power),
            'effect_size': float(self.effect_size),
            'accuracy': float(self.accuracy),
            'total_tests': self.total_tests,
            'passed_tests': self.passed_tests,
            'reason': self.reason
        }


class FalsificationTest(ABC):
    """Abstract base class for all falsification tests."""

    def __init__(self, config: Dict[str, Any]):
        """Initialize test with configuration."""
        self.config = config
        self.results: List[TestResult] = []

    @abstractmethod
    def generate_test_data(self, sample_size: int) -> Tuple[List[Tuple[int, int]], Dict[str, Any]]:
        """
        Generate test data (signatures) for this test.

        Returns:
            (signatures, metadata) where signatures are List[(r, s)]
        """
        pass

    @abstractmethod
    def expected_outcome(self) -> bool:
        """
        What outcome do we expect from this test?

        Returns:
            True if geometric structure SHOULD be detected, False otherwise
        """
        pass

    @abstractmethod
    def test_name(self) -> str:
        """Unique name for this test."""
        pass

    @abstractmethod
    def test_category(self) -> str:
        """Category of this test (e.g., 'negative_control', 'positive_control')."""
        pass

    @abstractmethod
    def falsifies_claim(self) -> str:
        """What claim does this test falsify?"""
        pass

    def run_test(self, technique_analyzer, iterations: int = 50) -> List[TestResult]:
        """
        Run this test multiple times and collect results.

        Args:
            technique_analyzer: Function that analyzes signatures and returns similarity score
            iterations: Number of independent test runs

        Returns:
            List of TestResult objects
        """
        import time

        logger.info(f"Running {self.test_name()}: {iterations} iterations")
        logger.info(f"  Expected outcome: {'Structure detected' if self.expected_outcome() else 'No structure'}")
        logger.info(f"  Falsifies: {self.falsifies_claim()}")

        results = []

        for i in range(iterations):
            start_time = time.time()

            # Generate test data
            sample_size = self.config.get('sample_size', 50)
            signatures, metadata = self.generate_test_data(sample_size)

            # Run technique analyzer
            analysis_result = technique_analyzer(signatures)

            # Determine if structure was detected
            threshold = self.config.get('similarity_threshold', 0.5)
            detected_structure = analysis_result['similarity_score'] > threshold

            execution_time = time.time() - start_time

            # Create result
            result = TestResult(
                test_name=self.test_name(),
                test_category=self.test_category(),
                expected_structure=self.expected_outcome(),
                detected_structure=detected_structure,
                similarity_score=analysis_result['similarity_score'],
                p_value=analysis_result.get('p_value', 1.0),
                effect_size=analysis_result.get('effect_size', 0.0),
                sample_size=sample_size,
                technique_name=analysis_result.get('technique_name', 'unknown'),
                configuration=metadata,
                execution_time_seconds=execution_time
            )

            results.append(result)

            if (i + 1) % 10 == 0:
                logger.debug(f"  Completed {i + 1}/{iterations} iterations")

        self.results.extend(results)

        # Summary statistics
        correct_count = sum(1 for r in results if r.is_correct)
        fp_count = sum(1 for r in results if r.is_false_positive)
        fn_count = sum(1 for r in results if r.is_false_negative)

        logger.info(f"  Results: {correct_count}/{len(results)} correct "
                   f"(FP: {fp_count}, FN: {fn_count})")

        return results


class FalsificationFramework:
    """Main framework for running falsification tests."""

    def __init__(self, config_path_or_dict: Any = "falsification_config.yaml"):
        """Initialize framework with configuration.

        Args:
            config_path_or_dict: Either a path to YAML config file (str/Path)
                                 or a config dictionary
        """
        if isinstance(config_path_or_dict, dict):
            self.config = self._merge_with_defaults(config_path_or_dict)
        else:
            self.config = self._load_config(config_path_or_dict)
        self.output_dir = Path(self.config['output']['directory'])
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Set up logging
        log_level = getattr(logging, self.config.get('logging', {}).get('level', 'INFO'))
        logging.getLogger().setLevel(log_level)

        if self.config.get('logging', {}).get('file'):
            log_file = Path(self.config['logging']['file'])
            log_file.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(log_file)
            file_handler.setFormatter(logging.Formatter(
                self.config.get('logging', {}).get('format', '%(message)s')
            ))
            logging.getLogger().addHandler(file_handler)

        logger.info("=" * 70)
        logger.info(f"SELF-FALSIFYING FRAMEWORK: {self.config['framework']['name']}")
        logger.info(f"Version: {self.config['framework']['version']}")
        logger.info("=" * 70)
        logger.info(f"Output directory: {self.output_dir}")
        logger.info(f"Mode: {self.config['framework']['mode']}")
        logger.info("")

    def _load_config(self, config_path: str) -> Dict[str, Any]:
        """Load configuration from YAML file."""
        config_file = Path(config_path)

        if not config_file.exists():
            logger.warning(f"Config file not found: {config_path}")
            logger.warning("Using default configuration")
            return self._get_default_config()

        try:
            with open(config_file, 'r') as f:
                config = yaml.safe_load(f)
            logger.info(f"Loaded configuration from {config_path}")
            return config
        except Exception as e:
            logger.error(f"Error loading config: {e}")
            logger.warning("Falling back to default configuration")
            return self._get_default_config()

    def _get_default_config(self) -> Dict[str, Any]:
        """Return default configuration."""
        return {
            'framework': {
                'name': 'Self-Falsifying Geometric Cryptanalysis',
                'version': '1.0.0',
                'mode': 'single_shot'
            },
            'test_generation': {
                'categories': ['same_nonce_different_keys', 'pure_random_baseline'],
                'iterations_per_test': 50
            },
            'statistical_thresholds': {
                'alpha': 0.05,
                'power': 0.80,
                'false_positive_rate_max': 0.05,
                'true_positive_rate_min': 0.90
            },
            'output': {
                'directory': './falsification_results',
                'generate_report': True
            },
            'logging': {
                'level': 'INFO'
            }
        }

    def _merge_with_defaults(self, user_config: Dict[str, Any]) -> Dict[str, Any]:
        """Merge user config with defaults."""
        defaults = self._get_default_config()

        # Deep merge function
        def deep_merge(base: dict, override: dict) -> dict:
            result = base.copy()
            for key, value in override.items():
                if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                    result[key] = deep_merge(result[key], value)
                else:
                    result[key] = value
            return result

        return deep_merge(defaults, user_config)

    def register_test(self, test: FalsificationTest):
        """Register a test to be run by the framework."""
        if not hasattr(self, 'tests'):
            self.tests = []
        self.tests.append(test)
        logger.info(f"Registered test: {test.test_name()}")

    def run_all_tests(self, technique_analyzer) -> Dict[str, List[TestResult]]:
        """
        Run all registered tests with the given technique.

        Args:
            technique_analyzer: Function that analyzes signatures

        Returns:
            Dictionary mapping test names to results
        """
        if not hasattr(self, 'tests') or not self.tests:
            logger.warning("No tests registered!")
            return {}

        logger.info(f"\nRunning {len(self.tests)} falsification tests...")
        logger.info("=" * 70)

        all_results = {}
        iterations = self.config['test_generation']['iterations_per_test']

        for test in self.tests:
            logger.info(f"\n{test.test_name()}")
            logger.info("-" * 70)

            results = test.run_test(technique_analyzer, iterations=iterations)
            all_results[test.test_name()] = results

        logger.info("\n" + "=" * 70)
        logger.info("All tests completed")
        logger.info("=" * 70)

        return all_results

    def evaluate_technique(self, results: Dict[str, List[TestResult]],
                          technique_name: str) -> FalsificationVerdict:
        """
        Evaluate a technique based on test results.

        Args:
            results: Dictionary of test results
            technique_name: Name of the technique being evaluated

        Returns:
            FalsificationVerdict with statistical analysis
        """
        # Flatten all results
        all_results = []
        for test_results in results.values():
            all_results.extend(test_results)

        if not all_results:
            return FalsificationVerdict(
                technique_name=technique_name,
                verdict_type=VerdictType.INCONCLUSIVE,
                false_positive_rate=0.0,
                false_negative_rate=0.0,
                true_positive_rate=0.0,
                true_negative_rate=0.0,
                statistical_power=0.0,
                effect_size=0.0,
                total_tests=0,
                passed_tests=0,
                reason="No test results available"
            )

        # Separate by expected outcome
        negative_tests = [r for r in all_results if not r.expected_structure]
        positive_tests = [r for r in all_results if r.expected_structure]

        # Calculate error rates
        false_positives = sum(1 for r in negative_tests if r.detected_structure)
        false_negatives = sum(1 for r in positive_tests if not r.detected_structure)
        true_positives = sum(1 for r in positive_tests if r.detected_structure)
        true_negatives = sum(1 for r in negative_tests if not r.detected_structure)

        fpr = false_positives / len(negative_tests) if negative_tests else 0.0
        fnr = false_negatives / len(positive_tests) if positive_tests else 0.0
        tpr = true_positives / len(positive_tests) if positive_tests else 0.0
        tnr = true_negatives / len(negative_tests) if negative_tests else 0.0

        # Statistical power
        power = 1 - fnr

        # Average effect size
        effect_size = np.mean([r.effect_size for r in all_results])

        # Count passed tests
        passed_tests = sum(1 for r in all_results if r.is_correct)
        total_tests = len(all_results)

        # Determine verdict
        thresholds = self.config['statistical_thresholds']

        if fpr > thresholds['false_positive_rate_max']:
            verdict = VerdictType.FALSIFIED
            reason = f"False positive rate ({fpr:.3f}) exceeds threshold ({thresholds['false_positive_rate_max']})"

        elif power < thresholds['power']:
            verdict = VerdictType.UNDERPOWERED
            reason = f"Statistical power ({power:.3f}) below threshold ({thresholds['power']})"

        elif effect_size < thresholds.get('effect_size_min', 0.5):
            verdict = VerdictType.WEAK_EFFECT
            reason = f"Effect size ({effect_size:.3f}) too small"

        elif tpr < thresholds['true_positive_rate_min']:
            verdict = VerdictType.UNDERPOWERED
            reason = f"True positive rate ({tpr:.3f}) below threshold ({thresholds['true_positive_rate_min']})"

        else:
            verdict = VerdictType.SUPPORTED
            reason = "Passes all falsification criteria"

        return FalsificationVerdict(
            technique_name=technique_name,
            verdict_type=verdict,
            false_positive_rate=fpr,
            false_negative_rate=fnr,
            true_positive_rate=tpr,
            true_negative_rate=tnr,
            statistical_power=power,
            effect_size=effect_size,
            total_tests=total_tests,
            passed_tests=passed_tests,
            reason=reason
        )

    def save_results(self, results: Dict[str, List[TestResult]],
                    verdict: FalsificationVerdict):
        """Save results to disk."""
        # Save raw results as JSON
        if self.config['output'].get('save_raw_data', True):
            results_file = self.output_dir / f"{verdict.technique_name}_results.json"

            results_data = {
                'technique_name': verdict.technique_name,
                'verdict': verdict.to_dict(),
                'tests': {
                    test_name: [r.to_dict() for r in test_results]
                    for test_name, test_results in results.items()
                }
            }

            with open(results_file, 'w') as f:
                json.dump(results_data, f, indent=2)

            logger.info(f"Saved results to {results_file}")

    def print_verdict(self, verdict: FalsificationVerdict):
        """Print verdict in human-readable format."""
        logger.info("\n" + "=" * 70)
        logger.info(f"FALSIFICATION VERDICT: {verdict.technique_name}")
        logger.info("=" * 70)
        logger.info(f"\nVerdict: {verdict.verdict_type.value}")
        logger.info(f"Reason: {verdict.reason}")
        logger.info(f"\nStatistics:")
        logger.info(f"  Accuracy: {verdict.accuracy:.1%}")
        logger.info(f"  False Positive Rate: {verdict.false_positive_rate:.1%}")
        logger.info(f"  False Negative Rate: {verdict.false_negative_rate:.1%}")
        logger.info(f"  True Positive Rate: {verdict.true_positive_rate:.1%} (Sensitivity)")
        logger.info(f"  True Negative Rate: {verdict.true_negative_rate:.1%} (Specificity)")
        logger.info(f"  Statistical Power: {verdict.statistical_power:.1%}")
        logger.info(f"  Effect Size: {verdict.effect_size:.3f}")
        logger.info(f"\nTests: {verdict.passed_tests}/{verdict.total_tests} correct")

        if verdict.passed:
            logger.info(f"\n[PASS] {verdict.technique_name} PASSES FALSIFICATION")
        else:
            logger.info(f"\n[FAIL] {verdict.technique_name} FAILS FALSIFICATION")

        logger.info("=" * 70)


# Utility functions for signature generation

def generate_random_signatures(n: int, curve_order: int) -> List[Tuple[int, int]]:
    """Generate uniformly random (r, s) values (pure noise baseline)."""
    signatures = []
    for _ in range(n):
        r = secrets.randbelow(curve_order - 1) + 1
        s = secrets.randbelow(curve_order - 1) + 1
        signatures.append((r, s))
    return signatures


def generate_signatures_with_same_nonce(private_key1: int, private_key2: int,
                                       message_hash: int, nonce: int,
                                       curve_order: int, n_signatures: int) -> List[Tuple[int, int]]:
    """
    Generate signatures from two keys using the same nonce.
    This tests if methods incorrectly find similarity when only s differs.
    """
    signatures = []

    for i in range(n_signatures):
        # Same nonce k for both keys
        k = (nonce + i * 1000) % curve_order
        if k == 0:
            k = 1

        # Generate r (same for both since r = k*G depends only on k)
        r = pow(k, 2, curve_order)  # Simplified

        # Generate s values (different since s depends on private key)
        s1 = (message_hash + private_key1 * r) * pow(k, -1, curve_order) % curve_order
        s2 = (message_hash + private_key2 * r) * pow(k, -1, curve_order) % curve_order

        # Alternate between the two keys
        s = s1 if i % 2 == 0 else s2
        signatures.append((r, s))

    return signatures


def generate_vulnerable_signatures(vulnerability_type: str, n_signatures: int,
                                   curve_order: int) -> List[Tuple[int, int]]:
    """Generate signatures with known vulnerabilities for positive control tests."""

    if vulnerability_type == "nonce_reuse":
        # PS3-style: reuse same nonce for many signatures
        fixed_nonce = secrets.randbelow(curve_order - 1) + 1
        fixed_r = pow(fixed_nonce, 2, curve_order)

        signatures = []
        for i in range(n_signatures):
            if i % 2 == 0:
                r = fixed_r  # Reused!
            else:
                k = secrets.randbelow(curve_order - 1) + 1
                r = pow(k, 2, curve_order)

            s = secrets.randbelow(curve_order - 1) + 1
            signatures.append((r, s))

        return signatures

    elif vulnerability_type == "biased_rng":
        # Android-style: only 2^32 entropy
        signatures = []
        for _ in range(n_signatures):
            k_biased = secrets.randbelow(2**32) + 1
            r = pow(k_biased, 2, curve_order)
            s = secrets.randbelow(curve_order - 1) + 1
            signatures.append((r, s))

        return signatures

    elif vulnerability_type == "small_nonce_space":
        # Artificially constrained nonce space
        small_max = curve_order >> 8  # 1/256th of full space

        signatures = []
        for _ in range(n_signatures):
            k_small = secrets.randbelow(small_max) + 1
            r = pow(k_small, 2, curve_order)
            s = secrets.randbelow(curve_order - 1) + 1
            signatures.append((r, s))

        return signatures

    else:
        raise ValueError(f"Unknown vulnerability type: {vulnerability_type}")


if __name__ == '__main__':
    # Demo usage
    print("Self-Falsifying Framework initialized")
    print("Import this module to use the framework")
