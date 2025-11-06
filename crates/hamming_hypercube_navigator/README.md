# Hamming Hypercube Navigator

Public-key-only ECDSA diagnostic tool that walks the 256-D mod-2 hypercube of signature space via bit flips.

## Overview

This navigator tests whether bit-level "Hamming descent" can bridge the discrete-continuous gap in ECDSA signature space. It:

- Treats (r,s) as a 256-dimensional hypercube (each bit is a dimension)
- Projects via ECDSA verification map: Φ(r,s) = x(u1·G + u2·Q) mod n
- Measures two distances:
  - **Circular distance** on Z_n: min(Δ, n-Δ) / n
  - **Hamming distance**: number of differing bits between r and Φ(r,s)
- Searches via:
  - **Greedy 1-bit descent**: sample neighbors, pick best strict improver
  - **"Bursting asunder"**: multi-bit leaps (weights 2/4/8) when stuck

## Safety

**CRITICAL**: This is a **public-key-only diagnostic**. It:
- ✅ Uses ONLY message, public key Q, and signature (r,s)
- ✅ NEVER uses or accesses private key d
- ✅ Implements black-box ECDSA verification
- ❌ Does NOT compute s from d (not a signing oracle)

Any `verified:true` in output is a fluke worth logging, NOT a forgery method.

## Build

```bash
cd hamming_hypercube_navigator
cargo build --release
```

## Usage

Basic run:
```bash
cargo run --release -- \
  --msg "TEST_MESSAGE" \
  --Qx 0x<public_key_x_hex> \
  --Qy 0x<public_key_y_hex> \
  --r 0x<signature_r_hex> \
  --s 0x<signature_s_hex> \
  --iters 800 \
  --neigh 128 \
  --flip s \
  --bursts 2,4,8 \
  --seed 1 > trace.json
```

### Arguments

- `--msg TEXT` or `--msg-hex HEX`: Message to verify
- `--Qx HEX`, `--Qy HEX`: Public key coordinates (required)
- `--r HEX`, `--s HEX`: Starting signature (required)
- `--iters N`: Number of iterations (default: 600)
- `--neigh N`: Neighbors sampled per iteration (default: 96)
- `--flip s|r|both`: Which component to flip (default: s, safer)
- `--bursts W1,W2,...`: Burst weights for multi-bit leaps (default: 2,4,8)
- `--seed N`: RNG seed for reproducibility (default: 1)
- `--allow-flip-r`: Enable flipping r bits (use with caution)

### Output

JSON trace with per-iteration:
- `circ_frac`: Circular distance as fraction of n
- `hamming`: Hamming distance between r and projection
- `verified`: Whether public-key verification passed
- `action`: Type of move (1bit-s, burst-s, stall, etc.)
- `bits`: Which bits were flipped

Final summary includes:
- `ever_verified`: Whether any iteration passed verification
- `steps_taken`: Number of improving moves
- `millis`: Runtime in milliseconds

## Integration with Falsification Campaign

### Experiment 1: Best-case starting point

Extract best result from Iteration 1 (2.3% distance):
```bash
# From results/barrier_analysis.json, trial 8 had min distance
python3 -c "import json; d=json.load(open('results/barrier_analysis.json')); t=d['trials'][7]; print(t['final_signature'])"
```

Run navigator:
```bash
cargo run --release -- \
  --msg "BARRIER_ANALYSIS_TEST" \
  --Qx <from_trial> \
  --Qy <from_trial> \
  --r <from_trial> \
  --s <from_trial> \
  --iters 800 \
  --flip s > results/rust_hamming/exp1_best_case.json
```

### Experiment 2: Burst tuning

Test different burst patterns:
```bash
# Conservative bursts
cargo run --release -- ... --bursts 1,2,3 > exp2_conservative.json

# Default bursts
cargo run --release -- ... --bursts 2,4,8 > exp2_default.json

# Aggressive bursts
cargo run --release -- ... --bursts 4,8,16 > exp2_aggressive.json
```

### Experiment 3: s-only vs both

```bash
# Safe: s-only
cargo run --release -- ... --flip s > exp3_s_only.json

# Aggressive: both (requires --allow-flip-r)
cargo run --release -- ... --flip both --allow-flip-r > exp3_both.json
```

### Experiment 4: Long-run test

```bash
cargo run --release -- ... --iters 5000 --neigh 200 > exp4_long_run.json
```

## Expected Results

Based on prior falsification work:
- **NO valid signatures expected** (all methods fail)
- Likely final distance: ~2-35% (similar to gradient descent)
- Provides independent confirmation of discrete-continuous gap
- Hamming descent will likely stall in local minima

## Analysis Tools

Parse JSON trace:
```bash
# Extract final distance
jq '.final.circ_frac' trace.json

# Check if any verification passed
jq '.final.ever_verified' trace.json

# Count improving steps
jq '.final.steps_taken' trace.json

# Plot distance over time
jq '.trace[] | [.iter, .circ_frac]' trace.json | ...
```

Compare with Python results:
```bash
# Python Hamming radius 3 (Iteration 2)
cat results/iteration_2_extended_mutations.json

# Gradient descent (Iteration 1)
cat results/barrier_analysis.json
```

## Design Notes

### Why Hamming Descent?

Tests hypothesis: "Can discrete bit-level moves in (r,s) space reliably approach validity?"

If geometric structure is strong → expect downward trends
If discrete gap is fundamental → expect stalls and noise

### Why Public-Key-Only?

To prove forgery, must use ONLY:
- Message m (public)
- Public key Q (public)
- Candidate signature (r,s) (public)

Any use of private key d = ordinary signing, not forgery.

### Why "Bursting Asunder"?

When greedy 1-bit descent stalls (local minimum), try multi-bit leaps to:
- Escape local basins
- Cross discrete barriers
- Find alternative paths

Weights 2,4,8 = progressively larger jumps.

## Contribution to Falsification

This Rust navigator provides **third independent attack vector**:

1. **Gradient descent** (Python: monotone navigator) - continuous optimization
2. **Bit mutations** (Python: Hamming radius 1-3) - exhaustive discrete search
3. **Hamming descent** (Rust: this tool) - greedy discrete navigation

All three expected to fail → comprehensive multi-method falsification of geometric forgery claim.

## License

Part of ECDSA geometric cryptanalysis falsification research.
