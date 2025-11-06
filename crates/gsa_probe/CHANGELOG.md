# GSA Probe Changelog

## v0.1.0 - Initial Release (2025-10-31)

### Overview
Complete replacement of `factorized_probe` with efficient complex-plane geometric analysis for ECDSA signatures.

### Architecture
- **CLI binary**: Rust implementation with release optimizations
- **WASM library**: Browser-compatible analysis via WebAssembly
- **Shared analysis module**: Single source of truth for both targets

### Features

#### Complex-Plane Walk Invariants (PRIMARY LENS)
- **Arc length**: Total path length through 16-point complex walk
- **Winding number**: Rotations about origin (÷ 2π)
- **Curvature variance**: Variance of turning angles between segments
- Computed for both R and S signature components

#### Statistical Classification
- **kNN LOOCV (k=3)**: Leave-one-out cross-validation
- **Permutation testing**: 499 iterations for null distribution
- **p-values**: Statistical significance thresholds
- Operates on 3D chunk-sum lens (three 64-bit bins)

#### Effect Size Quantification
- **Cliff's Delta**: Non-parametric effect size measure
- **Bootstrap CI**: 2000 iterations, 95% confidence intervals
- Thresholds: negligible, small, medium, large

#### Spectral Analysis
- **WHT (Walsh-Hadamard Transform)**: DC-less mean spectrum (255 frequencies)
- **Order-band energy**: Hamming weight grouping (order 1, 2, 3+)

#### Distribution Analysis
- **Hypercube histograms**: 32 chunks × 9 weights (Hamming distribution)
- **Separability metrics**: Within/between ratio for labeled data

#### Vulnerability Detection
- **Duplicate-R detection**: Nonce reuse (PS3 bug, Android CVE-2013-4254)
- **Cluster reporting**: Sorted by size, descending

### Performance
- **Runtime**: 2-5 minutes for 4096 signatures (vs 50+ min for v0)
- **Optimization**: 499 permutation iterations (down from 1000+)
- **Efficiency**: kNN LOOCV instead of full permutation grids

### Documentation
- **README.md**: Technical architecture, interpretation guidelines
- **USAGE.md**: Practical examples, workflows, troubleshooting
- **CHANGELOG.md**: This file

### Testing
- **Integration test suite**: 12 tests covering:
  - JSON parsing and output structure
  - Complex-plane invariant bounds
  - Duplicate-R detection
  - WHT spectrum length (255)
  - Hypercube structure (32×9)
  - Cliff's Delta with labeled data
  - Error handling (invalid JSON, missing hex prefix)

### Browser Explorer
- **Single-page application**: `explorer.html`
- **WASM integration**: Client-side analysis (no server required)
- **Visualizations**:
  - Complex-plane invariants panels (R & S)
  - Classification accuracy + p-values
  - Separability ratios
  - Effect size (Cliff's Delta) with CI
  - Duplicate-R alerts
  - WHT spectrum line chart (dual)
  - Hypercube heatmaps (side-by-side)
- **Example datasets**: Secure signatures, PS3 bug demonstration
- **File loading**: Drag-and-drop JSON input

### Dependencies
- `serde` + `serde_json`: JSON serialization
- `rand`: Permutation tests, bootstrap
- `getrandom` (with "js" feature): WASM-compatible RNG
- `wasm-bindgen`: WebAssembly bindings
- `itertools`: Utility functions

### Build Targets
- **CLI**: `cargo build --release` → `./target/release/gsa_probe`
- **WASM**: `wasm-pack build --target web --features wasm` → `./pkg/`

### Migration from v0 (factorized_probe)
- **Archived**: `factorized_probe_v0_backup/.archived`
- **Replaced by**: `gsa_probe` for efficiency and clarity
- **Key differences**:
  - Complex-plane invariants as primary lens (vs full permutations)
  - kNN LOOCV instead of expensive grid searches
  - 10-25× faster runtime
  - WASM-enabled for browser use

### Interpretation Philosophy
- **Falsification-first**: Statistical rigor with p ≤ 0.05 thresholds
- **Effect size matters**: Cliff's Delta quantifies practical significance
- **Mirage awareness**: "near-valid ≠ close in k-space" — geometric proximity ≠ cryptographic weakness
- **Fail-to-find interpretation**: Absence of signal does NOT prove security
- **Public-key-only diagnostics**: No private key operations

### Known Limitations
1. kNN requires n ≥ 5 signatures (preferably n ≥ 20) for meaningful results
2. Labels (0/1) optional but required for classification/effect size metrics
3. Not a proof of security — diagnostic tool for known weaknesses only
4. Complex-plane invariants are geometric diagnostics, not direct cryptanalysis

### Future Considerations
- Rayon parallelization for large datasets (10k+ signatures)
- Additional lenses (e.g., lattice-based metrics)
- Streaming mode for memory-constrained environments
- Pre-built binaries for common platforms

### License
MIT

### References
- **Falsification framework**: `../FALSIFICATION_FRAMEWORK.md`
- **Signal exploration**: `../SIGNAL_EXPLORATION.md`
- **PS3 ECDSA bug**: fail0verflow presentation (27C3, 2010)
- **Android CVE-2013-4254**: Bitcoin wallet entropy failure
- **Cliff's Delta**: Romano et al. (2006)
