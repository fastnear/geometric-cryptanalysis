# Spherical Harmonics Leakage Detection - Technical Specification

**Version:** 1.1.0
**Date:** 2025-11-01
**Status:** Production

---

## Table of Contents

1. [Overview](#overview)
2. [Mathematical Foundation](#mathematical-foundation)
3. [Byte-to-Sphere Warps](#byte-to-sphere-warps)
4. [Coefficient Estimation](#coefficient-estimation)
5. [Leakage Score](#leakage-score)
6. [Implementation Details](#implementation-details)
7. [Test Vectors](#test-vectors)
8. [Falsification Criteria](#falsification-criteria)
9. [References](#references)

---

## Overview

### Purpose

Detect geometric anisotropy in ECDSA signature byte distributions using spherical harmonic decomposition. This technique identifies non-uniform distributions that may indicate RNG vulnerabilities, even when standard statistical tests pass.

### Key Innovation

By mapping signature bytes to directions on the unit sphere S² and decomposing into spherical harmonics, we can detect:
- **Low-frequency structure** (dipole/quadrupole bias)
- **High-frequency patterns** (periodic byte structure)
- **Geometric singularities** (concentrated hotspots)

All analysis is **public-key-only** – no private keys are used or required.

### Integration

- **Rust/WASM core** (`sigviz_core/src/spherical_harmonics.rs`)
- **JavaScript module** (`sph_leakage.js`) - Enhanced browser/Node module with null calibration
- **JavaScript CLI** (`sph_cli.mjs`) - Lightweight CLI for quick metrics
- **JavaScript probe** (`spherical_harmonics_probe.mjs`) - Full hypothesis testing
- **Web visualization** (`web_app/index.html`)
- **Python falsification** (planned: `tests/test_sh_*.py`)

---

## Mathematical Foundation

### Spherical Harmonics

Real spherical harmonics Y_l^m(θ, φ) form a complete orthonormal basis for functions on the unit sphere S².

#### Definition

For degree `l ≥ 0` and order `m ∈ [-l, l]`:

```
Y_l^m(θ, φ) = K_lm · P_l^|m|(cos θ) · Φ_m(φ)
```

Where:
- **K_lm** = normalization constant = `√[(2l+1)/(4π) · (l-|m|)!/(l+|m|)!]`
- **P_l^m(x)** = Associated Legendre polynomial
- **Φ_m(φ)** = angular function:
  - For m > 0: `√2 · cos(mφ)`
  - For m < 0: `√2 · sin(|m|φ)`
  - For m = 0: `1`

#### Orthonormality

```
∫∫ Y_l^m(θ,φ) Y_{l'}^{m'}(θ,φ) sin(θ) dθ dφ = δ_{ll'} δ_{mm'}
```

### Associated Legendre Polynomials

P_l^m(x) computed via stable three-term recurrence:

#### Base Cases

```
P_m^m(x) = (-1)^m (2m-1)!! (1-x²)^(m/2)
P_{m+1}^m(x) = x (2m+1) P_m^m(x)
```

#### Recurrence Relation

```
(l+1) P_{l+1}^m(x) = (2l+1) x P_l^m(x) - (l+m) P_{l-1}^m(x)
```

This is numerically stable for |x| ≤ 1 and avoids catastrophic cancellation.

### Coefficient Flattening

Coefficients a_{lm} are stored in a flat array using the index mapping:

```
index(l, m) = l² + l + m
```

Total coefficients for L_max: `(L_max + 1)²`

---

## Byte-to-Sphere Warps

Four distinct mappings from signature bytes to unit sphere directions:

### 1. xyz3 Warp

**Chunk size:** 3 bytes
**Algorithm:**
```
bytes[i:i+3] → (x, y, z) ∈ [-1, 1]³
x = 2·(bytes[i]/255) - 1
y = 2·(bytes[i+1]/255) - 1
z = 2·(bytes[i+2]/255) - 1
normalize → (x/r, y/r, z/r) where r = √(x²+y²+z²)
```

**Spherical coords:**
```
θ = arccos(z/r) ∈ [0, π]
φ = atan2(y, x) ∈ [0, 2π)
```

**Use case:** Simple, direct mapping. Good for detecting coarse structure.

### 2. hopf4 Warp

**Chunk size:** 4 bytes
**Algorithm:** Hopf fibration S³ → S²

```
bytes[i:i+4] → (a_r, a_i, b_r, b_i) ∈ [-1, 1]⁴
Treat as complex numbers: a = a_r + i·a_i, b = b_r + i·b_i

Hopf map:
  x = 2·Re(a·b*) / (|a|² + |b|²)
  y = 2·Im(a·b*) / (|a|² + |b|²)
  z = (|a|² - |b|²) / (|a|² + |b|²)
```

**Properties:**
- Already normalized (|x|² + |y|² + |z|² = 1 by construction)
- Exposes phase relationships between byte pairs
- Sensitive to correlations in 4-byte windows

**Use case:** Detects phase-like structure, correlations between adjacent bytes.

### 3. hadamard4 Warp

**Chunk size:** 4 bytes
**Algorithm:** 4-point Hadamard transform + Hopf map

```
bytes[i:i+4] → (t0, t1, t2, t3) ∈ [-1, 1]⁴

H4 transform:
  a = (t0 + t1 + t2 + t3) / 2
  b = (t0 - t1 + t2 - t3) / 2
  c = (t0 + t1 - t2 - t3) / 2
  d = (t0 - t1 - t2 + t3) / 2

Then apply Hopf map on (a+ib, c+id)
```

**Properties:**
- Pre-whitens byte structure via Walsh-Hadamard transform
- Decorrelates local byte dependencies
- Most sensitive to global periodic patterns

**Use case:** Detects periodic structure, LFSR artifacts, after removing local correlations.

### 4. quat4 Warp

**Chunk size:** 4 bytes
**Algorithm:** Unit quaternion rotation

```
bytes[i:i+4] → (w, x, y, z) ∈ [-1, 1]⁴
w = 2·(bytes[i]/255) - 1
x = 2·(bytes[i+1]/255) - 1
y = 2·(bytes[i+2]/255) - 1
z = 2·(bytes[i+3]/255) - 1

Normalize to unit quaternion: q = (w,x,y,z) / ||(w,x,y,z)||

Rotate ẑ = (0,0,1) by quaternion q:
  v' = q * (0,0,1) * q⁻¹

Result (using quaternion conjugate q⁻¹ = (w,-x,-y,-z)):
  x' = 2·(x·z + w·y)
  y' = 2·(y·z - w·x)
  z' = 1 - 2·(x² + y²)
```

**Properties:**
- Directly normalized (already on S² by construction)
- Exposes quaternion-like structure in 4-byte windows
- Alternative to Hopf fibration with simpler geometric interpretation
- Sensitive to rotational patterns in byte sequences

**Use case:** Detects rotational symmetry, quaternion-structured RNGs, geometric biases.

### Warp Selection Heuristic

| Pattern Type | Recommended Warp | Reason |
|--------------|------------------|--------|
| Coarse bias (e.g., z-axis concentration) | xyz3 | Direct geometric mapping |
| Byte correlations (e.g., adjacent bytes linked) | hopf4 | Phase sensitivity |
| Periodic structure (e.g., LFSR output) | hadamard4 | Decorrelation + global view |
| Rotational patterns, quaternion structure | quat4 | Quaternion rotation sensitivity |
| Unknown / general screening | **all four** | Cross-validation |

---

## Coefficient Estimation

### Sample Average Estimator

Given N directions {(θ_i, φ_i)} from warped bytes:

```
a_{lm} ≈ (1/N) Σ_{i=1}^N Y_l^m(θ_i, φ_i)
```

**Properties:**
- Unbiased for large N
- Variance scales as O(1/N)
- Requires L_max << √N for stable estimates

### Per-Degree Power

```
C_l = (1/(2l+1)) Σ_{m=-l}^l a_{lm}²
```

**Interpretation:**
- C_0 = monopole (mean)
- C_1 = dipole (directional bias)
- C_2 = quadrupole (equatorial vs. polar bias)
- C_l for l > 2 = higher-order structure

---

## Leakage Score

### Bias-Corrected Formula

```
Leakage = Σ_{l=1}^{L_max} max(0, C_l - noise) / Σ_{l=0}^{L_max} C_l
```

Where `noise = 1/(4πN)` is the expected power per mode for uniform distribution.

### Interpretation

| Leakage Score | Interpretation | Action |
|---------------|----------------|--------|
| 0.00 - 0.02 | Highly uniform (cryptographically random) | PASS |
| 0.02 - 0.05 | Minor anisotropy (acceptable) | PASS |
| 0.05 - 0.10 | Moderate structure (investigate) | WARN |
| > 0.10 | Strong anisotropy (likely vulnerable) | FAIL |

### Additional Metrics

1. **Entropy over degrees:**
   ```
   H = -Σ_{l=1}^{L_max} p_l log(p_l)
   where p_l = C_l / Σ C_l
   ```
   - High entropy (> 2.0): Power spread across many degrees (random)
   - Low entropy (< 1.5): Power concentrated in few degrees (structured)

2. **Dipole axis:**
   Extract dominant direction from l=1 coefficients
   - For random: axis should wander unpredictably
   - For biased: axis should be stable across cohorts

3. **Singularity count:**
   Number of local maxima in reconstructed field above contrast threshold
   - Random: few singularities (< 5 per signature)
   - Vulnerable: many concentrated hotspots (> 10)

---

## Null Calibration

### Purpose

Establish statistical significance by comparing observed leakage against a null distribution generated from randomized signatures.

### Bootstrap Methodology

Given N signatures, generate null distribution via:

1. **Randomization modes:**
   - **shuffle:** Byte shuffling within concatenated (r,s)
   - **xormask:** XOR with random mask

2. **Procedure:**
   ```
   For t = 1 to T trials:
     1. Generate random seed s_t
     2. Randomize each signature: (r,s) → (r',s') via shuffle/xormask
     3. Compute leakage score L_t

   Null distribution: {L_1, ..., L_T}
   Mean: μ = (1/T) Σ L_t
   Std: σ = sqrt((1/(T-1)) Σ (L_t - μ)²)
   ```

3. **Statistical test:**
   ```
   Observed leakage: L_obs
   Z-score: z = (L_obs - μ) / σ
   P-value (two-sided): p = 2·(1 - Φ(|z|))
   where Φ = standard normal CDF
   ```

### Interpretation

| P-value | Interpretation | Action |
|---------|----------------|--------|
| < 0.01 | FAIL (significant anisotropy) | Reject uniformity hypothesis |
| 0.01 - 0.05 | WARN (marginal anisotropy) | Investigate further |
| ≥ 0.05 | PASS (consistent with random) | Accept uniformity |

### Implementation

**JavaScript** (`sph_leakage.js`):
```javascript
const nul = nullCalibrate(signatures, {
  Lmax: 6,
  warp: 'hopf4',
  trials: 200,
  mode: 'shuffle'  // or 'xormask'
});

// nul = { mean, std, trials, samples: [...] }
const z = (observedLeakage - nul.mean) / nul.std;
const p = 2 * (1 - normalCDF(Math.abs(z)));
```

**CLI** (`sph_cli.mjs`):
```bash
node sph_cli.mjs --input sigs.json --null 200
# Output includes: { null: { z_score, p_value, interpretation } }
```

### Recommendations

- **Minimum trials:** 100 (adequate for p < 0.05)
- **Recommended trials:** 200-500 (stable p-value estimates)
- **High precision:** 1000+ trials (research-grade)

**Trade-off:** More trials = better p-value stability, but slower execution (linear cost).

---

## Peak Classification

### Enhanced Singularity Detection

Beyond simple local maxima, classify peaks using discrete Laplacian:

### Discrete Laplacian

For reconstructed field f(θ, φ) on grid:

```
Laplacian at (i,j):
  Δf = f(i-1,j) + f(i+1,j) + f(i,j-1) + f(i,j+1) - 4·f(i,j)

Peak type:
  Δf < 0 → Local maximum (hotspot)
  Δf > 0 → Local minimum (coldspot)
  Δf ≈ 0 → Saddle point
```

### Peak Properties

Each peak includes:
- **(θ, φ):** Spherical coordinates
- **value:** Field intensity at peak
- **contrast:** Peak height / median field
- **type:** 'max', 'min', or 'saddle' (via Laplacian sign)

### Classification Threshold

```
Peak candidate if:
  1. value > median(field) + threshold
  2. |Δf| > noise_floor
```

**Typical threshold:** 2× median for hotspot detection

### Use Cases

1. **Vulnerability detection:**
   - Many maxima (> 10) → concentrated structure
   - High contrast (> 3.0) → strong singularities

2. **Artifact identification:**
   - Saddle points indicate directional bias transitions
   - Minima show avoided regions (implementation artifacts)

### Implementation

**JavaScript** (`sph_leakage.js`):
```javascript
const rec = reconstructField(coefficients, Lmax, nTheta, nPhi);
// rec.peaks = [{theta, phi, value, contrast, type}, ...]

// Filter to top hotspots
const hotspots = rec.peaks
  .filter(p => p.type === 'max' && p.contrast > 2.5)
  .slice(0, 32);
```

**CLI** (`sph_cli.mjs`):
```bash
node sph_cli.mjs --input sigs.json --peaks --grid 48x96
# Output includes: { peaks: [...] }  (top 32)
```

---

## Implementation Details

### Rust Implementation

**File:** `sigviz_core/src/spherical_harmonics.rs`

**Key functions:**
- `associated_legendre(l, m, x)` - Stable recurrence
- `spherical_harmonic_real(l, m, theta, phi)` - Real Y_l^m
- `apply_warp(bytes, warp_type)` - Byte-to-sphere mapping
- `estimate_coefficients(directions, lmax)` - Coefficient estimation
- `degree_powers(coeffs, lmax)` - Per-degree power
- `leakage_score(powers, n_samples)` - Bias-corrected leakage

**Exports to WASM:**
```rust
pub fn sh_leakage_score_hex(bytes_hex: &str, lmax: u32, warp: &str) -> f64
pub fn sh_degree_powers_hex(bytes_hex: &str, lmax: u32, warp: &str) -> Vec<f64>
pub fn sh_coefficients_hex(bytes_hex: &str, lmax: u32, warp: &str) -> Vec<f64>
pub fn sh_entropy_hex(bytes_hex: &str, lmax: u32, warp: &str) -> f64
pub fn sh_dipole_axis_hex(bytes_hex: &str, warp: &str) -> Vec<f64>
pub fn sh_reconstruct_field_hex(...) -> JsValue
pub fn sh_singularities_hex(...) -> JsValue
```

### JavaScript Implementation

Three complementary tools:

#### 1. sph_leakage.js (Enhanced Module)

**Purpose:** Browser/Node.js module with null calibration and peak classification

**Features:**
- All 4 warps (xyz3, hopf4, hadamard4, quat4)
- Null calibration via bootstrap (shuffle/xormask)
- Enhanced peak detection with Laplacian classification
- UMD pattern (works in browser and Node.js)
- No external dependencies

**Usage:**
```javascript
// Node.js
const { computeLeakage, nullCalibrate, reconstructField } = require('./sph_leakage.js');

const lens = computeLeakage(signatures, { Lmax: 8, warp: 'quat4' });
const nul = nullCalibrate(signatures, { trials: 200 });
const rec = reconstructField(lens.coefficients, 8, 48, 96);
```

#### 2. sph_cli.mjs (Lightweight CLI)

**Purpose:** Quick metrics + peaks analysis without full hypothesis testing

**Usage:**
```bash
# Basic analysis
node sph_cli.mjs --input sigs.json --Lmax 12 --warp quat4

# With peak detection
node sph_cli.mjs --input sigs.json --peaks --grid 64x128

# With null calibration (statistical significance)
node sph_cli.mjs --input sigs.json --null 500

# All features
node sph_cli.mjs --input sigs.json --Lmax 12 --warp quat4 --peaks --null 200
```

**Output:** JSON with `{metadata, metrics, peaks?, null?}`

**Exit codes:**
- 0 = PASS (p ≥ 0.05 or no null test)
- 1 = FAIL (p < 0.05)

#### 3. spherical_harmonics_probe.mjs (Full Hypothesis Testing)

**Purpose:** Complete falsification framework with 5 hypotheses (H7-H11)

**Usage:**
```bash
node spherical_harmonics_probe.mjs \
  --in signatures.csv \
  --lmax 12 \
  --warp hopf4 \
  --out report.json
```

**Output:** JSON report with 5 hypothesis verdicts (H7-H11)

**All tools:** Pure JS, no external dependencies, cross-validated with Rust

### Performance

| Dataset Size | L_max | Warp | Processing Time | Memory |
|--------------|-------|------|-----------------|--------|
| 100 sigs | 12 | hopf4 | ~50ms (Rust), ~200ms (JS) | < 1MB |
| 1000 sigs | 12 | hopf4 | ~400ms (Rust), ~1.8s (JS) | < 5MB |
| 10000 sigs | 12 | hopf4 | ~3.5s (Rust), ~18s (JS) | < 50MB |

**Recommendations:**
- Use Rust/WASM for interactive web tools
- Use JavaScript for CLI batch processing (acceptable for < 5000 sigs)
- For > 10000 sigs, consider parallel processing or sampling

---

## Test Vectors

### Test Vector 1: All-Zero Bytes

**Input:** 32 bytes of `0x00`

**Warp:** xyz3

**Expected output:**
- All directions map to (-1, -1, -1) → same (θ, φ)
- Leakage score: **~1.0** (maximum concentration)
- Dipole axis: stable
- Verdict: **FAIL** (not random)

### Test Vector 2: Sequential Bytes

**Input:** bytes = [0, 1, 2, 3, ..., 31]

**Warp:** hopf4

**Expected output:**
- Directions should form smooth progression
- Leakage score: **0.3 - 0.5** (moderate structure)
- Verdict: **FAIL** (structured)

### Test Vector 3: Cryptographically Random

**Input:** 32 bytes from `crypto.getRandomValues()`

**Warp:** all four (xyz3, hopf4, hadamard4, quat4)

**Expected output:**
- Leakage score: **< 0.05** for all warps
- Entropy: **> 2.0**
- Singularities: **< 5**
- Verdict: **PASS** (random)

### Test Vector 4: quat4 Specific Test

**Input:** bytes = [127, 0, 0, 255, 255, 127, 0, 0, 0, 255, 127, 0, 0, 0, 255, 127]

**Warp:** quat4

**Expected directions (first 4 quaternions):**
```
Quaternion 1: (127, 0, 0, 255)/255 → normalized q₁
  Rotates ẑ → (θ₁, φ₁)

Quaternion 2: (255, 127, 0, 0)/255 → normalized q₂
  Rotates ẑ → (θ₂, φ₂)

Quaternion 3: (0, 255, 127, 0)/255 → normalized q₃
  Rotates ẑ → (θ₃, φ₃)

Quaternion 4: (0, 0, 255, 127)/255 → normalized q₄
  Rotates ẑ → (θ₄, φ₄)
```

**Purpose:** Cross-validation between Rust and JavaScript implementations

**Expected behavior:**
- All 4 directions should be distinct (not clustered)
- Leakage score: **0.2 - 0.4** (moderate structure due to pattern)
- Verdict: **WARN** or **FAIL** (structured input)

### Cross-Language Validation

**Requirement:** Rust and JavaScript implementations must produce **identical results** (±1e-10) for the same input.

**Test procedure:**
1. Generate test signature with known bytes
2. Compute sh_leakage_score_hex in Rust
3. Compute leakageScore in JavaScript
4. Assert: |rust_score - js_score| < 1e-10

---

## Falsification Criteria

### Statistical Rigor

All tests must meet:
- **FPR ≤ 5%**: False positive rate on random data
- **TPR ≥ 90%**: True positive rate on vulnerable data
- **Power ≥ 80%**: Sufficient sample size to detect effect
- **Effect Size ≥ 0.5**: Cohen's d (medium effect)

### Five Falsifiable Hypotheses

#### H7: SH Leakage Uniformity

**Claim:** Cryptographically random signatures have leakage ≈ 0

**Test:**
- Generate 1000 random signatures
- Compute leakage scores
- Threshold: avg(leakage) < 0.05

**Verdict:**
- PASS if avg < 0.05 (no false alarms)
- FAIL if avg ≥ 0.05 (technique flags random as vulnerable)

#### H8: Degree Power Decay

**Claim:** Random signatures have decreasing power with degree l

**Test:**
- Compute C_l for l = 0..L_max
- Check ratio: C_{high} / C_{low} where high = last 3 degrees, low = degrees 1-3
- Threshold: ratio < 1.5

**Verdict:**
- PASS if ratio < 1.5 (natural decay)
- FAIL if ratio ≥ 1.5 (anomalous high-frequency structure)

#### H9: Warp Independence

**Claim:** All warps agree on randomness

**Test:**
- Compute leakage with xyz3, hopf4, hadamard4, quat4
- Check variance across warps
- Threshold: var < 0.01

**Verdict:**
- PASS if var < 0.01 (robust detection)
- FAIL if var ≥ 0.01 (warp-dependent artifact)

#### H10: Dipole Axis Stability

**Claim:** Random signatures have wandering dipole axes

**Test:**
- Extract dipole axis (θ, φ) for each signature
- Compute angular variance
- Threshold: combined_var > 0.5

**Verdict:**
- PASS if combined_var > 0.5 (axis wanders)
- FAIL if combined_var ≤ 0.5 (stable axis = bias)

#### H11: Singularity Sparsity

**Claim:** Random signatures have few hotspots

**Test:**
- Reconstruct field, find local maxima above 2× median
- Count singularities
- Threshold: avg < 5, max_contrast < 3.0

**Verdict:**
- PASS if both conditions met
- FAIL otherwise (concentrated structure)

---

## References

### Mathematical Foundations

1. **Spherical Harmonics:**
   - Arfken & Weber, "Mathematical Methods for Physicists" (7th ed.), Chapter 12
   - Varshalovich et al., "Quantum Theory of Angular Momentum" (1988)

2. **Associated Legendre Polynomials:**
   - Abramowitz & Stegun, "Handbook of Mathematical Functions" (1964), §8.6
   - Press et al., "Numerical Recipes" (3rd ed.), §6.7

3. **Hopf Fibration:**
   - Lyons, "An Elementary Introduction to the Hopf Fibration" (2003)
   - Urbantke, "The Hopf fibration—seven times in physics" (2003)

### Cryptographic Analysis

4. **ECDSA Vulnerabilities:**
   - Nguyen & Shparlinski, "The Insecurity of the Digital Signature Algorithm with Partially Known Nonces" (2002)
   - Howgrave-Graham & Smart, "Lattice Attacks on Digital Signature Schemes" (2001)
   - Android SecureRandom CVE-2013-4254

5. **Geometric Detection Methods:**
   - This framework (archives/historical/HYPERSPACE_NAVIGATION_FINDINGS.md)
   - Detection-first philosophy (SIGNAL_EXPLORATION.md)

### Implementation References

6. **WASM Integration:**
   - wasm-bindgen documentation: https://rustwasm.github.io/docs/wasm-bindgen/
   - sigviz_core implementation

7. **Falsification Framework:**
   - FALSIFICATION_FRAMEWORK.md (this project)
   - Null hypothesis testing approach

---

## Appendix: Quick Reference

### Command Examples

```bash
# Quick metrics (sph_cli.mjs)
node sph_cli.mjs --input sigs.json --Lmax 12 --warp quat4 --peaks --null 200

# Full hypothesis testing (spherical_harmonics_probe.mjs)
node spherical_harmonics_probe.mjs \
  --in dataset.csv --lmax 12 --warp hopf4 --out report.json

# JavaScript module (sph_leakage.js)
const { computeLeakage } = require('./sph_leakage.js');
const result = computeLeakage(signatures, { Lmax: 8, warp: 'quat4' });

# Rust (via web)
# See web_app/index.html for interactive usage

# Python (future)
# python test_sh_random_baseline.py
```

### Typical Workflow

1. **Generate/load signatures** (CSV/JSON with r,s columns)
2. **Quick screen** (sph_cli.mjs):
   ```bash
   node sph_cli.mjs --input sigs.json --null 200
   ```
   - If p < 0.05: signatures show anisotropy, investigate further
   - If p ≥ 0.05: consistent with random, optionally run full tests

3. **Full analysis** (if screening shows concerns):
   - Run all warps (xyz3, hopf4, hadamard4, quat4) for cross-validation
   - Check all 5 hypotheses (H7-H11) via spherical_harmonics_probe.mjs

4. **Interpret results:**
   - All PASS → signatures appear random
   - Any FAIL → investigate specific failure mode
   - Check which warp(s) detected issue (warp-specific vs. robust)

5. **Deep dive** (if failures found):
   - Examine peak locations (theta, phi) for geometric patterns
   - Compare degree powers across different signature cohorts
   - Escalate to signal exploration, lattice analysis if needed

### Thresholds Summary

| Metric | Threshold | Meaning |
|--------|-----------|---------|
| Leakage | < 0.05 | Random |
| Entropy | > 2.0 | Spread across degrees |
| Warp variance | < 0.01 | Warps agree |
| Dipole variance | > 0.5 | Axis wanders |
| Singularities | < 5 | Few hotspots |

---

## Changelog

### Version 1.1.0 (2025-11-01)

**New features:**
- Added **quat4 warp**: Quaternion-based byte-to-sphere mapping
- Added **null calibration**: Bootstrap hypothesis testing with z-scores and p-values
- Added **enhanced peak classification**: Discrete Laplacian for max/min/saddle identification
- Added **sph_leakage.js**: Enhanced browser/Node module with null calibration
- Added **sph_cli.mjs**: Lightweight CLI tool for quick metrics

**Updates:**
- Updated all warp tables to include quat4 (4 warps total)
- Enhanced test vectors with quat4-specific validation
- Updated H9 (Warp Independence) to test all 4 warps
- Expanded workflow to include quick screening step
- Added performance recommendations for null calibration

**Compatibility:** Fully backward compatible with v1.0.0

### Version 1.0.0 (2025-10-31)

Initial production release with 3 warps (xyz3, hopf4, hadamard4) and 5 falsifiable hypotheses.

---

**Document Status:** Production-ready
**Last Updated:** 2025-11-01
**Maintainer:** Geometric Cryptanalysis Project
**License:** MIT
