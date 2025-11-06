// P-256 Hamming-fault evaluator.
// Generates null vs. single-bit-fault distributions of Hamming(s,s'), then reports
// Cliff's δ, 95% bootstrap CI, and descriptives. Public-key *verification* is not
// needed here; we simulate sign paths to *build datasets* for PE, not forging.
//
// Build:
//   cargo build --release
//
// Example (10k/10k, Gray code faults, 1000 bootstrap reps):
//   ./target/release/p256_hamming_fault_eval \
//     --n-sigs 10000 --n-pairs 10000 \
//     --fault gray --bootstrap 1000 --seed 1 \
//     --out summary.json --csv dists.csv
//
// Example (fixed fault bit 127; smaller N for a quick smoke test):
//   ./target/release/p256_hamming_fault_eval --n-sigs 2000 --n-pairs 2000 \
//     --fault fixed --fault-bit 127 --bootstrap 500 --seed 42

use p256::{
    AffinePoint, FieldElement, ProjectivePoint, Scalar,
    elliptic_curve::bigint::U256
};
use sha2::{Digest, Sha256};
use std::{env, fs, io::Write, time::Instant};

// -------------------- CLI --------------------
#[derive(Clone)]
enum FaultMode { Random, Fixed(usize), Gray }
struct Args {
    n_sigs: usize,
    n_pairs: usize,
    fault: FaultMode,
    bootstrap: usize,
    seed: u128,
    out_json: String,
    out_csv: String,
}
fn usage_and_exit() -> ! {
    eprintln!("Usage:");
    eprintln!("  p256_hamming_fault_eval [--n-sigs 10000] [--n-pairs 10000]");
    eprintln!("                           [--fault random|fixed|gray] [--fault-bit j]");
    eprintln!("                           [--bootstrap 1000] [--seed 1]");
    eprintln!("                           [--out summary.json] [--csv dists.csv]");
    std::process::exit(2)
}
fn parse_args() -> Args {
    let mut a = Args {
        n_sigs: 10_000,
        n_pairs: 10_000,
        fault: FaultMode::Gray,
        bootstrap: 1000,
        seed: 1,
        out_json: "summary.json".into(),
        out_csv: "dists.csv".into(),
    };
    let args_vec: Vec<String> = env::args().skip(1).collect();
    let mut i = 0;
    let mut fixed_bit: Option<usize> = None;
    while i < args_vec.len() {
        let k = &args_vec[i];
        let v = if i + 1 < args_vec.len() { Some(&args_vec[i + 1]) } else { None };
        match k.as_str() {
            "--n-sigs" => {
                if let Some(val) = v {
                    a.n_sigs = val.parse().unwrap_or(a.n_sigs);
                    i += 1;
                }
            }
            "--n-pairs" => {
                if let Some(val) = v {
                    a.n_pairs = val.parse().unwrap_or(a.n_pairs);
                    i += 1;
                }
            }
            "--fault" => {
                if let Some(val) = v {
                    let f = val.to_lowercase();
                    a.fault = match f.as_str() {
                        "random" => FaultMode::Random,
                        "fixed" => FaultMode::Fixed(0), // filled by --fault-bit
                        "gray" => FaultMode::Gray,
                        _ => FaultMode::Gray
                    };
                    i += 1;
                }
            }
            "--fault-bit" => {
                if let Some(val) = v {
                    fixed_bit = Some(val.parse().expect("bad --fault-bit"));
                    i += 1;
                }
            }
            "--bootstrap" => {
                if let Some(val) = v {
                    a.bootstrap = val.parse().unwrap_or(a.bootstrap);
                    i += 1;
                }
            }
            "--seed" => {
                if let Some(val) = v {
                    a.seed = val.parse().unwrap_or(a.seed);
                    i += 1;
                }
            }
            "--out" => {
                if let Some(val) = v {
                    a.out_json = val.clone();
                    i += 1;
                }
            }
            "--csv" => {
                if let Some(val) = v {
                    a.out_csv = val.clone();
                    i += 1;
                }
            }
            "--help" | "-h" => usage_and_exit(),
            _ => {}
        }
        i += 1;
    }
    if let FaultMode::Fixed(_) = a.fault {
        let j = fixed_bit.unwrap_or_else(|| { eprintln!("--fault fixed requires --fault-bit"); usage_and_exit() });
        a.fault = FaultMode::Fixed(j);
    }
    a
}

// -------------------- RNG / helpers --------------------
struct Lcg(u128);
impl Lcg {
    fn new(seed: u128) -> Self { Self(seed) }
    fn next64(&mut self) -> u64 {
        self.0 = self.0.wrapping_mul(6364136223846793005u128).wrapping_add(1);
        (self.0 >> 64) as u64
    }
    fn scalar(&mut self) -> Scalar {
        let mut b = [0u8; 32];
        for i in 0..4 {
            b[i*8..i*8+8].copy_from_slice(&self.next64().to_be_bytes());
        }
        let mut s = Scalar::from_repr(b.into()).unwrap_or(Scalar::ONE);
        if bool::from(s.is_zero()) { s = Scalar::ONE; }
        s
    }
}
fn sha256(msg: &[u8]) -> [u8;32] {
    let mut h=Sha256::new(); h.update(msg); h.finalize().into()
}
fn scalar_from_fe(x: &FieldElement) -> Scalar {
    Scalar::from_repr(x.to_bytes()).unwrap_or(Scalar::ONE)
}
fn hamming256(a:&Scalar,b:&Scalar)->u32{
    let ra=a.to_bytes(); let rb=b.to_bytes();
    ra.as_slice().iter().zip(rb.as_slice()).map(|(x,y)|(x^y).count_ones()).sum()
}
fn flip_bit_scalar(x:&Scalar, bit: usize) -> Scalar {
    let mut bytes = x.to_bytes();
    if bit < 256 {
        let byte = 31 - (bit / 8);
        let mask = 1u8 << (bit % 8);
        bytes[byte] ^= mask;
    }
    let mut s = Scalar::from_repr(bytes).unwrap_or(Scalar::ONE);
    if bool::from(s.is_zero()) { s = Scalar::ONE; }
    s
}
fn gray(i: usize) -> usize { i ^ (i >> 1) }

// -------------------- ECDSA (P-256) signing primitives --------------------
fn sign_with_k(d:&Scalar, k:&Scalar, msg:&[u8]) -> Option<(Scalar, Scalar)> {
    // r = x(kG) mod n; s = k^{-1}(h + r d)
    let h = Scalar::from_repr(sha256(msg).into()).unwrap_or(Scalar::ONE);
    let R = ProjectivePoint::GENERATOR * *k;
    if bool::from(R.is_identity()) { return None; }
    let r = scalar_from_fe(AffinePoint::from(R).x());
    if bool::from(r.is_zero()) { return None; }
    let kinv = k.invert();
    if kinv.is_none().into() { return None; }
    let s = kinv.unwrap() * (h + (r * *d));
    if bool::from(s.is_zero()) { return None; }
    Some((r, s))
}

// -------------------- stats: Cliff's δ, bootstrapping, descriptives --------
#[derive(Clone, Copy)]
struct Descr { mean:f64, std:f64, min:u32, max:u32, skew:f64, kurt:f64 }
fn describe(xs:&[u32])->Descr{
    let n = xs.len() as f64;
    let mean = xs.iter().map(|&x| x as f64).sum::<f64>()/n;
    let var = xs.iter().map(|&x| { let d=(x as f64 - mean); d*d }).sum::<f64>()/(n-1.0);
    let std = var.sqrt();
    let (mut mn, mut mx) = (u32::MAX, 0u32);
    for &x in xs { if x<mn {mn=x}; if x>mx {mx=x}; }
    // sample skewness & excess kurtosis
    let m3 = xs.iter().map(|&x| { let d=(x as f64 - mean); d*d*d }).sum::<f64>()/n;
    let m4 = xs.iter().map(|&x| { let d=(x as f64 - mean); d*d*d*d }).sum::<f64>()/n;
    let skew = m3 / (std.powi(3) + 1e-18);
    let kurt = m4 / (std.powi(4) + 1e-18) - 3.0;
    Descr { mean, std, min: mn, max: mx, skew, kurt }
}

// Mann–Whitney U → Cliff's δ  (ties handled by average ranks)
fn cliffs_delta(a:&[u32], b:&[u32]) -> f64 {
    let m = a.len(); let n = b.len();
    let mut all: Vec<(u32,u8)> = Vec::with_capacity(m+n);
    all.extend(a.iter().copied().map(|x|(x,0)));
    all.extend(b.iter().copied().map(|x|(x,1)));
    all.sort_unstable_by(|x,y| x.0.cmp(&y.0));

    // average ranks for ties
    let mut rank_sum_a = 0.0f64;
    let mut i = 0usize;
    while i < all.len() {
        let j = {
            let mut k = i+1;
            while k < all.len() && all[k].0 == all[i].0 { k+=1; }
            k
        };
        let avg_rank = (i + j - 1) as f64 / 2.0 + 1.0; // 1-based
        for k in i..j {
            if all[k].1 == 0 { rank_sum_a += avg_rank; }
        }
        i = j;
    }
    let m_f = m as f64; let n_f = n as f64;
    let u = rank_sum_a - (m_f*(m_f+1.0))/2.0;
    2.0*u/(m_f*n_f) - 1.0
}

// Percentile bootstrap CI for δ
fn bootstrap_ci(a:&[u32], b:&[u32], reps:usize, seed:u128) -> (f64, f64, f64) {
    let mut rng = Lcg::new(seed);
    let m=a.len(); let n=b.len();
    let mut deltas = Vec::with_capacity(reps);
    for _ in 0..reps {
        let mut sa = Vec::with_capacity(m);
        let mut sb = Vec::with_capacity(n);
        for _ in 0..m { sa.push(a[rng.next64() as usize % m]); }
        for _ in 0..n { sb.push(b[rng.next64() as usize % n]); }
        deltas.push(cliffs_delta(&sa, &sb));
    }
    deltas.sort_by(|x,y| x.partial_cmp(y).unwrap());
    let lo_idx = ((reps as f64)*0.025).floor().clamp(0.0, (reps-1) as f64) as usize;
    let hi_idx = ((reps as f64)*0.975).floor().clamp(0.0, (reps-1) as f64) as usize;
    let mean = deltas.iter().copied().sum::<f64>()/(reps as f64);
    (deltas[lo_idx], deltas[hi_idx], mean)
}

// histogram over 0..=256
fn hist256(xs:&[u32]) -> [u32;257] {
    let mut h = [0u32;257];
    for &x in xs {
        let k = if x<=256 { x as usize } else { 256usize };
        h[k]+=1;
    }
    h
}

// -------------------- experiment --------------------
fn main() {
    let args = parse_args();
    let t0 = Instant::now();

    // Generate N valid signatures (distinct d,k,msg), and their faulty counterparts via chosen fault model.
    let mut rng = Lcg::new(args.seed);
    let mut s_valid: Vec<Scalar> = Vec::with_capacity(args.n_sigs);
    let mut s_faulty: Vec<Scalar> = Vec::with_capacity(args.n_sigs);

    let mut gray_i = 0usize;
    for i in 0..args.n_sigs {
        // signer params
        let d = rng.scalar();
        let k = rng.scalar();
        let msg = format!("MSG_{}", i);
        let (r_ok, s_ok) = match sign_with_k(&d, &k, msg.as_bytes()) {
            Some(t) => t,
            None => { // extremely rare; resample k
                let kk = rng.scalar();
                sign_with_k(&d, &kk, msg.as_bytes()).expect("resample")
            }
        };

        // faulted nonce k'
        let bitpos = match args.fault {
            FaultMode::Random => (rng.next64() as usize) % 256,
            FaultMode::Fixed(j) => j % 256,
            FaultMode::Gray     => { let g = gray(gray_i % 256); gray_i += 1; g }
        };
        let k_fault = flip_bit_scalar(&k, bitpos);
        let (r_f, s_f) = match sign_with_k(&d, &k_fault, msg.as_bytes()) {
            Some(t) => t,
            None => { // if degenerate, flip a nearby bit deterministically
                let k2 = flip_bit_scalar(&k, (bitpos+1)%256);
                sign_with_k(&d, &k2, msg.as_bytes()).expect("fault retry")
            }
        };

        debug_assert!(r_ok != Scalar::ZERO && s_ok != Scalar::ZERO);
        debug_assert!(r_f  != Scalar::ZERO && s_f  != Scalar::ZERO);

        s_valid.push(s_ok);
        s_faulty.push(s_f);
        let _ = (r_ok, r_f); // r not used for distances here
    }

    // Build test distribution: Hamming(s, s_faulty)
    let mut dist_test: Vec<u32> = Vec::with_capacity(args.n_sigs);
    for i in 0..args.n_sigs {
        dist_test.push(hamming256(&s_valid[i], &s_faulty[i]));
    }

    // Build null distribution: Hamming(s_i, s_j) for random pairs (independent valids)
    let m = args.n_pairs;
    let mut dist_null: Vec<u32> = Vec::with_capacity(m);
    for _ in 0..m {
        let i = (rng.next64() as usize) % args.n_sigs;
        let mut j = (rng.next64() as usize) % args.n_sigs;
        if j == i { j = (j+1) % args.n_sigs; }
        dist_null.push(hamming256(&s_valid[i], &s_valid[j]));
    }

    // Stats
    let descr_null = describe(&dist_null);
    let descr_test = describe(&dist_test);
    let delta = cliffs_delta(&dist_test, &dist_null); // "smaller than null" => positive δ if test distances tend smaller
    let (ci_lo, ci_hi, delta_boot_mean) = if args.bootstrap > 0 {
        bootstrap_ci(&dist_test, &dist_null, args.bootstrap, args.seed ^ 0xA5A5A5A5A5A5A5A5u128)
    } else { (delta, delta, delta) };

    let h_null = hist256(&dist_null);
    let h_test = hist256(&dist_test);

    // JSON
    let mut json = String::new();
    json.push_str("{\n");
    writeln!(json, "  \"curve\": \"P-256\",").unwrap();
    writeln!(json, "  \"n_sigs\": {},", args.n_sigs).unwrap();
    writeln!(json, "  \"n_pairs\": {},", args.n_pairs).unwrap();
    writeln!(json, "  \"fault\": \"{}\",",
        match args.fault {
            FaultMode::Random => "random",
            FaultMode::Fixed(_) => "fixed",
            FaultMode::Gray => "gray"
        }
    ).unwrap();
    writeln!(json, "  \"bootstrap\": {},", args.bootstrap).unwrap();
    writeln!(json, "  \"seed\": {},", args.seed).unwrap();
    writeln!(json, "  \"elapsed_ms\": {},", t0.elapsed().as_millis()).unwrap();
    writeln!(json, "  \"effect\": {{\"cliffs_delta\": {:.6}, \"ci95\": [{:.6}, {:.6}], \"bootstrap_mean\": {:.6}}},",
        delta, ci_lo, ci_hi, delta_boot_mean).unwrap();
    writeln!(json, "  \"descriptives\": {{").unwrap();
    writeln!(json, "    \"null\": {{\"mean\": {:.6}, \"std\": {:.6}, \"min\": {}, \"max\": {}, \"skew\": {:.6}, \"kurt\": {:.6}}},",
        descr_null.mean, descr_null.std, descr_null.min, descr_null.max, descr_null.skew, descr_null.kurt).unwrap();
    writeln!(json, "    \"test\": {{\"mean\": {:.6}, \"std\": {:.6}, \"min\": {}, \"max\": {}, \"skew\": {:.6}, \"kurt\": {:.6}}}",
        descr_test.mean, descr_test.std, descr_test.min, descr_test.max, descr_test.skew, descr_test.kurt).unwrap();
    writeln!(json, "  }},").unwrap();
    // compact histograms
    writeln!(json, "  \"hist\": {{\"bins\": 257, \"null\": [").unwrap();
    for (i,c) in h_null.iter().enumerate() {
        if i>0 { json.push(','); }
        let _ = write!(json, "{}", c);
    }
    writeln!(json, "], \"test\": [").unwrap();
    for (i,c) in h_test.iter().enumerate() {
        if i>0 { json.push(','); }
        let _ = write!(json, "{}", c);
    }
    writeln!(json, "]}}").unwrap();
    json.push_str("}\n");
    fs::write(&args.out_json, &json).expect("write json");

    // CSV with two columns: group,label,value  (group∈{null,test})
    let mut csv = String::from("group,value\n");
    for &v in &dist_null { let _ = writeln!(csv, "null,{}", v); }
    for &v in &dist_test { let _ = writeln!(csv, "test,{}", v); }
    fs::write(&args.out_csv, &csv).expect("write csv");

    // STDOUT: path summary
    println!("{{\"json\":\"{}\",\"csv\":\"{}\",\"delta\":{:.6},\"ci95\":[{:.6},{:.6}]}}",
        args.out_json, args.out_csv, delta, ci_lo, ci_hi);
}
