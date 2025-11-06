# Self-Falsifying Geometric Cryptanalysis Framework

## Overview

This framework implements a **self-falsifying research methodology** for geometric cryptanalysis techniques. Instead of cherry-picking examples that work, it systematically tries to **break our own assumptions** using rigorous statistical testing.

### Philosophy

> "Assume everything is broken until proven otherwise"

We **steel-man** geometric analysis methods (assume they CAN work), then subject them to batteries of falsification tests. Only techniques that survive rigorous testing are considered valid.

## Core Concepts

### 1. Negative Controls (Should NOT detect structure)

Tests where there is provably NO exploitable pattern:

- **Pure Random Baseline**: Uniformly random (r, s) values
- **Same Nonce, Different Keys**: Identical r-values from different private keys
- **Cross-Curve Comparison**: Signatures from different elliptic curves (secp256k1 vs secp256r1 vs Ed25519)

**Expected outcome**: Similarity score < 0.3, no detection

If methods detect patterns here, it's a **false positive** (the method is broken).

### 2. Positive Controls (MUST detect structure)

Tests with KNOWN vulnerabilities that have caused real-world thefts:

- **PS3 ECDSA Bug (2010)**: Fixed nonce reuse (50% of signatures)
- **Android SecureRandom (CVE-2013-4254)**: Only 2^32 bits of entropy
- **blockchain.info Weak RNG (2014)**: Sequential correlation
- **Injected Clustering**: Artificially tight geometric clusters

**Expected outcome**: Detection rate ≥ 90%

If methods fail to detect these, they lack sensitivity (the method is broken).

### 3. Statistical Rigor

- **False Positive Rate (FPR)**: Must be ≤ 5%
- **True Positive Rate (TPR)**: Must be ≥ 90%
- **Statistical Power**: Must be ≥ 80%
- **Effect Size**: Cohen's d ≥ 0.5

## Architecture

```
falsification_framework.py          # Core classes and verdict system
├── VerdictType                     # Enum: FALSIFIED, SUPPORTED, etc.
├── TestResult                      # Single test result with metrics
├── FalsificationVerdict            # Statistical verdict on technique
├── FalsificationTest               # Abstract base class for tests
└── FalsificationFramework          # Main test orchestration

tests/
├── test_random_baseline.py         # Negative control: pure noise
├── test_same_nonce.py              # Negative control: nonce reuse artifact
├── test_cross_curve.py             # Negative control: curve independence
├── test_known_vulnerable.py        # Positive control: real vulnerabilities
└── test_injected_clustering.py     # Positive control: geometric clusters

run_falsification_demo.py           # End-to-end demonstration
falsification_config.yaml           # Configuration file
```

## Quick Start

### Run the Complete Demo

```bash
python3 run_falsification_demo.py
```

This demonstrates:
1. Registering 6 falsification tests
2. Running a dummy technique through all tests
3. Calculating FPR, FNR, TPR, statistical power
4. Getting a verdict (FALSIFIED, SUPPORTED, etc.)

### Run Individual Tests

Each test can be run standalone:

```bash
python3 tests/test_random_baseline.py
python3 tests/test_known_vulnerable.py
python3 tests/test_injected_clustering.py
```

## Creating Your Own Technique

To test a new geometric analysis technique:

```python
from falsification_framework import FalsificationFramework
from tests.test_random_baseline import PureRandomBaselineTest
# ... import other tests

class MyGeometricTechnique:
    """Your technique to be tested."""

    def analyze_signatures(self, signatures):
        """
        Analyze a set of (r, s) signature tuples.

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
        pass

# Initialize framework
framework = FalsificationFramework()

# Register tests
framework.register_test(PureRandomBaselineTest(config))
framework.register_test(KnownVulnerableTest(config, VulnerabilityType.PS3_NONCE_REUSE))
# ... register more tests

# Test your technique
technique = MyGeometricTechnique()
results = framework.run_all_tests(technique.analyze_signatures)

# Get verdict
verdict = framework.evaluate_technique(results, "My Technique")
print(f"Verdict: {verdict.verdict_type.value}")
print(f"FPR: {verdict.false_positive_rate:.1%}")
print(f"TPR: {verdict.true_positive_rate:.1%}")
```

## Test Categories

### Negative Controls

| Test | What It Tests | Expected Outcome |
|------|---------------|------------------|
| `test_random_baseline.py` | Pure cryptographic random noise | NO structure detected |
| `test_same_nonce.py` | Same k, different keys | NO structure detected |
| `test_cross_curve.py` | Different elliptic curves | NO structure detected |

**Failure mode**: High false positive rate indicates the method is detecting spurious patterns.

### Positive Controls

| Test | What It Tests | Expected Outcome |
|------|---------------|------------------|
| `test_known_vulnerable.py` | PS3 nonce reuse | Structure DETECTED |
| `test_known_vulnerable.py` | Android biased RNG | Structure DETECTED |
| `test_known_vulnerable.py` | Small nonce space | Structure DETECTED |
| `test_injected_clustering.py` | Artificial clusters | Structure DETECTED |

**Failure mode**: High false negative rate indicates the method lacks sensitivity.

## Verdict Types

The framework produces one of five verdicts:

1. **✅ SUPPORTED**: Passes all falsification tests
   - FPR ≤ 5%
   - TPR ≥ 90%
   - Power ≥ 80%

2. **❌ FALSIFIED**: High false positive rate
   - Detects patterns in random noise
   - Method is fundamentally broken

3. **⚡ UNDERPOWERED**: Test lacks statistical power
   - Sample size too small
   - Need more test iterations

4. **📉 WEAK_EFFECT**: Effect size too small
   - Patterns exist but too weak to be useful
   - Not practically exploitable

5. **❓ INCONCLUSIVE**: Insufficient data
   - Need more tests or iterations

## Configuration

Edit `falsification_config.yaml` to customize:

```yaml
statistical_thresholds:
  alpha: 0.05                      # Significance level
  power: 0.80                      # Minimum statistical power
  effect_size_min: 0.5             # Minimum Cohen's d
  false_positive_rate_max: 0.05    # Maximum FPR (5%)
  true_positive_rate_min: 0.90     # Minimum TPR (90%)

test_generation:
  iterations_per_test: 50          # Number of test iterations
  sample_size: 100                 # Signatures per test

output:
  directory: "./falsification_results"
  generate_report: true
  save_plots: true
```

## Example Results

From `run_falsification_demo.py`:

```
FALSIFICATION VERDICT
======================================================================

❌ Hypothesis falsified (high false positive rate)

STATISTICAL SUMMARY:
  False Positive Rate: 46.7% (max: 5%)
  False Negative Rate: 42.7%
  True Positive Rate:  57.3% (min: 90%)
  Statistical Power:   57.3% (min: 80%)

CRITERIA:
  ✗ False Positive Rate ≤ 5%
  ✗ True Positive Rate ≥ 90%
  ✗ Statistical Power ≥ 80%

DETAILED BREAKDOWN:
  Total tests: 300
  True positives: 86
  False positives: 70
  True negatives: 80
  False negatives: 64
```

This verdict tells us:
- The dummy technique is **falsified**
- It has a 46.7% false positive rate (way above the 5% threshold)
- It only detects 57.3% of known vulnerabilities (below the 90% threshold)
- **Conclusion**: This technique cannot be trusted

## Known Vulnerabilities Database

The framework tests against real vulnerabilities:

### PS3 ECDSA Bug (2010)
- **Impact**: CRITICAL - Private key recovery
- **Pattern**: Fixed nonce reuse
- **Detection**: Duplicate r-values

### Android SecureRandom (CVE-2013-4254)
- **Impact**: CRITICAL - Bitcoin wallet thefts
- **Pattern**: Only 2^32 entropy instead of 2^256
- **Detection**: Non-uniform distribution, clustering

### blockchain.info Weak RNG (2014)
- **Impact**: HIGH - Predictable nonce sequence
- **Pattern**: Sequential correlation
- **Detection**: Sequential patterns in r-values

## Future Extensions

Planned additions:

1. **Statistical Evaluator** (`statistical_evaluator.py`)
   - Deeper statistical analysis
   - Power analysis and sample size calculation
   - Bayesian inference

2. **Visualization Suite** (`visualization_suite.py`)
   - 3D projections (PCA, t-SNE, UMAP)
   - Interactive plots
   - Cluster visualization

3. **Iteration Engine** (`iteration_engine.py`)
   - Autonomous technique refinement
   - Hyperparameter optimization
   - Adaptive test generation

## References

- **ECDSA Lattice Attacks**: Bleichenbacher (2000), Nguyen & Shparlinski (2002)
- **PS3 Bug**: fail0verflow (2010)
- **Android Bug**: CVE-2013-4254
- **Falsification Framework**: Popper's philosophy of science

## License

Educational and research use only. Not for production cryptanalysis without explicit authorization.

---

**Remember**: The goal is not to prove techniques work. The goal is to **try as hard as possible to break them**. Only techniques that survive deserve trust.
