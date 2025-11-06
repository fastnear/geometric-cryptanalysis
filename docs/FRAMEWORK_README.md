# Geometric Cryptanalysis: Self-Falsifying Research Framework

> *"Assume everything is broken until proven otherwise. Then probe the boundaries to learn what's real."*

## What This Is

A **self-interrogating research framework** for geometric cryptanalysis of ECDSA signatures. Instead of cherry-picking examples that confirm our beliefs, we:

1. **Steel-man** geometric analysis methods (assume they CAN work)
2. **Systematically falsify** our own assumptions with negative/positive controls
3. **Probe signal gradients** to find where detection emerges and transitions
4. **Let data guide** the next question, not our hypotheses
5. **Iterate autonomously** until we find what survives rigorous testing

## Three Modes of Operation

### 1. Falsification Mode (Binary: Pass/Fail)

**Purpose**: Determine if a technique meets minimum statistical standards

**Tools**: `falsification_framework.py`, `run_falsification_demo.py`

**Tests**:
- **Negative Controls** (should NOT detect): Random baseline, same nonce/different keys, cross-curve
- **Positive Controls** (MUST detect): PS3 bug, Android CVE-2013-4254, clustering

**Verdict**: ✅ SUPPORTED / ❌ FALSIFIED / ⚡ UNDERPOWERED / 📉 WEAK_EFFECT

**Standards**:
- False Positive Rate ≤ 5%
- True Positive Rate ≥ 90%
- Statistical Power ≥ 80%

```bash
python3 run_falsification_demo.py
```

### 2. Signal Exploration Mode (Continuous: Gradient Mapping)

**Purpose**: Map the landscape of detection sensitivity across parameter space

**Tools**: `signal_explorer.py`

**Explorations**:
- Clustering radius: At what tightness does signal emerge?
- Nonce reuse rate: What's the minimum detectable reuse?
- Cross-curve similarity: How does curve parameter difference affect detection?

**Output**:
- Gradient visualizations (4-panel plots)
- Boundary locations (50% threshold, 90% threshold)
- Signal quality metrics (SNR, gradient steepness)
- Optimal parameters for detection

**Key insight**: Don't just test AT a threshold - **find WHERE the threshold is** and **how sharp the transition**.

```bash
python3 signal_explorer.py
```

### 3. Iteration Mode (Autonomous: Refinement)

**Purpose**: Autonomously refine techniques based on what survives testing

**Status**: 🚧 Planned (iteration_engine.py)

**Process**:
1. Generate technique variant
2. Run through falsification tests
3. If falsified → discard, try different approach
4. If supported → run signal exploration
5. Use gradient insights to optimize parameters
6. Generate next variant with improvements
7. Repeat until convergence

## Quick Start

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Run Complete Demo

See the full falsification framework in action:

```bash
python3 run_falsification_demo.py
```

This will:
1. Register 6 falsification tests (3 negative, 3 positive controls)
2. Run a dummy technique through all tests
3. Calculate FPR, FNR, TPR, statistical power
4. Generate verdict with recommendations

**Expected output**: Dummy technique gets **FALSIFIED** (46.7% FPR, 57.3% TPR)

### Explore Signal Gradients

See how detection varies with parameters:

```bash
python3 signal_explorer.py
```

This will:
1. Probe clustering radius from 0.1% to 20%
2. Probe nonce reuse rate from 5% to 50%
3. Generate gradient visualizations
4. Find detection thresholds and optimal parameters
5. Save results to `signal_exploration/`

**Expected insights**:
- Clustering: Signal emerges at 0.1%, drops at 7.5%
- Nonce reuse: Detected reliably even at 5% (probe lower to find limit)

### Run Individual Tests

Each test works standalone:

```bash
python3 tests/test_random_baseline.py
python3 tests/test_known_vulnerable.py
python3 tests/test_injected_clustering.py
```

## Architecture

```
Core Framework:
├── falsification_framework.py      # Core classes, verdict system
├── falsification_config.yaml       # Statistical thresholds, parameters
└── signal_explorer.py              # Gradient mapping, boundary detection

Falsification Tests:
├── tests/test_random_baseline.py        # Negative: pure noise
├── tests/test_same_nonce.py             # Negative: nonce artifact
├── tests/test_cross_curve.py            # Negative: curve independence
├── tests/test_known_vulnerable.py       # Positive: PS3, Android, blockchain.info
└── tests/test_injected_clustering.py    # Positive: artificial clusters

Demonstrations:
├── run_falsification_demo.py       # End-to-end falsification workflow
└── SIGNAL_EXPLORATION.md           # Signal exploration philosophy & usage

Legacy Tools (Educational):
├── geo.py                          # Original geometric analysis (simplified ECDSA)
├── config.yaml                     # Config for geo.py
├── secp256k1_geometric_analyzer.py # Real vulnerability detector
└── analyzer_config.yaml            # Config for analyzer

Documentation:
├── CLAUDE.md                       # Project overview for Claude Code
├── FALSIFICATION_FRAMEWORK.md      # Falsification testing guide
├── SIGNAL_EXPLORATION.md           # Signal gradient exploration
└── README_FRAMEWORK.md             # This file
```

## Core Concepts

### Negative Controls (Should NOT Detect)

| Test | Ground Truth | Expected Outcome |
|------|--------------|------------------|
| Pure Random | No structure | Similarity < 0.3, No detection |
| Same Nonce | r identical, s different | No key relationship detected |
| Cross-Curve | Different curves | No cross-curve correlation |

**If detected**: FALSE POSITIVE → Technique is broken

### Positive Controls (MUST Detect)

| Test | Ground Truth | Expected Outcome |
|------|--------------|------------------|
| PS3 Nonce Reuse | 50% r-value reuse | Detection ≥ 90% |
| Android Biased RNG | 2^32 entropy | Non-uniform detected |
| blockchain.info Weak RNG | Sequential correlation | Pattern detected |
| Injected Clustering | Tight geometric clusters | Clustering detected |

**If NOT detected**: FALSE NEGATIVE → Technique lacks sensitivity

### Signal Gradient Exploration

Instead of testing at fixed thresholds, **probe the parameter space**:

- **Binary approach**: "Test at 1% radius → PASS or FAIL"
- **Gradient approach**: "Probe at [0.1%, 0.5%, 1%, 2%, 5%, 10%, 20%] → Find where signal emerges (0.1%), plateaus, and vanishes (7.5%)"

**Key metrics**:
- Detection threshold (50% detection rate)
- High confidence threshold (90% detection rate)
- Gradient steepness (how sharply signal transitions)
- Signal-to-noise ratio
- Optimal parameter value

## Example: Testing Your Technique

```python
from falsification_framework import FalsificationFramework
from tests.test_random_baseline import PureRandomBaselineTest
from tests.test_known_vulnerable import KnownVulnerableTest, VulnerabilityType
from tests.test_injected_clustering import InjectedClusteringTest

class MyGeometricTechnique:
    """Your technique to test."""

    def analyze_signatures(self, signatures):
        """
        Analyze (r, s) signature tuples.

        Args:
            signatures: List of (r, s) tuples

        Returns:
            {
                'detected_structure': bool,
                'similarity_score': float (0.0-1.0),
                'p_value': float,
                'effect_size': float,
                'details': dict
            }
        """
        # Your analysis here
        # Examples: PCA, t-SNE, DBSCAN, lattice reduction, etc.
        pass

# Initialize framework
config = {
    'sample_size': 100,
    'alpha': 0.05,
    'power': 0.80,
    'iterations': 50
}

framework = FalsificationFramework(config)

# Register tests
framework.register_test(PureRandomBaselineTest(config))
framework.register_test(KnownVulnerableTest(config, VulnerabilityType.PS3_NONCE_REUSE))
framework.register_test(InjectedClusteringTest(config, num_clusters=4))

# Test your technique
technique = MyGeometricTechnique()
results = framework.run_all_tests(technique.analyze_signatures)

# Get verdict
verdict = framework.evaluate_technique(results, "My Technique")

print(f"Verdict: {verdict.verdict_type.value}")
print(f"FPR: {verdict.false_positive_rate:.1%}")
print(f"TPR: {verdict.true_positive_rate:.1%}")

if verdict.verdict_type == VerdictType.SUPPORTED:
    print("✅ Technique PASSES falsification - proceed to signal exploration")

    # Explore optimal parameters
    from signal_explorer import SignalExplorer
    explorer = SignalExplorer()

    gradient = explorer.explore_clustering_radius(
        technique.analyze_signatures,
        radius_factors=[0.001, 0.005, 0.01, 0.02, 0.05, 0.1],
        iterations=20
    )

    print(f"Optimal radius: {gradient.optimal_parameter:.3f}")
    print(f"Detection threshold: {gradient.detection_threshold:.3f}")
    explorer.visualize_gradient(gradient)
else:
    print(f"❌ Technique FALSIFIED: {verdict.verdict_type.value}")
    for rec in verdict.recommendations:
        print(f"  • {rec}")
```

## Known Vulnerabilities Database

Tests based on real-world bugs that caused actual cryptocurrency thefts:

### PS3 ECDSA Bug (2010)
- **Description**: Sony reused the same nonce for multiple firmware signatures
- **Impact**: CRITICAL - Private key recovery, PS3 jailbreak
- **Detection**: Duplicate r-values (trivial)
- **Ref**: fail0verflow (2010)

### Android SecureRandom (CVE-2013-4254)
- **Description**: Only 2^32 bits of entropy instead of 2^256 in ECDSA nonce generation
- **Impact**: CRITICAL - Bitcoin wallet thefts in 2013
- **Detection**: Non-uniform distribution, clustering in nonce space
- **Ref**: https://bitcoin.org/en/alert/2013-08-11-android

### blockchain.info Weak RNG (2014)
- **Description**: Sequential/correlated nonce generation from weak RNG
- **Impact**: HIGH - Predictable nonce sequence enabled private key recovery
- **Detection**: Sequential correlation in r-values
- **Ref**: Multiple wallet compromises in 2014

## Workflow

```
┌─────────────────────────────────────────────────────┐
│ 1. Develop Geometric Technique                      │
│    (PCA, t-SNE, UMAP, lattice, clustering, etc.)    │
└────────────────┬────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────┐
│ 2. Falsification Testing                            │
│    • Run negative controls (should NOT detect)      │
│    • Run positive controls (MUST detect)            │
│    • Calculate FPR, FNR, TPR, power                 │
└────────────────┬────────────────────────────────────┘
                 │
                 ▼
         ┌───────┴────────┐
         │  FALSIFIED?    │
         └───────┬────────┘
          Yes    │     No
           ▼     │      ▼
      ┌────────┐│   ┌──────────────────┐
      │ Reject ││   │ 3. Signal        │
      │ Discard││   │    Exploration   │
      └────────┘│   │                  │
                │   │ • Map gradients  │
                │   │ • Find boundaries│
                │   │ • Optimize params│
                │   └────────┬─────────┘
                │            │
                │            ▼
                │   ┌──────────────────┐
                │   │ 4. Insights      │
                │   │                  │
                │   │ • Where signal   │
                │   │   emerges        │
                │   │ • Optimal params │
                │   │ • Next questions │
                │   └────────┬─────────┘
                │            │
                │            ▼
                └───────────►│
                             ▼
                   ┌──────────────────┐
                   │ 5. Iterate       │
                   │                  │
                   │ Refine technique │
                   │ based on signal  │
                   └──────────────────┘
```

## Philosophy

### Traditional Science
1. Form hypothesis
2. Design experiment to test hypothesis
3. Confirm or reject
4. Publication bias toward positive results

### Self-Falsifying Approach
1. Assume technique is broken
2. Try as hard as possible to falsify it
3. Map where signal exists vs doesn't
4. Let gradients reveal next question
5. Only keep what survives rigorous testing

### Signal-Driven Research
- Don't force data into hypotheses
- **Probe the boundaries** to learn structure
- Signal strength informs next axiom
- Iterate until convergence on truth

## Outputs

### Falsification Testing
- `falsification_results/test_results.json` - All test results
- `falsification_results/verdict.json` - Statistical verdict
- Terminal output with pass/fail markers and recommendations

### Signal Exploration
- `signal_exploration/gradient_*.png` - 4-panel gradient visualizations
- `signal_exploration/signal_exploration.json` - All probe data and gradients
- `signal_exploration/insights.txt` - Human-readable insights

## Configuration

Edit `falsification_config.yaml` for global settings:

```yaml
statistical_thresholds:
  alpha: 0.05                      # Significance level
  power: 0.80                      # Minimum statistical power
  false_positive_rate_max: 0.05    # Maximum FPR (5%)
  true_positive_rate_min: 0.90     # Minimum TPR (90%)

test_generation:
  iterations_per_test: 50          # Iterations for each test
  sample_size: 100                 # Signatures per iteration
```

## Next Steps

Planned extensions:

1. **visualization_suite.py**: 3D projections (PCA, t-SNE, UMAP) of signature space
2. **iteration_engine.py**: Autonomous technique refinement loop
3. **statistical_evaluator.py**: Deeper statistical analysis, Bayesian inference
4. **Multi-dimensional exploration**: 2D/3D parameter space gradients
5. **Adaptive probing**: Use gradient info to decide where to probe next

## References

### Cryptographic Attacks
- **ECDSA Lattice Attacks**: Bleichenbacher (2000), Nguyen & Shparlinski (2002)
- **Hidden Number Problem**: Boneh & Venkatesan (1996)
- **LLL Algorithm**: Lenstra, Lenstra, Lovász (1982)

### Historical Vulnerabilities
- **PS3 ECDSA Bug**: fail0verflow (2010)
- **Android SecureRandom**: CVE-2013-4254
- **blockchain.info**: Various 2014 incidents

### Methodology
- **Falsificationism**: Karl Popper, "The Logic of Scientific Discovery" (1959)
- **Statistical Power**: Cohen (1988)
- **Signal Detection Theory**: Green & Swets (1966)

## License

Educational and research use only. Not for production cryptanalysis without explicit authorization.

---

**Core Principle**: *We don't prove techniques work. We try to break them. Only what survives deserves trust. Then we probe the boundaries to learn what's real.*
