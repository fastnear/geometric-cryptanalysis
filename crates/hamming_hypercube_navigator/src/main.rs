// hamming_hypercube_navigator: public-key-only ECDSA "projection by Hamming neighbors" on secp256k1.
// Walks the 256-D mod-2 hypercube of bits in s (and optionally r), measuring distance to the verify projection.
// Distance metrics:
//   - circular distance on Z_n between r and Φ(r,s) := x(u1*G + u2*Q) mod n
//   - Hamming-256 between r and Φ(r,s)
// Search:
//   - Greedy 1-bit descent (sampled neighbors per iter)
//   - "Bursting asunder" multi-bit leaps (weights 2/4/8) on stall
// Verification is *public-key only*. No private key is ever used here.
//
// Build:
//   cargo build --release
//
// Example:
//   cargo run --release -- \
//     --msg "NAVIGATE_ME" \
//     --Qx 0x... --Qy 0x... \
//     --r 0x... --s 0x... \
//     --iters 800 --neigh 128 --flip s --bursts 2,4,8 --seed 1
//
// Output: JSON trace to stdout.

use k256::{
    AffinePoint, FieldElement, ProjectivePoint, Scalar, U256,
    elliptic_curve::{
        subtle::CtOption,
        PrimeField,
        Group,
        sec1::FromEncodedPoint,
        point::AffineCoordinates,
        ops::Reduce,
        bigint::Encoding,
    },
};
use sha2::{Digest, Sha256};
use std::{env, fmt::Write as _, time::Instant};

// ---------- args ----------
#[derive(Default)]
struct Args {
    msg: Option<String>,
    msg_hex: Option<String>,
    qx: Option<String>,
    qy: Option<String>,
    r: Option<String>,
    s: Option<String>,
    iters: usize,
    neigh: usize,
    flip: FlipMode,
    bursts: Vec<usize>,
    seed: u128,
    allow_flip_r: bool,
}
#[derive(Clone, Copy, PartialEq)]
enum FlipMode { S, R, Both }
impl Default for FlipMode { fn default() -> Self { FlipMode::S } }

fn parse_args() -> Args {
    let mut a = Args {
        iters: 600,
        neigh: 96,
        flip: FlipMode::S,
        bursts: vec![2,4,8],
        seed: 1,
        allow_flip_r: false,
        ..Default::default()
    };
    let args: Vec<String> = env::args().skip(1).collect();
    let mut i = 0;
    while i < args.len() {
        let k = &args[i];
        let v = if i + 1 < args.len() { Some(&args[i + 1]) } else { None };
        let has_val = v.is_some() && !v.unwrap().starts_with("--");
        match k.as_str() {
            "--msg" => { if has_val { a.msg = Some(v.unwrap().clone()); i += 1; } },
            "--msg-hex" => { if has_val { a.msg_hex = Some(v.unwrap().clone()); i += 1; } },
            "--Qx" => { if has_val { a.qx = Some(v.unwrap().clone()); i += 1; } },
            "--Qy" => { if has_val { a.qy = Some(v.unwrap().clone()); i += 1; } },
            "--r"  => { if has_val { a.r = Some(v.unwrap().clone()); i += 1; } },
            "--s"  => { if has_val { a.s = Some(v.unwrap().clone()); i += 1; } },
            "--iters" => { if has_val { a.iters = v.unwrap().parse().unwrap_or(a.iters); i += 1; } },
            "--neigh" => { if has_val { a.neigh = v.unwrap().parse().unwrap_or(a.neigh); i += 1; } },
            "--flip" => {
                if has_val {
                    let f = v.unwrap().to_lowercase();
                    a.flip = match f.as_str() { "s" => FlipMode::S, "r" => FlipMode::R, "both" => FlipMode::Both, _ => FlipMode::S };
                    i += 1;
                }
            },
            "--bursts" => {
                if has_val {
                    let raw = v.unwrap();
                    a.bursts = raw.split(',').filter_map(|z| z.trim().parse::<usize>().ok()).collect();
                    if a.bursts.is_empty() { a.bursts = vec![2,4,8]; }
                    i += 1;
                }
            },
            "--seed" => { if has_val { a.seed = v.unwrap().parse().unwrap_or(a.seed); i += 1; } },
            "--allow-flip-r" => { a.allow_flip_r = true; },
            "--help" | "-h" => { usage(); std::process::exit(2); }
            _ => {}
        }
        i += 1;
    }
    if a.msg.is_none() && a.msg_hex.is_none() { usage(); std::process::exit(2); }
    for need in [&a.qx, &a.qy, &a.r, &a.s] {
        if need.is_none() { usage(); std::process::exit(2); }
    }
    a
}

fn usage() {
    eprintln!("Usage:");
    eprintln!("  hamming_hypercube_navigator --msg 'TXT' --Qx 0x.. --Qy 0x.. --r 0x.. --s 0x.. [--iters 600] [--neigh 96] [--flip s|r|both] [--bursts 2,4,8] [--seed 1] [--allow-flip-r]");
    eprintln!("Notes: public-key-only diagnostic; never uses a private key. Distance is circular on Z_n and Hamming-256 to the projection.");
}

// ---------- hex & bytes ----------
fn strip_0x(s: &str) -> &str { if s.starts_with("0x") || s.starts_with("0X") { &s[2..] } else { s } }
fn hex_to_bytes(s: &str) -> Option<Vec<u8>> {
    let t = strip_0x(s).trim();
    if t.is_empty() { return Some(vec![0]); }
    let mut out = Vec::with_capacity((t.len()+1)/2);
    let mut i = if t.len() % 2 == 1 { out.push(u8::from_str_radix(&t[0..1],16).ok()?); 1 } else { 0 };
    while i < t.len() { out.push(u8::from_str_radix(&t[i..i+2],16).ok()?); i+=2; }
    Some(out)
}
fn hex32(s: &str) -> Option<[u8;32]> { let v = hex_to_bytes(s)?; if v.len()>32 {return None;} let mut o=[0u8;32]; o[32-v.len()..].copy_from_slice(&v); Some(o) }

// ---------- curve helpers ----------
fn parse_scalar_exact(s:&str)->Option<Scalar>{ Scalar::from_repr(hex32(s)?.into()).into() }
fn parse_fe_exact(s:&str)->Option<FieldElement>{ FieldElement::from_repr(hex32(s)?.into()).into() }
fn parse_point_xy(qx:&str,qy:&str)->Option<AffinePoint>{
    let x = parse_fe_exact(qx)?;
    let y = parse_fe_exact(qy)?;
    AffinePoint::from_encoded_point(&k256::EncodedPoint::from_affine_coordinates(&x.to_bytes(), &y.to_bytes(), false)).into()
}

fn sha256_bytes(msg:&[u8])->[u8;32]{ let mut h=Sha256::new(); h.update(msg); h.finalize().into() }

#[allow(non_snake_case)]
fn verify_ecdsa(msg:&[u8], r:&Scalar, s:&Scalar, Q:&AffinePoint)->bool{
    if bool::from(r.is_zero()) || bool::from(s.is_zero()) { return false; }
    let h = <Scalar as Reduce<U256>>::reduce(U256::from_be_bytes(sha256_bytes(msg)));
    let w: CtOption<Scalar> = s.invert(); if w.is_none().into(){return false;}
    let w = w.unwrap();
    let u1 = h * w;
    let u2 = *r * w;
    let p = ProjectivePoint::GENERATOR * u1 + ProjectivePoint::from(*Q) * u2;
    if bool::from(p.is_identity()) { return false; }
    let v = {
        let a = AffinePoint::from(p);
        <Scalar as Reduce<U256>>::reduce(U256::from_be_slice(a.x().as_slice()))
    };
    v == *r
}

// Projection Φ(r,s): x(u1*G + u2*Q) mod n
#[allow(non_snake_case)]
fn project_r_image(msg:&[u8], r:&Scalar, s:&Scalar, Q:&AffinePoint)->Scalar{
    let h = <Scalar as Reduce<U256>>::reduce(U256::from_be_bytes(sha256_bytes(msg)));
    let w = s.invert().unwrap_or(Scalar::ZERO);
    let u1 = h * w;
    let u2 = *r * w;
    let p = ProjectivePoint::GENERATOR * u1 + ProjectivePoint::from(*Q) * u2;
    if bool::from(p.is_identity()) {
        Scalar::ZERO
    } else {
        let a = AffinePoint::from(p);
        <Scalar as Reduce<U256>>::reduce(U256::from_be_slice(a.x().as_slice()))
    }
}

// Circular distance on Z_n (min(Δ, n-Δ)) / n and integer form
fn n_u256() -> U256 {
    U256::from_be_hex("FFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141")
}
fn u256_from_scalar(x:&Scalar)->U256{ U256::from_be_slice(x.to_repr().as_slice()) }
fn circ_dist_u256(a:&Scalar, b:&Scalar)->U256{
    let n = n_u256();
    let au = u256_from_scalar(a); let bu = u256_from_scalar(b);
    let (hi, lo) = if au >= bu { (au, bu) } else { (bu, au) };
    let d = hi.wrapping_sub(&lo);
    let nd = n.wrapping_sub(&d);
    if d < nd { d } else { nd }
}
fn frac_from_u256(x:&U256)->f64{
    let num = to_f64_u256(x);
    let den = to_f64_u256(&n_u256());
    num / den
}
fn to_f64_u256(x:&U256)->f64{
    let limbs = x.as_words();
    let hi = ((limbs[3] as u128) << 64) | (limbs[2] as u128);
    let mid = limbs[1] as u128;
    let lo = limbs[0] as u128;
    (hi as f64) * (2f64.powi(128)) + (mid as f64) * (2f64.powi(64)) + (lo as f64)
}

fn hamming256(a:&Scalar, b:&Scalar)->u32{
    let ra = a.to_repr(); let rb = b.to_repr();
    ra.as_slice().iter().zip(rb.as_slice()).map(|(x,y)| (x^y).count_ones()).sum()
}

// Flip bits in big-endian 32-byte repr; reduce mod n.
fn flip_bits_scalar(base:&Scalar, bit_positions:&[usize])->Scalar{
    let mut bytes = base.to_repr();
    for &pos in bit_positions {
        if pos >= 256 { continue; }
        let byte = 31 - (pos / 8);
        let mask = 1u8 << (pos % 8);
        bytes[byte] ^= mask;
    }
    let mut s = <Scalar as Reduce<U256>>::reduce(U256::from_be_slice(bytes.as_slice()));
    if bool::from(s.is_zero()) { s = Scalar::ONE; }
    s
}

// RNG: small LCG for reproducibility
struct Lcg(u128);
impl Lcg { fn new(seed:u128)->Self{Self(seed)}
    fn next64(&mut self)->u64{ self.0 = self.0.wrapping_mul(6364136223846793005u128).wrapping_add(1); (self.0>>64) as u64 }
    fn gen_usize(&mut self, m:usize)->usize { (self.next64() as usize) % m }
}

// One iteration: sample neighbors, pick the best strict improver.
struct StepResult {
    #[allow(dead_code)]
    took: bool,
    improved: bool,
    new_r: Scalar,
    new_s: Scalar,
    new_rimg: Scalar,
    new_circ_u: U256,
    new_hamm: u32,
    flipped: Vec<usize>,
    flipped_kind: &'static str,
}

#[allow(non_snake_case)]
fn best_1bit_neighbor(
    msg:&[u8], r:&Scalar, s:&Scalar, Q:&AffinePoint,
    base_rimg:&Scalar, base_circ:&U256, base_hamm:u32,
    neigh:usize, flip:FlipMode, rng: &mut Lcg, allow_flip_r: bool
) -> StepResult {
    let mut best = None::<StepResult>;
    for _ in 0..neigh {
        let bit = rng.gen_usize(256);
        let mut cand_r = *r;
        let mut cand_s = *s;
        let kind: &'static str;
        match flip {
            FlipMode::S => { cand_s = flip_bits_scalar(s, &[bit]); kind = "1bit-s"; }
            FlipMode::R => {
                if allow_flip_r { cand_r = flip_bits_scalar(r, &[bit]); } else { continue; }
                kind = "1bit-r";
            }
            FlipMode::Both => {
                if rng.gen_usize(2)==0 { cand_s = flip_bits_scalar(s, &[bit]); kind = "1bit-s"; }
                else { if allow_flip_r { cand_r = flip_bits_scalar(r, &[bit]); kind = "1bit-r"; } else { cand_s = flip_bits_scalar(s, &[bit]); kind = "1bit-s"; } }
            }
        }
        let rimg = project_r_image(msg, &cand_r, &cand_s, Q);
        let circ = circ_dist_u256(&cand_r, &rimg);
        let hamm = hamming256(&cand_r, &rimg);
        let better = circ < *base_circ || (circ == *base_circ && hamm < base_hamm);
        if better {
            if best.is_none() || circ < best.as_ref().unwrap().new_circ_u || (circ == best.as_ref().unwrap().new_circ_u && hamm < best.as_ref().unwrap().new_hamm) {
                best = Some(StepResult{
                    took: true, improved: true,
                    new_r: cand_r, new_s: cand_s, new_rimg: rimg,
                    new_circ_u: circ, new_hamm: hamm,
                    flipped: vec![bit], flipped_kind: kind,
                });
            }
        }
    }
    best.unwrap_or(StepResult{
        took:false, improved:false,
        new_r:*r, new_s:*s, new_rimg:*base_rimg,
        new_circ_u:*base_circ, new_hamm:base_hamm,
        flipped: vec![], flipped_kind: "none",
    })
}

#[allow(non_snake_case)]
fn burst_neighbor(
    msg:&[u8], r:&Scalar, s:&Scalar, Q:&AffinePoint,
    base_rimg:&Scalar, base_circ:&U256, base_hamm:u32,
    weight:usize, tries:usize, rng:&mut Lcg, flip:FlipMode, allow_flip_r: bool
)-> StepResult {
    let mut best = None::<StepResult>;
    for _ in 0..tries {
        let mut bits_s = Vec::new();
        let mut bits_r = Vec::new();
        match flip {
            FlipMode::S => {
                for _ in 0..weight { bits_s.push(rng.gen_usize(256)); }
            }
            FlipMode::R => {
                if !allow_flip_r { continue; }
                for _ in 0..weight { bits_r.push(rng.gen_usize(256)); }
            }
            FlipMode::Both => {
                let ws = rng.gen_usize(weight+1);
                let wr = weight - ws;
                for _ in 0..ws { bits_s.push(rng.gen_usize(256)); }
                for _ in 0..wr { bits_r.push(rng.gen_usize(256)); }
                if !allow_flip_r { bits_s.extend(bits_r.drain(..)); }
            }
        }
        let cand_s = if bits_s.is_empty() { *s } else { flip_bits_scalar(s, &bits_s) };
        let cand_r = if bits_r.is_empty() { *r } else { flip_bits_scalar(r, &bits_r) };
        let rimg = project_r_image(msg, &cand_r, &cand_s, Q);
        let circ = circ_dist_u256(&cand_r, &rimg);
        let hamm = hamming256(&cand_r, &rimg);
        let better = circ < *base_circ || (circ == *base_circ && hamm < base_hamm);
        if better {
            let kind = if !bits_r.is_empty() && !bits_s.is_empty() { "burst-both" }
                       else if !bits_r.is_empty() { "burst-r" } else { "burst-s" };
            if best.is_none() || circ < best.as_ref().unwrap().new_circ_u || (circ == best.as_ref().unwrap().new_circ_u && hamm < best.as_ref().unwrap().new_hamm) {
                let mut flipped = Vec::new();
                flipped.extend(bits_s.iter().copied());
                flipped.extend(bits_r.iter().copied());
                best = Some(StepResult{
                    took:true, improved:true,
                    new_r:cand_r, new_s:cand_s, new_rimg:rimg,
                    new_circ_u:circ, new_hamm:hamm, flipped, flipped_kind: kind,
                });
            }
        }
    }
    best.unwrap_or(StepResult{
        took:false, improved:false, new_r:*r, new_s:*s, new_rimg:*base_rimg,
        new_circ_u:*base_circ, new_hamm:base_hamm, flipped:vec![], flipped_kind:"none"
    })
}

// ---------- main ----------
#[allow(non_snake_case)]
fn main() {
    let args = parse_args();

    let msg_bytes = if let Some(m) = &args.msg {
        m.as_bytes().to_vec()
    } else {
        let h = hex_to_bytes(args.msg_hex.as_ref().unwrap()).expect("bad msg-hex");
        h
    };
    let Q = parse_point_xy(args.qx.as_ref().unwrap(), args.qy.as_ref().unwrap()).expect("bad Qx/Qy");
    let mut r = parse_scalar_exact(args.r.as_ref().unwrap()).expect("bad r");
    let mut s = parse_scalar_exact(args.s.as_ref().unwrap()).expect("bad s");
    if bool::from(r.is_zero()) { r = Scalar::ONE; }
    if bool::from(s.is_zero()) { s = Scalar::ONE; }

    let mut rimg = project_r_image(&msg_bytes, &r, &s, &Q);
    let mut circ_u = circ_dist_u256(&r, &rimg);
    let mut circ_f = frac_from_u256(&circ_u);
    let mut hamm = hamming256(&r, &rimg);
    let mut best_circ = circ_u;
    let mut best_hamm = hamm;

    let mut rng = Lcg::new(args.seed);
    let started = Instant::now();
    let mut steps_taken = 0usize;
    let mut ever_verified = false;

    let mut out = String::with_capacity(1<<16);
    out.push_str("{\n");
    let _ = write!(&mut out, "  \"curve\":\"secp256k1\",\n");
    let _ = write!(&mut out, "  \"iters\":{},\n", args.iters);
    let _ = write!(&mut out, "  \"neigh\":{},\n", args.neigh);
    let _ = write!(&mut out, "  \"flip\":\"{}\",\n", match args.flip { FlipMode::S=>"s", FlipMode::R=>"r", FlipMode::Both=>"both" });
    let _ = write!(&mut out, "  \"bursts\":[{}],\n", args.bursts.iter().map(|x| x.to_string()).collect::<Vec<_>>().join(","));
    let _ = write!(&mut out, "  \"seed\":{},\n", args.seed);
    let _ = write!(&mut out, "  \"trace\":[\n");

    let verified0 = verify_ecdsa(&msg_bytes, &r, &s, &Q);
    ever_verified |= verified0;
    let _ = write!(&mut out,
        "    {{\"iter\":0,\"circ_frac\":{:.12},\"hamming\":{},\"verified\":{},\"action\":\"init\"}}",
        circ_f, hamm, if verified0 { "true" } else { "false" }
    );

    for it in 1..=args.iters {
        let one = best_1bit_neighbor(
            &msg_bytes, &r, &s, &Q, &rimg, &circ_u, hamm,
            args.neigh, args.flip, &mut rng, args.allow_flip_r
        );

        if one.improved {
            r = one.new_r; s = one.new_s; rimg = one.new_rimg;
            circ_u = one.new_circ_u; circ_f = frac_from_u256(&circ_u); hamm = one.new_hamm;
            best_circ = circ_u; best_hamm = hamm;
            steps_taken += 1;
            let v = verify_ecdsa(&msg_bytes, &r, &s, &Q); ever_verified |= v;
            let _ = write!(&mut out,
                ",\n    {{\"iter\":{},\"circ_frac\":{:.12},\"hamming\":{},\"verified\":{},\"action\":\"{}\",\"bits\":{}}}",
                it, circ_f, hamm, if v{"true"} else {"false"}, one.flipped_kind, json_bits(&one.flipped)
            );
            continue;
        }

        let mut moved = false;
        for &w in &args.bursts {
            let burst = burst_neighbor(
                &msg_bytes, &r, &s, &Q, &rimg, &circ_u, hamm,
                w, args.neigh, &mut rng, args.flip, args.allow_flip_r
            );
            if burst.improved {
                r = burst.new_r; s = burst.new_s; rimg = burst.new_rimg;
                circ_u = burst.new_circ_u; circ_f = frac_from_u256(&circ_u); hamm = burst.new_hamm;
                best_circ = circ_u; best_hamm = hamm;
                steps_taken += 1; moved = true;
                let v = verify_ecdsa(&msg_bytes, &r, &s, &Q); ever_verified |= v;
                let _ = write!(&mut out,
                    ",\n    {{\"iter\":{},\"circ_frac\":{:.12},\"hamming\":{},\"verified\":{},\"action\":\"{}\",\"weight\":{},\"bits\":{}}}",
                    it, circ_f, hamm, if v{"true"} else {"false"}, burst.flipped_kind, w, json_bits(&burst.flipped)
                );
                break;
            }
        }

        if !moved {
            let v = verify_ecdsa(&msg_bytes, &r, &s, &Q); ever_verified |= v;
            let _ = write!(&mut out,
                ",\n    {{\"iter\":{},\"circ_frac\":{:.12},\"hamming\":{},\"verified\":{},\"action\":\"stall\"}}",
                it, frac_from_u256(&best_circ), best_hamm, if v{"true"} else {"false"}
            );
        }
    }

    let ms = started.elapsed().as_millis();
    let _ = write!(&mut out, "\n  ],\n");
    let _ = write!(&mut out, "  \"final\":{{\"circ_frac\":{:.12},\"hamming\":{},\"ever_verified\":{},\"steps_taken\":{},\"millis\":{}}}\n",
        circ_f, hamm, if ever_verified{"true"} else {"false"}, steps_taken, ms
    );
    out.push_str("}\n");
    println!("{}", out);
}

fn json_bits(bits:&[usize])->String{
    let mut s = String::from("[");
    for (i,b) in bits.iter().enumerate() {
        if i>0 { s.push(','); }
        let _ = write!(&mut s,"{}", b);
    }
    s.push(']');
    s
}
