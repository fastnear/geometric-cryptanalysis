# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview - NEW STRUCTURE (v1.0.0)

This repository contains a **production-ready public-key-only ECDSA diagnostic framework** with frozen API (v1.0.0).

**Major Update (2025-11-01)**: Repository has been reorganized with professional package structure:
- Python framework moved to `src/`
- Rust crates consolidated under `crates/`
- Web applications under `web/`
- Documentation consolidated in `docs/`
- Experimental code archived in `attic/` and `archives/`

### Core Framework (Production)

1. **Python Diagnostic Framework** (`src/diagnostics/` - **Frozen API v1.0.0**)
   - `secp256k1_analyzer.py` - Production vulnerability detector
   - `falsification.py` - Falsification framework with rigorous controls
   - `signal_explorer.py` - Signal gradient exploration
   - `iteration_engine.py` - Autonomous technique refinement
   - `__init__.py` - Public API exports (semantic versioning)

2. **CLI Tools** (`src/tools/`)
   - `analyze.py` - Falsification analysis CLI
   - `vulnerability_demo.py` - Vulnerability comparison
   - `data_converter.py` - Data format conversion

3. **Supporting Libraries** (`src/lib/`)
   - `visualization.py` - Comprehensive visualization suite

4. **Test Suite** (`tests/`)
   - `test_random_baseline.py` - Negative control (pure random)
   - `test_same_nonce.py` - Negative control (same nonce)
   - `test_cross_curve.py` - Negative control (cross-curve)
   - `test_known_vulnerable.py` - Positive controls (PS3, Android CVE-2013-4254)
   - `test_injected_clustering.py` - Positive control (clustering)

### Rust Crates (`crates/`)

All Rust projects consolidated under `crates/` directory:

5. **hamming_hypercube_navigator/** - 256-D binary hypercube navigation
   - Public-key-only ECDSA diagnostic
   - Greedy 1-bit descent + multi-bit "bursting asunder" search
   - Tests discrete-continuous gap bridging

6. **sig_geom_safety/** - Null-forgery safety harness
   - Demonstrates vanishing size of valid signature manifold (~2^-256)
   - WebAssembly compatible (wasm-pack)
   - Educational proof that geometric approaches can't forge signatures

7. **sigviz_core/** - Interactive visualization (Rust/WASM)
   - R/S separation scatter plots (3D)
   - Walsh-Hadamard Transform spectral analysis
   - Hamming hypercube projections
   - Duplicate-r detection, falsification toggles

8. **p256_hamming_fault_eval/** - P-256 fault evaluation
9. **gsa_probe/** - Experimental geometric signature analysis probe
10. **nonce_viz/** - Nonce visualization tools

### JavaScript Validation Tools (Root directory)

11. **geo_ecdsa_probe.mjs** - 7 falsifiable hypotheses
12. **forge_claim_validator.mjs** - Forgery claim validation
13. **mirage_spec.mjs** - Mirage pattern specifications
14. **spherical_harmonics_probe.mjs** - Spherical harmonics analysis
15. **sph_cli.mjs** - Spherical harmonics CLI
16. **test_sh_warps.mjs** - SH warp testing

### Web Applications (`web/`)

17. **web/sigviz/** - Interactive signature visualizer
    - Single-file HTML + WASM
    - Load CSV, analyze in browser
    - 3D visualizations, duplicate-r detection

### Educational Tools (`educational/`)

18. **educational/geo.py** - Simplified geometric analysis demo
    - Educational only (simplified ECDSA, not production)
    - 6 geometric analysis techniques
    - 12-panel visualization suite

### Documentation (`docs/`)

All documentation consolidated in `docs/`:

19. **docs/API.md** - Complete API reference (v1.0.0)
20. **docs/FRAMEWORK.md** - Complete framework architecture
21. **docs/FALSIFICATION_FRAMEWORK.md** - Testing methodology
22. **docs/SIGNAL_EXPLORATION.md** - Gradient exploration
23. **docs/CONFORMANCE_BATTERY.md** - Conformance testing
24. **docs/SPHERICAL_HARMONICS_SPEC.md** - SH specification (v1.1.0)
25. **docs/RUST_NAVIGATOR_STATUS.md** - Rust navigator status
26. **docs/RUST_EXPERIMENTS_SUMMARY.md** - Rust experiments summary

### Archived Content

27. **attic/hyperspace_attack/** - Retracted forgery attempt (lessons learned)
28. **archives/historical/** - Retracted claims, historical documents
29. **archives/superseded/** - Deprecated experimental scripts

## Quick Start (Updated Paths)

```bash
# Python framework (NEW PATHS)
python -c "from src.diagnostics import SECP256K1Analyzer; a = SECP256K1Analyzer(); a.load_signatures_from_file('sigs.csv'); a.run_full_analysis()"

# CLI tools
python src/tools/analyze.py --input sigs.csv
python src/tools/vulnerability_demo.py

# Rust workspace (NEW - v1.0.0)
cargo build --release              # Build all crates in workspace
cargo test --workspace             # Test all crates
cargo fmt --all                    # Format all Rust code
cargo clippy --workspace           # Lint all crates

# Individual crate builds (if needed)
cd crates/hamming_hypercube_navigator && cargo build --release
./target/release/hamming_hypercube_navigator --msg "TEST" --pubkey <hex> --r <hex> --s <hex>

cd crates/sig_geom_safety
cargo run --example demo         # Native demo
wasm-pack build --release --target web  # WebAssembly build

# Web visualization (NEW PATHS)
cd web && npm install              # Install JavaScript tooling (first time only)
cd crates/sigviz_core && wasm-pack build --target web
cd ../../web/sigviz && python3 -m http.server 8000  # Open http://localhost:8000

# JavaScript validation (unchanged)
node geo_ecdsa_probe.mjs --in sigs.csv --curve secp256k1 --out report.json
node sph_cli.mjs --input sigs.json --Lmax 12 --warp quat4 --peaks --null 200

# Educational framework (NEW PATH)
python3 educational/geo.py
```

## Running the Tools

### Production Python Framework

**IMPORTANT**: Paths have changed! Use new import structure:

```python
# NEW (v1.0.0)
from src.diagnostics import (
    SECP256K1Analyzer,
    FalsificationFramework,
    FalsificationTest,
    SignalExplorer,
    IterationEngine
)

# Create analyzer
analyzer = SECP256K1Analyzer()
analyzer.load_signatures_from_file('signatures.csv')
report = analyzer.run_full_analysis()

# Check verdict
if report['summary']['verdict'] == 'FAIL':
    print("Vulnerabilities found!")
```

### Falsification Framework

```bash
# Run all tests
pytest tests/ -v

# Run specific test
python tests/test_random_baseline.py
```

### Rust Workspace (NEW - v1.0.0)

**Rust Workspace Setup**: All crates are now managed as a workspace with shared dependencies and unified build system.

```bash
# Build entire workspace
cargo build --release

# Test all crates
cargo test --workspace

# Format all Rust code
cargo fmt --all

# Lint all crates
cargo clippy --workspace --all-targets --all-features

# Build specific crate
cargo build -p hamming_hypercube_navigator --release

# Run specific crate's binary
cargo run -p hamming_hypercube_navigator --release -- --msg "TEST" --pubkey <hex>
```

**Benefits of Workspace**:
- Shared `target/` directory (faster builds, less disk space)
- Unified dependency resolution
- Single-command operations across all crates
- Better CI caching

### Educational Framework

```bash
# Educational demo (simplified ECDSA)
python3 educational/geo.py
```

## Configuration Files

### Core Configuration
- `analyzer_config.yaml` - SECP256K1Analyzer configuration
- `falsification_config.yaml` - Falsification framework configuration
- `config.yaml` - Educational framework configuration

### Python Configuration (v1.0.0)
- `pyproject.toml` - Python package metadata, pytest, coverage, mypy
- `ruff.toml` - **NEW** Ruff linting and formatting (replaces Black/flake8/isort)
- `requirements.txt` - Core dependencies

### Rust Configuration (v1.0.0)
- `Cargo.toml` - **NEW** Workspace definition for all crates
- `rust-toolchain.toml` - **NEW** Pinned Rust version (stable + rustfmt/clippy)
- `rustfmt.toml` - **NEW** Rust formatting rules (edition 2021, organized imports)

### Web/JavaScript Configuration (v1.0.0)
- `web/package.json` - **NEW** ESLint, Prettier, and npm scripts
- `web/.eslintrc.cjs` - **NEW** ESLint configuration (Standard style)
- `web/.prettierrc.json` - **NEW** Prettier formatting rules
- `web/.prettierignore` - **NEW** Files to exclude from Prettier

### Development Tools
- `.editorconfig` - **NEW** Editor consistency (cross-language)
- `.pre-commit-config.yaml` - **NEW** Pre-commit hooks (Ruff, Prettier, Rust fmt/clippy)
- `.gitignore` - Build artifacts, outputs, node_modules

## Output Directories

The framework generates outputs in several directories:

- `falsification_results/` - Falsification test results
- `iteration_results/` - Iteration engine history
- `signal_exploration/` - Signal gradient data
- `outputs/` - Educational framework visualizations
- `secp256k1_analysis/` - Vulnerability detector analysis
- `visualizations/` - General visualizations
- `detection_test_data/` - Test corpora
- `results/` - General results
- `cross_curve_exploration/` - Cross-curve visualizations (regenerable, excluded from archives)

## Architecture

### 1. Python Framework (`src/`)

**Structure:**
```
src/
├── diagnostics/        # Frozen API v1.0.0
│   ├── __init__.py     # Public API exports
│   ├── secp256k1_analyzer.py
│   ├── falsification.py
│   ├── signal_explorer.py
│   └── iteration_engine.py
├── tools/              # CLI tools
│   ├── analyze.py
│   ├── vulnerability_demo.py
│   └── data_converter.py
└── lib/                # Supporting libraries
    └── visualization.py
```

**Frozen API v1.0.0** - Semantic versioning applies. Breaking changes will increment major version.

### 2. Rust Crates (`crates/`)

**Structure:**
```
crates/
├── hamming_hypercube_navigator/  # 256-D hypercube navigation
├── sig_geom_safety/              # Null-forgery safety harness
├── sigviz_core/                  # Interactive visualization (WASM)
├── p256_hamming_fault_eval/      # P-256 fault evaluation
├── gsa_probe/                    # Experimental probe
├── nonce_viz/                    # Nonce visualization (NEW)
├── factorized_probe_v0_backup/   # Backup (may not compile, excluded from workspace)
└── message_fingerprint_v1_backup/ # Backup (may not compile, excluded from workspace)
```

**Workspace Configuration (v1.0.0)**:
- Root `Cargo.toml` manages all active crates as workspace members
- Shared `target/` directory for faster builds
- Unified dependency resolution
- Common build profiles (release: opt-level 3, LTO enabled)

### 3. Web Applications (`web/`)

```
web/
└── sigviz/                    # Interactive visualizer
    ├── index.html             # Single-file web app
    └── README.md              # Web app documentation
```

### 4. Documentation (`docs/`)

```
docs/
├── README.md                       # Documentation index
├── API.md                          # API reference (v1.0.0)
├── FRAMEWORK.md                    # Complete framework guide
├── FALSIFICATION_FRAMEWORK.md      # Testing methodology
├── SIGNAL_EXPLORATION.md           # Gradient exploration
├── CONFORMANCE_BATTERY.md          # Conformance testing
├── DETECTION_FRAMEWORK.md          # Detection framework
├── GEOMETRIC_DETECTION_FRAMEWORK.md # Geometric detection
├── SPHERICAL_HARMONICS_SPEC.md     # SH specification (v1.1.0)
├── RUST_NAVIGATOR_STATUS.md        # Rust navigator status
├── RUST_EXPERIMENTS_SUMMARY.md     # Rust experiments
├── FRAMEWORK_README.md             # Original framework README
├── COMPARATIVE_ANALYSIS.md         # Comparative analysis
└── COLLABORATION.md                # Collaboration guidelines
```

### 5. Archived Content

```
attic/
└── hyperspace_attack/          # Retracted forgery attempt
    └── README.md               # Explanation and lessons learned

archives/
├── historical/                 # Retracted claims
│   ├── FORGERY_CLAIM_RETRACTED.md
│   ├── HYPERSPACE_NAVIGATION_FINDINGS.md
│   └── WHY_0.00008_PERCENT_IS_NOT_CLOSE.md
└── superseded/                 # Deprecated experimental scripts
    ├── autonomous_exploration_fast.py
    ├── autonomous_exploration.py
    ├── iteration_*_*.py
    └── ... (14 files total)
```

## CI/CD

GitHub Actions workflows in `.github/workflows/`:

- **python.yml** - Python CI with coverage
  - Tests on Python 3.8-3.11
  - **Ruff** linting and formatting (v1.0.0 - replaces Black/flake8)
  - mypy type checking
  - pytest with coverage
  - Package building

- **rust.yml** - Rust CI + WASM builds
  - Tests on stable/beta Rust
  - **Workspace-aware** builds (v1.0.0)
  - Formatting (rustfmt), linting (clippy)
  - WASM builds with wasm-pack
  - Security audit

- **javascript.yml** - JavaScript validation
  - Tests on Node.js 14.x-20.x
  - **ESLint + Prettier** (v1.0.0 - new in web/)
  - Syntax checks, security checks

- **falsification.yml** - Falsification test suite
  - 5-stage comprehensive testing
  - Negative controls (random, same-nonce, cross-curve)
  - Positive controls (PS3, Android CVE-2013-4254, clustering)

## Dependencies

### Python Dependencies

Install core dependencies:
```bash
pip install -r requirements.txt
```

Install as package with development tools:
```bash
pip install -e .[dev]  # Includes ruff, pytest, mypy
```

**Core libraries**:
- `numpy` - Mathematical operations
- `matplotlib`, `seaborn` - Visualization
- `scipy` - Statistical analysis
- `scikit-learn` - PCA, DBSCAN clustering
- `pyyaml` - Configuration
- `pandas` - Data loading

**Development tools (v1.0.0)**:
- `ruff>=0.6.0` - **NEW** Fast Python linting and formatting (replaces Black/flake8/isort)
- `pytest>=7.0.0` - Testing framework
- `pytest-cov>=3.0.0` - Coverage reporting
- `mypy>=0.950` - Static type checking

### Rust Dependencies

**Workspace Management (v1.0.0)**: Dependencies managed via workspace `Cargo.toml` at repository root.

```bash
# Update all dependencies
cargo update

# Check for outdated dependencies
cargo outdated
```

**Common crate dependencies**:
- `k256` - secp256k1 curve operations
- `p256` - NIST P-256 curve operations
- `sha2` - SHA-256 hashing
- `hex` - Hexadecimal encoding/decoding
- `wasm-bindgen` - WebAssembly bindings
- `serde`, `serde_json` - Serialization

**Development tools**:
- `rust-toolchain.toml` - Pinned to stable Rust
- `rustfmt` - Code formatting (configured in `rustfmt.toml`)
- `clippy` - Linting

### JavaScript Dependencies

**Web tooling (v1.0.0)**: Development dependencies in `web/package.json`.

```bash
cd web
npm install              # Install ESLint, Prettier
npm run lint             # Run ESLint
npm run format:check     # Check Prettier formatting
npm run format           # Auto-format with Prettier
```

**Root-level JavaScript tools**: No external dependencies - uses Node.js built-ins only.
- `geo_ecdsa_probe.mjs`, `sph_cli.mjs`, etc. have no dependencies

## Development Workflow (v1.0.0)

### Pre-commit Hooks (Optional)

Install pre-commit hooks for automatic code quality checks:

```bash
pip install pre-commit
pre-commit install
```

This will automatically run before each commit:
- **Ruff** - Python linting and formatting
- **Prettier** - JavaScript/JSON/YAML formatting
- **rustfmt** - Rust code formatting
- **clippy** - Rust linting

### Manual Code Quality Checks

```bash
# Python
ruff check .              # Lint Python code
ruff format .             # Format Python code
ruff check --fix .        # Auto-fix issues
mypy src/diagnostics/     # Type check core modules

# Rust (workspace)
cargo fmt --all           # Format all Rust code
cargo clippy --workspace  # Lint all crates
cargo test --workspace    # Test all crates

# JavaScript (web/)
cd web
npm run lint              # ESLint
npm run format:check      # Check Prettier
npm run format            # Auto-format
```

### Testing

```bash
# Python unit tests
pytest tests/ -v

# Python with coverage
pytest --cov=src --cov-report=html

# Rust tests (workspace)
cargo test --workspace

# Falsification suite
pytest tests/ -v -k falsification
```

## Important Notes

### General
1. **Repository has been reorganized** - All paths updated (2025-11-01)
2. **Frozen API v1.0.0** - Python framework follows semantic versioning
3. **Multi-language**: Python (core), Rust (performance), JavaScript (validation)
4. **Public-Key-Only**: All tools strictly use public information
5. **Configuration System**: YAML-based with sensible defaults
6. **New Tooling (v1.0.0)**: Ruff (Python), Rust workspace, ESLint/Prettier (web/)

### Python Framework (src/)
1. **NEW IMPORT PATHS**: Use `from src.diagnostics import ...`
2. **Frozen API v1.0.0**: Breaking changes will increment major version
3. **Test imports updated**: All tests now import from `src.diagnostics`
4. **Relative imports**: Internal modules use relative imports (`.falsification`, `.signal_explorer`)

### Rust Crates (crates/)
1. **Workspace Structure (v1.0.0)**: All Rust projects managed as a workspace under `crates/`
2. **Public-Key-Only**: NEVER accesses or uses private keys
3. **WASM compatible**: sigviz_core and sig_geom_safety support WebAssembly
4. **Shared tooling**: Unified `rust-toolchain.toml` and `rustfmt.toml` at repository root
5. **Active crates**: hamming_hypercube_navigator, sig_geom_safety, sigviz_core, p256_hamming_fault_eval, gsa_probe, nonce_viz
6. **Backup crates**: factorized_probe_v0_backup and message_fingerprint_v1_backup may not compile (excluded from workspace)

### Documentation (docs/)
1. **Consolidated location**: All framework docs moved to `docs/`
2. **API Reference**: Complete frozen API docs in `docs/API.md`
3. **See docs/README.md**: Documentation index with all references

### Archived Content (attic/, archives/)
1. **hyperspace_attack/**: Retracted forgery attempt (lessons learned)
2. **archives/historical/**: Retracted claims, educational value
3. **archives/superseded/**: Deprecated experimental scripts (14 files)

## Ethical Considerations
- **Malware Analysis Warning**: This code analyzes cryptographic signatures - it should only be analyzed, not modified to create attacks
- **Responsible Disclosure**: If real vulnerabilities are found, follow responsible disclosure practices
- **Authorization Required**: Only analyze signatures you have permission to analyze

---

**Repository Structure Updated**: November 1, 2025
**API Version**: 1.0.0 (Frozen)
**Status**: Production-ready
**License**: Apache-2.0
