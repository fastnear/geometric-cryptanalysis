# ECDSA Nonce Reuse Detection Dashboard

**Ground-truth visualizations for PS3 (2010) and Android CVE-2013-7372 (2013) vulnerabilities.**

Version: 1.0.0
Status: Production-ready
Framework: Geometric Cryptanalysis v1.0.0

---

## Quick Start

### Option 1: Open Directly in Browser

```bash
# From repository root
open web/nonce_reuse_dashboard/index.html
```

The dashboard is **self-contained** - no server required for custom file uploads!

### Option 2: With Local Server (Recommended for Default Datasets)

```bash
# From repository root (geometric-cryptanalysis/)
python3 -m http.server 8000

# Open in browser: http://localhost:8000/web/nonce_reuse_dashboard/
```

**Important**: The server must run from the repository root to access CSV files in `detection_test_data/`.

---

## Ground Truth: What These Visualizations Show

### Key Invariant: Vertical Columns = Nonce Reuse

**Mathematical Fact**: In ECDSA, the r-value is derived from the nonce k:
```
r = (k * G).x mod n
```

If two signatures use the same nonce k, they will have **identical r-values** but different s-values (due to different message hashes). In a scatter plot of s vs r, this creates **vertical columns** of points.

### Known Vulnerability Cases

#### 1. PlayStation 3 Firmware Signing (2010)

**What Happened**: Sony's ECDSA implementation used a **constant nonce k = 4** for all firmware signatures.

**Citation**: fail0verflow team at 27th Chaos Communication Congress (27C3), December 29, 2010
- [Wired: PS3 Gets Hacked](https://www.wired.com/2011/01/ps3-hacked/)
- [Schneier on Security](https://www.schneier.com/blog/archives/2011/01/sony_ps3_securi.html)
- [fail0verflow Talk Video](https://www.youtube.com/watch?v=LP1t_pzxKyE)

**Expected Visual Signature**:
- **Scatter plot**: Single vertical column (all signatures share r = k*G.x)
- **Histogram**: Single bar at size = N (all N signatures in one group)
- **Verdict**: CRITICAL

**Impact**: Complete compromise of PS3 code signing. Attackers could sign arbitrary code as Sony.

**Root Cause**: Hardcoded k = 4 instead of random per-message nonce.

---

#### 2. Android SecureRandom Wallet Bug (2013)

**What Happened**: Android's `SecureRandom` (pre-4.4 / Apache Harmony) had **insufficient entropy** (~64 bits instead of 256 bits), producing predictable or repeated nonces.

**Citation**: Bitcoin.org security alert, August 11, 2013
- [Bitcoin.org Official Alert](https://bitcoin.org/en/alert/2013-08-11-android)
- [CVE-2013-7372](https://www.cvedetails.com/cve/CVE-2013-7372/)

**Expected Visual Signature**:
- **Scatter plot**: Some vertical columns (fewer than PS3, depends on sample size)
- **Histogram**: Right-tailed distribution (groups of size 2-10 typical)
- **Verdict**: WARNING or CRITICAL (depends on duplicate count)

**Impact**: Multiple Bitcoin wallet private keys compromised in the wild. Estimated losses in tens of thousands of dollars.

**Root Cause**: Apache Harmony's `SecureRandom` had only ~64 bits of entropy instead of required 256 bits.

**Fix**: Android 4.4+ replaced Apache Harmony with OpenSSL-based `SecureRandom`.

---

#### 3. Secure Baseline (FIPS 186-5)

**Standard**: Proper ECDSA implementation per FIPS 186-5 Digital Signature Standard

**Citation**:
- [FIPS 186-5](https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.186-5.pdf) (February 2023)
- [RFC 6979: Deterministic ECDSA](https://datatracker.ietf.org/doc/html/rfc6979) (August 2013)

**Expected Visual Signature**:
- **Scatter plot**: Diffuse cloud (no vertical columns, all r unique)
- **Histogram**: Single bar at size = 1 (all groups size 1, no duplicates)
- **Verdict**: PASS

**Implementation Requirements**:
- Use cryptographically secure RNG (e.g., `/dev/urandom`, CSPRNG)
- Generate full 256-bit nonce for secp256k1 (not truncated)
- Never reuse nonces across signatures
- Alternative: RFC 6979 deterministic nonces (no RNG required)

---

## Features

### Three Interactive Visualizations

1. **Nonce Reuse Detection: s vs r**
   - **Key invariant**: Vertical columns indicate duplicate r (same nonce k)
   - PS3 shows single column (all sigs share one r)
   - Android shows some columns (some duplicate r)
   - Secure shows diffuse cloud (all r unique)
   - Hover over points to see indices and hex values

2. **Duplicate R Group Sizes**
   - Histogram showing distribution of group sizes
   - X-axis: Group size (number of sigs sharing same r)
   - Y-axis: Frequency (number of groups with that size)
   - Secure baseline: All groups size 1
   - Vulnerable: Right-tailed distribution (groups of 2, 3, ...)

3. **Top Duplicate R Groups**
   - Table of r-values appearing in multiple signatures
   - Shows r (hex), count, and sample indices
   - Color-coded by severity (red for high count)
   - Click indices to verify in original dataset

### Analysis Summary

Dashboard displays:
- **Total Signatures**: Number of sigs analyzed
- **Unique R Values**: Number of distinct r-values
- **Duplicate R Groups**: Number of r-values appearing >1 time
- **Max Group Size**: Largest group (all sigs = N for PS3)
- **Verdict**: PASS / WARNING / CRITICAL

### Export Options

- **JSON**: Full analysis results for programmatic use
- **PNG**: Individual charts (right-click → Save Image)

---

## Mathematical Background

### ECDSA Signature Generation

For message `m` with hash `h = H(m)`, signature `(r, s)`:

```
k = random 256-bit nonce (CRITICAL: must be unique per signature)
R = k * G  (elliptic curve point multiplication)
r = R.x mod n  (x-coordinate of R)
s = k^-1 * (h + x * r) mod n  (where x is private key)
```

### Nonce Reuse Attack (PS3)

If two signatures `(r, s1)` and `(r, s2)` share the same `r` (same nonce `k`):

```
s1 = k^-1 * (h1 + x * r)
s2 = k^-1 * (h2 + x * r)

Attacker can recover:
k = (h1 - h2) / (s1 - s2) mod n
x = (s1 * k - h1) / r mod n  (private key!)
```

**Certainty**: **100% mathematical** (algebraic attack, not statistical)

### Why This Dashboard is Diagnostic Only

This tool **detects** vulnerabilities but **does NOT implement private key recovery**.

Key recovery would require:
- Message hashes (h1, h2)
- Modular arithmetic (field operations mod n)
- Extended Euclidean algorithm for inverses

We deliberately omit this code to keep the tool in the "diagnostic/forensics" lane.

---

## Usage

### Loading Datasets

The dashboard expects CSV files with columns:
```csv
r,s,h
0x1234...,0x5678...,0xabcd...
```

- `r`: R component of ECDSA signature (required, hex)
- `s`: S component of ECDSA signature (required, hex)
- `h`: Message hash (optional, for future analysis)

**Column Name Detection**: Dashboard auto-detects columns named:
- `r`, `R`, `sig_r`, `signature_r`, `ecdsa_r`, `r_hex`
- `s`, `S`, `sig_s`, `signature_s`, `ecdsa_s`, `s_hex`

**Hex Format**: Values can be with or without `0x` prefix.

### Default Datasets

When running with local server, you can load:
- `../../detection_test_data/ps3_signatures.csv`
- `../../detection_test_data/android_signatures.csv`
- `../../detection_test_data/secure_signatures.csv`

These are pre-validated test corpora matching the ground truth.

### Custom Datasets

Click "Choose File" → Select your CSV → Click "Analyze"

No server required for custom uploads!

---

## Interpreting Results

### Verdict: CRITICAL

**Indicators**:
- Duplicate r-groups detected
- Max group size > 10

**Meaning**: Severe nonce reuse (PS3-level). Private keys likely compromised.

**Action**: If this is a live system, immediately rotate keys and investigate implementation.

### Verdict: WARNING

**Indicators**:
- Some duplicate r-groups detected
- Max group size 2-10

**Meaning**: Weak RNG or occasional nonce reuse (Android-level).

**Action**: Investigate RNG implementation. May indicate entropy issues.

### Verdict: PASS

**Indicators**:
- Zero duplicate r-groups
- All r-values unique

**Meaning**: No nonce reuse detected in this sample.

**Note**: This does NOT prove the implementation is secure (could have other issues like bias), but it passes the duplicate-r test.

---

## Technical Details

### Implementation

**Frontend**: Pure vanilla JavaScript (ES2020+)
- No build step required
- Self-contained HTML file
- BigInt for 256-bit arithmetic
- Plotly.js for interactive charts
- TailwindCSS for styling (CDN)

**Browser Compatibility**:
- ✅ Chrome/Edge (recommended)
- ✅ Firefox
- ✅ Safari
- ❌ IE11 (not supported - uses BigInt)

### Performance

- **<1 second**: <1K signatures (client-side)
- **1-5 seconds**: 1-10K signatures
- **>10K signatures**: Use Rust CLI tool (`nonce_viz`) for batch processing

### Data Privacy

**All analysis is client-side** - your CSV files never leave your computer (when opened locally or via file upload).

---

## Companion Tools

### Rust CLI: `nonce_viz`

For batch processing or integration into CI/CD:

```bash
cd crates/nonce_viz
cargo build --release

./target/release/nonce_viz \
  detection_test_data/ps3_signatures.csv \
  detection_test_data/android_signatures.csv \
  --out report.json \
  --verbose
```

**Features**:
- Batch analysis of multiple CSV files
- JSON output for programmatic use
- Gini coefficient (inequality measure)
- Verbose mode for debugging

**Output Format**:
```json
{
  "files": [
    {
      "file": "ps3_signatures.csv",
      "n_rows": 100,
      "n_unique_r": 1,
      "n_dup_groups": 1,
      "max_group_size": 100,
      "gini_coefficient": 1.0,
      "verdict": "CRITICAL: 1 duplicate r-groups detected (max size: 100)",
      "top_r": [...]
    }
  ],
  "summary": "Analyzed 1 files (100 signatures total). Critical: 1, Warning: 0, Pass: 0"
}
```

### Known Cases Registry

`detection_test_data/known_cases.json` provides canonical source of truth:

```json
{
  "cases": [
    {
      "id": "ps3",
      "title": "PlayStation 3 Firmware Signing (2010-2011)",
      "citations": [...],
      "expected_invariants": [...]
    }
  ]
}
```

Use this registry to:
- Validate detection framework (regression tests)
- Cross-reference with primary sources
- Document expected results for each case

---

## Regression Tests

Run automated tests to validate detection:

```bash
python3 tests/test_duplicate_r_invariants.py
```

**Tests**:
1. `test_ps3_duplicate_r_detection`: MUST detect duplicate r in PS3 dataset
2. `test_android_duplicate_r_detection`: Analyze Android dataset (may not have duplicates in small samples)
3. `test_secure_baseline_no_duplicates`: MUST NOT detect duplicates in secure baseline
4. `test_known_cases_registry_consistency`: Validate `known_cases.json` structure

**Expected Output**:
```
ALL REGRESSION TESTS PASSED ✓
Duplicate-r detection is working correctly on known cases.
```

---

## Troubleshooting

### "Failed to fetch" Error

**Cause**: Running HTML file directly (`file://`) without server

**Solution**: Use local server
```bash
python3 -m http.server 8000
```

### Charts Not Displaying

**Cause**: Plotly CDN blocked by network/firewall

**Solution**: Check network settings, try different network

### CSV Parse Errors

**Cause**: Incorrect format or missing columns

**Solution**: Verify CSV has columns named `r` or `r_hex` and `s` or `s_hex`

Example valid row:
```csv
r,s,h
0x1234567890abcdef...,0xfedcba0987654321...,0x111222333444...
```

### Large Datasets Slow

**Cause**: >10K signatures

**Solution**: Use Rust CLI tool (`nonce_viz`) for batch processing

---

## Architecture

### Data Flow

```
CSV File
  ↓
parseCSV() → Signatures Array (BigInt r, s)
  ↓
analyze_duplicate_r() → Group by r-value
  ↓
plot_visualizations() → 3 Plotly charts
  ↓
update_summary() → Display statistics + verdict
```

### Key Functions

```javascript
// nonce_reuse_plots.js
drawNonceReuseFromCsv(csvText, outIds)
  → parseCSV() → load signatures
  → group by r-value (Map)
  → plotly scatter (vertical columns)
  → plotly histogram (group sizes)
  → render table (top duplicates)
  → return analysis results
```

---

## References

### Primary Sources (PS3)

1. **fail0verflow @ 27C3** (Dec 29, 2010)
   - [YouTube: Console Hacking 2010](https://www.youtube.com/watch?v=LP1t_pzxKyE)
   - First public demonstration of PS3 ECDSA vulnerability

2. **Wired** (Jan 4, 2011)
   - [PS3 Gets Hacked, Sony Gets Sued](https://www.wired.com/2011/01/ps3-hacked/)

3. **Schneier on Security** (Jan 5, 2011)
   - [Sony PS3 Security Broken](https://www.schneier.com/blog/archives/2011/01/sony_ps3_securi.html)

4. **Bitcoin Wiki**
   - [Private Key Recovery from Nonce Reuse](https://en.bitcoin.it/wiki/Private_key_recovery)

### Primary Sources (Android)

1. **Bitcoin.org Security Alert** (Aug 11, 2013)
   - [Android Security Vulnerability](https://bitcoin.org/en/alert/2013-08-11-android)
   - Official disclosure of CVE-2013-7372

2. **CVE Database**
   - [CVE-2013-7372](https://www.cvedetails.com/cve/CVE-2013-7372/)
   - Apache Harmony SecureRandom weakness

3. **Reddit /r/Bitcoin Discussion** (Aug 11, 2013)
   - Community reports of fund theft
   - Real-world impact documentation

### Standards

1. **FIPS 186-5: Digital Signature Standard** (Feb 2023)
   - [NIST FIPS 186-5](https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.186-5.pdf)

2. **RFC 6979: Deterministic ECDSA** (Aug 2013)
   - [IETF RFC 6979](https://datatracker.ietf.org/doc/html/rfc6979)

3. **SEC 1: Elliptic Curve Cryptography v2.0** (May 2009)
   - [SECG SEC1](https://www.secg.org/sec1-v2.pdf)

### Research Papers

1. Howgrave-Graham & Smart (2001) - Lattice attacks on DSA
2. Nguyen & Shparlinski (2002) - Insecurity with partially known nonces
3. Bernstein et al. (2019) - Biased Nonce Sense: Lattice Attacks Against Weak ECDSA Signatures in Cryptocurrencies

---

## License

Apache-2.0

---

## Support

**Questions**: See [framework documentation](../../docs/README.md)

---

**Dashboard v1.0.0** | **Framework v1.0.0**

Ground truth anchored to:
- fail0verflow 27C3 (PS3)
- Bitcoin.org Aug 2013 (Android)
- FIPS 186-5 (Secure baseline)

Detection Certainty: **100%** for nonce reuse (mathematical/algebraic attack)
