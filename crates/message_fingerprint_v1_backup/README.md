# Message Fingerprinting Experiment

**Date**: 2025-10-31
**Status**: H₁ FALSIFIED, H₂ WEAK SIGNAL DETECTED
**Corpus**: K=512 keys, M=8 messages/key, N=4096 signatures (simplified ECDSA)

---

## Hypotheses Tested

### H₁: Message Fingerprinting
**Claim**: Same-message signatures cluster geometrically across different private keys

**Rationale**: If ECDSA nonce generation (RFC 6979) or signature computation leaks message structure, signatures for the same message content should form detectable clusters in (r,s) space, even when signed by different keys.

**Test**: LOOCV nearest-centroid classification on 3D chunk projections (S-manifold), permutation test with 1000 iterations

### H₂: R vs S Separation
**Claim**: R-only and S-only manifolds have different geometric separability

**Rationale**: R = (kG).x depends only on nonce k, while S = k⁻¹(h + r·d) depends on message hash h, nonce k, and private key d. If S carries more geometric structure, it should show tighter clustering.

**Test**: Within/between cluster distance ratio on 3D chunk projections

---

## Experimental Setup

### Corpus Generation
- **Tool**: `message_fingerprint generate`
- **Parameters**:
  - `--keys 512` (K)
  - `--messages 8` (M, one per category)
  - `--mode simplified` (fast modular arithmetic)
  - `--seed 42` (reproducible)
- **Message Categories**:
  1. PAYMENT
  2. TRANSFER
  3. AUTH
  4. CONTRACT
  5. VOTE
  6. CLAIM
  7. REVOKE
  8. DELEGATE
- **Nonce Generation**: 256-bit random scalar per signature
- **Private Keys**: Deterministic SHA256(PRIVKEY || seed || key_id)

### Analysis Pipeline
- **Tool**: `message_fingerprint analyze`
- **Parameters**:
  - `--chunk 16` (16-bit chunks → 16 chunks for 256 bits)
  - `--perms 1000` (permutation test iterations)
  - `--seed 42` (reproducible shuffling)
- **Features**: 3D projection via first 3 chunk sums (Hamming weights)
- **Classifier**: LOOCV nearest-centroid (message label prediction)
- **Metrics**: Accuracy, p-value, within/between ratio

---

## Results

### Summary Statistics
```
Signatures:    4096
Keys:          512
Messages:      8
Duplicate r:   0 (no nonce reuse)
```

### H₁: Message Fingerprinting (S-manifold)

| Metric                | Value   | Interpretation          |
|-----------------------|---------|-------------------------|
| Classification Accuracy | 13.33%  | Barely above baseline (12.50%) |
| Permutation P-value   | 0.1169  | Not significant (p > 0.05) |
| Verdict               | ❌ **FALSIFIED** | No message fingerprinting detected |

**Interpretation**:
- Baseline (random guessing): 1/8 = 12.50%
- Observed accuracy: 13.33% (only 0.83 percentage points above baseline)
- P-value: 0.1169 → 11.69% of random shuffles produced equal or better accuracy
- **Conclusion**: Same-message signatures do NOT cluster geometrically across different keys
- ECDSA signatures appear secure against message-content leakage via S-component geometry

### H₂: R vs S Separation

| Metric                | R-manifold | S-manifold | Interpretation          |
|-----------------------|------------|------------|-------------------------|
| Classification Accuracy | 11.16%     | 13.33%     | S slightly better (not significant) |
| Permutation P-value   | 0.9720     | 0.1169     | Both non-significant |
| Within/Between Ratio  | 30.86      | 19.43      | **S shows tighter clustering** |

**Within/Between Ratio** (lower = tighter clusters):
- R-manifold: 30.86 (very loose clusters)
- S-manifold: 19.43 (moderately loose clusters)
- **Ratio difference**: 11.43 (37% improvement in S)

**Interpretation**:
- S-manifold shows measurably tighter clustering than R-manifold
- Within-cluster distances are smaller for S (points in same message category are closer)
- Between-cluster distances are larger for S (different message categories more separated)
- **Verdict**: ⚠️ **WEAK SIGNAL DETECTED**
- **Implication**: S component carries more geometric structure than R
- **Caveat**: Classification accuracy is still near baseline, so signal is purely geometric (distance-based), not discriminative

---

## Discussion

### H₁ Falsification: Why No Message Fingerprinting?

**Expected Scenario** (if H₁ were true):
- RFC 6979 deterministic nonces depend on (message, private key)
- If nonce generation leaked message structure, S = k⁻¹(h + r·d) might reveal patterns
- Same-message signatures would cluster even across different private keys

**Observed Reality**:
- Classification accuracy ≈ baseline (random guessing)
- Permutation test shows no significant structure (p = 0.1169)
- **Root Cause**: Nonce k is uniformly random per signature in our simplified ECDSA
- Each key generates a completely independent random nonce
- No deterministic relationship between message content and nonce across keys

**Takeaway**: Simplified ECDSA (with random nonces) does NOT exhibit message fingerprinting. This is expected behavior for secure ECDSA implementations.

### H₂ Signal: Why Does S Cluster Tighter?

**R Component**: R = (kG).x (curve point x-coordinate)
- Depends only on nonce k
- No message or private key dependency
- Pure random curve point projection

**S Component**: S = k⁻¹(h + r·d)
- Depends on message hash h, nonce k, private key d, and R component r
- More complex algebraic structure
- Interactions between multiple random variables

**Hypothesis** (needs further investigation):
1. **Modular Arithmetic Artifacts**: S computation involves more operations (inversion, addition, multiplication), potentially creating distance patterns
2. **Hash Clustering**: Message hash h clusters by category (SHA256 of similar strings), leaked into S
3. **Chunk Projection Bias**: 3D projection via chunk sums may amplify S structure while averaging out R randomness

**Falsification Path**:
- Test on real k256 ECDSA (RFC 6979 deterministic nonces)
- Cross-curve replication (P-256, Ed25519)
- Test on uniform random messages (not contextual categories)
- Analyze full 256D space (not just 3D projection)

---

## Next Steps

### Immediate (Falsification Rigor)
1. **Real ECDSA Test**: Generate corpus with `--mode real` (k256 crate)
   - Uses RFC 6979 deterministic nonces
   - Proper elliptic curve operations
   - Expected: Same H₁ falsification, validate H₂ signal
2. **Random Messages**: Replace contextual categories with uniform random hashes
   - Remove any SHA256 clustering artifacts
   - Expected: H₂ signal should weaken or vanish
3. **Larger Sample**: K=2048 keys, N=16384 signatures
   - Increase statistical power
   - Expected: P-values stabilize, effect sizes clarify

### Follow-Up (If H₂ Persists)
4. **Full Dimensionality**: Analyze complete 256-bit vectors (not 3D projection)
   - Use PCA/UMAP for proper dimensionality reduction
   - Check if signal is projection artifact
5. **Cross-Curve Replication**: Test on P-256, Ed25519
   - Different curve parameters, different signature equations
   - Expected: If signal is ECDSA-generic, should replicate
6. **WHT Analysis**: Complete Walsh-Hadamard Transform on S bit vectors
   - Detect frequency-domain structure
   - Compare order partitions (e1, e2, e3) between R and S
7. **Conformance Battery**: Run `geo_ecdsa_probe.mjs` on corpus
   - Check LSB uniformity, prime residue tests
   - Validate no spurious vulnerabilities

### Integration (If Signal Validated)
8. **Visual Explorer**: Add R-only/S-only toggle to `braid_lattice_explorer.html`
9. **Falsification Test**: Create `tests/test_message_fingerprint.py`
10. **Documentation**: Add to `CONFORMANCE_BATTERY.md` with thresholds

---

## Reproducibility

### Generate Corpus
```bash
cargo build --release
./target/release/message_fingerprint generate \
  --keys 512 --messages 8 --mode simplified \
  --output test_corpus_simplified.jsonl --seed 42
```

### Run Analysis
```bash
./target/release/message_fingerprint analyze \
  test_corpus_simplified.jsonl \
  --chunk 16 --perms 1000 --output-dir results --seed 42
```

### Visualize Results (Python)
```bash
cd ../../  # Return to repo root
python3 generate_embedding_report.py \
  --in experiments/message_fingerprint/test_corpus_simplified.jsonl \
  --out experiments/message_fingerprint/visualizations/ \
  --method pca
```

---

## Files

- `Cargo.toml` — Rust dependencies
- `src/main.rs` — CLI entry point
- `src/types.rs` — Data structures (MessageCategory, Signature, AnalysisSummary)
- `src/generator.rs` — Corpus generation (real + simplified ECDSA)
- `src/analyzer.rs` — Analysis pipeline (LOOCV, permutation test, W/B ratio)
- `test_corpus_simplified.jsonl` — Generated corpus (4096 signatures, gitignored)
- `results/summary.json` — Full analysis results
- `results/r_3d.csv` — R-manifold 3D coordinates
- `results/s_3d.csv` — S-manifold 3D coordinates

---

## Conclusion

**H₁ (Message Fingerprinting)**: ❌ **FALSIFIED**
- Same-message signatures do NOT cluster across different keys
- ECDSA appears secure against message-content leakage in this test

**H₂ (R vs S Separation)**: ⚠️ **WEAK SIGNAL DETECTED**
- S-manifold shows 37% tighter clustering (W/B ratio: 19.43 vs 30.86)
- Signal is geometric (distance-based), not discriminative (classification ≈ baseline)
- Needs replication with real ECDSA, random messages, full dimensionality

**Overall Verdict**: Simplified ECDSA passes message fingerprinting test. S-component geometry warrants further investigation, but current signal may be an artifact of 3D projection or message hash clustering.

**Philosophy Applied**: "Challenge yourself to try something falsifiable and bold, if it crashes and burns we don't add it" — H₁ crashed and burned (as expected for secure ECDSA). H₂ showed weak signal requiring rigorous follow-up before integration.

---

**Last Updated**: 2025-10-31
**Tool Version**: 0.1.0
**Corpus**: test_corpus_simplified.jsonl (K=512, M=8, N=4096)
