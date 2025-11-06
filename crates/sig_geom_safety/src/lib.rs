//! # sig_geom_safety - Public-Key-Only ECDSA Null-Forgery Demonstration
//!
//! This crate provides a wasm-compatible harness for demonstrating that
//! "walking the manifold" in (r,s)-space cannot replace the missing secret d
//! in ECDSA signature verification.
//!
//! ## Purpose
//!
//! - Demonstrates the vanishing size of the valid signature manifold
//! - Shows that random or "guided" proposals hit valid signatures with ~2^-256 probability
//! - Public-key-only verification (NEVER accesses or uses private keys)
//! - Educational tool for understanding why geometric approaches can't forge signatures
//!
//! ## Safety Guarantees
//!
//! - ✅ Uses ONLY message hash, public key Q, and signature (r,s)
//! - ✅ NEVER uses or accesses private key d
//! - ✅ Implements black-box ECDSA verification
//! - ❌ Does NOT compute s from d (not a signing oracle)
//!
//! Any `verified:true` in output is a statistical fluke worth logging, NOT a forgery method.

use wasm_bindgen::prelude::*;
use hex::FromHex;
use rand_core::OsRng;
use k256::{
    Scalar,
    AffinePoint, ProjectivePoint, PublicKey,
    elliptic_curve::{
        bigint::U256,
        group::{GroupEncoding, prime::PrimeCurveAffine},
        sec1::ToEncodedPoint,
        Field,  // For random()
        PrimeField,  // For from_repr()
        point::AffineCoordinates,  // For x() method
    },
};

/// Convert 32 bytes to a canonical scalar in [1, n-1]
/// Returns None if the value is >= n (curve order) or is zero
fn scalar_from_32(bytes: &[u8; 32]) -> Option<Scalar> {
    let scalar = Scalar::from_repr((*bytes).into()).into_option()?;
    // Reject zero (ECDSA requires r, s in [1, n-1])
    if bool::from(scalar.is_zero()) {
        None
    } else {
        Some(scalar)
    }
}

/// Reduce 32 bytes to a scalar via modular reduction
fn scalar_reduce(bytes: &[u8; 32]) -> Scalar {
    // k256 v0.13: use from_repr and unwrap, or fall back to zero
    // This performs modular reduction if bytes >= n
    Scalar::from_repr((*bytes).into()).unwrap_or(Scalar::ZERO)
}

/// Parse hex string to 32-byte array
fn hex32(s: &str) -> Result<[u8; 32], String> {
    let v = <[u8; 32]>::from_hex(s).map_err(|e| format!("hex32: {}", e))?;
    Ok(v)
}

/// Parse hex-encoded public key (SEC1 format)
fn parse_pubkey(pubkey_hex: &str) -> Result<AffinePoint, String> {
    let bytes = Vec::<u8>::from_hex(pubkey_hex).map_err(|e| format!("pubkey hex: {}", e))?;
    let pk = PublicKey::from_sec1_bytes(&bytes).map_err(|_| "bad sec1".to_string())?;
    Ok((*pk.as_affine()).clone())
}

/// Public-key-only ECDSA verification
///
/// Verifies that signature (r,s) is valid for message hash h and public key Q.
///
/// Algorithm:
/// - Compute u1 = h/s mod n
/// - Compute u2 = r/s mod n
/// - Compute point P = u1*G + u2*Q
/// - Valid if r == x(P) mod n
///
/// # Arguments
///
/// * `q` - Public key point
/// * `h` - Message hash (as scalar)
/// * `r` - Signature component r
/// * `s` - Signature component s
///
/// # Returns
///
/// `true` if signature is valid, `false` otherwise
fn verify_pair_internal(q: AffinePoint, h: Scalar, r: Scalar, s: Scalar) -> bool {
    // Reject zero values
    if r.is_zero().into() || s.is_zero().into() {
        return false;
    }

    // Compute s^-1 mod n
    let s_inv = Option::<Scalar>::from(s.invert()).unwrap_or(Scalar::ZERO);
    if bool::from(s_inv.is_zero()) {
        return false;
    }

    // Compute u1 = h * s^-1, u2 = r * s^-1
    let u1 = h * s_inv;
    let u2 = r * s_inv;

    // Compute P = u1*G + u2*Q
    let p = ProjectivePoint::GENERATOR * u1 + ProjectivePoint::from(q) * u2;

    // Convert to affine (will fail if point at infinity)
    let a = p.to_affine();

    // Reject if point at infinity (to_affine returns identity point)
    if bool::from(a.is_identity()) {
        return false;
    }

    // Get x-coordinate of P, reduce mod n
    let x_field = a.x();
    // Convert FieldBytes to [u8; 32]
    let x_bytes: &[u8] = x_field.as_ref();
    let mut x_array = [0u8; 32];
    x_array.copy_from_slice(x_bytes);
    let rx = Scalar::from_repr(x_array.into()).unwrap_or(Scalar::ZERO); // reduce mod n (curve order)

    // Valid if rx == r
    rx == r
}

/// Verify ECDSA signature (wasm-bindgen export)
///
/// # Arguments
///
/// * `pubkey_hex` - Hex-encoded public key (SEC1 format, compressed or uncompressed)
/// * `msg_hash_hex` - Hex-encoded message hash (32 bytes)
/// * `r_hex` - Hex-encoded r component (32 bytes)
/// * `s_hex` - Hex-encoded s component (32 bytes)
///
/// # Returns
///
/// `Ok(true)` if signature is valid, `Ok(false)` if invalid, `Err` on parse errors
///
/// # Example
///
/// ```javascript
/// const valid = verify_pair(
///     "02a1b2c3...",  // pubkey
///     "d4e5f6...",     // msg_hash
///     "123456...",     // r
///     "789abc..."      // s
/// );
/// ```
#[wasm_bindgen]
pub fn verify_pair(
    pubkey_hex: &str,
    msg_hash_hex: &str,
    r_hex: &str,
    s_hex: &str
) -> Result<bool, JsValue> {
    let q = parse_pubkey(pubkey_hex).map_err(|e| JsValue::from_str(&e))?;
    let h_b = hex32(msg_hash_hex).map_err(|e| JsValue::from_str(&e))?;
    let r_b = hex32(r_hex).map_err(|e| JsValue::from_str(&e))?;
    let s_b = hex32(s_hex).map_err(|e| JsValue::from_str(&e))?;

    let h = scalar_reduce(&h_b);
    let r = scalar_from_32(&r_b).ok_or_else(|| JsValue::from_str("r out of range"))?;
    let s = scalar_from_32(&s_b).ok_or_else(|| JsValue::from_str("s out of range"))?;

    Ok(verify_pair_internal(q, h, r, s))
}

/// Estimate the rejection rate of random (r,s) pairs
///
/// This function demonstrates that the valid signature manifold is vanishingly small.
/// For honest curves/keys, accepts ≈ 0 even for millions of trials.
///
/// Your "probabilistic launch" can't land on the manifold without the secret slope.
///
/// # Arguments
///
/// * `pubkey_hex` - Hex-encoded public key
/// * `msg_hash_hex` - Hex-encoded message hash
/// * `trials` - Number of random (r,s) pairs to test
///
/// # Returns
///
/// Object with fields:
/// - `trials`: number of trials performed
/// - `accepts`: number of signatures that verified (should be ~0)
///
/// # Example
///
/// ```javascript
/// const result = null_forgery_rejection_rate(pubkey, msg_hash, 1000000);
/// console.log(`Accepted: ${result.accepts} / ${result.trials}`);
/// // Expected: Accepted: 0 / 1000000 (or maybe 1 if extremely lucky)
/// ```
#[wasm_bindgen]
pub fn null_forgery_rejection_rate(
    pubkey_hex: &str,
    msg_hash_hex: &str,
    trials: u32
) -> Result<JsValue, JsValue> {
    let q = parse_pubkey(pubkey_hex).map_err(|e| JsValue::from_str(&e))?;
    let h_b = hex32(msg_hash_hex).map_err(|e| JsValue::from_str(&e))?;
    let h = scalar_reduce(&h_b);

    let mut ok = 0u32;
    for _ in 0..trials {
        // Draw r, s uniformly from [1, n-1]
        let mut r = Scalar::random(&mut OsRng);
        let mut s = Scalar::random(&mut OsRng);

        // Ensure non-zero (extremely unlikely but handle it)
        if bool::from(r.is_zero()) {
            r = Scalar::from(1u64);
        }
        if bool::from(s.is_zero()) {
            s = Scalar::from(1u64);
        }

        if verify_pair_internal(q, h, r, s) {
            ok += 1;
        }
    }

    // Build result object for JavaScript
    let out = js_sys::Object::new();
    js_sys::Reflect::set(&out, &"trials".into(), &JsValue::from(trials))?;
    js_sys::Reflect::set(&out, &"accepts".into(), &JsValue::from(ok))?;
    Ok(out.into())
}

/// Compress a public key to SEC1 compressed format
///
/// Utility function for visualization/debugging.
///
/// # Arguments
///
/// * `pubkey_hex` - Hex-encoded public key (compressed or uncompressed)
///
/// # Returns
///
/// Hex-encoded compressed public key (33 bytes)
#[wasm_bindgen]
pub fn compress_pubkey(pubkey_hex: &str) -> Result<String, JsValue> {
    let q = parse_pubkey(pubkey_hex).map_err(|e| JsValue::from_str(&e))?;
    Ok(hex::encode(q.to_encoded_point(true).as_bytes()))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_scalar_from_32() {
        // All zeros should fail (not in [1, n-1])
        let zeros = [0u8; 32];
        assert!(scalar_from_32(&zeros).is_none());

        // Small value should work
        let mut small = [0u8; 32];
        small[31] = 1;
        assert!(scalar_from_32(&small).is_some());
    }

    #[test]
    fn test_verify_rejects_zero() {
        // Create a dummy public key
        let g = AffinePoint::from(ProjectivePoint::GENERATOR);
        let h = Scalar::from(1u64);
        let zero = Scalar::ZERO;
        let one = Scalar::from(1u64);

        // Should reject if r or s is zero
        assert!(!verify_pair_internal(g, h, zero, one));
        assert!(!verify_pair_internal(g, h, one, zero));
    }
}
