# Rust Crates - ECDSA Diagnostic Tools

This directory contains Rust implementations of ECDSA signature analysis tools, providing performance-critical components and WebAssembly-compatible modules.

## Production Crates

### hamming_hypercube_navigator

**Purpose**: 256-dimensional binary hypercube navigation for ECDSA signature space exploration

**Description**:
- Treats (r,s) signatures as points in 256-D mod-2 hypercube
- Implements greedy 1-bit descent search strategy
- Multi-bit "bursting asunder" when stuck in local minima
- Measures circular distance on Z_n and Hamming distance
- Public-key-only (NEVER uses private key)

**Build & Run**:
```bash
cd crates/hamming_hypercube_navigator
cargo build --release

./target/release/hamming_hypercube_navigator \
  --msg "TEST_MESSAGE" \
  --pubkey <hex_pubkey> \
  --r <hex_r> \
  --s <hex_s> \
  --max-steps 1000 \
  --burst-weight 4
```

**Key Features**:
- Greedy descent: Sample all 256 1-bit neighbors, pick strict improver
- Bursting: Multi-bit leaps (2/4/8 bits) to escape local minima
- Distance metrics: Circular distance for continuous, Hamming for discrete
- Public-key-only verification

**Status**: Production-ready ✓

---

### sig_geom_safety

**Purpose**: Null-forgery safety harness demonstrating why geometric forgery doesn't work

**Description**:
- Public-key-only ECDSA verification harness
- Tests random (r,s) pairs to show ~2^-256 acceptance probability
- Demonstrates vanishing size of valid signature manifold
- Educational proof that geometric approaches can't forge signatures
- WebAssembly compatible (wasm-pack)

**Build & Run**:
```bash
cd crates/sig_geom_safety

# Native demo
cargo run --example demo

# WebAssembly build
wasm-pack build --release --target web

# Run tests
cargo test
```

**Key Features**:
- `verify_pair()` - Public-key-only ECDSA verification
- `null_forgery_rejection_rate()` - Shows ~0% acceptance of random signatures
- `compress_pubkey()` - SEC1 public key compression
- wasm-pack compatible for web integration

**Status**: Production-ready ✓ (Educational/Safety tool)

---

### sigviz_core

**Purpose**: Interactive ECDSA signature diagnostics visualization (Rust/WASM core)

**Description**:
- R/S separation scatter plots (3D) - Isolates nonce surface vs signature path
- Walsh-Hadamard Transform spectral analysis - Frequency-domain fingerprints
- Hamming hypercube projections - Bit-space trajectory visualization
- Multi-scale lenses (byte, half, granular) - Microscope views
- Duplicate-r detection - Nonce reuse identification
- Falsification toggles - Inject known-bad patterns for testing
- Public-key-only, WebAssembly target

**Build & Run**:
```bash
cd crates/sigviz_core
wasm-pack build --target web

# Serve the web app
cd ../web/sigviz
python3 -m http.server 8000
# Open http://localhost:8000
```

**Input Format (CSV)**:
```csv
r,s
0x1234567890abcdef...,0x9876543210fedcba...
0xabcdef1234567890...,0xfedcba9876543210...
```

**Status**: Production-ready ✓

---

### p256_hamming_fault_eval

**Purpose**: P-256 (NIST) Hamming distance fault evaluation

**Description**:
- Evaluates Hamming distance properties for P-256 curve
- Fault analysis for NIST P-256 ECDSA
- Comparative analysis with secp256k1

**Build & Run**:
```bash
cd crates/p256_hamming_fault_eval
cargo build --release
./target/release/p256_hamming_fault_eval
```

**Status**: Experimental

---

## Experimental Crates (Research)

### gsa_probe

**Purpose**: Geometric signature analysis probe (experimental)

**Description**:
- Experimental geometric analysis techniques
- Research-grade code for exploring signature patterns
- May have incomplete documentation

**Build & Run**:
```bash
cd crates/gsa_probe
cargo build --release
./target/release/gsa_probe
```

**Status**: Experimental 🔬

---

### factorized_probe_v0_backup

**Purpose**: Backup of factorized probe version 0

**Description**:
- Archived version of factorized signature analysis
- Preserved for historical reference
- May not compile with latest Rust

**Status**: Archived (Backup)

---

### message_fingerprint_v1_backup

**Purpose**: Backup of message fingerprint version 1

**Description**:
- Archived version of message fingerprinting tool
- Preserved for historical reference
- May not compile with latest Rust

**Status**: Archived (Backup)

---

## Building All Crates

Build all production crates:
```bash
cd crates/hamming_hypercube_navigator && cargo build --release && cd ../..
cd crates/sig_geom_safety && cargo build --release && cd ../..
cd crates/sigviz_core && wasm-pack build --target web && cd ../..
cd crates/p256_hamming_fault_eval && cargo build --release && cd ../..
```

Or use the CI workflow (see `.github/workflows/rust.yml`)

## Dependencies

All crates use standard Rust cryptography libraries:
- `k256` - secp256k1 curve operations
- `p256` - NIST P-256 curve operations
- `sha2` - SHA-256 hashing
- `hex` - Hexadecimal encoding/decoding
- `wasm-bindgen` - WebAssembly bindings (for wasm crates)
- `serde`, `serde_json` - Serialization

## Testing

Run tests for all crates:
```bash
for crate in hamming_hypercube_navigator sig_geom_safety sigviz_core p256_hamming_fault_eval gsa_probe; do
  echo "Testing $crate..."
  cd crates/$crate && cargo test && cd ../..
done
```

## Public-Key-Only Principle

**CRITICAL**: All Rust crates strictly adhere to the public-key-only principle:

- ✅ **Public information used**: message, public key, signature (r,s)
- ✅ **Verification only**: Check if signature is valid
- ❌ **NEVER use private key**: No private key access anywhere in code
- ❌ **No forgery**: Cannot generate valid signatures without private key

## CI/CD

Rust crates are tested via GitHub Actions:
- `.github/workflows/rust.yml` - Rust CI workflow
- Runs on: push, pull_request
- Tests all crates with `cargo test`
- Checks formatting with `cargo fmt`
- Lints with `cargo clippy`

## WebAssembly Integration

Two crates support WebAssembly:

1. **sig_geom_safety**: Safety demonstration (web-compatible)
2. **sigviz_core**: Interactive visualization (web app)

Both use `wasm-pack` for building:
```bash
wasm-pack build --release --target web
```

Output: `pkg/` directory with:
- `*.wasm` - WebAssembly binary
- `*.js` - JavaScript bindings
- `*.d.ts` - TypeScript definitions

## Further Reading

- **Rust Navigator Status**: `../RUST_NAVIGATOR_STATUS.md`
- **Rust Experiments Summary**: `../RUST_EXPERIMENTS_SUMMARY.md`
- **Main Framework**: `../README_FRAMEWORK.md`
- **Falsification Framework**: `../FALSIFICATION_FRAMEWORK.md`

---

**All crates are public-key-only and for diagnostic/educational purposes**
