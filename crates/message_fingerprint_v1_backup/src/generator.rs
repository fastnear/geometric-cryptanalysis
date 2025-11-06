use crate::types::{MessageCategory, Signature, SignatureMode};
use k256::ecdsa::{SigningKey, Signature as K256Signature, signature::Signer};
use num_bigint::BigUint;
use num_traits::{One, Zero};
use rand::{Rng, SeedableRng};
use rand::rngs::StdRng;
use sha2::{Digest, Sha256};
use std::io::{self, Write};

/// secp256k1 curve order
const SECP256K1_N: &str = "FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141";

/// secp256k1 generator x-coordinate (for simplified mode)
const SECP256K1_GX: &str = "79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798";

/// Generate corpus with K keys, M messages per key
pub fn generate_corpus<W: Write>(
    writer: &mut W,
    num_keys: usize,
    num_messages: usize,
    mode: SignatureMode,
    seed: u64,
) -> io::Result<()> {
    let mut rng = StdRng::seed_from_u64(seed);
    let categories = MessageCategory::all();

    if num_messages != 8 {
        eprintln!("Warning: num_messages={} but 8 categories available. Some will repeat.", num_messages);
    }

    eprintln!("Generating corpus: K={} keys, M={} messages/key, mode={}", num_keys, num_messages, mode);
    eprintln!("Total signatures: {}", num_keys * num_messages);

    let mut sig_count = 0;

    for key_id in 0..num_keys {
        // Progress indicator
        if key_id % 50 == 0 && key_id > 0 {
            eprintln!("  Progress: {}/{} keys ({} signatures)", key_id, num_keys, sig_count);
        }

        match mode {
            SignatureMode::Real => {
                // Generate real secp256k1 signing key
                let signing_key = SigningKey::random(&mut rng);

                for msg_id in 0..num_messages {
                    let category = categories[msg_id % 8];
                    let message = category.message_string(key_id);
                    let message_hash = compute_message_hash(&message);

                    // Sign with k256 (uses RFC 6979 deterministic nonces)
                    let signature: K256Signature = signing_key.sign(message_hash.as_bytes());
                    let sig_bytes = signature.to_bytes();

                    // Extract r and s (each 32 bytes)
                    let r_bytes = &sig_bytes[0..32];
                    let s_bytes = &sig_bytes[32..64];

                    let r_hex = format!("0x{}", hex::encode(r_bytes));
                    let s_hex = format!("0x{}", hex::encode(s_bytes));
                    let h_hex = format!("0x{}", message_hash);

                    let sig = Signature::new(r_hex, s_hex, h_hex, key_id, msg_id, category, mode);
                    writeln!(writer, "{}", sig.to_jsonl().unwrap())?;
                    sig_count += 1;
                }
            }
            SignatureMode::Simplified => {
                // Generate simplified ECDSA signatures (like Python framework)
                let private_key = generate_deterministic_privkey(key_id, seed);

                for msg_id in 0..num_messages {
                    let category = categories[msg_id % 8];
                    let message = category.message_string(key_id);
                    let message_hash = compute_message_hash(&message);

                    let (r, s) = sign_simplified(&private_key, &message_hash, &mut rng)?;

                    let r_hex = format!("0x{}", r.to_str_radix(16).to_uppercase());
                    let s_hex = format!("0x{}", s.to_str_radix(16).to_uppercase());
                    let h_hex = format!("0x{}", message_hash);

                    let sig = Signature::new(r_hex, s_hex, h_hex, key_id, msg_id, category, mode);
                    writeln!(writer, "{}", sig.to_jsonl().unwrap())?;
                    sig_count += 1;
                }
            }
        }
    }

    eprintln!("✓ Generated {} signatures", sig_count);
    Ok(())
}

/// Compute SHA256 hash of message as hex string
fn compute_message_hash(message: &str) -> String {
    let mut hasher = Sha256::new();
    hasher.update(message.as_bytes());
    let result = hasher.finalize();
    hex::encode(&result)
}

/// Generate deterministic private key from key_id and seed
fn generate_deterministic_privkey(key_id: usize, seed: u64) -> BigUint {
    let mut hasher = Sha256::new();
    hasher.update(b"PRIVKEY_");
    hasher.update(seed.to_le_bytes());
    hasher.update(key_id.to_le_bytes());
    let hash = hasher.finalize();

    let n = BigUint::parse_bytes(SECP256K1_N.as_bytes(), 16).unwrap();
    let privkey_raw = BigUint::from_bytes_be(&hash);

    // Ensure privkey is in [1, n-1]
    let privkey = (privkey_raw % (&n - BigUint::one())) + BigUint::one();
    privkey
}

/// Simplified ECDSA signature (fast, no elliptic curve ops)
fn sign_simplified<R: Rng>(
    privkey: &BigUint,
    message_hash_hex: &str,
    rng: &mut R,
) -> io::Result<(BigUint, BigUint)> {
    let n = BigUint::parse_bytes(SECP256K1_N.as_bytes(), 16).unwrap();
    let gx = BigUint::parse_bytes(SECP256K1_GX.as_bytes(), 16).unwrap();

    // Random nonce k in [1, n-1]
    let k = generate_random_scalar(&n, rng);

    // Simplified r = (k * Gx) mod n (not real curve point multiplication!)
    let r = (&k * &gx) % &n;

    // Parse message hash
    let h_bytes = hex::decode(message_hash_hex)
        .map_err(|e| io::Error::new(io::ErrorKind::InvalidData, e))?;
    let h_int = BigUint::from_bytes_be(&h_bytes);
    let h = h_int % &n;

    // Compute s = k^{-1} * (h + r * privkey) mod n
    let k_inv = mod_inverse(&k, &n)
        .ok_or_else(|| io::Error::new(io::ErrorKind::Other, "Failed to compute k inverse"))?;

    let s = (&k_inv * (h + &r * privkey)) % &n;

    Ok((r, s))
}

/// Generate random scalar in [1, n-1]
fn generate_random_scalar<R: Rng>(n: &BigUint, rng: &mut R) -> BigUint {
    loop {
        // Generate 256 random bits
        let mut bytes = [0u8; 32];
        rng.fill(&mut bytes);
        let candidate = BigUint::from_bytes_be(&bytes);

        if candidate > BigUint::zero() && &candidate < n {
            return candidate;
        }
    }
}

/// Modular multiplicative inverse (extended Euclidean algorithm)
fn mod_inverse(a: &BigUint, n: &BigUint) -> Option<BigUint> {
    if a.is_zero() {
        return None;
    }

    let (mut t, mut newt) = (BigUint::zero(), BigUint::one());
    let (mut r, mut newr) = (n.clone(), a.clone());

    while !newr.is_zero() {
        let quotient = &r / &newr;

        let temp_t = newt.clone();
        newt = if &quotient * &newt <= t {
            &t - &quotient * &newt
        } else {
            // Handle subtraction with wrapping
            n - (&quotient * &newt - &t) % n
        };
        t = temp_t;

        let temp_r = newr.clone();
        newr = &r - &quotient * &newr;
        r = temp_r;
    }

    if r > BigUint::one() {
        return None; // a is not invertible
    }

    Some(t % n)
}

// Add hex crate for encoding
mod hex {
    pub fn encode(bytes: &[u8]) -> String {
        bytes.iter().map(|b| format!("{:02x}", b)).collect()
    }

    pub fn decode(s: &str) -> Result<Vec<u8>, String> {
        if s.len() % 2 != 0 {
            return Err("Hex string must have even length".to_string());
        }

        (0..s.len())
            .step_by(2)
            .map(|i| {
                u8::from_str_radix(&s[i..i + 2], 16)
                    .map_err(|e| format!("Invalid hex: {}", e))
            })
            .collect()
    }
}
