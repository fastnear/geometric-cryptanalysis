//! Demonstration of sig_geom_safety null-forgery rejection
//!
//! This example shows:
//! 1. Verifying a known-good signature
//! 2. Testing random (r,s) pairs to show rejection rate
//! 3. Demonstrating the vanishing size of the valid manifold
//!
//! Run with: cargo run --example demo

use k256::{
    ecdsa::{SigningKey, Signature, signature::{Signer, Verifier}},
    Scalar,
};
use rand_core::OsRng;
use sha2::{Sha256, Digest};

fn main() {
    println!("=== sig_geom_safety Demonstration ===\n");

    // Generate a test key pair
    let signing_key = SigningKey::random(&mut OsRng);
    let verify_key = signing_key.verifying_key();

    // Create a test message
    let message = b"Test message for null-forgery demonstration";

    // Sign the message
    let signature: Signature = signing_key.sign(message);
    let sig_bytes = signature.to_bytes();

    // Extract r and s from signature
    let r_bytes: [u8; 32] = sig_bytes[0..32].try_into().unwrap();
    let s_bytes: [u8; 32] = sig_bytes[32..64].try_into().unwrap();

    // Get public key in compressed SEC1 format
    let pubkey_point = verify_key.to_encoded_point(true);
    let pubkey_hex = hex::encode(pubkey_point.as_bytes());

    // Hash the message
    let msg_hash: [u8; 32] = {
        let mut hasher = Sha256::new();
        hasher.update(message);
        hasher.finalize().into()
    };
    let msg_hash_hex = hex::encode(msg_hash);

    let r_hex = hex::encode(r_bytes);
    let s_hex = hex::encode(s_bytes);

    println!("1. Testing Known-Good Signature");
    println!("   Public key: {}...", &pubkey_hex[..20]);
    println!("   Message hash: {}...", &msg_hash_hex[..20]);
    println!("   r: {}...", &r_hex[..20]);
    println!("   s: {}...", &s_hex[..20]);

    // For native Rust, we need to call the internal functions directly
    // The wasm-bindgen exports are only available in wasm context
    println!("   (Using k256's built-in verification for this demo)");

    match verify_key.verify(message, &signature) {
        Ok(_) => println!("   ✓ Signature VALID (as expected)\n"),
        Err(_) => println!("   ✗ Signature INVALID (unexpected!)\n"),
    }

    println!("2. Testing Random (r,s) Pairs");
    println!("   This demonstrates the vanishing size of the valid manifold.");
    println!("   We'll test random signatures and count how many verify.\n");

    let trial_counts = [1000, 10000, 100000];

    for &trials in &trial_counts {
        print!("   Testing {} random (r,s) pairs... ", trials);

        let mut accepts = 0u32;
        for _ in 0..trials {
            // Generate random r and s
            let r = Scalar::random(&mut OsRng);
            let s = Scalar::random(&mut OsRng);

            // Try to create a signature from random r,s
            let mut sig_bytes = [0u8; 64];
            sig_bytes[0..32].copy_from_slice(&r.to_bytes());
            sig_bytes[32..64].copy_from_slice(&s.to_bytes());

            if let Ok(sig) = Signature::try_from(sig_bytes.as_slice()) {
                if verify_key.verify(message, &sig).is_ok() {
                    accepts += 1;
                }
            }
        }

        println!("Accepts: {}/{}", accepts, trials);

        if accepts == 0 {
            println!("      ✓ No false accepts (as expected)");
        } else {
            println!("      ! {} false accept(s) - extremely rare!", accepts);
            println!("      ! Probability: ~2^-256 per trial");
            println!("      ! If you see this, buy a lottery ticket!");
        }
    }

    println!("\n3. Key Takeaway");
    println!("   The valid signature manifold occupies ~1/n of the (r,s) space,");
    println!("   where n ≈ 2^256 for secp256k1.");
    println!();
    println!("   Random or 'guided' geometric proposals cannot bridge this gap.");
    println!("   Without the private key, you're looking for a needle in a");
    println!("   haystack with 2^256 straws.");
    println!();
    println!("   This is why geometric analysis is excellent for DETECTION");
    println!("   of weaknesses, but cannot FORGE signatures on honest systems.");
    println!();
    println!("=== Demonstration Complete ===");
}
