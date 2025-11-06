# Signal Exploration: Probing the Gradient

## Philosophy Shift

Rather than **binary pass/fail testing**, we explore the **gradient of signal strength**.

### Traditional Approach (Limiting)
```
Assumption: "Clusters with radius < 1% are detectable"
Test: Generate clusters at 1%
Result: PASS or FAIL
```

### Signal Exploration Approach (Expansive)
```
Question: "At WHAT radius does signal emerge? How sharp is the transition?"
Probe: Test at [0.1%, 0.5%, 1%, 2%, 5%, 10%, 20%]
Result: GRADIENT MAP showing:
  - Where signal emerges (detection threshold)
  - Where signal is strong (high confidence threshold)
  - How sharply signal changes (gradient steepness)
  - Optimal parameter for detection
```

## Key Insight

> **We hold assumptions, but we PROBE around them.**
> **Signal informs us of the next axiom.**

Instead of confirming/rejecting fixed hypotheses, we:
1. **Map the landscape** of detection sensitivity
2. **Find boundaries** where signal emerges/vanishes
3. **Measure gradients** to understand transitions
4. **Let data reveal** the next question to ask

## What Gets Explored

### 1. Clustering Radius
**Question**: At what cluster tightness does geometric structure become detectable?

**Probe points**: 0.1%, 0.5%, 1%, 2%, 5%, 10%, 20% of signature space

**Measurements**:
- Detection rate at each radius
- Similarity score progression
- P-value trajectory
- Effect size evolution

**Results** (from demo):
```
50% detection threshold: radius = 0.001 (0.1%)
90% detection threshold: radius = 0.075 (7.5%)
Gradient steepness: 4.000 (sharp transition)
Optimal parameter: 0.001 (tightest clustering)
```

**Interpretation**: Signal emerges sharply around 0.1% radius, plateaus quickly. This tells us the technique is sensitive to tight clustering but loses discrimination as clusters loosen.

### 2. Nonce Reuse Rate
**Question**: What's the MINIMUM reuse rate for vulnerability detection?

**Probe points**: 5%, 10%, 15%, 20%, 30%, 50%

**Results** (from demo):
```
50% detection threshold: 5% reuse
90% detection threshold: 5% reuse
Minimum detectable reuse: 5%
Gradient steepness: 0.000 (flat - always detected)
```

**Interpretation**: Even 5% nonce reuse is detected reliably (100%). The gradient is flat, meaning the technique doesn't degrade with lower reuse rates in this range. This suggests we should probe LOWER (1%, 2%) to find the true detection boundary.

**Next axiom**: "The technique can detect reuse rates as low as 5%. Let's probe 0.5% to 5% to find the actual limit."

## Signal Gradient Metrics

Each exploration produces:

### Detection Boundaries
- **50% threshold**: Where signal first emerges (coin-flip accuracy)
- **90% threshold**: Where signal is strong (high confidence)
- **Noise floor**: Baseline false positive rate

### Signal Quality
- **Signal-to-Noise Ratio (SNR)**: `max_detection / noise_floor`
  - SNR > 10: Excellent
  - SNR 5-10: Good
  - SNR 2-5: Moderate
  - SNR < 2: Poor

- **Gradient Steepness**: `max(Δdetection / Δparameter)`
  - \> 5.0: Very sharp transition (all-or-nothing)
  - 2.0-5.0: Sharp transition
  - 0.5-2.0: Moderate transition
  - < 0.5: Gradual transition (long tail)

### Optimal Parameter
The parameter value that maximizes detection rate. This is the **recommended setting** for the technique.

## Visualization

Each gradient exploration produces a 4-panel plot:

```
┌─────────────────────────┬─────────────────────────┐
│ Detection Rate          │ Similarity Score        │
│ (with thresholds)       │ (signal strength)       │
├─────────────────────────┼─────────────────────────┤
│ P-values                │ Effect Size             │
│ (statistical sig)       │ (Cohen's d)             │
└─────────────────────────┴─────────────────────────┘
```

Each plot shows:
- Parameter on X-axis
- Metric on Y-axis
- Threshold lines (50%, 90%, α=0.05, etc.)
- Boundary markers (where signal emerges)

## Usage

### Basic Exploration

```python
from signal_explorer import SignalExplorer

# Create explorer
explorer = SignalExplorer(output_dir="./my_exploration")

# Explore clustering radius
gradient = explorer.explore_clustering_radius(
    technique_analyzer=my_technique.analyze_signatures,
    radius_factors=[0.001, 0.005, 0.01, 0.02, 0.05, 0.1],
    sample_size=100,
    iterations=20
)

# Visualize
explorer.visualize_gradient(gradient)

# Get insights
print(f"Signal emerges at radius: {gradient.detection_threshold:.3f}")
print(f"Optimal radius: {gradient.optimal_parameter:.3f}")
print(f"SNR: {gradient.signal_to_noise_ratio:.2f}")
```

### Custom Parameter Exploration

```python
# Explore any parameter you want
def explore_custom_parameter(explorer, technique, param_values):
    probes = []

    for param_value in param_values:
        # Generate test data with this parameter
        test_data = generate_custom_test(param_value)

        # Analyze
        result = technique.analyze_signatures(test_data)

        # Record probe
        probes.append(SignalProbe(
            parameter_name="my_parameter",
            parameter_value=param_value,
            similarity_score=result['similarity_score'],
            detection_rate=result['detected_structure'],
            # ... etc
        ))

    return probes
```

## Example Explorations

### 1. Cross-Curve Parameter Similarity
**Question**: At what bit-similarity between curve parameters does cross-curve signal emerge?

**Probe**: Vary curves from 0% to 50% bit similarity

**Expected finding**: Signal should remain LOW (no correlation) across all similarities, confirming curves are independent.

### 2. Lattice Reduction Dimensions
**Question**: At what dimensionality does lattice reduction start detecting nonce bias?

**Probe**: Test 2D, 4D, 8D, 16D, 32D lattices

**Expected finding**: Detection improves with dimension, but plateaus. Find the optimal dimension for cost/benefit.

### 3. Temporal Correlation Window
**Question**: How far apart can correlated signatures be before signal is lost?

**Probe**: Inject correlation at gaps of 1, 10, 100, 1000 signatures

**Expected finding**: Signal decays with distance. Find the maximum gap for detection.

### 4. Noise Injection Tolerance
**Question**: How much random noise can be added before signal is buried?

**Probe**: Add 0%, 10%, 20%, 50%, 80% noise to vulnerable signatures

**Expected finding**: Detection degrades linearly or exponentially. Find the noise tolerance threshold.

## Insights Feed Forward

Signal exploration produces **actionable insights** that inform the next round:

### Example Loop

**Iteration 1**: "Test if clustering radius < 1% is detectable"
- Result: 100% detection at 0.1%, 80% at 10%
- **Next question**: "Where between 1% and 10% does it drop below 90%?"

**Iteration 2**: "Probe 1%, 2%, 4%, 6%, 8%, 10%"
- Result: Drops at 7.5%
- **Next question**: "Is the gradient smooth or stepped?"

**Iteration 3**: "Probe 7.0%, 7.2%, 7.4%, 7.6%, 7.8%, 8.0%"
- Result: Sharp drop between 7.4% and 7.6%
- **Axiom discovered**: "Detection threshold is 7.5% ± 0.1%"

**Iteration 4**: "Why does it drop sharply there? Test mathematical relationship to curve parameters"
- Result: 7.5% corresponds to 1/13.3 of curve order
- **New hypothesis**: "Detection tied to specific fraction of order"

This is **signal-driven research** rather than hypothesis confirmation.

## JSON Output

All probes are saved to `signal_exploration.json`:

```json
{
  "probes": [
    {
      "parameter_name": "cluster_radius_factor",
      "parameter_value": 0.001,
      "similarity_score": 0.510,
      "detection_rate": 1.0,
      "p_value": 0.490,
      "effect_size": 1.020,
      "sample_size": 500,
      "test_category": "positive_control",
      "expected_detection": true
    },
    ...
  ],
  "gradients": [
    {
      "parameter_name": "cluster_radius_factor",
      "detection_threshold": 0.001,
      "high_confidence_threshold": 0.075,
      "signal_to_noise_ratio": 1.25,
      "gradient_steepness": 4.0,
      "optimal_parameter": 0.001
    }
  ]
}
```

This enables:
- Reproducible research
- Comparison across techniques
- Meta-analysis of signal landscapes
- Automated insight generation

## Integration with Falsification Framework

Signal exploration complements the falsification framework:

### Falsification Framework
- **Goal**: Determine if technique is valid (passes statistical rigor)
- **Output**: FALSIFIED / SUPPORTED verdict
- **Binary**: Yes/No on whether technique meets standards

### Signal Explorer
- **Goal**: Map the landscape of technique sensitivity
- **Output**: Gradient maps, boundary locations, optimal parameters
- **Continuous**: Full spectrum of performance across parameter space

**Combined workflow**:
1. Use falsification framework to validate technique meets minimum standards
2. If supported, use signal explorer to find optimal operating parameters
3. Use gradient insights to refine technique
4. Re-test with falsification framework
5. Iterate until signal is maximized

## Future Extensions

### Automated Boundary Refinement
Instead of fixed probe points, use binary search or Bayesian optimization to efficiently find exact boundary locations.

### Multi-Dimensional Exploration
Explore 2D or 3D parameter spaces:
- Radius × Number of clusters
- Reuse rate × Signature count
- Dimension × Correlation strength

### Adaptive Probing
Let the algorithm decide where to probe next based on gradient steepness and uncertainty.

### Signal Decomposition
Break down detection into components (geometric, statistical, information-theoretic) and explore each independently.

---

**Core principle**: Let the data tell us where the signal lives. Don't force data into our assumptions. **Probe, measure, learn, iterate.**
