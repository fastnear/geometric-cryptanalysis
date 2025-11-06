# Web Applications and Interactive Tools

This directory contains web-based visualization and interactive diagnostic tools for ECDSA signature analysis.

## Architecture (v2.0 - Modular)

**NEW**: Shared library modules in `web/lib/` provide reusable components:

- **`seeded-rng.js`** - Deterministic PRNG (mulberry32) for reproducible simulations
- **`csv-parser.js`** - Unified CSV parsing (hex/decimal, flexible headers)
- **`analysis-core.js`** - Common metrics (duplicate-R, variance, entropy, WHT, clustering)
- **`plot-templates.js`** - Reusable Plotly configurations (3D scatter, 2D, bar, line, heatmap)
- **`sph-integration.js`** - Spherical harmonics leakage integration (optional, graceful fallback)

All web applications can import these modules for consistent analysis and visualization.

## Applications

### sigviz/ - Unified Signature Analysis Framework

**Purpose**: Comprehensive browser-based ECDSA signature diagnostic visualization

**Features**:
- **H₁ Falsification Test** - "Turing Machine" test: same message, different keys (no signal = security)
- **3D Clustering Visualization** - Compare robust vs flawed datasets (Android, PS3, simulated)
- **Multi-Scale Lenses** - Byte-level and half-level granularity views
- **WHT Spectral Analysis** - Walsh-Hadamard Transform power spectrum (256 frequencies)
- **Hamming March** - Chunk-by-chunk 3D trajectory (position, entropy, GCD features)
- **Complex Residuals** - (r−μ_r, s−μ_s) 2D scatter plots
- **Duplicate-R Detection** - Automatic nonce reuse identification
- **Spherical Harmonics Leakage** - Optional SH analysis (if `sph_leakage.js` available)
- **Real Dataset Loading** - Android CVE-2013-4254, PS3 nonce reuse

**Technology Stack**:
- **Core**: Pure JavaScript (ES6 modules) + shared `web/lib/` modules
- **Frontend**: Single-file HTML with Plotly.js for 3D visualization
- **Optional**: Rust WASM (`crates/sigviz_core/`) for performance-critical operations
- **Optional**: Spherical harmonics (`sph_leakage.js` in project root)

**How to Run**:
```bash
# Serve web app (from repository root)
python3 -m http.server 8000

# Open browser
# Navigate to http://localhost:8000/web/sigviz/

# The app will:
# 1. Load shared modules from ../lib/
# 2. Optionally load ../../sph_leakage.js if present
# 3. Bootstrap with deterministic simulated dataset
```

**Key Improvements (v2.0)**:
- ✅ **No Tailwind @apply issues** - Uses plain CSS custom properties
- ✅ **Deterministic simulations** - Seeded RNG for reproducible demos
- ✅ **Unified module architecture** - Shared code across dashboards
- ✅ **Spherical harmonics integration** - Optional leakage lens
- ✅ **Real dataset support** - Android, PS3 CSVs from `detection_test_data/`
- ✅ **Clean lifecycle management** - One event path per plot
- ✅ **Accessible UI** - Focus rings, keyboard navigation, consistent styling

**Input Format (CSV)**:
```csv
r,s
0x1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef,0x9876543210fedcba9876543210fedcba9876543210fedcba9876543210fedcba
0xabcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890,0xfedcba9876543210fedcba9876543210fedcba9876543210fedcba9876543210
```

**Interactive Features**:
- Load CSV or simulate random dataset
- Toggle falsification patterns (nonce reuse, bias, periodicity)
- Inspect individual signatures with march + WHT views
- Real-time statistics (duplicate-r count, S-Y variance)
- Rotate/zoom 3D plots

**Use Cases**:
- Detect nonce reuse vulnerabilities (duplicate r values)
- Identify biased random number generators
- Visualize geometric patterns in signature space
- Educational demonstrations of signature properties
- Falsification testing (inject known-bad patterns, verify detection)

---

## JavaScript CLI Tools

JavaScript validation and analysis tools are located in the **project root**:

- `geo_ecdsa_probe.mjs` - 7 falsifiable hypotheses (LSB uniformity, prime residues, u-space coupling, WHT spectral)
- `forge_claim_validator.mjs` - Forgery claim validation
- `mirage_spec.mjs` - Mirage pattern specifications
- `spherical_harmonics_probe.mjs` - Spherical harmonics analysis
- `sph_cli.mjs` - Spherical harmonics CLI
- `test_sh_warps.mjs` - Spherical harmonics warp testing

These are **Node.js CLI tools**, not web applications. See project root README for usage.

---

## Building from Source

### Prerequisites

1. **Rust toolchain** (for WASM compilation):
   ```bash
   curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
   ```

2. **wasm-pack** (for WebAssembly builds):
   ```bash
   cargo install wasm-pack
   ```

3. **Python 3** (for local web server):
   ```bash
   python3 --version  # Should be 3.7+
   ```

### Build Steps

1. **Build sigviz WASM core**:
   ```bash
   cd crates/sigviz_core
   wasm-pack build --release --target web
   ```

   This creates `pkg/` directory with:
   - `sigviz_core_bg.wasm` - WebAssembly binary
   - `sigviz_core.js` - JavaScript bindings
   - `sigviz_core.d.ts` - TypeScript definitions

2. **Link WASM package to web app**:
   ```bash
   # The index.html already references the correct path
   # No additional steps needed if built in crates/sigviz_core
   ```

3. **Serve the application**:
   ```bash
   cd web/sigviz
   python3 -m http.server 8000
   ```

   Or use any static file server (nginx, Apache, etc.)

---

## Development

### Modifying the Visualization

1. **Update Rust core** (`crates/sigviz_core/src/lib.rs`):
   - Add new analysis functions
   - Modify data structures
   - Implement new metrics

2. **Rebuild WASM**:
   ```bash
   cd crates/sigviz_core
   wasm-pack build --target web
   ```

3. **Update HTML** (`web/sigviz/index.html`):
   - Add new UI controls
   - Update Plotly.js visualizations
   - Wire up new WASM functions

4. **Test locally**:
   ```bash
   cd web/sigviz
   python3 -m http.server 8000
   ```

### Testing with Sample Data

**Generate test signatures** (Python):
```python
import secrets
import csv

n = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

with open('test_sigs.csv', 'w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(['r', 's'])
    for _ in range(100):
        r = secrets.randbelow(n - 1) + 1
        s = secrets.randbelow(n - 1) + 1
        writer.writerow([hex(r), hex(s)])
```

Then load `test_sigs.csv` in the web interface.

---

## Security Considerations

### Public-Key-Only Principle

**All web tools are strictly public-key-only**:
- ✅ Analyze signatures (r, s) - public information
- ✅ Detect vulnerabilities (nonce reuse, bias) - diagnostic only
- ❌ **NEVER** request or use private keys
- ❌ **NEVER** sign messages or generate signatures
- ❌ **NEVER** transmit sensitive data to external servers

### Data Privacy

- All analysis happens **client-side** (in browser)
- No data sent to external servers
- CSV files processed entirely in browser memory
- Safe to analyze sensitive signature sets (they never leave your machine)

### Browser Compatibility

**Tested on**:
- Chrome 90+
- Firefox 88+
- Safari 14+
- Edge 90+

**Requirements**:
- WebAssembly support (all modern browsers)
- ES6 modules support
- Plotly.js compatibility

---

## Deployment

### Static Hosting

Deploy to any static host:
- GitHub Pages
- Netlify
- Vercel
- AWS S3 + CloudFront
- Your own server

**Example: GitHub Pages**:
```bash
# 1. Build WASM
cd crates/sigviz_core
wasm-pack build --release --target web

# 2. Copy to gh-pages branch
git checkout -b gh-pages
cp -r web/sigviz/* .
git add .
git commit -m "Deploy sigviz"
git push origin gh-pages

# 3. Enable GitHub Pages in repository settings
```

### Docker Container

```dockerfile
FROM nginx:alpine
COPY web/sigviz /usr/share/nginx/html
COPY crates/sigviz_core/pkg /usr/share/nginx/html/pkg
EXPOSE 80
```

Build and run:
```bash
docker build -t sigviz .
docker run -p 8080:80 sigviz
```

---

## Further Reading

- **Main Framework**: `../README_FRAMEWORK.md`
- **Falsification Framework**: `../FALSIFICATION_FRAMEWORK.md`
- **Rust Navigator**: `../RUST_NAVIGATOR_STATUS.md`
- **WASM Core**: `../crates/sigviz_core/README.md`

---

**All web tools are public-key-only and for diagnostic/educational purposes**
**No private keys ever used or requested**
