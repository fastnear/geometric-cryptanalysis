// spherical_harmonics.rs
// Spherical harmonics leakage detection for ECDSA signature analysis
//
// Implements:
// - Associated Legendre polynomials P_l^m(x)
// - Real spherical harmonics Y_l^m(θ, φ) with Condon-Shortley phase
// - Three byte-to-sphere warps: xyz3, hopf4, hadamard4
// - Coefficient estimation, per-degree power, leakage score

use std::f64::consts::PI;

const SQRT_2: f64 = 1.41421356237309504880168872420969807856967187537694;

// ================================
// Associated Legendre Polynomials
// ================================

/// Compute factorial n!
fn factorial(n: u32) -> f64 {
    let mut result = 1.0;
    for i in 2..=n {
        result *= i as f64;
    }
    result
}

/// Compute (l-m)! / (l+m)! efficiently
fn factorial_ratio(l: u32, m: u32) -> f64 {
    if m > l {
        return 0.0;
    }
    let mut numerator = 1.0;
    let mut denominator = 1.0;
    for k in 1..=m {
        numerator *= (l - k + 1) as f64;
        denominator *= (l + k) as f64;
    }
    numerator / denominator
}

/// Associated Legendre polynomial P_l^m(x) via stable recurrence
///
/// Uses the recurrence relations:
/// - P_m^m(x) = (-1)^m (2m-1)!! (1-x²)^(m/2)
/// - P_{m+1}^m(x) = x (2m+1) P_m^m(x)
/// - (l+1) P_{l+1}^m = (2l+1) x P_l^m - (l+m) P_{l-1}^m
pub fn associated_legendre(l: u32, m: u32, x: f64) -> f64 {
    if m > l {
        return 0.0;
    }

    // Clamp x to [-1, 1] for numerical stability
    let x = x.max(-1.0).min(1.0);

    // Base case: P_m^m(x)
    let mut p_mm = 1.0;
    if m > 0 {
        let somx2 = ((1.0 - x) * (1.0 + x)).max(0.0).sqrt();
        let mut fact = 1.0;
        for _ in 1..=m {
            p_mm *= -fact * somx2;
            fact += 2.0;
        }
    }

    if l == m {
        return p_mm;
    }

    // Case: P_{m+1}^m(x)
    let mut p_mp1 = x * (2 * m + 1) as f64 * p_mm;
    if l == m + 1 {
        return p_mp1;
    }

    // Recurrence: P_{l+1}^m from P_l^m and P_{l-1}^m
    let mut p_ll = 0.0;
    for ll in (m + 2)..=l {
        p_ll = ((2 * ll - 1) as f64 * x * p_mp1 - (ll + m - 1) as f64 * p_mm) / (ll - m) as f64;
        p_mm = p_mp1;
        p_mp1 = p_ll;
    }

    p_ll
}

// ================================
// Real Spherical Harmonics
// ================================

/// Real spherical harmonic Y_l^m(θ, φ) with Condon-Shortley phase
///
/// Normalization: ∫∫ Y_l^m Y_{l'}^{m'} sin(θ) dθ dφ = δ_{ll'} δ_{mm'}
///
/// For m > 0: Y_l^m = √2 K_lm P_l^m(cos θ) cos(mφ)
/// For m < 0: Y_l^m = √2 K_lm P_l^|m|(cos θ) sin(|m|φ)
/// For m = 0: Y_l^0 = K_l0 P_l^0(cos θ)
///
/// where K_lm = √[(2l+1)/(4π) × (l-|m|)!/(l+|m|)!]
pub fn spherical_harmonic_real(l: u32, m: i32, theta: f64, phi: f64) -> f64 {
    let abs_m = m.abs() as u32;

    // Normalization constant
    let k_lm = (((2 * l + 1) as f64 / (4.0 * PI)) * factorial_ratio(l, abs_m)).sqrt();

    // Associated Legendre polynomial
    let p_lm = associated_legendre(l, abs_m, theta.cos());

    // Apply angular part
    if m > 0 {
        SQRT_2 * k_lm * p_lm * (m as f64 * phi).cos()
    } else if m < 0 {
        SQRT_2 * k_lm * p_lm * (abs_m as f64 * phi).sin()
    } else {
        k_lm * p_lm
    }
}

// ================================
// Cartesian to Spherical
// ================================

/// Convert normalized 3D vector to spherical coordinates (θ, φ)
///
/// θ ∈ [0, π] - polar angle from +z axis
/// φ ∈ [0, 2π) - azimuthal angle in xy-plane from +x axis
pub fn cartesian_to_spherical(x: f64, y: f64, z: f64) -> (f64, f64) {
    let r = (x * x + y * y + z * z).sqrt();
    if r < 1e-12 {
        return (0.0, 0.0);
    }

    let theta = (z / r).max(-1.0).min(1.0).acos();
    let mut phi = y.atan2(x);
    if phi < 0.0 {
        phi += 2.0 * PI;
    }

    (theta, phi)
}

// ================================
// Byte-to-Sphere Warps
// ================================

/// Warp type enum
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum WarpType {
    Xyz3,      // 3 bytes → (x,y,z) → normalize
    Hopf4,     // 4 bytes → S³ → Hopf map → S²
    Hadamard4, // 4 bytes → WHT → S³ → Hopf → S²
    Quat4,     // 4 bytes → unit quaternion → rotate ẑ → S²
}

impl WarpType {
    pub fn from_str(s: &str) -> Option<Self> {
        match s.to_lowercase().as_str() {
            "xyz3" => Some(WarpType::Xyz3),
            "hopf4" => Some(WarpType::Hopf4),
            "hadamard4" => Some(WarpType::Hadamard4),
            "quat4" => Some(WarpType::Quat4),
            _ => None,
        }
    }
}

/// Normalize 3D vector
fn normalize3(x: f64, y: f64, z: f64) -> Option<(f64, f64, f64)> {
    let r = (x * x + y * y + z * z).sqrt();
    if r < 1e-12 {
        None
    } else {
        Some((x / r, y / r, z / r))
    }
}

/// xyz3 warp: Map 3 bytes to unit sphere
///
/// bytes[0..3] → (x,y,z) ∈ [-1,1]³ → normalize
pub fn warp_xyz3(bytes: &[u8]) -> Vec<(f64, f64)> {
    let mut directions = Vec::new();
    let len = bytes.len() - (bytes.len() % 3);

    for i in (0..len).step_by(3) {
        let x = (bytes[i] as f64 / 255.0) * 2.0 - 1.0;
        let y = (bytes[i + 1] as f64 / 255.0) * 2.0 - 1.0;
        let z = (bytes[i + 2] as f64 / 255.0) * 2.0 - 1.0;

        if let Some((nx, ny, nz)) = normalize3(x, y, z) {
            directions.push(cartesian_to_spherical(nx, ny, nz));
        }
    }

    directions
}

/// hopf4 warp: Map 4 bytes to unit sphere via Hopf fibration
///
/// Hopf map: S³ → S², (a+bi, c+di) ↦ (x,y,z)
/// where x = 2(ac+bd), y = 2(bc-ad), z = |a|²+|b|²-|c|²-|d|²
/// normalized by |a|²+|b|²+|c|²+|d|²
pub fn warp_hopf4(bytes: &[u8]) -> Vec<(f64, f64)> {
    let mut directions = Vec::new();
    let len = bytes.len() - (bytes.len() % 4);

    for i in (0..len).step_by(4) {
        // Map bytes to [-1, 1]
        let ar = (bytes[i] as f64 / 255.0) * 2.0 - 1.0;
        let ai = (bytes[i + 1] as f64 / 255.0) * 2.0 - 1.0;
        let br = (bytes[i + 2] as f64 / 255.0) * 2.0 - 1.0;
        let bi = (bytes[i + 3] as f64 / 255.0) * 2.0 - 1.0;

        // Complex multiplication: a * conj(b)
        let ab_r = ar * br + ai * bi;  // Re(a * b̄)
        let ab_i = ai * br - ar * bi;  // Im(a * b̄)

        // Norms
        let na = ar * ar + ai * ai;
        let nb = br * br + bi * bi;
        let denom = na + nb;

        if denom < 1e-12 {
            continue;
        }

        // Hopf coordinates
        let x = (2.0 * ab_r) / denom;
        let y = (2.0 * ab_i) / denom;
        let z = (na - nb) / denom;

        // Already normalized by construction
        if let Some((nx, ny, nz)) = normalize3(x, y, z) {
            directions.push(cartesian_to_spherical(nx, ny, nz));
        }
    }

    directions
}

/// hadamard4: Apply 4-point Hadamard transform before Hopf map
///
/// H4 = [[1,1,1,1], [1,-1,1,-1], [1,1,-1,-1], [1,-1,-1,1]] / 2
pub fn warp_hadamard4(bytes: &[u8]) -> Vec<(f64, f64)> {
    let mut directions = Vec::new();
    let len = bytes.len() - (bytes.len() % 4);

    for i in (0..len).step_by(4) {
        // Map bytes to [-1, 1]
        let t0 = (bytes[i] as f64 / 255.0) * 2.0 - 1.0;
        let t1 = (bytes[i + 1] as f64 / 255.0) * 2.0 - 1.0;
        let t2 = (bytes[i + 2] as f64 / 255.0) * 2.0 - 1.0;
        let t3 = (bytes[i + 3] as f64 / 255.0) * 2.0 - 1.0;

        // Apply H4
        let a = (t0 + t1 + t2 + t3) * 0.5;
        let b = (t0 - t1 + t2 - t3) * 0.5;
        let c = (t0 + t1 - t2 - t3) * 0.5;
        let d = (t0 - t1 - t2 + t3) * 0.5;

        // Treat as (a+bi, c+di) and apply Hopf
        let ar = a;
        let ai = b;
        let br = c;
        let bi = d;

        let ab_r = ar * br + ai * bi;
        let ab_i = ai * br - ar * bi;
        let na = ar * ar + ai * ai;
        let nb = br * br + bi * bi;
        let denom = na + nb;

        if denom < 1e-12 {
            continue;
        }

        let x = (2.0 * ab_r) / denom;
        let y = (2.0 * ab_i) / denom;
        let z = (na - nb) / denom;

        if let Some((nx, ny, nz)) = normalize3(x, y, z) {
            directions.push(cartesian_to_spherical(nx, ny, nz));
        }
    }

    directions
}

/// quat4 warp: Map 4 bytes to unit quaternion, rotate ẑ axis to S²
///
/// Quaternion rotation: v' = q * (0,0,1) * q⁻¹ where q = (w,x,y,z) ∈ S³
pub fn warp_quat4(bytes: &[u8]) -> Vec<(f64, f64)> {
    let mut directions = Vec::new();
    let len = bytes.len() - (bytes.len() % 4);

    for i in (0..len).step_by(4) {
        // Map bytes to [-1, 1]
        let mut w = (bytes[i] as f64 / 255.0) * 2.0 - 1.0;
        let mut x = (bytes[i + 1] as f64 / 255.0) * 2.0 - 1.0;
        let mut y = (bytes[i + 2] as f64 / 255.0) * 2.0 - 1.0;
        let mut z = (bytes[i + 3] as f64 / 255.0) * 2.0 - 1.0;

        // Normalize to unit quaternion
        let n = (w * w + x * x + y * y + z * z).sqrt().max(1e-12);
        w /= n;
        x /= n;
        y /= n;
        z /= n;

        // Rotate ẑ = (0,0,1) by quaternion q
        // For v = (0,0,1), v' = q * v * q⁻¹ simplifies to:
        let vx = 2.0 * (x * z + w * y);
        let vy = 2.0 * (y * z - w * x);
        let vz = 1.0 - 2.0 * (x * x + y * y);

        if let Some((nx, ny, nz)) = normalize3(vx, vy, vz) {
            directions.push(cartesian_to_spherical(nx, ny, nz));
        }
    }

    directions
}

/// Apply warp transformation to bytes
pub fn apply_warp(bytes: &[u8], warp: WarpType) -> Vec<(f64, f64)> {
    match warp {
        WarpType::Xyz3 => warp_xyz3(bytes),
        WarpType::Hopf4 => warp_hopf4(bytes),
        WarpType::Hadamard4 => warp_hadamard4(bytes),
        WarpType::Quat4 => warp_quat4(bytes),
    }
}

// ================================
// Spherical Harmonics Analysis
// ================================

/// Flatten (l, m) into linear index
fn coefficient_index(l: u32, m: i32) -> usize {
    (l * l) as usize + (l as i32 + m) as usize
}

/// Estimate spherical harmonic coefficients from directions
///
/// a_{lm} ≈ (1/N) Σ_i Y_lm(θ_i, φ_i)
pub fn estimate_coefficients(directions: &[(f64, f64)], lmax: u32) -> Vec<f64> {
    let n_coeffs = ((lmax + 1) * (lmax + 1)) as usize;
    let mut coeffs = vec![0.0; n_coeffs];

    if directions.is_empty() {
        return coeffs;
    }

    let n = directions.len() as f64;

    for &(theta, phi) in directions {
        for l in 0..=lmax {
            for m in -(l as i32)..=(l as i32) {
                let idx = coefficient_index(l, m);
                coeffs[idx] += spherical_harmonic_real(l, m, theta, phi);
            }
        }
    }

    // Normalize by sample size
    for c in &mut coeffs {
        *c /= n;
    }

    coeffs
}

/// Compute per-degree power C_l = (1/(2l+1)) Σ_m a_{lm}²
pub fn degree_powers(coeffs: &[f64], lmax: u32) -> Vec<f64> {
    let mut powers = vec![0.0; (lmax + 1) as usize];

    for l in 0..=lmax {
        let mut sum = 0.0;
        for m in -(l as i32)..=(l as i32) {
            let idx = coefficient_index(l, m);
            if idx < coeffs.len() {
                sum += coeffs[idx] * coeffs[idx];
            }
        }
        powers[l as usize] = sum / (2 * l + 1) as f64;
    }

    powers
}

/// Compute bias-corrected leakage score
///
/// Leakage = Σ_{l=1}^{Lmax} max(0, C_l - noise) / Σ_{l=0}^{Lmax} C_l
///
/// where noise = 1/(4πN) is the expected power per mode for uniform distribution
pub fn leakage_score(powers: &[f64], n_samples: usize) -> f64 {
    if powers.is_empty() || n_samples == 0 {
        return 0.0;
    }

    let noise = 1.0 / (4.0 * PI * n_samples as f64);
    let total: f64 = powers.iter().sum();

    if total < 1e-12 {
        return 0.0;
    }

    let mut leak_num = 0.0;
    for l in 1..powers.len() {
        leak_num += (powers[l] - noise).max(0.0);
    }

    (leak_num / total).max(0.0).min(1.0)
}

/// Compute Shannon entropy over degree distribution
///
/// H = -Σ_l p_l log(p_l) where p_l = C_l / Σ C_l
pub fn degree_entropy(powers: &[f64], start_l: usize) -> f64 {
    let slice = &powers[start_l..];
    let total: f64 = slice.iter().sum();

    if total < 1e-12 {
        return 0.0;
    }

    let mut entropy = 0.0;
    for &c in slice {
        if c > 0.0 {
            let p = c / total;
            entropy -= p * p.ln();
        }
    }

    entropy
}

/// Extract dipole axis from l=1 coefficients
///
/// For l=1: a_{10}, a_{11}, a_{1,-1}
/// Direction: x ∝ a_{11}, y ∝ a_{1,-1}, z ∝ a_{10}
pub fn dipole_axis(coeffs: &[f64]) -> (f64, f64) {
    let idx_10 = coefficient_index(1, 0);
    let idx_11 = coefficient_index(1, 1);
    let idx_1m1 = coefficient_index(1, -1);

    let a10 = if idx_10 < coeffs.len() { coeffs[idx_10] } else { 0.0 };
    let a11 = if idx_11 < coeffs.len() { coeffs[idx_11] } else { 0.0 };
    let a1m1 = if idx_1m1 < coeffs.len() { coeffs[idx_1m1] } else { 0.0 };

    // Approximate dipole direction (not exact, but good enough for diagnostic)
    if let Some((x, y, z)) = normalize3(a11, a1m1, a10) {
        cartesian_to_spherical(x, y, z)
    } else {
        (0.0, 0.0)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_factorial() {
        assert_eq!(factorial(0), 1.0);
        assert_eq!(factorial(1), 1.0);
        assert_eq!(factorial(5), 120.0);
    }

    #[test]
    fn test_factorial_ratio() {
        // (3-1)!/(3+1)! = 2!/4! = 2/24 = 1/12
        assert!((factorial_ratio(3, 1) - 1.0 / 12.0).abs() < 1e-10);
    }

    #[test]
    fn test_associated_legendre_base_cases() {
        // P_0^0(x) = 1
        assert!((associated_legendre(0, 0, 0.5) - 1.0).abs() < 1e-10);

        // P_1^0(x) = x
        assert!((associated_legendre(1, 0, 0.7) - 0.7).abs() < 1e-10);

        // P_1^1(x) = -(1-x²)^(1/2)
        let x = 0.6_f64;
        let expected = -((1.0 - x * x).sqrt());
        assert!((associated_legendre(1, 1, x) - expected).abs() < 1e-10);
    }

    #[test]
    fn test_spherical_harmonic_real_y00() {
        // Y_0^0 = 1/√(4π) for all θ, φ
        let expected = 1.0 / (4.0 * PI).sqrt();
        let y00 = spherical_harmonic_real(0, 0, 1.0, 0.5);
        assert!((y00 - expected).abs() < 1e-10);
    }

    #[test]
    fn test_cartesian_to_spherical() {
        // +z axis → θ=0
        let (theta, _phi) = cartesian_to_spherical(0.0, 0.0, 1.0);
        assert!(theta.abs() < 1e-10);

        // +x axis → θ=π/2, φ=0
        let (theta, phi) = cartesian_to_spherical(1.0, 0.0, 0.0);
        assert!((theta - PI / 2.0).abs() < 1e-10);
        assert!(phi.abs() < 1e-10);
    }

    #[test]
    fn test_warp_xyz3() {
        let bytes = vec![255, 0, 128, 0, 255, 255];
        let dirs = warp_xyz3(&bytes);
        assert_eq!(dirs.len(), 2);
    }

    #[test]
    fn test_warp_hopf4() {
        let bytes = vec![255, 128, 64, 32];
        let dirs = warp_hopf4(&bytes);
        assert_eq!(dirs.len(), 1);
    }

    #[test]
    fn test_warp_quat4() {
        // Test quaternion warp with known bytes
        let bytes = vec![255, 128, 64, 32];
        let dirs = warp_quat4(&bytes);
        assert_eq!(dirs.len(), 1);

        // Verify direction is on unit sphere (θ ∈ [0,π], φ ∈ [0,2π))
        let (theta, phi) = dirs[0];
        assert!(theta >= 0.0 && theta <= PI);
        assert!(phi >= 0.0 && phi < 2.0 * PI);
    }

    #[test]
    fn test_estimate_coefficients() {
        // Uniform distribution on z-axis should give high l=0 coefficient
        let directions = vec![(0.0, 0.0); 100];
        let coeffs = estimate_coefficients(&directions, 2);

        // a_00 should be dominant
        assert!(coeffs[0].abs() > 0.1);
    }

    #[test]
    fn test_leakage_score_uniform() {
        // For truly uniform distribution, leakage should be low
        let powers = vec![0.08, 0.01, 0.01, 0.01, 0.01];
        let leakage = leakage_score(&powers, 1000);
        assert!(leakage < 0.2);
    }
}
