# Security Policy

## Scope: Public-Key-Only Diagnostic Framework

This project provides **public-key-only diagnostic tools** for detecting ECDSA implementation vulnerabilities. All tools in this repository operate strictly on public information.

### What This Means

**Public Information (Used by our tools)**:
- ✅ ECDSA signatures (r, s values)
- ✅ Public keys (Q = d * G)
- ✅ Message hashes
- ✅ Curve parameters (public domain)

**Private Information (NEVER used)**:
- ❌ Private keys (d values)
- ❌ Nonce values (k values) during signing
- ❌ Any secret material

### Purpose

Our tools **detect implementation vulnerabilities**, not cryptographic breaks:

**Detectable Issues (Implementation Bugs)**:
- Nonce reuse (PS3 bug, blockchain.info bug)
- Biased random number generators (Android CVE-2013-4254)
- Predictable nonce generation
- Non-uniform signature distributions
- Small nonce spaces
- Lattice attack vulnerabilities (bit bias, correlation)

**NOT a Cryptographic Attack**:
- Cannot forge signatures without private key
- Cannot recover private keys from properly generated signatures
- Cannot break ECDSA when implemented correctly

## Supported Versions

| Component | Version | Supported |
|-----------|---------|-----------|
| Python Framework | 1.0.0 | ✅ |
| Rust Crates | Latest | ✅ |
| JavaScript Tools | Latest | ✅ |

## Reporting a Vulnerability

### For Implementation Vulnerabilities Detected by Our Tools

If you use our tools to **detect a vulnerability in a real system**:

1. **DO NOT** publicly disclose the vulnerability
2. Follow responsible disclosure practices:
   - Contact the affected vendor privately
   - Allow reasonable time for patching (typically 90 days)
   - Coordinate disclosure timeline
3. Optionally notify us at: security@mikepurvis.com (we can provide guidance)

### For Vulnerabilities in Our Tools

If you find a **security issue in our diagnostic tools**:

**Report via**:
- Email: security@mikepurvis.com
- GitHub Security Advisory: [Private vulnerability reporting](https://github.com/mikepurvis/geometric-cryptanalysis/security/advisories)

**Please include**:
1. Description of the vulnerability
2. Steps to reproduce
3. Potential impact
4. Suggested fix (if available)

**What qualifies as a security issue in our tools**:
- Private key leakage or exposure
- Ability to generate valid signatures without private key (signature forgery)
- Code execution vulnerabilities
- Dependency vulnerabilities (critical/high severity)
- Information disclosure beyond public signature analysis

**What does NOT qualify**:
- "Vulnerability" is that our tools detect weak implementations (this is the intended purpose)
- Theoretical attacks that require private key access
- False positives in detection (these are reliability issues, not security issues)

## Response Timeline

- **Acknowledgment**: Within 48 hours
- **Initial Assessment**: Within 7 days
- **Fix Timeline**: Depends on severity
  - Critical: 7-14 days
  - High: 14-30 days
  - Medium: 30-60 days
  - Low: 60-90 days

## Security Best Practices for Users

### When Using Our Diagnostic Tools

1. **Verify Public-Key-Only Principle**
   ```bash
   # Check that tools NEVER request private keys
   grep -rn "private.*key\|PRIVATE_KEY" src/
   # Should find only comments/documentation, not usage
   ```

2. **Run in Isolated Environment**
   - Use virtual machines or containers for analyzing unknown signature sets
   - Don't run on production systems

3. **Validate Input Data**
   - Only analyze signatures from trusted sources
   - Verify CSV format before loading large datasets

4. **Keep Dependencies Updated**
   ```bash
   # Python dependencies
   pip install --upgrade -r requirements.txt

   # Rust dependencies
   cargo update
   ```

### When Deploying Web Applications

1. **sigviz Web App Security**
   - All analysis happens client-side (no server-side processing)
   - No data transmitted to external servers
   - Safe to analyze sensitive signature sets (data never leaves browser)
   - Deploy with HTTPS for public instances

2. **Content Security Policy**
   ```html
   <meta http-equiv="Content-Security-Policy"
         content="default-src 'self';
                  script-src 'self' 'wasm-unsafe-eval';
                  style-src 'self' 'unsafe-inline';">
   ```

## Known Limitations (Not Security Issues)

### False Positives
Our tools may flag secure implementations if:
- Sample size is too small (< 100 signatures)
- Signatures come from multiple different implementations
- Statistical fluctuations in small datasets

**Mitigation**: Use larger sample sizes (1000+ signatures recommended)

### False Negatives
Our tools may miss vulnerabilities if:
- Vulnerability is subtle (requires domain knowledge)
- Bias is below detection threshold
- Implementation uses intentional obfuscation

**Mitigation**: Combine multiple detection techniques, manual review

### Performance Limits
- Large datasets (>100,000 signatures) may cause memory issues
- Complex visualizations may be slow in browser

**Mitigation**: Use sampling for large datasets, run locally (not in browser)

## Cryptographic Assumptions

Our tools assume:
1. **ECDSA is cryptographically secure** when properly implemented
2. **Signatures are valid** (verification passes)
3. **Public keys are authentic** (not forged)
4. **Curve parameters are standard** (secp256k1, P-256, etc.)

If any of these assumptions is violated, results may be invalid.

## Responsible Disclosure Examples

### Good Example: Nonce Reuse Detected

```
Subject: Nonce Reuse Vulnerability in YourWallet v2.3.1

Dear YourWallet Security Team,

I used the Geometric Signature Analysis (GSA) toolkit to analyze
ECDSA signatures from your wallet software. I detected nonce reuse
(duplicate r values) in 15 out of 500 analyzed signatures.

This vulnerability allows private key recovery. I have not exploited
this vulnerability or disclosed it publicly.

Details:
- Affected version: YourWallet v2.3.1
- Detection method: GSA SECP256K1Analyzer
- Nonce reuse rate: 3%
- Private key recovery: Confirmed (test key only)

I recommend:
1. Immediate patch to fix nonce generation
2. Key rotation for affected users
3. Coordinated disclosure in 90 days

I'm available to discuss details privately.

Best regards,
[Your Name]
```

### Bad Example: Public Disclosure Without Coordination

```
Twitter: "Just found CRITICAL BUG in YourWallet using GSA!
         Nonce reuse = private keys leaked! #cryptocurrency #vulnerability"
```

**Don't do this!** This puts users at risk and violates responsible disclosure.

## Security Audits

Our framework has NOT undergone formal security audits. Use at your own risk.

**We welcome security audits from**:
- Academic researchers
- Professional security firms
- Open source community

If you perform a security audit, please share results with us.

## Public-Key-Only Verification

**Critical Requirement**: Our tools must NEVER use private keys.

**Verification Checklist**:
- [ ] Code review: No private key variables (`d`, `private_key`, etc.)
- [ ] Grep search: No secret material references
- [ ] Test suite: All tests use public-key-only verification
- [ ] Documentation: Public-key-only principle clearly stated
- [ ] Examples: Demonstrate vulnerability detection without private keys

**Automated Check** (run before each release):
```bash
# Check for private key usage
grep -rni "PRIVATE_KEY\|private.*key.*=" src/ crates/ | grep -v "# \|comment\|doc"

# Should return empty (or only comments/docs)
```

## License and Liability

This software is provided under the Apache-2.0 license "AS IS" without warranty.

**We are NOT liable for**:
- Damages from using our tools
- Missed vulnerabilities
- False positive detections
- Data loss or corruption
- Any other damages

**Use at your own risk.**

## References

- **OWASP Responsible Disclosure**: https://owasp.org/www-community/Vulnerability_Disclosure_Cheat_Sheet
- **HackerOne Disclosure Guidelines**: https://www.hackerone.com/disclosure-guidelines
- **NIST Vulnerability Disclosure**: https://nvd.nist.gov/general/cve-process

---

**Last Updated**: November 1, 2025
**Contact**: security@mikepurvis.com
