# Documentation Index

Complete documentation for the Geometric Signature Analysis (GSA) Framework.

## Quick Start

**New users start here**:
1. [Main README](../README.md) - Project overview and quick start
2. [FRAMEWORK.md](FRAMEWORK.md) - Complete framework guide
3. [API.md](API.md) - API reference for developers

## Core Framework Documentation

### Main Framework Guide
- **[FRAMEWORK.md](FRAMEWORK.md)** - Complete framework architecture and usage
- **[FRAMEWORK_README.md](FRAMEWORK_README.md)** - Original framework README
- **[FALSIFICATION_FRAMEWORK.md](FALSIFICATION_FRAMEWORK.md)** - Testing methodology with rigorous controls
- **[FALSIFICATION_SUMMARY.md](FALSIFICATION_SUMMARY.md)** - Summary of falsification approach
- **[SIGNAL_EXPLORATION.md](SIGNAL_EXPLORATION.md)** - Signal gradient exploration philosophy
- **[CONFORMANCE_BATTERY.md](CONFORMANCE_BATTERY.md)** - Conformance testing suite
- **[DETECTION_FRAMEWORK.md](DETECTION_FRAMEWORK.md)** - Detection framework details
- **[GEOMETRIC_DETECTION_FRAMEWORK.md](GEOMETRIC_DETECTION_FRAMEWORK.md)** - Geometric detection methodology

## Language-Specific Documentation

### Python Framework
- **[API.md](API.md)** - Python API reference
- **[FRAMEWORK.md](FRAMEWORK.md)** - Python framework usage

**Key Python Components**:
- `src/diagnostics/` - Core diagnostic framework
  - `secp256k1_analyzer.py` - Production vulnerability detector
  - `falsification.py` - Falsification testing framework
  - `signal_explorer.py` - Parameter space exploration
  - `iteration_engine.py` - Autonomous refinement
- `src/tools/` - CLI tools
- `src/lib/` - Supporting libraries

### Rust Crates
- **[RUST_NAVIGATOR_STATUS.md](RUST_NAVIGATOR_STATUS.md)** - Hamming navigator status
- **[RUST_EXPERIMENTS_SUMMARY.md](RUST_EXPERIMENTS_SUMMARY.md)** - Summary of Rust experiments
- **[../crates/README.md](../crates/README.md)** - Rust crates documentation

**Key Rust Components**:
- `hamming_hypercube_navigator` - 256-D binary hypercube navigation
- `sig_geom_safety` - Null-forgery safety demonstration
- `sigviz_core` - Interactive WASM visualization
- `p256_hamming_fault_eval` - P-256 fault evaluation

### JavaScript Tools
- **[Inline documentation]** - See `*.mjs` file headers

**Key JavaScript Tools**:
- `geo_ecdsa_probe.mjs` - 7 falsifiable hypotheses
- `forge_claim_validator.mjs` - Forgery claim validation
- `spherical_harmonics_probe.mjs` - Spherical harmonics analysis

### Web Applications
- **[../web/README.md](../web/README.md)** - Web applications documentation
- **[SPHERICAL_HARMONICS_SPEC.md](SPHERICAL_HARMONICS_SPEC.md)** - SH specification

## Testing Documentation

### Falsification Testing
- **[FALSIFICATION_FRAMEWORK.md](FALSIFICATION_FRAMEWORK.md)** - Complete testing methodology
- **[CONFORMANCE_BATTERY.md](CONFORMANCE_BATTERY.md)** - Conformance test suite

**Test Categories**:
1. **Negative Controls** - Should NOT detect structure
   - Pure random baseline
   - Same nonce, different keys
   - Cross-curve signatures

2. **Positive Controls** - SHOULD detect structure
   - PS3 nonce reuse bug
   - Android CVE-2013-4254 (biased RNG)
   - Injected clustering

**Quality Criteria**:
- False Positive Rate (FPR) ≤ 5%
- True Positive Rate (TPR) ≥ 90%
- Statistical Power ≥ 80%

### Test Files
Located in `../tests/`:
- `test_random_baseline.py` - Negative control (pure random)
- `test_same_nonce.py` - Negative control (same nonce)
- `test_cross_curve.py` - Negative control (cross-curve)
- `test_known_vulnerable.py` - Positive controls (PS3, Android)
- `test_injected_clustering.py` - Positive control (clustering)

## Research Documentation

### Analysis & Comparison
- **[COMPARATIVE_ANALYSIS.md](COMPARATIVE_ANALYSIS.md)** - Comparative analysis of techniques
- **[COLLABORATION.md](COLLABORATION.md)** - Collaboration guidelines

### Experimental Research
- **[../attic/hyperspace_attack/README.md](../attic/hyperspace_attack/README.md)** - Archived hyperspace attack experiments
- **[../archives/historical/](../archives/historical/)** - Historical documents and retracted claims

## Educational Resources

### Educational Framework
- **[../educational/README.md](../educational/README.md)** - Educational tools documentation

**Educational Tools**:
- `geo.py` - Simplified geometric analysis demonstration
- Uses simplified ECDSA (not production-grade)
- 6 geometric analysis techniques
- 12-panel visualization suite

### Learning Path
1. **Beginner**: Start with `educational/geo.py`
2. **Intermediate**: Read falsification framework docs
3. **Advanced**: Use production `src/diagnostics/` tools
4. **Expert**: Explore signal gradients and iteration engine

## Archived Documentation

Historical documents preserved for reference:

### Archives Directory
Located in `../archives/`:
- `historical/FORGERY_CLAIM_RETRACTED.md` - Retracted forgery claim (lessons learned)
- `historical/HYPERSPACE_NAVIGATION_FINDINGS.md` - Hyperspace navigation findings
- `historical/WHY_0.00008_PERCENT_IS_NOT_CLOSE.md` - Distance metric analysis
- `superseded/` - Deprecated experimental scripts (14 files)

## Configuration Documentation

### Python Configuration
- **`config.yaml`** - Educational framework configuration
- **`analyzer_config.yaml`** - SECP256K1 analyzer configuration
- **`falsification_config.yaml`** - Falsification framework configuration

### Build Configuration
- **`../pyproject.toml`** - Python package configuration
- **`../crates/*/Cargo.toml`** - Rust crate configurations
- **`../.github/workflows/`** - CI/CD workflows

## API Documentation

### Python API
- **[API.md](API.md)** - Complete Python API reference

**Main Classes**:
- `SECP256K1Analyzer` - Production vulnerability detector
- `FalsificationFramework` - Testing framework
- `FalsificationTest` - Test base class
- `SignalExplorer` - Signal gradient explorer
- `IterationEngine` - Autonomous refinement

**Frozen API v1.0.0** - Semantic versioning applies

### Rust API
- **Inline documentation** - See `crates/*/src/lib.rs`
- Run: `cargo doc --open` in each crate directory

### JavaScript API
- **Inline documentation** - See `*.mjs` file headers
- No external dependencies (Node.js built-ins only)

## Security Documentation

- **[../SECURITY.md](../SECURITY.md)** - Security policy and responsible disclosure

**Public-Key-Only Principle**:
- ✅ Uses only public information (signatures, public keys)
- ❌ NEVER uses private keys
- ❌ Cannot forge signatures

## Contributing Documentation

- **[COLLABORATION.md](COLLABORATION.md)** - Collaboration guidelines
- **[../CLAUDE.md](../CLAUDE.md)** - Developer guide for Claude Code

## Documentation Standards

### Markdown Style
- Use headers (#, ##, ###) for structure
- Code blocks with language specification
- Links to related documents
- Examples with expected output

### API Documentation
- Docstrings for all public functions/classes
- Type hints in Python
- Examples in docstrings
- Parameter descriptions
- Return value descriptions

### Test Documentation
- Describe test purpose in header
- Expected outcomes
- Falsifies which claim
- Sample size requirements

## Building Documentation

### Python Documentation
```bash
# Install sphinx
pip install sphinx sphinx-rtd-theme

# Build HTML docs (future)
cd docs && make html
```

### Rust Documentation
```bash
# Build Rust docs
cd crates/hamming_hypercube_navigator
cargo doc --open

# Or build all
for crate in crates/*; do
  cd $crate && cargo doc && cd ../..
done
```

## Documentation Roadmap

### Completed ✅
- [x] Main framework documentation
- [x] Falsification framework guide
- [x] Signal exploration guide
- [x] Security policy
- [x] Crates documentation
- [x] Web applications documentation

### In Progress 🔄
- [ ] API.md reference (in progress)
- [ ] Sphinx-based HTML documentation
- [ ] Tutorial series
- [ ] Video walkthroughs

### Planned 📋
- [ ] Jupyter notebooks with examples
- [ ] Interactive documentation
- [ ] Architecture diagrams
- [ ] Performance benchmarks documentation

## Quick Reference

| Task | Documentation |
|------|---------------|
| Get started | [README.md](../README.md) |
| Understand framework | [FRAMEWORK.md](FRAMEWORK.md) |
| Test techniques | [FALSIFICATION_FRAMEWORK.md](FALSIFICATION_FRAMEWORK.md) |
| Explore signals | [SIGNAL_EXPLORATION.md](SIGNAL_EXPLORATION.md) |
| Use Python API | [API.md](API.md) |
| Use Rust crates | [../crates/README.md](../crates/README.md) |
| Deploy web app | [../web/README.md](../web/README.md) |
| Report vulnerabilities | [../SECURITY.md](../SECURITY.md) |
| Understand retracted claims | [../archives/historical/](../archives/historical/) |

---

**Last Updated**: November 1, 2025
**Documentation Version**: 1.0.0
