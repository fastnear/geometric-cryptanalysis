#!/usr/bin/env python3
"""
SECP256K1 GEOMETRIC ANALYZER
============================

Applies geometric analysis techniques to ECDSA signatures on secp256k1.
Detects bias, clustering, and potential vulnerabilities in real-world signatures.

Based on techniques developed for GeometricSign validation.

What it analyzes:
- (r, s) coordinate distribution in signature space
- Nonce bias detection (k value patterns)
- Lattice structure visibility
- Clustering in normalized residuals
- Known vulnerability patterns (reuse, bias)

Use cases:
- Analyze Bitcoin/Ethereum transactions
- Detect weak RNG implementations
- Find nonce reuse (private key recovery!)
- Validate cryptographic implementations
- Research signature patterns
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
from typing import List, Tuple, Dict, Optional
from collections import Counter
from sklearn.decomposition import PCA
from sklearn.cluster import DBSCAN
from scipy import stats
import yaml
import json

# Optional: Interactive visualizations with Plotly
try:
    from src.lib.interactive_viz import InteractiveVisualizer
    PLOTLY_AVAILABLE = True
except ImportError:
    PLOTLY_AVAILABLE = False

# secp256k1 parameters
SECP256K1_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
SECP256K1_P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F

class SECP256K1Analyzer:
    """
    Geometric analyzer for secp256k1 ECDSA signatures.
    """

    def __init__(self, output_dir: str = "secp256k1_analysis", config_path: Optional[str] = None,
                 use_interactive: bool = False):
        # Load configuration
        self.config = self._load_config(config_path or "analyzer_config.yaml")

        # Set output directory (from config or parameter)
        self.output_dir = Path(output_dir if output_dir != "secp256k1_analysis"
                              else self.config.get('output', {}).get('directory', output_dir))
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.n = SECP256K1_N
        self.p = SECP256K1_P

        # Interactive visualization mode
        self.use_interactive = use_interactive and PLOTLY_AVAILABLE
        if use_interactive and not PLOTLY_AVAILABLE:
            print("[WARNING] Plotly not available - falling back to static matplotlib")
            print("   Install with: pip install plotly kaleido")
            print()

        if self.use_interactive and PLOTLY_AVAILABLE:
            self.interactive_viz = InteractiveVisualizer(str(self.output_dir))

        if self.config.get('console', {}).get('show_header', True):
            print("SECP256K1 GEOMETRIC ANALYZER")
            print("=" * 70)
            print("Analyzing ECDSA signatures for geometric patterns and vulnerabilities")
            print()
            print(f"Curve order (n): {hex(self.n)}")
            print(f"Field prime (p): {hex(self.p)}")
            print(f"Output directory: {self.output_dir}")
            print(f"Visualization mode: {'Interactive (Plotly)' if self.use_interactive else 'Static (Matplotlib)'}")
            print()

        self.signatures = []
        self.results = {}

    def _load_config(self, config_path: str) -> Dict:
        """Load configuration from YAML file with defaults."""
        defaults = {
            'output': {
                'directory': 'secp256k1_analysis',
                'dpi': 150,
                'save_json': True
            },
            'analysis': {
                'uniformity_bins': 20,
                'clustering_eps': 0.05,
                'clustering_min_samples': 10,
                'sample_size_visualizations': 2000
            },
            'thresholds': {
                'uniformity_alpha': 0.05,
                'entropy_ratio_min': 0.95,
                'range_ratio_max': 0.01,
                'high_bits_zero_max': 0.1,
                'small_nonce_max': 0.05
            },
            'console': {
                'show_header': True,
                'verbose': True
            }
        }

        try:
            config_file = Path(config_path)
            if config_file.exists():
                with open(config_file, 'r') as f:
                    user_config = yaml.safe_load(f) or {}
                # Deep merge
                for section in defaults:
                    if section in user_config:
                        defaults[section].update(user_config[section])
                    elif section in user_config:
                        defaults[section] = user_config[section]
        except Exception:
            pass  # Use defaults if config loading fails

        return defaults

    def load_signatures_from_blockchain(self, tx_hashes: List[str] = None):
        """
        Load real signatures from Bitcoin/Ethereum blockchain.

        Note: This is a placeholder. In production, you'd use:
        - Bitcoin RPC / blockchain.info API
        - Ethereum web3.py / Infura
        - Local node with transaction data
        """
        print("📥 Loading blockchain signatures...")
        print("   (Using synthetic data for demo - replace with real API)")
        print()

        # For demo: generate synthetic signatures
        # In production: fetch from blockchain API
        n_sigs = 1000

        for i in range(n_sigs):
            # Simulate signature components (use secrets module for large integers)
            import secrets
            r = secrets.randbelow(self.n - 1) + 1
            s = secrets.randbelow(self.n - 1) + 1

            self.signatures.append({
                'r': r,
                's': s,
                'tx_hash': f"synthetic_{i}",
                'source': 'synthetic'
            })

        print(f"Loaded {len(self.signatures)} signatures")
        return self.signatures

    def load_signatures_from_file(self, filepath: str):
        """
        Load signatures from CSV file.

        Format: r,s,tx_hash
        """
        print(f"📥 Loading signatures from {filepath}...")

        df = pd.read_csv(filepath)
        for _, row in df.iterrows():
            self.signatures.append({
                'r': int(row['r'], 16) if isinstance(row['r'], str) else row['r'],
                's': int(row['s'], 16) if isinstance(row['s'], str) else row['s'],
                'tx_hash': row.get('tx_hash', 'unknown'),
                'source': 'file'
            })

        print(f"Loaded {len(self.signatures)} signatures")
        return self.signatures

    def add_signature(self, r: int, s: int, tx_hash: str = None):
        """Add a single signature for analysis."""
        self.signatures.append({
            'r': r,
            's': s,
            'tx_hash': tx_hash or f"sig_{len(self.signatures)}",
            'source': 'manual'
        })

    def normalize_signature_space(self) -> Tuple[np.ndarray, np.ndarray]:
        """
        Normalize (r, s) values to [0, 1] for geometric analysis.

        This is the KEY operation - same as GeometricSign residual normalization.
        """
        r_values = np.array([sig['r'] for sig in self.signatures], dtype=object)
        s_values = np.array([sig['s'] for sig in self.signatures], dtype=object)

        # Normalize by curve order (convert to float)
        r_norm = np.array([float(r) / float(self.n) for r in r_values], dtype=np.float64)
        s_norm = np.array([float(s) / float(self.n) for s in s_values], dtype=np.float64)

        return r_norm, s_norm

    def test_1_distribution_uniformity(self):
        """
        TEST 1: Check if (r, s) are uniformly distributed over [0, 1].

        Non-uniform distribution indicates:
        - Biased RNG
        - Implementation bug
        - Side-channel leakage
        """
        print("\n" + "=" * 70)
        print("TEST 1: Distribution Uniformity Analysis")
        print("=" * 70)

        r_norm, s_norm = self.normalize_signature_space()

        # Kolmogorov-Smirnov test
        ks_r = stats.kstest(r_norm, 'uniform', args=(0, 1))
        ks_s = stats.kstest(s_norm, 'uniform', args=(0, 1))

        print(f"\nKolmogorov-Smirnov Test (H0: uniform [0,1]):")
        print(f"  r values: D={ks_r.statistic:.4f}, p={ks_r.pvalue:.4e}")
        print(f"  s values: D={ks_s.statistic:.4f}, p={ks_s.pvalue:.4e}")

        # Chi-squared test
        n_bins = self.config['analysis']['uniformity_bins']
        r_hist, _ = np.histogram(r_norm, bins=n_bins, range=(0, 1))
        s_hist, _ = np.histogram(s_norm, bins=n_bins, range=(0, 1))

        expected = len(r_norm) / n_bins
        chi2_r = np.sum((r_hist - expected)**2 / expected)
        chi2_s = np.sum((s_hist - expected)**2 / expected)

        print(f"\nChi-squared Test:")
        print(f"  r values: χ²={chi2_r:.2f} (critical @ α=0.05: ~{n_bins*1.5:.1f})")
        print(f"  s values: χ²={chi2_s:.2f} (critical @ α=0.05: ~{n_bins*1.5:.1f})")

        # Interpretation
        alpha = self.config['thresholds']['uniformity_alpha']
        uniform_r = ks_r.pvalue > alpha and chi2_r < n_bins * 1.5
        uniform_s = ks_s.pvalue > alpha and chi2_s < n_bins * 1.5

        print(f"\n{'='*70}")
        print("VERDICT:")
        if uniform_r and uniform_s:
            print("  [PASS] SECURE: Signatures are uniformly distributed")
            print("     No obvious RNG bias detected")
        else:
            print("  [ALERT] WARNING: Non-uniform distribution detected!")
            if not uniform_r:
                print("     r values show bias - potential nonce generation issue")
            if not uniform_s:
                print("     s values show bias - potential implementation bug")

        # Visualize
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))

        # r histogram
        axes[0, 0].hist(r_norm, bins=50, alpha=0.7, edgecolor='black')
        axes[0, 0].axhline(y=len(r_norm)/50, color='red', linestyle='--',
                          label='Expected (uniform)')
        axes[0, 0].set_xlabel('r / n')
        axes[0, 0].set_ylabel('Count')
        axes[0, 0].set_title('r Distribution (normalized)')
        axes[0, 0].legend()
        axes[0, 0].grid(True, alpha=0.3)

        # s histogram
        axes[0, 1].hist(s_norm, bins=50, alpha=0.7, edgecolor='black')
        axes[0, 1].axhline(y=len(s_norm)/50, color='red', linestyle='--',
                          label='Expected (uniform)')
        axes[0, 1].set_xlabel('s / n')
        axes[0, 1].set_ylabel('Count')
        axes[0, 1].set_title('s Distribution (normalized)')
        axes[0, 1].legend()
        axes[0, 1].grid(True, alpha=0.3)

        # (r, s) scatter
        sample_size = min(self.config['analysis']['sample_size_visualizations'], len(r_norm))
        indices = np.random.choice(len(r_norm), sample_size, replace=False)
        axes[1, 0].scatter(r_norm[indices], s_norm[indices], alpha=0.3, s=10)
        axes[1, 0].set_xlabel('r / n')
        axes[1, 0].set_ylabel('s / n')
        axes[1, 0].set_title('Signature Space (r, s)')
        axes[1, 0].grid(True, alpha=0.3)

        # Density hexbin
        axes[1, 1].hexbin(r_norm, s_norm, gridsize=30, cmap='YlOrRd')
        axes[1, 1].set_xlabel('r / n')
        axes[1, 1].set_ylabel('s / n')
        axes[1, 1].set_title('Density Plot (hexbin)')
        plt.colorbar(axes[1, 1].collections[0], ax=axes[1, 1], label='Count')

        plt.tight_layout()
        dpi = self.config['output']['dpi']
        plt.savefig(self.output_dir / 'test1_uniformity.png', dpi=dpi, bbox_inches='tight')
        plt.close()

        print(f"\n  Visualization saved: test1_uniformity.png")

        self.results['uniformity'] = {
            'ks_r_pvalue': float(ks_r.pvalue),
            'ks_s_pvalue': float(ks_s.pvalue),
            'chi2_r': float(chi2_r),
            'chi2_s': float(chi2_s),
            'uniform': bool(uniform_r and uniform_s)
        }

    def test_2_nonce_reuse_detection(self):
        """
        TEST 2: Detect nonce reuse (catastrophic vulnerability).

        If k is reused for different messages:
        - r will be identical
        - Private key can be recovered!

        Famous exploits: Sony PS3, blockchain.info bug
        """
        print("\n" + "=" * 70)
        print("TEST 2: Nonce Reuse Detection (Critical Vulnerability)")
        print("=" * 70)

        r_values = [sig['r'] for sig in self.signatures]
        r_counts = Counter(r_values)

        # Find duplicates
        duplicates = {r: count for r, count in r_counts.items() if count > 1}

        print(f"\nAnalyzed {len(self.signatures)} signatures")
        print(f"Unique r values: {len(r_counts)}")
        print(f"Duplicate r values: {len(duplicates)}")

        if duplicates:
            print(f"\n🚨 CRITICAL: NONCE REUSE DETECTED!")
            print(f"   Found {len(duplicates)} reused nonce(s)")
            print(f"\n   Top reused values:")
            for r, count in sorted(duplicates.items(), key=lambda x: x[1], reverse=True)[:5]:
                print(f"      r={hex(r)[:20]}... : {count} times")
            print(f"\n   [CRITICAL] PRIVATE KEY RECOVERY POSSIBLE!")
            print(f"      Two signatures with same r reveal private key")
            print(f"      See: https://en.bitcoin.it/wiki/Private_key_recovery")
        else:
            print(f"\n[PASS] SECURE: No nonce reuse detected")
            print(f"   All {len(r_counts)} r values are unique")

        self.results['nonce_reuse'] = {
            'total_signatures': len(self.signatures),
            'unique_r_values': len(r_counts),
            'duplicates_found': len(duplicates),
            'critical_vulnerability': len(duplicates) > 0
        }

    def test_3_geometric_clustering(self):
        """
        TEST 3: Detect geometric clustering in signature space.

        Clustering indicates:
        - Predictable nonce generation
        - Implementation weakness
        - Side-channel vulnerability
        """
        print("\n" + "=" * 70)
        print("TEST 3: Geometric Clustering Analysis")
        print("=" * 70)

        r_norm, s_norm = self.normalize_signature_space()
        coords = np.column_stack([r_norm, s_norm])

        # DBSCAN clustering
        eps = self.config['analysis']['clustering_eps']
        min_samples = self.config['analysis']['clustering_min_samples']
        db = DBSCAN(eps=eps, min_samples=min_samples)
        labels = db.fit_predict(coords)

        n_clusters = len(set(labels)) - (1 if -1 in labels else 0)
        n_noise = list(labels).count(-1)

        print(f"\nDBSCAN Clustering (eps={eps}, min_samples={min_samples}):")
        print(f"  Clusters detected: {n_clusters}")
        print(f"  Noise points: {n_noise} ({n_noise/len(labels):.1%})")

        # PCA to detect structure
        pca = PCA(n_components=2)
        pca.fit(coords)

        print(f"\nPCA Analysis:")
        print(f"  PC1 explained variance: {pca.explained_variance_ratio_[0]:.3f}")
        print(f"  PC2 explained variance: {pca.explained_variance_ratio_[1]:.3f}")

        print(f"\n{'='*70}")
        print("VERDICT:")
        if n_clusters == 0 and pca.explained_variance_ratio_[0] < 0.6:
            print("  [PASS] SECURE: No geometric clustering detected")
            print("     Signatures appear randomly distributed")
        else:
            print("  [WARNING] Geometric structure detected!")
            if n_clusters > 0:
                print(f"     {n_clusters} clusters found - nonces may be predictable")
            if pca.explained_variance_ratio_[0] > 0.6:
                print(f"     High PC1 variance - exploitable structure exists")

        # Visualize
        fig, axes = plt.subplots(1, 2, figsize=(14, 6))

        # Clustering visualization
        sample_size = min(self.config['analysis']['sample_size_visualizations'], len(coords))
        indices = np.random.choice(len(coords), sample_size, replace=False)

        scatter = axes[0].scatter(coords[indices, 0], coords[indices, 1],
                                 c=labels[indices], cmap='tab10', alpha=0.5, s=10)
        axes[0].set_xlabel('r / n')
        axes[0].set_ylabel('s / n')
        axes[0].set_title(f'DBSCAN Clustering ({n_clusters} clusters)')
        axes[0].grid(True, alpha=0.3)

        # PCA projection
        transformed = pca.transform(coords)
        axes[1].scatter(transformed[indices, 0], transformed[indices, 1], alpha=0.3, s=10)
        axes[1].set_xlabel(f'PC1 ({pca.explained_variance_ratio_[0]:.2%} variance)')
        axes[1].set_ylabel(f'PC2 ({pca.explained_variance_ratio_[1]:.2%} variance)')
        axes[1].set_title('PCA Projection')
        axes[1].grid(True, alpha=0.3)

        plt.tight_layout()
        dpi = self.config['output']['dpi']
        plt.savefig(self.output_dir / 'test3_clustering.png', dpi=dpi, bbox_inches='tight')
        plt.close()

        print(f"\n  Visualization saved: test3_clustering.png")

        # Generate interactive version if enabled
        if self.use_interactive:
            # Convert to list of tuples for interactive_viz
            r_values = [sig['r'] for sig in self.signatures]
            s_values = [sig['s'] for sig in self.signatures]
            sig_tuples = list(zip(r_values, s_values))

            self.interactive_viz.plot_clustering_interactive(
                sig_tuples,
                labels,
                title=f"ECDSA Signature Clustering ({n_clusters} clusters)",
                save_html=True
            )
            print(f"  Interactive visualization saved: clustering_interactive.html")

        self.results['clustering'] = {
            'n_clusters': int(n_clusters),
            'noise_ratio': float(n_noise / len(labels)),
            'pc1_variance': float(pca.explained_variance_ratio_[0]),
            'has_structure': bool(n_clusters > 0 or pca.explained_variance_ratio_[0] > 0.6)
        }

    def test_4_lattice_attack_vulnerability(self):
        """
        TEST 4: Assess vulnerability to lattice attacks.

        If nonces have bias or correlation, lattice reduction
        can recover private key with enough signatures.

        See: Howgrave-Graham & Smart (2001)
        """
        print("\n" + "=" * 70)
        print("TEST 4: Lattice Attack Vulnerability Assessment")
        print("=" * 70)

        r_norm, s_norm = self.normalize_signature_space()

        # Check for low bits bias (common vulnerability)
        r_values = [sig['r'] for sig in self.signatures]

        # Analyze low bits (convert to int for bitwise operations)
        low_bits = np.array([int(r) & 0xFF for r in r_values], dtype=np.int64)
        low_bit_entropy = stats.entropy(np.bincount(low_bits, minlength=256))
        theoretical_max_entropy = np.log2(256)

        print(f"\nLow Bits Analysis (last 8 bits of r):")
        print(f"  Observed entropy: {low_bit_entropy:.3f} bits")
        print(f"  Theoretical max: {theoretical_max_entropy:.3f} bits")
        print(f"  Entropy ratio: {low_bit_entropy/theoretical_max_entropy:.3f}")

        # Check for correlation between consecutive signatures
        ks_diff_pvalue = 1.0
        if len(self.signatures) > 1:
            r_diffs = np.array([float(r_values[i+1] - r_values[i]) for i in range(len(r_values)-1)])
            r_diff_norm = r_diffs / float(self.n)

            # If diffs are not uniformly distributed, there's correlation
            ks_diff = stats.kstest(np.abs(r_diff_norm), 'uniform', args=(0, 1))
            ks_diff_pvalue = ks_diff.pvalue

            print(f"\nSequential Correlation Analysis:")
            print(f"  KS test on |r[i+1] - r[i]|: p={ks_diff.pvalue:.4e}")

        print(f"\n{'='*70}")
        print("VERDICT:")

        vulnerable = False
        min_entropy_ratio = self.config['thresholds']['entropy_ratio_min']

        if low_bit_entropy / theoretical_max_entropy < min_entropy_ratio:
            print("  [WARNING] Low bit bias detected!")
            print("     Lattice attack may be feasible with enough signatures")
            vulnerable = True

        if len(self.signatures) > 1 and ks_diff_pvalue < 0.05:
            print("  [WARNING] Sequential correlation detected!")
            print("     Nonce generation may be predictable")
            vulnerable = True

        if not vulnerable:
            print("  [PASS] SECURE: No obvious lattice attack vulnerabilities")
            print("     Low bits appear random, no sequential correlation")

        self.results['lattice_vulnerability'] = {
            'low_bit_entropy_ratio': float(low_bit_entropy / theoretical_max_entropy),
            'sequential_correlation_p': float(ks_diff_pvalue),
            'vulnerable': bool(vulnerable)
        }

    def test_5_known_weak_patterns(self):
        """
        TEST 5: Check for known weak implementations.

        Detects patterns from historical vulnerabilities:
        - Android SecureRandom bug (k had only 2^32 entropy)
        - Blockchain.info RNG bug
        - Hardware wallet bugs
        """
        print("\n" + "=" * 70)
        print("TEST 5: Known Weak Pattern Detection")
        print("=" * 70)

        r_values = [sig['r'] for sig in self.signatures]

        patterns_found = []

        # Check 1: Values clustered in small range (Android bug pattern)
        r_min = min(r_values)
        r_max = max(r_values)
        r_range = r_max - r_min
        range_ratio = float(r_range) / float(self.n)

        print(f"\nRange Analysis:")
        print(f"  r value range: {range_ratio:.6f} of full space")

        max_range_ratio = self.config['thresholds']['range_ratio_max']
        if range_ratio < max_range_ratio:
            patterns_found.append("ANDROID_BUG_PATTERN")
            print(f"  🚨 CRITICAL: Values clustered in tiny range!")
            print(f"     Similar to Android SecureRandom bug (CVE-2013-4254)")

        # Check 2: High bits are zero (truncation bug)
        high_bits = np.array([(int(r) >> 200) & 0xFFFFFFFF for r in r_values])
        zero_high_bits = np.sum(high_bits == 0) / len(high_bits)

        print(f"\nHigh Bits Analysis:")
        print(f"  Signatures with zero high bits: {zero_high_bits:.1%}")

        max_zero_high = self.config['thresholds']['high_bits_zero_max']
        if zero_high_bits > max_zero_high:
            patterns_found.append("TRUNCATION_BUG")
            print(f"  🚨 WARNING: High bit truncation detected!")

        # Check 3: Small k values (predictable nonce)
        threshold = self.n >> 8
        small_r = sum(1 for r in r_values if r < threshold) / len(r_values)

        print(f"\nSmall Nonce Detection:")
        print(f"  Signatures with small r: {small_r:.1%}")

        max_small_nonce = self.config['thresholds']['small_nonce_max']
        if small_r > max_small_nonce:
            patterns_found.append("SMALL_NONCE")
            print(f"  🚨 WARNING: Unusually many small nonces!")

        print(f"\n{'='*70}")
        print("VERDICT:")
        if patterns_found:
            print(f"  [CRITICAL] {len(patterns_found)} known weak pattern(s) detected!")
            for pattern in patterns_found:
                print(f"     - {pattern}")
            print(f"\n  [CRITICAL] IMMEDIATE ACTION REQUIRED")
            print(f"     These patterns have led to massive Bitcoin thefts")
        else:
            print("  [PASS] SECURE: No known weak patterns detected")

        self.results['weak_patterns'] = {
            'patterns_found': patterns_found,
            'range_ratio': float(range_ratio),
            'zero_high_bits': float(zero_high_bits),
            'small_nonce_ratio': float(small_r),
            'critical': bool(len(patterns_found) > 0)
        }

    def compare_with_secure_baseline(self, n_secure: int = 500):
        """
        Generate side-by-side comparison of analyzed signatures vs secure baseline.

        This creates a visual comparison showing the difference between
        potentially vulnerable signatures and cryptographically secure ones.

        Args:
            n_secure: Number of secure signatures to generate for comparison
        """
        if not self.use_interactive:
            print("\n[INFO] Comparison view requires interactive mode")
            print("   Initialize with use_interactive=True")
            return

        print("\n" + "=" * 70)
        print("Generating Vulnerable vs Secure Comparison")
        print("=" * 70)

        import secrets

        # Generate secure baseline signatures (truly random)
        print(f"\nGenerating {n_secure} secure baseline signatures...")
        secure_sigs = [
            (secrets.randbelow(self.n - 1) + 1, secrets.randbelow(self.n - 1) + 1)
            for _ in range(n_secure)
        ]

        # Get analyzed (potentially vulnerable) signatures
        vulnerable_sigs = [(sig['r'], sig['s']) for sig in self.signatures[:n_secure]]

        print(f"Creating side-by-side comparison...")
        self.interactive_viz.plot_comparison_side_by_side(
            secure_sigs,
            vulnerable_sigs,
            title="Secure Baseline vs Analyzed Signatures",
            save_html=True
        )

        print(f"✓ Comparison saved: comparison_secure_vs_vulnerable.html")
        print(f"\nOpen in browser to visually compare:")
        print(f"  - LEFT: Secure random signatures (cryptographically sound)")
        print(f"  - RIGHT: Analyzed signatures (potentially vulnerable)")
        print()

    def generate_report(self):
        """Generate comprehensive analysis report."""
        print("\n" + "=" * 70)
        print("📊 COMPREHENSIVE SECURITY REPORT")
        print("=" * 70)

        print(f"\nAnalyzed {len(self.signatures)} secp256k1 ECDSA signatures")
        print()

        # Count vulnerabilities
        critical_issues = 0
        warnings = 0

        if self.results.get('nonce_reuse', {}).get('critical_vulnerability'):
            critical_issues += 1

        if self.results.get('weak_patterns', {}).get('critical'):
            critical_issues += 1

        if not self.results.get('uniformity', {}).get('uniform'):
            warnings += 1

        if self.results.get('clustering', {}).get('has_structure'):
            warnings += 1

        if self.results.get('lattice_vulnerability', {}).get('vulnerable'):
            warnings += 1

        print(f"[CRITICAL] Critical Issues: {critical_issues}")
        print(f"[INFO] Warnings: {warnings}")
        print()

        if critical_issues > 0:
            print("="*70)
            print("🚨 CRITICAL SECURITY FAILURES DETECTED 🚨")
            print("="*70)
            print("\nYour implementation has CRITICAL vulnerabilities that can lead to")
            print("PRIVATE KEY RECOVERY. Immediate action required!")
            print()

            if self.results.get('nonce_reuse', {}).get('critical_vulnerability'):
                print("• NONCE REUSE: Private key can be calculated from signatures")

            if self.results.get('weak_patterns', {}).get('critical'):
                print("• WEAK PATTERNS: Implementation matches known vulnerable code")

        elif warnings > 0:
            print("="*70)
            print("[WARNING] SECURITY WARNINGS")
            print("="*70)
            print("\nYour implementation shows concerning patterns that may be")
            print("exploitable with enough signatures or computational resources.")
            print()
        else:
            print("="*70)
            print("[PASS] NO MAJOR VULNERABILITIES DETECTED")
            print("="*70)
            print("\nYour implementation appears cryptographically sound.")
            print("All signatures pass geometric security checks.")
            print()

        # Save JSON report
        if self.config['output'].get('save_json', True):
            with open(self.output_dir / 'security_report.json', 'w') as f:
                json.dump(self.results, f, indent=2)
            print(f"Detailed report saved: {self.output_dir}/security_report.json")

        print(f"Visualizations in: {self.output_dir}/")
        print()

    def run_full_analysis(self):
        """Execute complete geometric analysis."""
        verbose = self.config.get('console', {}).get('verbose', True)

        if verbose:
            print("Starting comprehensive geometric analysis...\n")

        if not self.signatures:
            print("❌ No signatures loaded. Use load_signatures_*() first.")
            return

        self.test_1_distribution_uniformity()
        self.test_2_nonce_reuse_detection()
        self.test_3_geometric_clustering()
        self.test_4_lattice_attack_vulnerability()
        self.test_5_known_weak_patterns()
        self.generate_report()

        print("="*70)
        print("[COMPLETE] Analysis complete!")
        print("="*70)

def main():
    """Demo: Analyze synthetic signatures with interactive visualizations."""
    import sys

    # Check if --interactive flag is provided
    use_interactive = '--interactive' in sys.argv

    if use_interactive:
        print("🎨 Interactive visualization mode enabled")
        print("   HTML files will be generated alongside static PNG files")
        print()

    analyzer = SECP256K1Analyzer(use_interactive=use_interactive)

    # Load signatures (in production, use real blockchain data)
    analyzer.load_signatures_from_blockchain()

    # Run full analysis
    analyzer.run_full_analysis()

    # Generate comparison view if interactive mode
    if use_interactive and PLOTLY_AVAILABLE:
        analyzer.compare_with_secure_baseline()

    print("\n" + "="*70)
    print("NEXT STEPS")
    print("="*70)
    print("""
To analyze real Bitcoin/Ethereum signatures:

1. Fetch transaction data:
   - Bitcoin: blockchain.info API, local node RPC
   - Ethereum: etherscan API, web3.py

2. Extract (r, s) values from signature bytes

3. Load into analyzer:
   analyzer.load_signatures_from_file('real_sigs.csv')

4. Run analysis:
   analyzer.run_full_analysis()

For interactive visualizations:
   analyzer = SECP256K1Analyzer(use_interactive=True)
   analyzer.run_full_analysis()
   analyzer.compare_with_secure_baseline()

Example CSV format:
r,s,tx_hash
0x1234...,0x5678...,0xabcd...
""")

if __name__ == '__main__':
    main()
