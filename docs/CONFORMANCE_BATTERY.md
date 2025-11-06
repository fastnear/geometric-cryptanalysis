# Conformance Battery: Operational Geometric Detection

**Status**: Production-ready operational detection toolkit
**Purpose**: Public-key-only vulnerability detection for ECDSA implementations
**Coverage**: Nonce reuse, biased RNG, Android/PS3 bugs, lattice vulnerability

---

## Quick Start

### Run Detection on Your Signatures

```bash
# JavaScript probe (recommended for speed)
node geo_ecdsa_probe.mjs --in signatures.csv --curve secp256k1 --out report.json

# Python analyzer (comprehensive visualizations)
python3 secp256k1_geometric_analyzer.py  # then load CSV via interactive prompt

# Embedding visualization (diagnostic UX)
python3 generate_embedding_report.py --in signatures.csv --out viz_dir/
```

### Validate Your Changes

```bash
# Run full CI test suite locally
bash run_ci_local.sh

# Run individual falsification tests
python3 tests/test_random_baseline.py  # Negative control (FPR ≤ 5%)
python3 tests/test_known_vulnerable.py # Positive control (TPR ≥ 90%)

# Run integration tests
python3 tests/test_integration_pipeline.py
```

---

## Tools Overview

### 1. `geo_ecdsa_probe.mjs` — Fast Conformance Checker

**What it does**: Single-pass streaming analysis of signature corpora. Computes 7 geometric/statistical tests without touching private keys.

**Tests**:
- **H1: LSB uniformity** — Chi-squared on LSB windows (4/8/12/16 bits) of r, s, u1, u2
- **H2: Small-prime residues** — Fisher's method combining residue tests mod 997 primes
- **H3: U-space coupling** — Spearman ρ(u1, u2) (should be ≈ 0)
- **H6: Nonce reuse** — Duplicate r-value detection (PS3/blockchain.info bugs)
- **H7: WHT spectral** — Walsh-Hadamard Transform on s (frequency-domain bias)

**Input**: CSV or JSONL with `r,s,h[,origin]`
**Output**: JSON report with p-values, effect sizes, top-K WHT coefficients

**When to use**: Ingress filters, bulk corpus scanning, dashboards

**Example**:
```bash
node geo_ecdsa_probe.mjs --in my_sigs.csv --out probe_report.json
jq '.wht_spectral.top_coefficients | .[0:5]' probe_report.json
```

**Thresholds**:
- **LSB χ² p-value < 0.01**: Reject (spatial bias detected)
- **Prime residue Fisher p < 0.001**: Reject (modular bias)
- **|Spearman ρ| > 0.3**: Reject (u-space coupling)
- **Duplicate r > 0**: **CRITICAL** (nonce reuse → key recovery)
- **WHT coefficient > 0.5**: Suspect (frequency-domain structure)

---

### 2. `secp256k1_geometric_analyzer.py` — Deep Analyzer

**What it does**: 5 comprehensive tests with PNG visualizations, DBSCAN clustering, PCA, JSON security report.

**Tests**:
1. **Distribution uniformity** — KS test, chi-squared, scatter/heatmap plots
2. **Nonce reuse detection** — Exact duplicate r-values
3. **Geometric clustering** — DBSCAN + PCA (detects non-uniform structure)
4. **Lattice attack vulnerability** — Low-bit entropy, sequential correlation
5. **Known weak patterns** — Android SecureRandom, PS3, high-bit truncation

**Input**: CSV via `load_signatures_from_file('data.csv')`
**Output**: `secp256k1_analysis/security_report.json` + PNG visualizations

**When to use**: Post-incident forensics, vendor audits, PE gate validation

**Example**:
```python
from secp256k1_geometric_analyzer import SECP256K1Analyzer
analyzer = SECP256K1Analyzer(output_dir="audit_report")
analyzer.load_signatures_from_file('vendor_sigs.csv')
analyzer.run_full_analysis()
```

**Verdict**:
- **🔴 CRITICAL**: Nonce reuse or Android/PS3 pattern detected
- **⚠️  WARNING**: 3+ issues (clustering, weak uniformity, lattice risk)
- **✓ SECURE**: ≤ 2 minor warnings, no critical issues

---

### 3. `generate_embedding_report.py` — Visual Diagnostics

**What it does**: Extracts geometric features (LSB8(r), LSB8(s), u1 mod 997, u2 mod 997), reduces to 2D with UMAP/PCA, clusters with DBSCAN, generates annotated scatter plots.

**Input**: CSV with `r,s,h[,origin]`
**Output**: `embedding_2d.png`, `embedding_report.json`

**When to use**: Exploring unknown corpora, comparing secure vs biased datasets, dashboard UX

**Example**:
```bash
# Single corpus
python3 generate_embedding_report.py --in data.csv --out embed_report/ --method umap

# Comparative (secure vs suspect)
python3 generate_embedding_report.py \
  --in secure.csv --in2 suspect.csv --out comparison/ --method pca
```

**Interpretation**:
- **0-2 clusters, low silhouette**: Likely secure (uniform random)
- **3+ tight clusters, silhouette > 0.5**: Likely biased RNG
- **Vertical line (in r-axis)**: Nonce reuse (PS3 pattern)
- **Dense blob (Android pattern)**: 32-bit entropy collapse

---

### 4. `data_converter.py` — Format Unification

**What it does**: Bidirectional CSV ↔ JSON ↔ JSONL conversion with schema validation.

**Standard schema**:
```json
{
  "r": "0x...",
  "s": "0x...",
  "h": "0x...",
  "origin": "source_label",
  "timestamp": "ISO8601"
}
```

**Example**:
```bash
# Convert formats
python3 data_converter.py --in data.csv --out data.jsonl
python3 data_converter.py --in data.jsonl --out data.json

# Validate
python3 data_converter.py --in data.csv --validate
```

---

## Falsification Framework

The battery is built on **falsification-first** testing: techniques must survive negative controls (pure random, same-nonce-different-keys) and positive controls (PS3, Android bugs).

### Falsification Tests

Located in `tests/`:

#### Negative Controls (Should NOT detect)
1. **`test_random_baseline.py`** — Pure cryptographic RNG (establishes FPR baseline)
2. **`test_same_nonce.py`** — Same k, different private keys (no spurious correlation)
3. **`test_cross_curve.py`** — secp256k1 vs P-256 vs Ed25519 (curve-specific checks)

#### Positive Controls (MUST detect)
4. **`test_known_vulnerable.py`** — PS3, Android CVE-2013-4254, blockchain.info, small nonce
5. **`test_injected_clustering.py`** — Synthetic clusters (discriminative power test)

### Statistical Rigor Gates

- **False Positive Rate (FPR)**: ≤ 5% on negative controls
- **True Positive Rate (TPR)**: ≥ 90% on positive controls (PS3, Android)
- **Statistical Power**: ≥ 80% (1 - β)

### Running Falsification Tests

```bash
# Individual test
python3 tests/test_random_baseline.py

# Full suite (local CI simulation)
bash run_ci_local.sh

# CI gates (automated on push/PR)
# See .github/workflows/falsification.yml
```

**Verdicts**:
- **SUPPORTED**: Passes FPR/TPR/power thresholds
- **FALSIFIED**: Fails negative control (detects structure in random)
- **UNDERPOWERED**: β > 20% (sample size too small)
- **WEAK_EFFECT**: Detects but effect size < 0.5 (Cliff's δ)

---

## Decision Tree: Which Tool When?

```
START
  │
  ├─ Need bulk ingress filter (100K+ sigs/sec)?
  │   → geo_ecdsa_probe.mjs (streaming, JSON output)
  │
  ├─ Investigating specific incident (vendor audit)?
  │   → secp256k1_geometric_analyzer.py (forensics + viz)
  │
  ├─ Exploring unknown corpus (UX/discovery)?
  │   → generate_embedding_report.py (UMAP/PCA scatter)
  │
  ├─ Converting between formats (CSV/JSON/JSONL)?
  │   → data_converter.py
  │
  ├─ Adding new detection technique (research)?
  │   → tests/test_*.py (must pass falsification gates)
  │
  └─ CI/CD integration (pre-deployment gate)?
      → .github/workflows/falsification.yml (FPR/TPR checks)
```

---

## Interpretation Guide

### geo_ecdsa_probe.mjs Output

```json
{
  "n_signatures": 1000,
  "duplicate_r": {
    "n_clusters": 0  // 🔴 > 0 = CRITICAL
  },
  "lsb_uniformity": {
    "r": { "8": {"p": 0.82} },  // ✓ p > 0.01 = uniform
    "s": { "8": {"p": 0.003} }  // 🔴 p < 0.01 = biased
  },
  "prime_residue_uniformity": {
    "s": {"p": 0.0001}  // 🔴 < 0.001 = reject
  },
  "u_space": {
    "spearman_rho_u1_u2": {"rho": 0.02}  // ✓ |ρ| < 0.3 = independent
  },
  "wht_spectral": {
    "top_coefficients": [
      {"index": 37, "order": 3, "value": -0.68}  // 🔴 |val| > 0.5 = structured
    ]
  }
}
```

**Action**:
- **0 duplicates, all p > thresholds, |ρ| < 0.3, WHT < 0.5**: ✓ PASS
- **Any duplicates**: 🔴 **STOP** — nonce reuse → key recovery possible
- **p-values < threshold**: ⚠️  Investigate bias (LSB/prime/WHT)
- **|ρ| > 0.3**: ⚠️  U-space coupling (lattice risk)

---

### secp256k1_geometric_analyzer.py Verdicts

```
🔴 CRITICAL (≥1):
  - Nonce reuse detected
  - Android SecureRandom pattern
  - PS3 pattern

⚠️  WARNING (≥3):
  - Non-uniform distributions
  - Geometric clustering (3+ clusters)
  - Lattice vulnerability indicators

✓ SECURE:
  - ≤2 minor warnings, no critical
```

---

### generate_embedding_report.py

**Silhouette score**:
- **< 0.3**: No clear structure (likely secure)
- **0.3 - 0.5**: Weak structure (investigate)
- **> 0.5**: Well-separated clusters (likely biased)

**Cluster count**:
- **0-2**: Secure baseline range
- **3-10**: Suspect (biased RNG families)
- **> 10**: Highly structured (LFSR/weak PRNG)

**Visual patterns**:
- **Uniform scatter**: ✓ Secure
- **Tight blobs**: Android-class bias
- **Lines/rays**: Deterministic or affine relationships
- **Concentric rings**: Modular arithmetic artifacts

---

## CI/CD Integration

### GitHub Actions (`.github/workflows/falsification.yml`)

**Runs on**: Push to `main`/`develop`, all PRs

**Gates**:
1. Generate test corpora
2. Run 5 falsification tests
3. Fail build if:
   - Negative control detects structure (FPR > 5%)
   - Positive control misses PS3/Android (TPR < 90%)
   - Clustering test underpowered (Power < 80%)

**Artifacts**: Test logs uploaded on failure

**Local simulation**:
```bash
bash run_ci_local.sh  # Mimics CI workflow
```

---

## Dataset Requirements

### Minimum Sample Sizes

- **Conformance checks** (LSB/prime): ≥ 100 signatures
- **Clustering detection** (DBSCAN): ≥ 200 signatures
- **Lattice vulnerability** (correlation): ≥ 500 signatures
- **WHT spectral analysis**: ≥ 100 signatures (256 bits → 256-dim transform)

### Input Format

**CSV** (preferred):
```csv
r,s,h,origin
0x123...,0x456...,0x789...,device_A
```

**JSONL**:
```jsonl
{"r":"0x123...","s":"0x456...","h":"0x789...","origin":"device_A"}
```

**Notes**:
- `r`, `s`, `h` must be hex (`0x...`) or decimal strings
- `origin` is optional but recommended for multi-source analysis
- `timestamp` (ISO 8601) optional for time-series checks

---

## Known Limitations

1. **WHT noise floor**: Small samples (N < 100) produce noisy WHT coefficients; use thresholds cautiously.
2. **DBSCAN parameter sensitivity**: Default `eps=0.3` may miss very tight or very loose clusters; tune per-dataset.
3. **Ed25519 cross-curve**: Ed25519 uses different nonce generation (deterministic); tests may not transfer directly.
4. **Statistical power**: Underpowered tests (N < 50) yield UNDERPOWERED verdict; collect more data.
5. **UMAP availability**: `generate_embedding_report.py` requires `umap-learn` (install: `pip install umap-learn`).

---

## Roadmap

### Implemented ✓
- [x] WHT spectral analysis (H7)
- [x] CI falsification gates (FPR/TPR/Power)
- [x] Unified data pipeline (CSV/JSON/JSONL)
- [x] Embedding visualization (UMAP/PCA + DBSCAN)
- [x] Integration test suite (9 tests)

### Planned
- [ ] Frequency-domain FDR gate (Benjamini-Hochberg on WHT families)
- [ ] Cross-curve replication tests (secp256k1 ↔ P-256 stability)
- [ ] Streaming mode for geo_ecdsa_probe.mjs (stdin/stdout pipes)
- [ ] Rust port of conformance battery (performance + portability)
- [ ] Time-series drift detection (KS test on sliding windows)

---

## Support & Contributing

**Issues**: https://github.com/[your-repo]/geometric-cryptanalysis/issues
**Documentation**: See `README_FRAMEWORK.md`, `FALSIFICATION_FRAMEWORK.md`, `SIGNAL_EXPLORATION.md`

### Adding a New Test

1. Implement test class extending `FalsificationTest` in `tests/`
2. Run against 3 negative + 2 positive control corpora
3. Verify FPR ≤ 5%, TPR ≥ 90%, Power ≥ 80%
4. Add to `.github/workflows/falsification.yml`
5. Document thresholds in this file

---

## References

- **Nonce Reuse**: ECDSA k-reuse attack (PS3 2010, blockchain.info 2014)
- **Android CVE-2013-4254**: SecureRandom weak seeding (32-bit entropy)
- **Walsh-Hadamard Transform**: Frequency-domain analysis for LFSR detection
- **DBSCAN**: Density-based clustering for arbitrary-shaped structure
- **Falsification Testing**: Popper's criterion applied to cryptanalysis

---

**Last Updated**: 2025-10-31
**Version**: 1.0 (Production)
