# Understanding Coordinate Systems in Geometric Cryptanalysis

## Overview

Geometric cryptanalysis transforms ECDSA signatures into points in high-dimensional coordinate spaces, allowing us to detect implementation vulnerabilities through geometric patterns. This document explains how signatures become coordinates and why vulnerable implementations create visible structures.

## The Fundamental Transform: Signatures to Coordinates

### ECDSA Signature Structure

Every ECDSA signature consists of two values:
- **r**: The x-coordinate of the elliptic curve point k*G (where k is the nonce)
- **s**: The signature proof value, computed as s = k^(-1)(h + r*d) mod n

These (r,s) pairs are large integers (256 bits for secp256k1), but we can view them as coordinates in a 2D space.

### Basic 2D Visualization

The simplest geometric view treats each signature as a point:
- X-axis: r value (normalized to [0,1] by dividing by curve order n)
- Y-axis: s value (normalized to [0,1] by dividing by curve order n)

```
Secure signatures: Points uniformly distributed across [0,1] × [0,1]
Vulnerable signatures: Points cluster or form patterns
```

## Coordinate System Transformations

### 1. Direct (r,s) Space
- **Coordinates**: (r/n, s/n)
- **Detects**: Nonce reuse (vertical lines at same r-value)
- **Example**: PS3 hack shows clear vertical lines where r values repeat

### 2. Normalized Residual Space
- **Transform**: r' = r/n, s' = (s - mean(s))/std(s)
- **Purpose**: Centers and scales data for better clustering detection
- **Detects**: Subtle biases in nonce generation

### 3. Binary Decomposition (Bit Planes)
- **Transform**: Each 256-bit value → 256 binary coordinates
- **Purpose**: Analyzes bit-level patterns
- **Detects**: Weak RNG with bit biases (e.g., Android CVE-2013-4254)

### 4. Hamming Distance Space
- **Transform**: Distance from signature to reference points
- **Purpose**: Maps signatures by their bit differences
- **Detects**: Clustering in binary structure

### 5. Principal Component Space
- **Transform**: PCA on (r,s) values
- **Purpose**: Finds directions of maximum variance
- **Detects**: Hidden linear relationships

## Why Vulnerabilities Create Geometric Patterns

### Case 1: PS3 Nonce Reuse

**Vulnerability**: Same k value used for multiple signatures
**Geometric Pattern**: Vertical lines in (r,s) space

```
When k is reused:
- r = (k*G).x is identical
- s values differ (different messages)
- Result: Multiple points with same x-coordinate
```

### Case 2: Android Biased RNG (CVE-2013-4254)

**Vulnerability**: Only 2^32 possible k values (instead of 2^256)
**Geometric Pattern**: Dense clustering in reduced space

```
Limited nonce space causes:
- r values repeat frequently (birthday paradox)
- Points cluster around limited set of r coordinates
- Detectable through DBSCAN clustering algorithm
```

### Case 3: Weak Bit Generation

**Vulnerability**: Some bits of k are predictable
**Geometric Pattern**: Patterns in binary decomposition

```
Bit-level weakness appears as:
- Non-uniform distribution in bit planes
- Correlation between specific bit positions
- Visible through Walsh-Hadamard transform
```

## The "Chunking" Process

Signatures are "chunked" into coordinates through various projections:

1. **Direct Chunking**: (r,s) → (x,y) coordinates
2. **Bit Chunking**: 256-bit value → 256 binary dimensions
3. **Window Chunking**: Groups of bits → reduced dimensions
4. **Transform Chunking**: Mathematical transforms → spectral coefficients

Each chunking method reveals different vulnerability types.

## Trajectory Analysis

By viewing signatures as trajectories through coordinate space:

1. **Sequential Path**: Connect signatures in time order
2. **Velocity**: Rate of movement through space
3. **Acceleration**: Changes in movement pattern
4. **Curvature**: Deviation from random walk

Vulnerable implementations show:
- Predictable trajectories
- Confined regions
- Repeating patterns

## Practical Implementation

```python
# Example: Transform signatures to 2D coordinates
def signatures_to_coordinates(signatures, curve_order):
    coords = []
    for (r, s) in signatures:
        x = r / curve_order  # Normalize to [0,1]
        y = s / curve_order  # Normalize to [0,1]
        coords.append((x, y))
    return np.array(coords)

# Detect clustering
coords = signatures_to_coordinates(signatures, SECP256K1_N)
clustering = DBSCAN(eps=0.01).fit(coords)
n_clusters = len(set(clustering.labels_)) - 1
```

## Key Insight

The power of geometric cryptanalysis lies in this principle:

**Secure implementations produce points that fill the space uniformly, while vulnerable implementations create geometric structures - lines, clusters, manifolds - that are mathematically detectable.**

This is why we can detect vulnerabilities using only public information: the geometric patterns are inherent in the mathematics of weak implementations.