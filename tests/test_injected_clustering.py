#!/usr/bin/env python3
"""
TEST: Injected Clustering
=========================

Critical falsification test: Artificially cluster signatures in geometric space.

EXPECTED BEHAVIOR:
- r values: Clustered in tight ranges (multiple distinct clusters)
- s values: Clustered in tight ranges (multiple distinct clusters)
- Geometric similarity: HIGH (> 0.7)
- True positive rate: ≥ 90%

FALSIFIES:
"Methods lack discriminative power to detect geometric clustering"

This is a POSITIVE CONTROL - methods MUST detect these clusters.
If they don't, the methods lack sensitivity.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.diagnostics import FalsificationTest
import secrets
import numpy as np
from typing import List, Tuple, Dict, Any
from dataclasses import dataclass


@dataclass
class Cluster:
    """A cluster in signature space."""
    center_r: int
    center_s: int
    radius_r: int
    radius_s: int
    size: int


class InjectedClusteringTest(FalsificationTest):
    """
    Test with artificially injected geometric clusters.

    This tests whether methods can detect obvious clustering patterns.
    If methods can't detect these clear clusters, they lack basic
    discriminative power.

    We create 3-5 distinct clusters in (r, s) space, with tight
    radius constraints around cluster centers.
    """

    def __init__(self, config: Dict[str, Any], num_clusters: int = 4):
        super().__init__(config)

        # Curve parameters (secp256k1)
        self.n = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

        # Clustering parameters
        self.num_clusters = num_clusters
        self.cluster_radius_factor = 0.01  # Clusters are 1% of full space

    def test_name(self) -> str:
        return f"injected_clustering_{self.num_clusters}_clusters"

    def test_category(self) -> str:
        return "positive_control"

    def expected_outcome(self) -> bool:
        """SHOULD detect geometric structure."""
        return True

    def falsifies_claim(self) -> str:
        return "Methods can discriminate geometric clustering patterns"

    def generate_test_data(self, sample_size: int) -> Tuple[List[Tuple[int, int]], Dict[str, Any]]:
        """
        Generate signatures clustered around multiple centers.

        Args:
            sample_size: Number of signatures

        Returns:
            (signatures, metadata)
        """
        # Generate cluster centers (well-separated in space)
        clusters = self._generate_cluster_centers()

        # Distribute signatures across clusters
        signatures_per_cluster = sample_size // len(clusters)
        signatures = []
        cluster_assignments = []

        for cluster_idx, cluster in enumerate(clusters):
            cluster_sigs = self._generate_cluster_signatures(
                cluster,
                signatures_per_cluster if cluster_idx < len(clusters) - 1
                else sample_size - len(signatures)
            )
            signatures.extend(cluster_sigs)
            cluster_assignments.extend([cluster_idx] * len(cluster_sigs))

        # Analyze clustering quality
        r_values = [sig[0] for sig in signatures]
        s_values = [sig[1] for sig in signatures]

        # Calculate intra-cluster variance
        intra_cluster_variance_r = self._calculate_intra_cluster_variance(
            r_values, cluster_assignments, [c.center_r for c in clusters]
        )
        intra_cluster_variance_s = self._calculate_intra_cluster_variance(
            s_values, cluster_assignments, [c.center_s for c in clusters]
        )

        # Calculate inter-cluster distance
        inter_cluster_distances = self._calculate_inter_cluster_distances(clusters)

        # Silhouette score approximation (simplified)
        mean_intra = (intra_cluster_variance_r + intra_cluster_variance_s) / 2
        mean_inter = np.mean(inter_cluster_distances)
        silhouette_approx = (mean_inter - mean_intra) / max(mean_inter, mean_intra)

        metadata = {
            'num_clusters': len(clusters),
            'signatures_per_cluster': [
                cluster_assignments.count(i) for i in range(len(clusters))
            ],
            'total_signatures': len(signatures),
            'cluster_radius_factor': self.cluster_radius_factor,
            'clusters': [
                {
                    'center_r': hex(c.center_r)[:20] + "...",
                    'center_s': hex(c.center_s)[:20] + "...",
                    'radius_r': hex(c.radius_r)[:20] + "...",
                    'radius_s': hex(c.radius_s)[:20] + "...",
                    'size': c.size
                }
                for c in clusters
            ],
            'intra_cluster_variance_r': float(intra_cluster_variance_r),
            'intra_cluster_variance_s': float(intra_cluster_variance_s),
            'inter_cluster_distances': {
                'mean': float(mean_inter),
                'min': float(min(inter_cluster_distances)),
                'max': float(max(inter_cluster_distances))
            },
            'silhouette_approximation': float(silhouette_approx),
            'clustering_quality': 'HIGH' if silhouette_approx > 0.5 else 'MODERATE',
            'expected_detection': True,
            'detection_method': 'DBSCAN, K-means, or visual inspection'
        }

        return signatures, metadata

    def _generate_cluster_centers(self) -> List[Cluster]:
        """Generate well-separated cluster centers."""
        clusters = []

        # Divide signature space into grid
        grid_size = int(np.ceil(np.sqrt(self.num_clusters)))
        cell_size_r = self.n // grid_size
        cell_size_s = self.n // grid_size

        cluster_radius_r = int(cell_size_r * self.cluster_radius_factor)
        cluster_radius_s = int(cell_size_s * self.cluster_radius_factor)

        for i in range(self.num_clusters):
            grid_x = i % grid_size
            grid_y = i // grid_size

            # Place cluster center in middle of grid cell
            center_r = (grid_x + 0.5) * cell_size_r
            center_s = (grid_y + 0.5) * cell_size_s

            # Ensure within valid range
            center_r = int(center_r) % self.n
            center_s = int(center_s) % self.n

            if center_r == 0:
                center_r = 1
            if center_s == 0:
                center_s = 1

            clusters.append(Cluster(
                center_r=center_r,
                center_s=center_s,
                radius_r=cluster_radius_r,
                radius_s=cluster_radius_s,
                size=0
            ))

        return clusters

    def _generate_cluster_signatures(self, cluster: Cluster, count: int) -> List[Tuple[int, int]]:
        """Generate signatures within a cluster."""
        signatures = []

        for _ in range(count):
            # Generate point within cluster radius (uniform in box)
            r_offset = secrets.randbelow(2 * cluster.radius_r + 1) - cluster.radius_r
            s_offset = secrets.randbelow(2 * cluster.radius_s + 1) - cluster.radius_s

            r = (cluster.center_r + r_offset) % self.n
            s = (cluster.center_s + s_offset) % self.n

            # Ensure positive
            if r <= 0:
                r = 1
            if s <= 0:
                s = 1

            signatures.append((r, s))

        return signatures

    def _calculate_intra_cluster_variance(self,
                                         values: List[int],
                                         assignments: List[int],
                                         centers: List[int]) -> float:
        """Calculate average intra-cluster variance."""
        if not values or not assignments:
            return 0.0

        variances = []
        for cluster_idx in range(len(centers)):
            cluster_values = [
                float(values[i]) for i in range(len(values))
                if assignments[i] == cluster_idx
            ]
            if len(cluster_values) > 1:
                variances.append(np.var(cluster_values))

        return np.mean(variances) if variances else 0.0

    def _calculate_inter_cluster_distances(self, clusters: List[Cluster]) -> List[float]:
        """Calculate pairwise distances between cluster centers."""
        distances = []

        for i in range(len(clusters)):
            for j in range(i + 1, len(clusters)):
                # Euclidean distance (normalized)
                dr = float(clusters[i].center_r - clusters[j].center_r)
                ds = float(clusters[i].center_s - clusters[j].center_s)
                dist = np.sqrt(dr**2 + ds**2)
                distances.append(dist)

        return distances


if __name__ == '__main__':
    # Standalone test demonstration
    print("=" * 70)
    print("INJECTED CLUSTERING TEST")
    print("=" * 70)
    print()

    for num_clusters in [3, 4, 5]:
        print(f"\nTesting: {num_clusters} clusters")
        print("-" * 70)

        test = InjectedClusteringTest({'sample_size': 100}, num_clusters=num_clusters)
        signatures, metadata = test.generate_test_data(100)

        print(f"Generated {metadata['total_signatures']} signatures")
        print(f"Number of clusters: {metadata['num_clusters']}")
        print(f"Signatures per cluster: {metadata['signatures_per_cluster']}")
        print()
        print(f"Cluster radius factor: {metadata['cluster_radius_factor']:.1%}")
        print(f"Intra-cluster variance (r): {metadata['intra_cluster_variance_r']:.2e}")
        print(f"Intra-cluster variance (s): {metadata['intra_cluster_variance_s']:.2e}")
        print()
        print(f"Inter-cluster distances:")
        print(f"  Mean: {metadata['inter_cluster_distances']['mean']:.2e}")
        print(f"  Min:  {metadata['inter_cluster_distances']['min']:.2e}")
        print(f"  Max:  {metadata['inter_cluster_distances']['max']:.2e}")
        print()
        print(f"Silhouette approximation: {metadata['silhouette_approximation']:.3f}")
        print(f"Clustering quality: {metadata['clustering_quality']}")
        print()
        print(f"Expected detection: {metadata['expected_detection']}")
        print(f"Detection method: {metadata['detection_method']}")
        print()

    print("=" * 70)
    print("✓ All clustering tests generated successfully")
    print()
    print("These are POSITIVE CONTROLS - methods MUST detect these clusters")
    print("If not detected, methods lack discriminative power")
