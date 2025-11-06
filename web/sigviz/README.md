# Unified Geometric Signature Analysis Framework

**Interactive browser-based visualization for ECDSA signature diagnostics (v2.0)**

## Overview

This is a comprehensive, single-file web application providing real-time, interactive visualization of geometric and spectral properties of ECDSA signatures. All analysis is **public-key-only** - no private keys are used or required.

**New in v2.0**: Modular architecture with shared libraries, deterministic simulations, spherical harmonics integration, and real dataset support (Android CVE-2013-4254, PS3 nonce reuse).

## Features

### 1. H₁ Falsification Test ("Turing Machine" Test)

**Core Security Proof**:
- **Hypothesis**: Same message across different keys produces "shape" signature
- **Test**: Generate independent random bit marches for three cases:
  - Plot A: r value (Key 1)
  - Plot B: s value (Key 1, same message)
  - Plot C: s value (Key 2, same message)
- **Expected**: Plots B and C show NO correlation (independent random walks)
- **Interpretation**: If message "shape" existed, B and C would rhyme. They don't. ✓

This is the clearest proof of security: **lack of signal across keys**.

### 2. 3D Clustering Visualization

Compare **robust** vs **flawed** datasets:

- **Robust (Blue)**: Uniform cloud in 3D space
- **Flawed (Orange)**: Lines, planes, or tight clusters

**Available Datasets**:
- **Simulate: Robust** - Random uniform distribution (200 sigs)
- **Simulate: Flawed** - Constrained r-values (nonce reuse pattern)
- **Load Android** - CVE-2013-4254 (related-nonce RNG fault)
- **Load PS3** - Egregious nonce reuse (k=4, all sigs share one r)

### 3. Multi-Scale Lenses

**Lens 1 - Halves:**
- Sums bits [0-127], [128-255]
- Reveals coarse-grained patterns

**Lens 2 - Bytes:**
- Sums bits [0-63], [64-127], [128-191]
- Reveals byte-level structure

**Purpose**: Different lenses expose different vulnerabilities. A line in one lens may be a knot in another.

### 4. Complex Residuals

Top-down 2D scatter plots of (r − μ_r, s − μ_s):

- **Robust**: Round cloud (uniform distribution)
- **Flawed**: Smears along r-axis (related nonces)

### 5. WHT "Spectral Fingerprint"

Walsh-Hadamard Transform power spectrum:

- **Robust**: Flat spectrum (no structure)
- **Flawed**: Low-order spikes (predictability)

### 6. Statistics Dashboard

Real-time metrics:

- **Duplicate-R Count** - Detects nonce reuse (r value collisions)
- **Y-Axis Variance** - Measures spread in S projection
- **SH Leakage (Optional)** - Spherical harmonics leakage score (if `sph_leakage.js` available)
  - Format: `0.0234 (l*=3)` where l* is dominant harmonic degree
  - Interpretation: <0.05 = uniform, 0.05-0.10 = investigate, >0.10 = structure detected

### 7. Void Detection (NEW in v2.1)

**Purpose**: Detect "forbidden regions" in signature space - areas systematically avoided by flawed RNGs.

**Visualization**:
- **Robust Corpus**: Uniformly fills [0,1]³ space
- **Flawed Corpus**: Avoids spherical void region (center: [0.5, 0.5, 0.5], radius: 0.3)

**Interpretation**:
- Void = structure = non-randomness
- Real-world example: Bitcoin weak k signatures avoided certain ranges

### 8. Animated Braid of Complexity (NEW in v2.1)

**Purpose**: Visualize signature as 3D path through (position, entropy, GCD) space.

**Features**:
- **Frame-by-frame animation**: Watch 32 8-bit chunks march through space
- **Complexity metrics**:
  - **Arc Length**: Total path length in 3D (higher = more complex)
  - **Winding Number**: Total rotations around origin (units of 2π)
  - **Curvature Variance**: Smoothness of path (high = erratic)
- **Reduced Motion**: Auto-detects `prefers-reduced-motion` and disables animation

**Controls**:
- "Play Animation" button - Trigger animation manually
- Auto-plays on page load (after 1.5s delay)

### 9. Sonification (NEW in v2.1)

**Purpose**: "Hear" signature properties through audio representation.

**Modes**:
- **Robust Hum**: Steady 330 Hz sine wave (pure randomness)
- **Flawed Hum**: 440 Hz with 5 Hz frequency modulation (structure/wobble)

**Technical Details**:
- Uses Web Audio API
- Duration: 2 seconds
- Volume: 12% (gentle)
- Fade in/out envelope to avoid clicks

**Interpretation**:
The "wobble" in the flawed hum represents predictability or structure in the signature - the audio analog of visual clustering.

### 10. LLL Reduction Conceptual (NEW in v2.1)

**Purpose**: Illustrate lattice basis reduction concept for signature analysis.

**Visualization**:
- **Left Plot**: Zoomed cluster view (byte-level lens)
- **Right Plot**: Basis vector comparison
  - **Robust**: 3 orthogonal unit vectors (independent dimensions)
  - **Flawed**: 2 near-orthogonal + 1 short vector (reduced basis = exploitable)

**Interpretation**:
LLL algorithm finds short vectors in lattice. In signature context:
- Short vector in (r,s) space → linear relation → private key recovery
- This is **conceptual** - real LLL requires actual nonce/key data

## Quick Start

### Prerequisites

**No build required!** The app is pure JavaScript with modular imports.

Optional: `sph_leakage.js` in repository root for spherical harmonics analysis.

### Run the App

From **repository root**:

```bash
python3 -m http.server 8000
```

Open browser: **http://localhost:8000/web/sigviz/**

The app will:
1. Load shared modules from `../lib/`
2. Optionally load `../../sph_leakage.js` (graceful fallback if missing)
3. Bootstrap with deterministic simulated dataset (seed=1337)

### Alternative Servers

**Node.js (http-server):**
```bash
npm install -g http-server
http-server -p 8000
```

**VS Code Live Server:**
- Right-click `index.html` → "Open with Live Server"

## Usage

### Simulate Data

Click buttons to switch datasets:

- **Simulate: Robust** - Uniform random (no vulnerabilities)
- **Simulate: Flawed** - Clustered r-values (nonce reuse pattern)
- **Load Android** - Real CVE-2013-4254 signatures
- **Load PS3** - Real PlayStation 3 ECDSA failure (k=4)

All simulations use **seeded RNG (seed=1337)** for reproducibility.

### Load Custom CSV Data

Manually load your own signature data:

**CSV Format:**
```csv
r,s
0x1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef,0x9876543210fedcba9876543210fedcba9876543210fedcba9876543210fedcba
0xabcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890,0xfedcba9876543210fedcba9876543210fedcba9876543210fedcba9876543210
```

Also supports: `r_hex,s_hex` or plain `r,s` with decimal values.

Place CSV in `../../detection_test_data/` and load via buttons, or modify code to load from custom path.

## Interpretation Guide

### Clean Signatures (Expected)

- **3D scatter**: Uniform blue cloud (robust)
- **Duplicate-r**: 0
- **Y-axis variance**: Moderate (e^77 scale)
- **WHT spectrum**: Flat (no strong peaks)
- **Residuals**: Round cloud
- **SH leakage**: <0.05 (if available)

### Nonce Reuse (PS3/Blockchain.info Pattern)

- **3D scatter**: Orange line or tight cluster
- **Duplicate-r**: >0 (indicates reuse)
- **Residuals**: Vertical line (same r, different s)
- **Critical**: Private key can be recovered!

### Biased RNG (Android SecureRandom Pattern)

- **3D scatter**: Compressed cloud (small range)
- **WHT spectrum**: Strong low-order peaks
- **SH leakage**: 0.10-0.30 (moderate structure)
- **Indicates**: Predictable nonce generation

### Periodic Structure (Toy Example)

- **3D scatter**: Striations or bands
- **WHT spectrum**: Sharp spikes at specific frequencies
- **March**: Repetitive patterns

## Technical Details

### Modular Architecture (v2.0)

**Shared Libraries** (`web/lib/`):

1. **`seeded-rng.js`**
   - `createSeededRNG(seed)` - Deterministic PRNG (mulberry32)
   - `generateRandomBits(seed, n)` - Reproducible bit arrays
   - `shuffleArray(array, seed)` - Fisher-Yates shuffle

2. **`csv-parser.js`**
   - `loadSignatureCSV(url)` - Fetch and parse CSV
   - `parseSignatureCSV(text)` - Parse raw CSV text
   - `hexToBytes(hex)` / `bytesToHex(bytes)` - Conversions

3. **`analysis-core.js`**
   - `detectDuplicateR(rValues)` - Nonce reuse detection
   - `variance(values)`, `mean(values)`, `stdDev(values)` - Statistics
   - `computeResiduals(data)` - (r−μ, s−μ) residuals
   - `shannonEntropy(bits)` - Bit entropy
   - `projectBraid(bits256)` - 3D march projection
   - `syntheticWHTSpectrum(N, kind, seed)` - Demo WHT spectrum
   - `projectBraidWithStats(bits256)` - **NEW**: Enhanced braid with arc/winding/curvature
   - `generateVoidCloud(rng, N, center, radius)` - **NEW**: Void detection corpus
   - `generateLLLBasisConcept()` - **NEW**: LLL basis vectors (conceptual)

4. **`plot-templates.js`**
   - `plot3DScatter(id, traces, title, axisLabels)` - 3D scatter
   - `plot2DScatter(id, x, y, title, color, axisLabels)` - 2D scatter
   - `plotBar(id, x, y, title, color, axisLabels)` - Bar chart
   - `plotMarch3D(id, data, title, ranges)` - March trajectory
   - `plotAnimatedBraid(id, braidData, title, color, animate)` - **NEW**: Animated 3D braid
   - `plotVoid3D(id, cloudData, title, color, voidInfo)` - **NEW**: 3D void visualization
   - `plotLLLVectors(id, vectors, title, colors)` - **NEW**: LLL basis vectors
   - `cancelAnimation(id)` - **NEW**: Animation cleanup
   - `COLORS` - Consistent color palette

5. **`sph-integration.js`**
   - `computeLeakage(signatures, options)` - SH leakage score
   - `nullCalibrate(signatures, options)` - Randomization test
   - `assessLeakageSeverity(leakage, zScore)` - Severity levels
   - `formatLeakageShort(result)` - Compact display format

6. **`audio-utils.js`** (NEW in v2.1)
   - `playSignatureHum({flawed, duration, volume})` - Signature sonification
   - `getAudioContext()` / `resumeAudioContext()` - Web Audio API management
   - `stopAllAudio()` - Cleanup active oscillators
   - `playSignatureMarch(bits256, tempo)` - Bonus: 32-note sequence
   - `isAudioSupported()` / `getAudioState()` - Feature detection

### Key Improvements (v2.0 → v2.1)

**v2.0 (Modular Foundation)**:
- ✅ **No Tailwind @apply** - Fixed CSS with custom properties
- ✅ **Deterministic simulations** - Seeded RNG (seed=1337)
- ✅ **Clean Plotly lifecycle** - One event path per plot
- ✅ **Spherical harmonics** - Optional graceful integration
- ✅ **Real datasets** - Android, PS3 from `detection_test_data/`
- ✅ **Accessible UI** - Focus rings, keyboard navigation
- ✅ **Analyst's Slate theme** - Consistent design language

**v2.1 (Enhanced Visualizations)** - NEW:
- ✅ **Void detection** - Forbidden region visualization (3D scatter)
- ✅ **Animated braid** - Frame-by-frame path animation with complexity metrics
- ✅ **Sonification** - Audio representation (robust hum vs flawed wobble)
- ✅ **LLL conceptual** - Lattice basis reduction visualization
- ✅ **Auto-animation** - Braid animates on page load (1.5s delay)
- ✅ **Reduced motion support** - Respects `prefers-reduced-motion` media query
- ✅ **Audio utils module** - Reusable Web Audio API components

### Performance

- Simulates 200 signatures instantly
- Real-time updates (<100ms)
- Handles datasets up to ~1000 signatures smoothly
- Larger datasets may experience lag (browser limitation)

### Browser Compatibility

Requires modern browser with:
- ES6 modules
- Fetch API
- Plotly.js compatibility

Tested on:
- Chrome 90+
- Firefox 88+
- Safari 14+
- Edge 90+

## Integration with Framework

### CSV Export from Python Tools

Generate CSV from existing analyzers:

```python
# From secp256k1_geometric_analyzer.py
from src.diagnostics import SECP256K1Analyzer
import pandas as pd

analyzer = SECP256K1Analyzer()
analyzer.load_signatures_from_file('sigs.json')

signatures = [
    {"r": hex(sig['r']), "s": hex(sig['s'])}
    for sig in analyzer.signatures
]

df = pd.DataFrame(signatures)
df.to_csv("detection_test_data/custom_signatures.csv", index=False)
```

Then load in web app via dataset buttons.

### Falsification Framework

This web app demonstrates the **falsification battery** philosophy:

1. **Hypothesis**: "Geometric lenses detect RNG flaws"
2. **Negative test**: Clean data shows no structure ✓
3. **Positive test**: Known-bad patterns light up ✓
4. **Conclusion**: Technique is SUPPORTED

Mirrors Python test suite:
- `tests/test_random_baseline.py` (negative control)
- `tests/test_known_vulnerable.py` (positive control: PS3, Android)

## Safety & Ethics

- **Public-key-only**: No private keys used or accessible
- **Diagnostic purpose**: Detection and education, not attack
- **No signing oracle**: Cannot generate valid signatures
- **Client-side only**: No data sent to external servers
- **Ethical use**: Analyze only signatures you have permission to analyze

## References

- **Python Framework**: `src/diagnostics/` (v1.0.0 frozen API)
- **Falsification Tests**: `tests/test_*.py`
- **Detection Framework**: `docs/DETECTION_FRAMEWORK.md`
- **Spherical Harmonics**: `docs/SPHERICAL_HARMONICS_SPEC.md` (v1.1.0)
- **Rust Navigator**: `crates/hamming_hypercube_navigator/`

## Future Enhancements

Potential additions (not yet implemented):

- [ ] WebAssembly integration (`crates/sigviz_core/`) for performance
- [ ] CSV upload widget (replace dataset buttons)
- [ ] Export reports (JSON, PNG plots)
- [ ] Batch processing (multiple CSVs)
- [ ] Animated transitions between datasets

## License

Apache-2.0 (matches repository license)

---

**All tools are public-key-only and for diagnostic/educational purposes**
**No private keys ever used or requested**
