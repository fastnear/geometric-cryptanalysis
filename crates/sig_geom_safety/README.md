# sig_geom_safety

**Public-key-only ECDSA null-forgery demonstration harness**

## Purpose

This Rust/WebAssembly library demonstrates why "walking the manifold" in (r,s)-space cannot replace the missing secret key `d` in ECDSA signature verification.

### Key Demonstrations

1. **Vanishingly small valid manifold**: For a fixed public key Q and message hash h, valid (r,s) pairs occupy approximately 1/n of the signature space, where n ≈ 2^256 for secp256k1.

2. **Random rejection rate**: Random or "guided" proposals hit the valid manifold with probability ~2^-256 on secp256k1.

3. **Public-key-only verification**: All functions use ONLY the public key, message hash, and signature components—never the private key.

## Safety Guarantees

- ✅ Uses ONLY message hash, public key Q, and signature (r,s)
- ✅ NEVER uses or accesses private key d
- ✅ Implements black-box ECDSA verification
- ❌ Does NOT compute s from d (not a signing oracle)

**Any `verified:true` output is a statistical fluke worth logging, NOT a forgery method.**

## Building

### Native Rust

```bash
cargo build --release
cargo test
```

### WebAssembly (for web integration)

```bash
# Install wasm-pack if needed
cargo install wasm-pack

# Build for web
wasm-pack build --release --target web
```

This generates a `pkg/` directory with JavaScript bindings.

## Usage

### Rust API

```rust
use sig_geom_safety::*;

// Parse components
let pubkey = parse_pubkey("02a1b2c3...")?;
let msg_hash = hex32("d4e5f6...")?;
let r = scalar_from_32(&hex32("123456...")?).unwrap();
let s = scalar_from_32(&hex32("789abc...")?).unwrap();

// Verify signature
let valid = verify_pair_internal(pubkey, msg_hash, r, s);
```

### JavaScript/WebAssembly API

```javascript
import init, { verify_pair, null_forgery_rejection_rate } from './pkg/sig_geom_safety.js';

await init();

// Verify a signature
const valid = verify_pair(
    "02a1b2c3...",  // pubkey (hex)
    "d4e5f6...",    // msg_hash (hex)
    "123456...",    // r (hex)
    "789abc..."     // s (hex)
);
console.log(`Signature valid: ${valid}`);

// Demonstrate rejection rate
const result = null_forgery_rejection_rate(
    pubkey_hex,
    msg_hash_hex,
    1000000  // 1 million trials
);
console.log(`Accepted: ${result.accepts} / ${result.trials}`);
// Expected output: Accepted: 0 / 1000000 (or maybe 1 if extremely lucky)
```

## Functions

### `verify_pair(pubkey_hex, msg_hash_hex, r_hex, s_hex)`

Verifies an ECDSA signature using public-key-only verification.

**Algorithm:**
1. Compute u1 = h/s mod n
2. Compute u2 = r/s mod n
3. Compute P = u1·G + u2·Q
4. Valid if r == x(P) mod n

**Returns:** `true` if valid, `false` otherwise

### `null_forgery_rejection_rate(pubkey_hex, msg_hash_hex, trials)`

Samples random (r,s) pairs and counts how many verify as valid signatures.

**Purpose:** Demonstrates that random proposals almost never land on the valid manifold.

**Returns:** Object with `{ trials, accepts }` where `accepts` is typically 0.

### `compress_pubkey(pubkey_hex)`

Converts a public key to SEC1 compressed format (33 bytes).

**Purpose:** Utility for visualization/debugging.

## Why the Manifold Walk Can't Substitute the Signer

### Measure-Zero Target

Valid (r,s) pairs for fixed (Q,h) occupy ~1/n of the grid. Blind or "guided" proposals don't change the exponent—you're looking for a needle in a 2^256-sized haystack.

### No Lipschitz Handle

The verification map `(r,s) ↦ x(u₁G + u₂Q) - r` composes:
- Modular inversion (s^-1)
- Scalar multiplication (elliptic curve ops)
- x-coordinate projection
- Modular reduction

Being "near" in Hamming or Euclidean distance doesn't correlate with being "closer" to validity. The function has no exploitable gradient.

### Hidden State is Essential

Producing `s` with the correct affine dependence on `d` (via k^-1(h + rd)) requires the secret key. Replacing it with geometry amounts to solving the Elliptic Curve Discrete Logarithm Problem (ECDLP).

## Integration with Geometric Cryptanalysis Framework

This harness complements the falsification framework by:

1. **Negative Control**: Demonstrates that random geometric proposals don't create valid signatures
2. **Educational Tool**: Shows concretely why "0.00008% close" is not close at all
3. **Safety Demonstration**: Public-key-only verification proves no secret information leakage
4. **CI Integration**: Can be used in continuous integration to verify safety properties

## Expected Results

For 1 million random trials with honest implementations:
- **Expected accepts**: 0 (or possibly 1-2 if extremely lucky)
- **Probability of any accept**: ~1/2^256 per trial ≈ 0.0000...0003% (78 zeros)

If you see significantly more accepts, you've either:
1. Found a broken ECDSA implementation (report it!)
2. Made an implementation error in this harness
3. Hit the lottery multiple times (buy a lottery ticket!)

## References

- **FORGERY_CLAIM_RETRACTED.md**: Historical account of why geometric forgery doesn't work
- **WHY_0.00008_PERCENT_IS_NOT_CLOSE.md**: Explanation of the measure-theoretic gap
- **Falsification Framework**: Main testing framework for geometric cryptanalysis techniques

## License

MIT
