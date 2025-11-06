# sigviz_core

**WebAssembly core for geometric signature diagnostics**

## Purpose

This Rust/WASM library provides public-key-only diagnostic functions for analyzing ECDSA signatures using geometric and spectral techniques:

- **Walsh-Hadamard Transform (WHT)** - Frequency-domain spectral analysis
- **Hamming distance** - Bit-level distance measurements
- **Chunk marching** - 3D trajectory projections through signature space
- **R/S separation** - Independent analysis of nonce (r) and path (s) components
- **Multi-scale lenses** - Byte, half, and granular views
- **Duplicate detection** - Nonce reuse identification

## Safety Guarantees

- ✅ **Public-key-only**: Uses ONLY signature components (r,s) - never private keys
- ✅ **Diagnostic-only**: Visualization and detection, not signing or forging
- ✅ **No secrets**: All computations use publicly available data
- ❌ **Not a signing oracle**: Cannot generate valid signatures

## Building

### Prerequisites

- Rust toolchain (install from https://rustup.rs)
- wasm-pack (install with `cargo install wasm-pack`)

### Build for Web

```bash
cd sigviz_core
wasm-pack build --target web
```

This generates `pkg/` directory with:
- `sigviz_core.js` - JavaScript bindings
- `sigviz_core_bg.wasm` - WebAssembly module
- TypeScript definitions

## Functions

### `hamming_distance_hex(a_hex: string, b_hex: string) -> number`

Computes Hamming distance (number of differing bits) between two 256-bit hex values.

**Example:**
```javascript
const dist = hamming_distance_hex("0x1234...", "0x5678...");
console.log(`Hamming distance: ${dist} bits`);
```

### `wht_energy256_hex(x_hex: string) -> Float64Array`

Computes Walsh-Hadamard Transform power spectrum of 256 bits.

Returns normalized power at each of 256 frequencies. High peaks indicate periodic structure.

**Example:**
```javascript
const spectrum = wht_energy256_hex("0xabcd...");
// spectrum[i] = power at frequency i (0-255)
```

### `chunk_march_xyz_hex(x_hex: string) -> Float64Array`

Projects 256 bits as 32 chunks of 8 bits each, mapping to 3D coordinates.

Returns: `[x0, y0, z0, x1, y1, z1, ..., x31, y31, z31]` (96 values)

- x = W[0..2] (bits 0-2 popcount)
- y = W[3..5] (bits 3-5 popcount)
- z = W[6..7] (bits 6-7 popcount)

**Example:**
```javascript
const march = chunk_march_xyz_hex(s_hex);
for (let i = 0; i < 32; i++) {
  const x = march[i*3 + 0];
  const y = march[i*3 + 1];
  const z = march[i*3 + 2];
  // Plot (x, y, z) for chunk i
}
```

### `bytes_halves_features_hex(x_hex: string) -> Float64Array`

Multi-scale popcount features for different bit ranges.

Returns: `[sum(0..64), sum(64..128), sum(128..192), sum(0..128), sum(128..256)]`

**Example:**
```javascript
const features = bytes_halves_features_hex(r_hex);
const [q1, q2, q3, first_half, second_half] = features;
```

### `coords3_from_sig(r_hex: string, s_hex: string) -> Float64Array`

Deterministic 3D projection for scatter plot visualization.

Returns: `[x, y, z]` where:
- x = popcount(r[0..128])
- y = popcount(s[128..256]) / 128
- z = (top WHT peak index of r) / 255

**Example:**
```javascript
// R projection (nonce surface)
const r_coords = coords3_from_sig(r_hex, "0x0");

// S projection (linked path)
const s_coords = coords3_from_sig("0x0", s_hex);
```

### `duplicate_r_count(rs: {items: string[]}) -> number`

Counts how many r values appear more than once (nonce reuse detection).

**Example:**
```javascript
const r_values = dataset.map(d => d.r);
const dups = duplicate_r_count({items: r_values});
if (dups > 0) {
  console.warn(`Found ${dups} duplicate r values (nonce reuse!)`);
}
```

### `top_wht_peaks_hex(x_hex: string, k: number) -> Float64Array`

Returns top k frequency peaks from WHT spectrum.

Returns: `[idx0, power0, idx1, power1, ..., idx(k-1), power(k-1)]` (2k values)

**Example:**
```javascript
const peaks = top_wht_peaks_hex(r_hex, 10);  // Top 10 peaks
for (let i = 0; i < peaks.length; i += 2) {
  const freq_idx = peaks[i];
  const power = peaks[i+1];
  console.log(`Peak at frequency ${freq_idx}: ${power}`);
}
```

## Integration with Falsification Framework

This WASM core complements the existing falsification framework:

1. **Negative Controls**: Use with random signatures - should show no structure
2. **Positive Controls**: Use with known-vulnerable patterns - should light up
3. **Nonce Reuse**: `duplicate_r_count()` detects PS3/blockchain.info patterns
4. **Spectral Bias**: `wht_energy256_hex()` detects Android SecureRandom patterns
5. **R/S Separation**: Isolates nonce surface vs. signature path

## Example Usage

```javascript
import init, {
  coords3_from_sig,
  duplicate_r_count,
  wht_energy256_hex
} from "./pkg/sigviz_core.js";

await init();

// Load signatures from CSV or API
const signatures = [
  { r: "0x1234...", s: "0x5678..." },
  // ... more signatures
];

// Check for nonce reuse
const r_values = signatures.map(s => s.r);
const nonce_reuse = duplicate_r_count({items: r_values});
console.log(`Nonce reuse count: ${nonce_reuse}`);

// Analyze first signature
const {r, s} = signatures[0];
const spectrum = wht_energy256_hex(r);
const coords = coords3_from_sig(r, s);

console.log(`WHT peak power: ${Math.max(...spectrum)}`);
console.log(`3D position: (${coords[0]}, ${coords[1]}, ${coords[2]})`);
```

## References

- Complements `sig_geom_safety/` (null-forgery demonstration)
- Integrates with `falsification_framework.py` test suite
- Visualizes patterns from `secp256k1_geometric_analyzer.py`
- Supports analysis of `detection_test_data/` corpora

## License

MIT
