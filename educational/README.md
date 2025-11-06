# Educational ECDSA Geometric Analysis

This directory contains educational tools for learning about ECDSA signature geometry and cryptanalysis concepts.

## Contents

### geo.py - Simplified Geometric Cryptanalysis Engine

**Purpose**: Educational demonstration of geometric analysis techniques applied to ECDSA signatures.

**What it does:**
- Uses **simplified ECDSA** implementation (not production-grade cryptography)
- Demonstrates 6 different geometric analysis techniques
- Generates comprehensive visualizations showing signature patterns
- Performs statistical validation with confidence intervals
- Configuration-driven with sensible defaults

**Key Features:**
1. **Basic Coordinate Correlation** - Correlations between (r,s) coordinates
2. **Hyperspace Dimensional Mapping** - PCA-based dimensional analysis
3. **Orbital Trajectory Dynamics** - Signature sequences as orbital paths
4. **Curl and Rotation Field Analysis** - Local rotation field computation
5. **Geometric Invariant Preservation** - Topological invariants (winding number, curvature)
6. **Comprehensive Pattern Synthesis** - Weighted synthesis of all analyses

**Usage:**
```bash
python3 educational/geo.py
```

**Configuration:**
- Edit `config.yaml` to customize parameters
- Default output: `./outputs/geometric_analysis.png`
- Deterministic results using configurable base nonce

**Important Notes:**
- ⚠️ **Educational Only**: Uses simplified ECDSA, not production cryptography
- ⚠️ **Not for Security Assessment**: Real vulnerability detection uses `src/diagnostics/`
- ✓ **Reproducible**: Configurable seed ensures same results each run
- ✓ **Visualization Suite**: 12-panel comprehensive visualization

## Relationship to Production Tools

For **real ECDSA vulnerability detection**, use:

- **`src/diagnostics/secp256k1_analyzer.py`** - Production analyzer
  - Detects nonce reuse, biased RNG, implementation bugs
  - Works with actual secp256k1 signatures from Bitcoin, Ethereum, etc.
  - Rigorous statistical testing (KS test, chi-squared, entropy analysis)

- **`src/diagnostics/falsification.py`** - Falsification framework
  - Tests techniques against negative controls (random, same-nonce, cross-curve)
  - Positive controls for known vulnerabilities (PS3, Android CVE-2013-4254)
  - Statistical rigor: FPR ≤ 5%, TPR ≥ 90%, Power ≥ 80%

## Learning Path

1. **Start here**: Run `geo.py` to understand geometric concepts
2. **Understand validation**: Read about falsification framework in `FALSIFICATION_FRAMEWORK.md`
3. **Real analysis**: Use `src/diagnostics/secp256k1_analyzer.py` for actual signatures
4. **Advanced topics**: Explore signal gradients with `src/diagnostics/signal_explorer.py`

## Key Concepts Demonstrated

### Signature Geometry
- Signatures (r,s) as points in 2D space over finite field
- Geometric relationships between signatures from same key
- Orbital interpretation: radius, angle, angular velocity

### Statistical Analysis
- Correlation analysis between signature components
- Principal Component Analysis (PCA) for dimensionality reduction
- Confidence intervals and p-values
- Effect size measurements

### Topological Invariants
- Winding number (topological invariant measuring total rotation)
- Total curvature (integrated curvature along trajectory)
- Geometric moments (statistical distribution properties)
- Fourier descriptors (frequency domain shape analysis)

### Visualization Techniques
- Scatter plots: signature distributions
- Heatmaps: correlation matrices
- Trajectory plots: signature sequences as paths
- Radar charts: multi-dimensional pattern synthesis
- Phase space plots: dynamical system representation

## Configuration Example

```yaml
# config.yaml
output:
  directory: "./outputs"
  visualization_filename: "geometric_analysis.png"
  dpi: 300

analysis:
  dimensions: 8                       # Hyperspace dimensionality
  signature_sequence_length: 50       # Samples per key
  statistical_confidence: 0.95        # 95% confidence intervals
  correlation_threshold: 0.7          # Significance threshold

crypto:
  base_nonce: 0x1337BEEF             # Reproducible seed
  test_message: "GEOMETRIC_ANALYSIS_DEMO"

visualization:
  enabled: true
  figure_size: [20, 15]
```

## Output Interpretation

The visualization suite includes:

1. **Top Row**: Basic signature distributions and correlations
2. **Middle Rows**: Hyperspace PCA, orbital trajectories, curl fields
3. **Bottom Rows**: Geometric invariants, pattern synthesis, phase spaces

**Colors**: Each key pair has a distinct color throughout all plots

**Interpretation**:
- High correlations (> 0.7) suggest exploitable patterns
- Low correlations (< 0.3) suggest independent, secure signatures
- Clustering indicates predictable nonce generation
- Uniform distributions indicate secure random number generation

## Comparison with Production Tools

| Feature | geo.py (Educational) | secp256k1_analyzer.py (Production) |
|---------|---------------------|-----------------------------------|
| **Purpose** | Learn concepts | Detect vulnerabilities |
| **Cryptography** | Simplified ECDSA | Real secp256k1 |
| **Input** | Generated signatures | Real signatures (CSV) |
| **Tests** | 6 geometric analyses | 5 vulnerability tests |
| **Output** | Visualizations | Security report + viz |
| **Validation** | Basic statistics | Rigorous falsification |
| **Known Bugs** | Detects patterns | PS3, Android, blockchain.info |

## Further Reading

- **Main Framework**: `README_FRAMEWORK.md`
- **Falsification Testing**: `FALSIFICATION_FRAMEWORK.md`
- **Signal Exploration**: `SIGNAL_EXPLORATION.md`
- **Production Detector**: `GEOMETRIC_DETECTION_FRAMEWORK.md`

---

**Status**: Educational tools for learning ECDSA geometry concepts
**Not for**: Production security assessment, vulnerability disclosure
**For real analysis**: Use `src/diagnostics/secp256k1_analyzer.py`
