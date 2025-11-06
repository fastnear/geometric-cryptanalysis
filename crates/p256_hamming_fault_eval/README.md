# P-256 Hamming Fault Injection Evaluator

**Status**: Code integrated, requires p256 0.13 API updates to compile

## Purpose

This tool evaluates the statistical detectability of single-bit fault injection attacks on P-256 ECDSA nonces using Hamming distance analysis and Cliff's δ effect size measurement.

## What It Does

**NOT a forgery tool** - This tests fault injection **detection** (defensive security):
- Simulates single-bit faults in ECDSA nonces during signing
- Measures Hamming distance distributions between valid and faulted signatures
- Computes Cliff's δ effect size with 95% bootstrap confidence intervals
- Exports JSON summary + CSV distributions for visualization

## Research Context

This harness complements the geometric-cryptanalysis framework's **detection capabilities**:

**Forgery Falsification** (main repo):
- Tests if geometric navigation can forge signatures
- Public-key-only attacks
- Result: NO valid signatures found (ECDSA secure)

**Fault Injection Detection** (this tool):
- Tests if faults in signing operations are statistically detectable
- Hamming distance anomaly detection
- Application: Signature quality assessment, HSM monitoring

## Compilation Status

**Current**: Requires p256 0.13 API compatibility updates

The provided code uses methods that changed in p256 0.13:
- `Scalar::from_repr()` returns `Option<Scalar>` (not infallible)
- `AffinePoint::x()` returns different type
- Similar issues as `hamming_hypercube_navigator` encountered

## Intended Usage

Once compiled:

```bash
# Quick test (2k signatures, Gray code faults)
./target/release/p256_hamming_fault_eval \
  --n-sigs 2000 --n-pairs 2000 \
  --fault gray --bootstrap 500 --seed 42 \
  --out results/p256_fault_summary.json \
  --csv results/p256_fault_dists.csv

# Full production run (10k signatures)
./target/release/p256_hamming_fault_eval \
  --n-sigs 10000 --n-pairs 10000 \
  --fault gray --bootstrap 1000 --seed 1 \
  --out summary.json --csv dists.csv

# Fixed-bit fault test
./target/release/p256_hamming_fault_eval \
  --n-sigs 5000 --n-pairs 5000 \
  --fault fixed --fault-bit 127 \
  --bootstrap 500 --seed 42
```

## Output Format

### JSON Summary
```json
{
  "curve": "P-256",
  "n_sigs": 10000,
  "n_pairs": 10000,
  "fault": "gray",
  "bootstrap": 1000,
  "seed": 1,
  "elapsed_ms": 45230,
  "effect": {
    "cliffs_delta": 0.456789,
    "ci95": [0.423456, 0.489012],
    "bootstrap_mean": 0.455678
  },
  "descriptives": {
    "null": {"mean": 128.234, "std": 8.456, "min": 95, "max": 165, ...},
    "test": {"mean": 115.123, "std": 7.890, "min": 87, "max": 151, ...}
  },
  "hist": {
    "bins": 257,
    "null": [0, 0, 1, 5, 12, ...],
    "test": [0, 0, 3, 9, 18, ...]
  }
}
```

### CSV Distributions
```csv
group,value
null,127
null,132
test,114
test,109
...
```

## Statistical Methods

**Cliff's δ Effect Size**:
- δ = 2U/(mn) - 1 where U is Mann-Whitney U statistic
- Interprets as: proportion of test < null minus proportion of test > null
- Range: [-1, 1], where positive δ means test distances tend smaller

**Bootstrap CI**:
- Percentile method (2.5th and 97.5th percentiles)
- Configurable replications (default: 1000)
- Deterministic seeding for reproducibility

**Descriptive Statistics**:
- Mean, std, min, max
- Sample skewness and excess kurtosis
- Full 257-bin histograms (0-256 Hamming distance)

## Integration with Framework

This tool adds **hypothesis H7** to the detection framework:

**H1-H6**: Statistical tests for nonce quality (LSB uniformity, prime residues, u-space coupling, etc.)

**H7 (this tool)**: Fault injection signature via Hamming distribution anomalies
- Null distribution: Independent valid signatures
- Test distribution: Valid vs single-bit-faulted signatures
- Detection: Cliff's δ with CI excluding zero

## Next Steps

To make this production-ready:

1. **Fix p256 API compatibility** (same issues as Hamming navigator)
2. **Integrate with existing framework** as H7 test
3. **Validate on real fault data** (if available from TPM/HSM testing)
4. **Add to comparative benchmarks** alongside lattice methods

## References

- Minerva attack (2020): Timing-based nonce bit-length leakage
- TPM-FAIL (2020): Timing side-channels in TPM 2.0
- Biased Nonce Sense (2019): Lattice attacks on weak nonces

---

**Contributed by**: User (Principal Engineer)
**Integrated**: 2025-10-31
**Status**: Awaiting API compatibility fixes
