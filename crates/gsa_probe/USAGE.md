# GSA Probe Usage Guide

Practical examples and workflows for analyzing ECDSA signatures.

## Installation

### Build from Source

```bash
# Clone or navigate to gsa_probe directory
cd gsa_probe

# Build CLI binary (release mode)
cargo build --release

# Binary location: ./target/release/gsa_probe

# Build WASM package (for browser use)
wasm-pack build --target web --features wasm
# Output: ./pkg/gsa_probe_bg.wasm + JS bindings
```

## CLI Examples

### Example 1: Analyze from File

```bash
./target/release/gsa_probe signatures.json
```

Input (`signatures.json`):
```json
{
  "signatures": [
    {"r": "0x89ab...", "s": "0x1234...", "label": 0},
    {"r": "0xfedc...", "s": "0xabcd...", "label": 1}
  ]
}
```

### Example 2: Analyze from stdin

```bash
cat signatures.json | ./target/release/gsa_probe
```

### Example 3: Extract Specific Metrics

```bash
# Check for duplicate R (nonce reuse)
./target/release/gsa_probe sigs.json | jq '.dup_r_clusters'

# Get classification accuracy
./target/release/gsa_probe sigs.json | jq '.classification.acc_r_bits'

# Extract complex-plane invariants
./target/release/gsa_probe sigs.json | jq '.complex_invariants'

# Get effect size
./target/release/gsa_probe sigs.json | jq '.cliffs_delta.delta'
```

### Example 4: Pipeline Processing

```bash
# Convert CSV to JSON, analyze, save results
python3 convert_csv_to_json.py input.csv | \
  ./target/release/gsa_probe | \
  jq '.' > results.json
```

## Browser Explorer Usage

### Step 1: Start Local Server

```bash
# Simple HTTP server (Python 3)
python3 -m http.server 8000

# Or using Node.js (http-server)
npx http-server -p 8000
```

### Step 2: Open Browser

Navigate to: `http://localhost:8000/explorer.html`

### Step 3: Analyze Signatures

**Option A: Paste JSON**
1. Paste JSON into textarea
2. Click "🔬 Analyze Signatures"
3. View results in panels below

**Option B: Load File**
1. Click "📁 Load JSON File"
2. Select `.json` file
3. Click "🔬 Analyze Signatures"

**Option C: Use Examples**
- Click "Example: Secure Sigs" → 100 random signatures
- Click "Example: PS3 Bug" → Nonce reuse demonstration

### Example: Testing PS3 Bug

1. Click "Example: PS3 Bug"
2. Click "Analyze"
3. Observe:
   - 🚨 Red vulnerability alert appears
   - Duplicate-R panel shows cluster sizes
   - Classification shows high accuracy (detects flaw)

## Data Preparation

### Converting Blockchain Signatures

Example Python script to convert Bitcoin/Ethereum signatures:

```python
import json

def extract_signatures(txs):
    """Extract r, s from transaction signatures"""
    sigs = []
    for tx in txs:
        # Extract DER-encoded signature
        # Parse r, s components (32 bytes each)
        r = tx['signature'][:64]  # First 32 bytes (hex)
        s = tx['signature'][64:128]  # Next 32 bytes (hex)

        sigs.append({
            "r": f"0x{r}",
            "s": f"0x{s}",
            "label": 0  # Default: secure
        })

    return {"signatures": sigs}

# Usage
with open('bitcoin_txs.json') as f:
    txs = json.load(f)

output = extract_signatures(txs)

with open('signatures.json', 'w') as f:
    json.dump(output, f, indent=2)
```

### CSV to JSON Converter

```python
import csv
import json

def csv_to_json(csv_path):
    """Convert CSV (r, s, label) to JSON format"""
    with open(csv_path) as f:
        reader = csv.DictReader(f)
        sigs = [
            {
                "r": f"0x{row['r']}" if not row['r'].startswith('0x') else row['r'],
                "s": f"0x{row['s']}" if not row['s'].startswith('0x') else row['s'],
                "label": int(row.get('label', 0))
            }
            for row in reader
        ]

    return {"signatures": sigs}

# Usage
output = csv_to_json('signatures.csv')
print(json.dumps(output, indent=2))
```

## Interpretation Workflows

### Workflow 1: Quick Vulnerability Scan

**Goal**: Check for critical vulnerabilities

```bash
./target/release/gsa_probe sigs.json | jq '{
  dup_r: .dup_r_clusters,
  r_acc: .classification.acc_r_bits,
  r_p: .classification.p_r_bits
}'
```

**Interpretation**:
- `dup_r` not empty → 🚨 CRITICAL: Nonce reuse detected
- `r_acc > 0.6` AND `r_p < 0.05` → Detectable structure (investigate)
- Otherwise → No obvious weaknesses

### Workflow 2: RNG Quality Assessment

**Goal**: Assess randomness quality of signature generation

```bash
./target/release/gsa_probe sigs.json | jq '.complex_invariants'
```

**Healthy RNG baselines** (from 1000+ secure signatures):
- Arc length: 16.5 - 17.5
- Winding mean: -0.5 to +0.5
- Curvature var: 2.0 - 4.0

**Red flags**:
- |winding mean| > 1.0 → Potential bias
- Curvature var < 1.0 → Reduced randomness
- Arc length < 15.0 or > 18.0 → Non-uniform byte distribution

### Workflow 3: Implementation Comparison

**Goal**: Compare two ECDSA implementations

**Prepare data**:
```json
{
  "signatures": [
    // OpenSSL signatures (label=0)
    {"r": "0x...", "s": "0x...", "label": 0},
    // Custom implementation (label=1)
    {"r": "0x...", "s": "0x...", "label": 1}
  ]
}
```

**Analyze**:
```bash
./target/release/gsa_probe comparison.json | jq '{
  classification: .classification,
  effect_size: .cliffs_delta,
  separability: .separability
}'
```

**Interpretation**:
- High accuracy + low p-value → Implementations differ geometrically
- Large effect size (|Δ| > 0.474) → Strong difference
- Low W/B ratio (< 1.0) → Clear separation between implementations

**⚠️ Important**: Geometric difference ≠ security difference. Custom impl may be equally secure but use different RNG.

### Workflow 4: Historical Pattern Matching

**Goal**: Check if signatures match known vulnerability patterns

**PS3 Bug Pattern** (fixed k):
```bash
# Check for duplicate R values
./target/release/gsa_probe sigs.json | jq '.dup_r_clusters | length'
# Non-zero → Nonce reuse present
```

**Android Bug Pattern** (CVE-2013-4254 - tiny entropy pool):
```bash
# Complex-plane invariants will show tight clustering
./target/release/gsa_probe sigs.json | jq '.complex_invariants | {
  arc_s: .s_arc_len_mean,
  wind_s: .s_wind_mean,
  curv_s: .s_curv_var
}'

# Low curvature variance (< 1.0) + short arc length (< 15) → Android-like pattern
```

## Advanced Usage

### Batch Analysis

Analyze multiple files and aggregate results:

```bash
#!/bin/bash
for file in data/*.json; do
  echo "Analyzing $file..."
  ./target/release/gsa_probe "$file" | jq '{
    file: "'$file'",
    dup_r_count: (.dup_r_clusters | length),
    acc_r: .classification.acc_r_bits,
    delta: .cliffs_delta.delta
  }'
done > batch_results.jsonl
```

### Integration with Python

```python
import subprocess
import json

def analyze_signatures(sig_dict):
    """Run gsa_probe from Python"""
    input_json = json.dumps(sig_dict)

    result = subprocess.run(
        ['./target/release/gsa_probe'],
        input=input_json,
        capture_output=True,
        text=True
    )

    return json.loads(result.stdout)

# Usage
sigs = {
    "signatures": [
        {"r": "0x89ab...", "s": "0x1234...", "label": 0}
    ]
}

output = analyze_signatures(sigs)
print(f"Arc length (R): {output['complex_invariants']['r_arc_len_mean']:.2f}")
```

### Custom Threshold Detection

```bash
#!/bin/bash
# Alert if duplicate R found or high classification accuracy

OUTPUT=$(./target/release/gsa_probe sigs.json)

DUP_COUNT=$(echo "$OUTPUT" | jq '.dup_r_clusters | length')
ACC_R=$(echo "$OUTPUT" | jq '.classification.acc_r_bits // 0')
P_R=$(echo "$OUTPUT" | jq '.classification.p_r_bits // 1')

if [ "$DUP_COUNT" -gt 0 ]; then
  echo "🚨 ALERT: Nonce reuse detected ($DUP_COUNT clusters)"
fi

if (( $(echo "$ACC_R > 0.65" | bc -l) )) && (( $(echo "$P_R < 0.05" | bc -l) )); then
  echo "⚠️  WARNING: Detectable structure (acc=$ACC_R, p=$P_R)"
fi
```

## Performance Tuning

### Large Datasets (10,000+ signatures)

1. **Reduce permutation iterations** (edit `analysis.rs`):
   ```rust
   // Change line ~310 from 499 to 199
   let p_r_bits = acc_r_bits.and_then(|a| perm_p_value(a, &r_lens, &labels, 199));
   ```

2. **Subsample for faster analysis**:
   ```bash
   # Take first 1000 signatures
   jq '.signatures = (.signatures | .[0:1000])' large.json | ./target/release/gsa_probe
   ```

3. **Skip expensive metrics**:
   ```bash
   # Use only dup-R detection and complex invariants (modify code to skip kNN)
   ```

### Memory-Constrained Environments

- **Streaming mode**: Process signatures in batches of 1000
- **Skip WHT if not needed**: Comment out WHT computation in `analysis.rs`

## Troubleshooting

### Issue: "parse error"

**Cause**: Invalid JSON format

**Solution**: Validate JSON:
```bash
jq '.' input.json  # Will show parse errors
```

### Issue: All metrics are `null`

**Cause**: Insufficient signatures (n < 5)

**Solution**: Provide at least 5-10 signatures for kNN LOOCV

### Issue: WASM fails to load in browser

**Cause**: CORS policy or file:// protocol

**Solution**: Use local HTTP server (not file://)
```bash
python3 -m http.server 8000
# Then open http://localhost:8000/explorer.html
```

### Issue: Slow analysis (>10 min)

**Cause**: Large n and 499 permutations

**Solution**:
1. Reduce permutation count (edit `analysis.rs`)
2. Subsample signatures
3. Use release build (not debug)

## Best Practices

1. **Always check duplicate-R first** → Critical vulnerability
2. **Use labeled data** (0/1) for full analysis capabilities
3. **Collect baselines** → Run tool on known-secure implementations
4. **Don't over-interpret** → Geometric signals ≠ automatic security failure
5. **Statistical rigor** → Only trust p ≤ 0.05 + effect size
6. **Fail-to-find ≠ secure** → Absence of signal doesn't prove security

## Example Scripts

See `examples/` directory (if created) for:
- `convert_bitcoin_sigs.py` - Bitcoin transaction parser
- `batch_analysis.sh` - Bulk analysis script
- `compare_implementations.py` - A/B testing framework
- `alert_on_vuln.sh` - CI integration script

## References

- **README.md**: Technical architecture and interpretation
- **FALSIFICATION_FRAMEWORK.md**: Statistical methodology (parent repo)
- **SIGNAL_EXPLORATION.md**: Gradient exploration philosophy (parent repo)
