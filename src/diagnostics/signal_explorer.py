#!/usr/bin/env python3
"""
SIGNAL EXPLORATION ENGINE
=========================

Rather than binary pass/fail, this explores the GRADIENT of signal strength.

Philosophy:
- We hold assumptions, but PROBE around them
- Signal strength at different parameter ranges informs next axiom
- Find the BOUNDARIES where signal emerges/vanishes
- Map the LANDSCAPE of detection sensitivity

Examples:
- At what cluster radius does signal become detectable?
- What reuse rate threshold separates noise from vulnerability?
- How does cross-curve similarity vary with curve parameter differences?
"""

import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
from typing import List, Dict, Any, Callable, Tuple
import json
from dataclasses import dataclass, asdict
from enum import Enum

from .falsification import FalsificationFramework, TestResult
from tests.test_injected_clustering import InjectedClusteringTest
from tests.test_known_vulnerable import KnownVulnerableTest, VulnerabilityType

# Optional: Interactive visualizations with Plotly
try:
    from src.lib.interactive_viz import InteractiveVisualizer
    PLOTLY_AVAILABLE = True
except ImportError:
    PLOTLY_AVAILABLE = False


@dataclass
class SignalProbe:
    """A single probe point in parameter space."""
    parameter_name: str
    parameter_value: float

    # Signal measurements
    similarity_score: float
    detection_rate: float
    p_value: float
    effect_size: float

    # Statistical confidence
    sample_size: int
    confidence_interval: Tuple[float, float]

    # Context
    test_category: str
    expected_detection: bool


@dataclass
class SignalGradient:
    """Gradient of signal strength across parameter range."""
    parameter_name: str
    parameter_range: List[float]

    # Signal measurements at each point
    similarity_scores: List[float]
    detection_rates: List[float]
    p_values: List[float]
    effect_sizes: List[float]

    # Boundary detection
    detection_threshold: float  # Where signal emerges (50% detection)
    high_confidence_threshold: float  # Where signal is strong (90% detection)
    noise_floor: float  # Baseline false positive rate

    # Insights
    signal_to_noise_ratio: float
    gradient_steepness: float  # How sharply signal emerges
    optimal_parameter: float  # Parameter value with strongest signal


class SignalExplorer:
    """
    Explores the signal landscape around assumed boundaries.

    Rather than testing at fixed thresholds, probes multiple parameter
    values to find where signal emerges, strengthens, and plateaus.
    """

    def __init__(self, output_dir: str = "./signal_exploration", use_interactive: bool = False):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.probes: List[SignalProbe] = []
        self.gradients: List[SignalGradient] = []

        # Interactive visualization mode
        self.use_interactive = use_interactive and PLOTLY_AVAILABLE
        if use_interactive and not PLOTLY_AVAILABLE:
            print("[WARNING] Plotly not available - falling back to static matplotlib")
            print("   Install with: pip install plotly kaleido")

        if self.use_interactive:
            self.interactive_viz = InteractiveVisualizer(str(self.output_dir))

    def explore_clustering_radius(self,
                                  technique_analyzer: Callable,
                                  radius_factors: List[float] = None,
                                  sample_size: int = 100,
                                  iterations: int = 20) -> SignalGradient:
        """
        Explore: At what cluster radius does signal become detectable?

        Hypothesis: Tight clusters (small radius) → strong signal
                   Loose clusters (large radius) → weak signal

        Question: WHERE is the boundary? How sharp is the transition?
        """
        if radius_factors is None:
            # Probe from 0.1% (very tight) to 50% (very loose)
            radius_factors = [0.001, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5]

        print("=" * 70)
        print("SIGNAL PROBE: Clustering Radius")
        print("=" * 70)
        print(f"Testing {len(radius_factors)} radius values: {radius_factors}")
        print(f"Iterations per value: {iterations}")
        print()

        similarity_scores = []
        detection_rates = []
        p_values = []
        effect_sizes = []

        for radius_factor in radius_factors:
            print(f"Probing radius_factor={radius_factor:.3f} ({radius_factor*100:.1f}%)... ", end="", flush=True)

            # Create test with this specific radius
            config = {
                'sample_size': sample_size,
                'alpha': 0.05,
                'iterations': iterations
            }

            # Temporarily modify the test class
            test = InjectedClusteringTest(config, num_clusters=4)
            test.cluster_radius_factor = radius_factor

            # Run test
            results = test.run_test(technique_analyzer, iterations=iterations)

            # Aggregate results
            avg_similarity = np.mean([r.similarity_score for r in results])
            detection_rate = np.mean([r.detected_structure for r in results])
            avg_p_value = np.mean([r.p_value for r in results])
            avg_effect_size = np.mean([r.effect_size for r in results])

            similarity_scores.append(avg_similarity)
            detection_rates.append(detection_rate)
            p_values.append(avg_p_value)
            effect_sizes.append(avg_effect_size)

            print(f"Detection: {detection_rate:.1%}, Similarity: {avg_similarity:.3f}")

            # Record probe
            self.probes.append(SignalProbe(
                parameter_name="cluster_radius_factor",
                parameter_value=radius_factor,
                similarity_score=avg_similarity,
                detection_rate=detection_rate,
                p_value=avg_p_value,
                effect_size=avg_effect_size,
                sample_size=sample_size * iterations,
                confidence_interval=(0.0, 0.0),  # TODO: Calculate CI
                test_category="positive_control",
                expected_detection=True
            ))

        # Find boundaries
        detection_threshold = self._find_threshold(radius_factors, detection_rates, 0.5)
        high_confidence_threshold = self._find_threshold(radius_factors, detection_rates, 0.9)
        noise_floor = min(detection_rates) if detection_rates else 0.0

        # Calculate gradient steepness (how fast signal changes)
        gradient_steepness = self._calculate_gradient_steepness(radius_factors, detection_rates)

        # Find optimal parameter (highest detection rate)
        optimal_idx = np.argmax(detection_rates)
        optimal_parameter = radius_factors[optimal_idx]

        # Signal-to-noise ratio
        signal_strength = max(detection_rates)
        snr = signal_strength / noise_floor if noise_floor > 0 else float('inf')

        gradient = SignalGradient(
            parameter_name="cluster_radius_factor",
            parameter_range=list(radius_factors),
            similarity_scores=similarity_scores,
            detection_rates=detection_rates,
            p_values=p_values,
            effect_sizes=effect_sizes,
            detection_threshold=detection_threshold,
            high_confidence_threshold=high_confidence_threshold,
            noise_floor=noise_floor,
            signal_to_noise_ratio=snr,
            gradient_steepness=gradient_steepness,
            optimal_parameter=optimal_parameter
        )

        self.gradients.append(gradient)

        print()
        print("SIGNAL ANALYSIS:")
        print(f"  50% detection threshold: {detection_threshold:.3f}")
        print(f"  90% detection threshold: {high_confidence_threshold:.3f}")
        print(f"  Noise floor: {noise_floor:.1%}")
        print(f"  Signal-to-noise ratio: {snr:.2f}")
        print(f"  Gradient steepness: {gradient_steepness:.3f}")
        print(f"  Optimal radius: {optimal_parameter:.3f}")
        print()

        return gradient

    def explore_nonce_reuse_rate(self,
                                 technique_analyzer: Callable,
                                 reuse_rates: List[float] = None,
                                 sample_size: int = 100,
                                 iterations: int = 20) -> SignalGradient:
        """
        Explore: At what nonce reuse rate does vulnerability become detectable?

        Hypothesis: High reuse (50%) → strong signal
                   Low reuse (1%) → weak signal

        Question: What's the MINIMUM reuse rate for detection?
        """
        if reuse_rates is None:
            # Probe from 1% to 50% reuse
            reuse_rates = [0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.3, 0.5]

        print("=" * 70)
        print("SIGNAL PROBE: Nonce Reuse Rate")
        print("=" * 70)
        print(f"Testing {len(reuse_rates)} reuse rates: {reuse_rates}")
        print(f"Iterations per rate: {iterations}")
        print()

        similarity_scores = []
        detection_rates = []
        p_values = []
        effect_sizes = []

        for reuse_rate in reuse_rates:
            print(f"Probing reuse_rate={reuse_rate:.1%}... ", end="", flush=True)

            # Generate signatures with specific reuse rate
            config = {
                'sample_size': sample_size,
                'alpha': 0.05,
                'iterations': iterations
            }

            # Create custom test data generator
            from tests.test_known_vulnerable import KnownVulnerableTest
            test = KnownVulnerableTest(config, VulnerabilityType.PS3_NONCE_REUSE)

            # Override to use custom reuse rate
            results_list = []
            for _ in range(iterations):
                signatures, metadata = test.generate_test_data(sample_size)

                # Manually adjust reuse rate by replacing some signatures
                n_reuse = int(sample_size * reuse_rate)
                if n_reuse > 0:
                    # Make first n_reuse signatures have same r-value
                    fixed_r = signatures[0][0]
                    for i in range(n_reuse):
                        signatures[i] = (fixed_r, signatures[i][1])

                # Analyze
                analysis = technique_analyzer(signatures)
                results_list.append(analysis['detected_structure'])

            detection_rate = np.mean(results_list)

            # Estimate similarity (higher reuse → higher similarity)
            avg_similarity = min(reuse_rate * 2, 1.0)
            avg_p_value = 1.0 - detection_rate
            avg_effect_size = detection_rate * 2.0

            similarity_scores.append(avg_similarity)
            detection_rates.append(detection_rate)
            p_values.append(avg_p_value)
            effect_sizes.append(avg_effect_size)

            print(f"Detection: {detection_rate:.1%}, Similarity: {avg_similarity:.3f}")

            # Record probe
            self.probes.append(SignalProbe(
                parameter_name="nonce_reuse_rate",
                parameter_value=reuse_rate,
                similarity_score=avg_similarity,
                detection_rate=detection_rate,
                p_value=avg_p_value,
                effect_size=avg_effect_size,
                sample_size=sample_size * iterations,
                confidence_interval=(0.0, 0.0),
                test_category="positive_control",
                expected_detection=True
            ))

        # Analyze gradient
        detection_threshold = self._find_threshold(reuse_rates, detection_rates, 0.5)
        high_confidence_threshold = self._find_threshold(reuse_rates, detection_rates, 0.9)
        noise_floor = min(detection_rates) if detection_rates else 0.0
        gradient_steepness = self._calculate_gradient_steepness(reuse_rates, detection_rates)
        optimal_idx = np.argmax(detection_rates)
        optimal_parameter = reuse_rates[optimal_idx]
        snr = max(detection_rates) / noise_floor if noise_floor > 0 else float('inf')

        gradient = SignalGradient(
            parameter_name="nonce_reuse_rate",
            parameter_range=list(reuse_rates),
            similarity_scores=similarity_scores,
            detection_rates=detection_rates,
            p_values=p_values,
            effect_sizes=effect_sizes,
            detection_threshold=detection_threshold,
            high_confidence_threshold=high_confidence_threshold,
            noise_floor=noise_floor,
            signal_to_noise_ratio=snr,
            gradient_steepness=gradient_steepness,
            optimal_parameter=optimal_parameter
        )

        self.gradients.append(gradient)

        print()
        print("SIGNAL ANALYSIS:")
        print(f"  50% detection threshold: {detection_threshold:.1%} reuse")
        print(f"  90% detection threshold: {high_confidence_threshold:.1%} reuse")
        print(f"  Minimum detectable reuse: {detection_threshold:.1%}")
        print(f"  Gradient steepness: {gradient_steepness:.3f}")
        print()

        return gradient

    def _find_threshold(self, x_values: List[float], y_values: List[float],
                       target: float) -> float:
        """Find x where y crosses target threshold (interpolated)."""
        for i in range(len(y_values) - 1):
            if y_values[i] <= target <= y_values[i+1] or y_values[i] >= target >= y_values[i+1]:
                # Linear interpolation
                x0, x1 = x_values[i], x_values[i+1]
                y0, y1 = y_values[i], y_values[i+1]
                if y1 != y0:
                    alpha = (target - y0) / (y1 - y0)
                    return x0 + alpha * (x1 - x0)

        # Fallback: return first or last value
        return x_values[0] if y_values[0] >= target else x_values[-1]

    def _calculate_gradient_steepness(self, x_values: List[float],
                                     y_values: List[float]) -> float:
        """Calculate steepness of gradient (max derivative)."""
        if len(x_values) < 2:
            return 0.0

        max_derivative = 0.0
        for i in range(len(x_values) - 1):
            dx = x_values[i+1] - x_values[i]
            dy = y_values[i+1] - y_values[i]
            if dx > 0:
                derivative = abs(dy / dx)
                max_derivative = max(max_derivative, derivative)

        return max_derivative

    def visualize_gradient(self, gradient: SignalGradient, save_path: str = None):
        """Visualize signal gradient with boundary annotations."""
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        fig.suptitle(f'Signal Exploration: {gradient.parameter_name}', fontsize=16)

        x = gradient.parameter_range

        # Plot 1: Detection Rate
        ax = axes[0, 0]
        ax.plot(x, gradient.detection_rates, 'o-', linewidth=2, markersize=8)
        ax.axhline(0.5, color='orange', linestyle='--', label='50% threshold')
        ax.axhline(0.9, color='green', linestyle='--', label='90% threshold')
        ax.axhline(gradient.noise_floor, color='red', linestyle=':', label='Noise floor')
        if gradient.detection_threshold > 0:
            ax.axvline(gradient.detection_threshold, color='orange', linestyle=':', alpha=0.5)
        if gradient.high_confidence_threshold > 0:
            ax.axvline(gradient.high_confidence_threshold, color='green', linestyle=':', alpha=0.5)
        ax.set_xlabel(gradient.parameter_name)
        ax.set_ylabel('Detection Rate')
        ax.set_title('Detection Rate vs Parameter')
        ax.legend()
        ax.grid(True, alpha=0.3)
        ax.set_ylim(-0.05, 1.05)

        # Plot 2: Similarity Score
        ax = axes[0, 1]
        ax.plot(x, gradient.similarity_scores, 'o-', color='purple', linewidth=2, markersize=8)
        ax.set_xlabel(gradient.parameter_name)
        ax.set_ylabel('Similarity Score')
        ax.set_title('Similarity Score vs Parameter')
        ax.grid(True, alpha=0.3)

        # Plot 3: P-values
        ax = axes[1, 0]
        ax.plot(x, gradient.p_values, 'o-', color='red', linewidth=2, markersize=8)
        ax.axhline(0.05, color='black', linestyle='--', label='α=0.05')
        ax.set_xlabel(gradient.parameter_name)
        ax.set_ylabel('P-value')
        ax.set_title('Statistical Significance vs Parameter')
        ax.set_yscale('log')
        ax.legend()
        ax.grid(True, alpha=0.3)

        # Plot 4: Effect Size
        ax = axes[1, 1]
        ax.plot(x, gradient.effect_sizes, 'o-', color='green', linewidth=2, markersize=8)
        ax.axhline(0.5, color='black', linestyle='--', label='Medium effect')
        ax.axhline(0.8, color='black', linestyle=':', label='Large effect')
        ax.set_xlabel(gradient.parameter_name)
        ax.set_ylabel('Effect Size (Cohen\'s d)')
        ax.set_title('Effect Size vs Parameter')
        ax.legend()
        ax.grid(True, alpha=0.3)

        plt.tight_layout()

        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"Saved visualization: {save_path}")
        else:
            save_path = self.output_dir / f"gradient_{gradient.parameter_name}.png"
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"Saved visualization: {save_path}")

        plt.close()

        # Generate interactive version if enabled
        if self.use_interactive:
            self.interactive_viz.plot_gradient_exploration(
                parameter_values=gradient.parameter_range,
                detection_rates=gradient.detection_rates,
                optimal_value=gradient.optimal_parameter,
                threshold=0.9,
                parameter_name=gradient.parameter_name,
                save_html=True
            )
            print(f"Saved interactive gradient: gradient_{gradient.parameter_name.lower().replace(' ', '_')}.html")

    def save_results(self, filename: str = "signal_exploration.json"):
        """Save all probes and gradients to JSON."""
        output_file = self.output_dir / filename

        data = {
            'probes': [asdict(p) for p in self.probes],
            'gradients': [asdict(g) for g in self.gradients]
        }

        with open(output_file, 'w') as f:
            json.dump(data, f, indent=2)

        print(f"Saved exploration results: {output_file}")

    def generate_insights(self) -> Dict[str, Any]:
        """Generate insights from signal exploration."""
        insights = {
            'total_probes': len(self.probes),
            'parameters_explored': list(set(p.parameter_name for p in self.probes)),
            'gradients_mapped': len(self.gradients),
            'key_findings': []
        }

        for gradient in self.gradients:
            finding = {
                'parameter': gradient.parameter_name,
                'detection_threshold': gradient.detection_threshold,
                'high_confidence_threshold': gradient.high_confidence_threshold,
                'signal_to_noise_ratio': gradient.signal_to_noise_ratio,
                'gradient_steepness': gradient.gradient_steepness,
                'optimal_parameter': gradient.optimal_parameter,
                'interpretation': self._interpret_gradient(gradient)
            }
            insights['key_findings'].append(finding)

        return insights

    def _interpret_gradient(self, gradient: SignalGradient) -> str:
        """Generate human-readable interpretation of gradient."""
        if gradient.gradient_steepness > 5.0:
            sharpness = "very sharp"
        elif gradient.gradient_steepness > 2.0:
            sharpness = "sharp"
        elif gradient.gradient_steepness > 0.5:
            sharpness = "moderate"
        else:
            sharpness = "gradual"

        if gradient.signal_to_noise_ratio > 10:
            snr_quality = "excellent"
        elif gradient.signal_to_noise_ratio > 5:
            snr_quality = "good"
        elif gradient.signal_to_noise_ratio > 2:
            snr_quality = "moderate"
        else:
            snr_quality = "poor"

        return (f"Signal emerges at {gradient.detection_threshold:.3f} with {sharpness} "
                f"transition. SNR is {snr_quality} ({gradient.signal_to_noise_ratio:.2f}). "
                f"Optimal detection at {gradient.optimal_parameter:.3f}.")


if __name__ == '__main__':
    # Example: Explore signal landscape
    print("=" * 70)
    print("SIGNAL EXPLORATION DEMO")
    print("=" * 70)
    print()
    print("This demonstrates exploring the GRADIENT of signal strength")
    print("rather than binary pass/fail testing.")
    print()

    # Create dummy technique
    from run_falsification_demo import DummyGeometricTechnique
    technique = DummyGeometricTechnique()

    # Create explorer
    explorer = SignalExplorer()

    # Explore clustering radius
    print("\n1. EXPLORING CLUSTERING RADIUS")
    print("   Question: At what radius does clustering become detectable?")
    print()

    gradient1 = explorer.explore_clustering_radius(
        technique.analyze_signatures,
        radius_factors=[0.001, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2],
        sample_size=50,
        iterations=10
    )

    explorer.visualize_gradient(gradient1)

    # Explore nonce reuse rate
    print("\n2. EXPLORING NONCE REUSE RATE")
    print("   Question: What's the minimum detectable reuse rate?")
    print()

    gradient2 = explorer.explore_nonce_reuse_rate(
        technique.analyze_signatures,
        reuse_rates=[0.05, 0.1, 0.15, 0.2, 0.3, 0.5],
        sample_size=50,
        iterations=10
    )

    explorer.visualize_gradient(gradient2)

    # Generate insights
    print("\n" + "=" * 70)
    print("INSIGHTS FROM SIGNAL EXPLORATION")
    print("=" * 70)

    insights = explorer.generate_insights()
    for finding in insights['key_findings']:
        print(f"\n{finding['parameter']}:")
        print(f"  {finding['interpretation']}")

    # Save results
    explorer.save_results()

    print("\n" + "=" * 70)
    print("✓ Signal exploration complete")
    print(f"✓ Results saved to: {explorer.output_dir}")
    print("=" * 70)
