# GSA Probe - Geometric Signature Analysis

**Efficient ECDSA signature analysis using complex-plane walk invariants + kNN LOOCV**

## Overview

GSA Probe analyzes ECDSA signatures (secp256k1) for potential weaknesses using geometric diagnostics:

- **Complex-plane walk invariants** (arc length, winding number, curvature variance)
- **kNN LOOCV classification** (k=3 with permutation testing, 499 iterations)
- **Cliff's Delta effect size** with bootstrap 95% CI
- **WHT spectrum analysis** (DC-less mean, 255 frequencies)
- **Hypercube Hamming weight distributions** (32 chunks × 9 weights)
- **Duplicate-R detection** (nonce reuse vulnerability)

### Key Features

✅ **Fast**: 2-5 min runtime on 4096 signatures (vs 50+ min for full permutation tests)
✅ **WASM-enabled**: Client-side browser analysis via WebAssembly
✅ **Falsification-first**: Statistical rigor with p-values ≤ 0.05, effect sizes
✅ **Public-key-only**: No private key operations required

## Quick Start

### CLI Usage

```bash
# Build release binary
cargo build --release

# Analyze signatures from file
./target/release/gsa_probe input.json

# Or from stdin
cat input.json | ./target/release/gsa_probe
```

### Browser Explorer

1. Build WASM package:
```bash
wasm-pack build --target web --features wasm
```

2. Serve the directory:
```bash
python3 -m http.server 8000
```

3. Open browser: `http://localhost:8000/explorer.html`

## Input Format

JSON with hex-encoded 32-byte signature components:

```json
{
  "signatures": [
    {
      "r": "0x89abcdef...",
      "s": "0x1234567...",
      "label": 0
    },
    {
      "r": "0xfedcba98...",
      "s": "0xabcdef01...",
      "label": 1
    }
  ]
}
```

**Labels** (optional):
- `0` = robust/secure implementation
- `1` = flawed/vulnerable implementation

Labels enable classification accuracy, separability, and effect size metrics.

## Output Structure

### Complex-Plane Invariants

16-point walk in complex plane (consecutive byte pairs → (x,y) ∈ [-1,1]²):

```json
"complex_invariants": {
  "r_arc_len_mean": 16.93,    // Total path length
  "r_wind_mean": -1.65,        // Winding number (÷ 2π)
  "r_curv_var": 3.36,          // Curvature variance
  "s_arc_len_mean": 16.97,
  "s_wind_mean": -1.94,
  "s_curv_var": 2.35
}
```

**Interpretation**:
- Healthy RNG: mean winding ≈ 0, high variance
- Biased RNG: tighter distributions, non-zero mean winding
- ⚠️ **Mirage note**: `near-valid ≠ close in k-space` — small geometric differences don't imply cryptographic weakness

### Classification (kNN LOOCV)

k=3 leave-one-out cross-validation on 3D chunk-sum lens:

```json
"classification": {
  "acc_r_bits": 0.67,      // R accuracy
  "p_r_bits": 0.023,       // Permutation p-value
  "acc_s_bits": 0.72,      // S accuracy
  "p_s_bits": 0.008        // Permutation p-value
}
```

**Interpretation**:
- High accuracy (>0.6) + low p-value (≤0.05) → detectable structure
- Null values if n < 5 signatures

### Effect Size (Cliff's Delta)

Non-parametric effect size for S arc length between label=0 and label=1:

```json
"cliffs_delta": {
  "delta": 0.42,           // Cliff's Δ ∈ [-1, 1]
  "ci_low": 0.28,          // Bootstrap 95% CI
  "ci_high": 0.56
}
```

**Thresholds**:
- |Δ| < 0.147: negligible
- |Δ| < 0.33: small
- |Δ| < 0.474: medium
- |Δ| ≥ 0.474: large

### Duplicate-R Detection

Critical vulnerability check:

```json
"dup_r_clusters": [5, 3, 2]  // Cluster sizes (if any)
```

**⚠️ CRITICAL**: Duplicate R values → nonce reuse → **private key recovery possible**

Known vulnerable implementations:
- PS3 ECDSA bug (fixed k=1)
- Android SecureRandom CVE-2013-4254 (tiny entropy pool)

### WHT Spectrum

DC-less mean spectrum (255 frequencies, dropping DC at idx=0):

```json
"wht_mean_r": [0.03, 0.03, ..., 0.59],  // Length 255
"wht_mean_s": [0.21, -0.28, ..., 1.15]
```

Order-banded energy analysis (Hamming weight of index):
- Order 1: `hw(i) = 1`
- Order 2: `hw(i) = 2`
- Order 3+: `hw(i) ≥ 3`

### Hypercube Histograms

Hamming weight distribution per 8-bit chunk (normalized probabilities):

```json
"hypercube_r": {
  "hist": [
    [0.0, 0.01, 0.05, 0.12, 0.20, 0.25, 0.18, 0.08, 0.01],  // Chunk 0
    // ... 31 more chunks
  ]
}
```

Each row: probabilities for weights 0, 1, 2, ..., 8 within that chunk.

## Use Cases

### 1. Detecting Known Vulnerabilities

```bash
# Analyze blockchain signatures for nonce reuse
./target/release/gsa_probe blockchain_sigs.json | jq '.dup_r_clusters'
```

### 2. RNG Quality Assessment

Check complex-plane invariants for bias:
- High mean winding (|μ| > 0.5) → potential bias
- Low curvature variance (σ² < 1.0) → reduced randomness

### 3. Implementation Comparison

Label signatures by implementation (0=OpenSSL, 1=custom) and check:
- Classification accuracy + p-values
- Cliff's Delta effect size
- W/B separability ratio

## Interpretation Guidelines

### Statistical Significance

- **p-value ≤ 0.05**: Statistically significant signal (⭐)
- **p-value ≤ 0.01**: Highly significant (⭐⭐)
- **p-value > 0.05**: Not significant (ns)

### Effect Size

Cliff's Delta quantifies **strength** of difference:
- Negligible: no practical concern
- Small: detectable but weak
- Medium/Large: strong signal, investigate further

### Separability

Within/Between ratio (requires labeled data):
- **< 1.0**: Good class separation
- **≈ 1.0**: Weak separation
- **> 1.0**: Classes overlap

### Mirage Warning

⚠️ **Near-valid signatures ≠ cryptographic weakness**

A "near-valid" signature (e.g., one bit flip away from valid) does NOT mean it's close in **nonce space (k)**. Geometric proximity in (r, s) space doesn't translate to cryptographic proximity.

**Fail-to-find interpretation**: These tools provide diagnostic signals for known weaknesses (nonce reuse, biased RNG, low entropy). Absence of signal does NOT prove security.

## Technical Details

### Complex-Plane Walk

Converts 32-byte signature component to 16 points in complex plane:

1. **Pair bytes**: `(byte[0], byte[1])` → `(x, y)`
2. **Normalize**: `x = (byte / 255) * 2 - 1` ∈ [-1, 1]
3. **Walk**: Connect 16 points sequentially

**Invariants**:
- **Arc length**: Σ√(dx² + dy²) — total path length
- **Winding number**: (Σ Δθ) / 2π — rotations about origin
- **Curvature variance**: Var(turning angles) — roughness of path

### kNN LOOCV

Leave-one-out cross-validation with k=3 nearest neighbors:

1. For each signature, remove it from training set
2. Find 3 nearest neighbors (Euclidean distance on 3D lens)
3. Predict label by majority vote
4. Compute accuracy across all predictions

**Permutation testing**: Shuffle labels 499 times, compute null distribution of accuracy.

### Cliff's Delta

Non-parametric effect size (robust to outliers):

```
Δ = (#{x > y} - #{x < y}) / (n_x * n_y)
```

Bootstrap 95% CI: resample with replacement 2000 times.

## Dependencies

- `serde` + `serde_json`: JSON I/O
- `rand`: Permutation tests, bootstrap
- `getrandom` (with "js" feature): WASM-compatible RNG
- `wasm-bindgen`: WebAssembly bindings
- `itertools`: Utility functions

## Performance

- **4096 signatures**: ~2-5 minutes (M1 Mac)
- **Parallelization**: Rayon not used (sequential permutation tests suffice for 499 iters)
- **Memory**: ~10-20 MB for typical workloads

## Architecture

```
gsa_probe/
├── src/
│   ├── main.rs          # CLI entry point
│   ├── lib.rs           # WASM bindings
│   └── analysis.rs      # Shared analysis logic
├── pkg/                 # WASM output (wasm-pack build)
├── explorer.html        # Browser UI
├── test_input.json      # Example input
└── Cargo.toml
```

## Limitations

1. **kNN requires n ≥ 5** for meaningful results (preferably n ≥ 20)
2. **Labels optional** but required for classification/effect size metrics
3. **Not a proof of security**: Diagnostic tool for known weaknesses only
4. **Complex-plane invariants**: Geometric diagnostics, not direct cryptanalysis

## License

MIT

## References

- **Falsification framework**: See `FALSIFICATION_FRAMEWORK.md` in parent repo
- **Signal exploration**: See `SIGNAL_EXPLORATION.md`
- **PS3 ECDSA bug**: [fail0verflow presentation](https://fahrplan.events.ccc.de/congress/2010/Fahrplan/attachments/1780_27c3_console_hacking_2010.pdf)
- **Android CVE-2013-4254**: Bitcoin wallet entropy failure
- **Cliff's Delta**: Romano et al., "Exploring methods for evaluating group differences" (2006)
