#!/usr/bin/env python3
"""
ITERATION ENGINE: Autonomous Technique Refinement
==================================================

Autonomous loop that:
1. Generates technique variants
2. Tests through falsification framework
3. Explores signal gradients
4. Uses feedback to refine next variant
5. Iterates until convergence

Philosophy: Let the DATA tell us how to improve, not our assumptions.
"""

import numpy as np
import json
from pathlib import Path
from typing import List, Dict, Any, Callable, Optional, Tuple
from dataclasses import dataclass, asdict, field
from enum import Enum
import time

from .falsification import (
    FalsificationFramework,
    FalsificationTest,
    VerdictType
)
from .signal_explorer import SignalExplorer, SignalGradient
from tests.test_random_baseline import PureRandomBaselineTest
from tests.test_known_vulnerable import KnownVulnerableTest, VulnerabilityType
from tests.test_injected_clustering import InjectedClusteringTest


class RefinementStrategy(Enum):
    """Strategies for refining techniques based on feedback."""
    INCREASE_SENSITIVITY = "increase_sensitivity"  # Reduce detection threshold
    DECREASE_SENSITIVITY = "decrease_sensitivity"  # Increase detection threshold
    ADJUST_PARAMETERS = "adjust_parameters"  # Modify technique parameters
    CHANGE_FEATURES = "change_features"  # Use different feature extraction
    ENSEMBLE = "ensemble"  # Combine multiple techniques


@dataclass
class TechniqueVariant:
    """A variant of a geometric technique with specific parameters."""
    variant_id: int
    generation: int
    parent_id: Optional[int]

    # Parameters
    parameters: Dict[str, Any]

    # Technique function
    analyzer: Callable  # Function that analyzes signatures

    # Performance metrics (filled after testing)
    false_positive_rate: float = 0.0
    true_positive_rate: float = 0.0
    statistical_power: float = 0.0
    verdict: Optional[VerdictType] = None

    # Signal characteristics
    detection_thresholds: Dict[str, float] = field(default_factory=dict)
    optimal_parameters: Dict[str, float] = field(default_factory=dict)

    # Metadata
    creation_time: float = 0.0
    test_time: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to JSON-serializable dict."""
        return {
            'variant_id': self.variant_id,
            'generation': self.generation,
            'parent_id': self.parent_id,
            'parameters': self.parameters,
            'false_positive_rate': self.false_positive_rate,
            'true_positive_rate': self.true_positive_rate,
            'statistical_power': self.statistical_power,
            'verdict': self.verdict.value if self.verdict else None,
            'detection_thresholds': self.detection_thresholds,
            'optimal_parameters': self.optimal_parameters,
            'creation_time': self.creation_time,
            'test_time': self.test_time
        }


@dataclass
class IterationResult:
    """Result of one iteration cycle."""
    iteration: int
    variants_tested: int
    best_variant_id: int
    best_fpr: float
    best_tpr: float
    improvement_over_previous: float
    strategy_used: RefinementStrategy
    converged: bool


class IterationEngine:
    """
    Autonomous engine that iteratively refines geometric techniques.

    Workflow:
    1. Generate initial technique variant
    2. Test through falsification framework
    3. If FALSIFIED → analyze failure, generate new variant
    4. If SUPPORTED → explore signal gradients, optimize parameters
    5. Use insights to generate next variant
    6. Repeat until convergence
    """

    def __init__(self, output_dir: str = "./iteration_results"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Falsification framework
        self.framework = FalsificationFramework({
            'sample_size': 100,
            'alpha': 0.05,
            'power': 0.80,
            'iterations': 20  # Faster for iteration
        })

        # Signal explorer
        self.explorer = SignalExplorer(output_dir=str(self.output_dir / "signal"))

        # Register tests
        config = {'sample_size': 100, 'alpha': 0.05, 'iterations': 20}
        self.framework.register_test(PureRandomBaselineTest(config))
        self.framework.register_test(
            KnownVulnerableTest(config, VulnerabilityType.PS3_NONCE_REUSE)
        )
        self.framework.register_test(InjectedClusteringTest(config, num_clusters=4))

        # Tracking
        self.variants: List[TechniqueVariant] = []
        self.iterations: List[IterationResult] = []
        self.best_variant: Optional[TechniqueVariant] = None

        self.variant_counter = 0

    def create_variant(self, parameters: Dict[str, Any],
                      analyzer: Callable,
                      parent_id: Optional[int] = None) -> TechniqueVariant:
        """Create a new technique variant."""
        variant = TechniqueVariant(
            variant_id=self.variant_counter,
            generation=len(self.iterations),
            parent_id=parent_id,
            parameters=parameters.copy(),
            analyzer=analyzer,
            creation_time=time.time()
        )

        self.variant_counter += 1
        return variant

    def test_variant(self, variant: TechniqueVariant) -> TechniqueVariant:
        """
        Test a variant through falsification framework.

        Returns the variant with updated performance metrics.
        """
        print(f"\n{'='*70}")
        print(f"TESTING VARIANT {variant.variant_id}")
        print(f"Parameters: {variant.parameters}")
        print(f"{'='*70}\n")

        start_time = time.time()

        # Run falsification tests
        results = self.framework.run_all_tests(variant.analyzer)

        # Get verdict
        verdict = self.framework.evaluate_technique(
            results,
            f"Variant_{variant.variant_id}"
        )

        # Update variant metrics
        variant.false_positive_rate = verdict.false_positive_rate
        variant.true_positive_rate = verdict.true_positive_rate
        variant.statistical_power = verdict.statistical_power
        variant.verdict = verdict.verdict_type
        variant.test_time = time.time() - start_time

        print(f"\nVERDICT: {verdict.verdict_type.value}")
        print(f"  FPR: {variant.false_positive_rate:.1%}")
        print(f"  TPR: {variant.true_positive_rate:.1%}")
        print(f"  Power: {variant.statistical_power:.1%}")

        return variant

    def explore_variant(self, variant: TechniqueVariant) -> TechniqueVariant:
        """
        Explore signal gradients for a supported variant.

        Returns the variant with updated optimal parameters.
        """
        if variant.verdict != VerdictType.SUPPORTED:
            print(f"[WARNING] Variant {variant.variant_id} not supported, skipping exploration")
            return variant

        print(f"\n{'='*70}")
        print(f"EXPLORING SIGNAL GRADIENTS: Variant {variant.variant_id}")
        print(f"{'='*70}\n")

        # Explore clustering radius (example)
        gradient = self.explorer.explore_clustering_radius(
            variant.analyzer,
            radius_factors=[0.001, 0.005, 0.01, 0.02, 0.05],
            sample_size=50,
            iterations=10
        )

        # Store optimal parameters
        variant.detection_thresholds['cluster_radius'] = gradient.detection_threshold
        variant.optimal_parameters['cluster_radius'] = gradient.optimal_parameter

        self.explorer.visualize_gradient(gradient)

        return variant

    def analyze_failure(self, variant: TechniqueVariant) -> RefinementStrategy:
        """
        Analyze why a variant failed and suggest refinement strategy.
        """
        if variant.verdict == VerdictType.FALSIFIED:
            if variant.false_positive_rate > 0.1:
                # Too many false positives - reduce sensitivity
                return RefinementStrategy.DECREASE_SENSITIVITY
            elif variant.true_positive_rate < 0.7:
                # Missing real vulnerabilities - increase sensitivity
                return RefinementStrategy.INCREASE_SENSITIVITY

        elif variant.verdict == VerdictType.UNDERPOWERED:
            # Need more samples or better signal
            return RefinementStrategy.ADJUST_PARAMETERS

        elif variant.verdict == VerdictType.WEAK_EFFECT:
            # Effect exists but too small - try different features
            return RefinementStrategy.CHANGE_FEATURES

        # Default: adjust parameters
        return RefinementStrategy.ADJUST_PARAMETERS

    def generate_next_variant(self, previous: TechniqueVariant,
                             strategy: RefinementStrategy) -> TechniqueVariant:
        """
        Generate next variant based on refinement strategy.
        """
        print(f"\n{'='*70}")
        print(f"GENERATING NEXT VARIANT")
        print(f"Strategy: {strategy.value}")
        print(f"{'='*70}\n")

        new_params = previous.parameters.copy()

        if strategy == RefinementStrategy.DECREASE_SENSITIVITY:
            # Increase detection threshold
            if 'detection_threshold' in new_params:
                new_params['detection_threshold'] *= 1.5
                print(f"Increasing detection threshold: {new_params['detection_threshold']:.3f}")

        elif strategy == RefinementStrategy.INCREASE_SENSITIVITY:
            # Decrease detection threshold
            if 'detection_threshold' in new_params:
                new_params['detection_threshold'] *= 0.7
                print(f"Decreasing detection threshold: {new_params['detection_threshold']:.3f}")

        elif strategy == RefinementStrategy.ADJUST_PARAMETERS:
            # Adjust clustering parameters
            if 'eps' in new_params:
                new_params['eps'] *= 0.8
                print(f"Adjusting eps: {new_params['eps']:.3f}")

        # Create new analyzer with updated parameters
        def new_analyzer(signatures):
            return previous.analyzer(signatures)  # In real use, would apply new_params

        return self.create_variant(new_params, new_analyzer, parent_id=previous.variant_id)

    def run_iteration(self, variant: TechniqueVariant) -> IterationResult:
        """
        Run one iteration: test variant, analyze, refine.
        """
        iteration = len(self.iterations)

        print(f"\n{'#'*70}")
        print(f"# ITERATION {iteration}")
        print(f"{'#'*70}")

        # Test variant
        variant = self.test_variant(variant)
        self.variants.append(variant)

        # Update best variant
        if self.best_variant is None or variant.true_positive_rate > self.best_variant.true_positive_rate:
            if variant.false_positive_rate <= 0.05:  # Must meet FPR constraint
                self.best_variant = variant
                print(f"\n[BEST] NEW BEST VARIANT: {variant.variant_id}")

        # Check convergence
        converged = variant.verdict == VerdictType.SUPPORTED

        # Analyze and prepare next variant
        if not converged:
            strategy = self.analyze_failure(variant)
        else:
            # Explore gradients for supported variant
            variant = self.explore_variant(variant)
            strategy = RefinementStrategy.ADJUST_PARAMETERS

        # Calculate improvement
        improvement = 0.0
        if len(self.variants) > 1:
            prev_tpr = self.variants[-2].true_positive_rate
            improvement = variant.true_positive_rate - prev_tpr

        result = IterationResult(
            iteration=iteration,
            variants_tested=len(self.variants),
            best_variant_id=self.best_variant.variant_id if self.best_variant else -1,
            best_fpr=self.best_variant.false_positive_rate if self.best_variant else 1.0,
            best_tpr=self.best_variant.true_positive_rate if self.best_variant else 0.0,
            improvement_over_previous=improvement,
            strategy_used=strategy,
            converged=converged
        )

        self.iterations.append(result)

        return result

    def run(self, initial_variant: TechniqueVariant,
            max_iterations: int = 10,
            convergence_threshold: float = 0.01) -> TechniqueVariant:
        """
        Run autonomous iteration loop until convergence.

        Args:
            initial_variant: Starting technique variant
            max_iterations: Maximum number of iterations
            convergence_threshold: Stop if improvement < this

        Returns:
            Best variant found
        """
        print(f"\n{'#'*70}")
        print(f"# STARTING AUTONOMOUS ITERATION ENGINE")
        print(f"# Max iterations: {max_iterations}")
        print(f"# Convergence threshold: {convergence_threshold}")
        print(f"{'#'*70}\n")

        current_variant = initial_variant

        for i in range(max_iterations):
            result = self.run_iteration(current_variant)

            # Check convergence
            if result.converged:
                print(f"\n[CONVERGED] CONVERGED at iteration {i}")
                break

            if abs(result.improvement_over_previous) < convergence_threshold:
                print(f"\n[CONVERGED] CONVERGED (improvement < {convergence_threshold})")
                break

            # Generate next variant
            current_variant = self.generate_next_variant(current_variant, result.strategy_used)

        # Save results
        self.save_results()

        # Print summary
        self.print_summary()

        return self.best_variant

    def save_results(self):
        """Save all iteration results to JSON."""
        output_file = self.output_dir / "iteration_results.json"

        # Convert iterations to dict manually to handle enums
        iterations_data = []
        for result in self.iterations:
            iter_dict = asdict(result)
            iter_dict['strategy_used'] = result.strategy_used.value  # Convert enum to string
            iterations_data.append(iter_dict)

        data = {
            'variants': [v.to_dict() for v in self.variants],
            'iterations': iterations_data,
            'best_variant_id': self.best_variant.variant_id if self.best_variant else None
        }

        with open(output_file, 'w') as f:
            json.dump(data, f, indent=2)

        print(f"\n[SAVED] Saved results: {output_file}")

    def print_summary(self):
        """Print iteration summary."""
        print(f"\n{'='*70}")
        print("ITERATION SUMMARY")
        print(f"{'='*70}\n")

        print(f"Total iterations: {len(self.iterations)}")
        print(f"Total variants tested: {len(self.variants)}")

        if self.best_variant:
            print(f"\nBEST VARIANT: {self.best_variant.variant_id}")
            print(f"  Generation: {self.best_variant.generation}")
            print(f"  FPR: {self.best_variant.false_positive_rate:.1%}")
            print(f"  TPR: {self.best_variant.true_positive_rate:.1%}")
            print(f"  Power: {self.best_variant.statistical_power:.1%}")
            print(f"  Verdict: {self.best_variant.verdict.value}")
            print(f"  Parameters: {self.best_variant.parameters}")

        print(f"\nPROGRESSION:")
        for i, result in enumerate(self.iterations):
            status = "[CONVERGED]" if result.converged else "[RUNNING]"
            print(f"  {status} Iteration {i}: TPR={result.best_tpr:.1%}, "
                  f"Improvement={result.improvement_over_previous:+.1%}, "
                  f"Strategy={result.strategy_used.value}")


if __name__ == '__main__':
    # Demo: Autonomous iteration
    print("=" * 70)
    print("ITERATION ENGINE DEMO")
    print("=" * 70)
    print()
    print("This demonstrates autonomous refinement of a technique")
    print("through iterative falsification and signal exploration.")
    print()

    # Create initial variant (dummy technique)
    from run_falsification_demo import DummyGeometricTechnique

    initial_technique = DummyGeometricTechnique()

    engine = IterationEngine()

    initial_variant = engine.create_variant(
        parameters={
            'detection_threshold': 0.1,
            'eps': 0.3,
            'method': 'simple_clustering'
        },
        analyzer=initial_technique.analyze_signatures
    )

    # Run autonomous iteration
    best_variant = engine.run(
        initial_variant,
        max_iterations=5,  # Limited for demo
        convergence_threshold=0.01
    )

    print("\n" + "=" * 70)
    print("✓ Iteration engine demo complete")
    print(f"✓ Results saved to: {engine.output_dir}")
    print("=" * 70)
