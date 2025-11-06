use wasm_bindgen::prelude::*;
use serde::{Serialize, Deserialize};
use serde_wasm_bindgen::from_value;

mod spherical_harmonics;

#[wasm_bindgen]
pub fn hamming_distance_hex(a_hex: &str, b_hex: &str) -> u32 {
    let a = hex_to_32(a_hex);
    let b = hex_to_32(b_hex);
    a.iter().zip(b.iter())
        .map(|(x,y)| (x ^ y).count_ones())
        .sum()
}

#[wasm_bindgen]
pub fn wht_energy256_hex(x_hex: &str) -> Vec<f64> {
    // Map 256 bits to +/-1, run FWT (Hadamard), return normalized power spectrum.
    let bits = hex_bits_256(x_hex);
    let mut v: Vec<f64> = bits.iter().map(|&b| if b { 1.0 } else { -1.0 }).collect();
    hadamard_in_place(&mut v);
    let n = v.len() as f64;
    v.iter().map(|c| (c*c)/(n*n)).collect()
}

#[wasm_bindgen]
pub fn chunk_march_xyz_hex(x_hex: &str) -> Vec<f64> {
    // 32 chunks * 3 coords (x=W[0..2], y=W[3..5], z=W[6..7])
    let bits = hex_bits_256(x_hex);
    let mut out = Vec::with_capacity(32*3);
    for i in 0..32 {
        let start = i*8;
        let w = |lo: usize, hi: usize| -> f64 {
            (lo..hi).map(|k| if bits[start+k] {1.0} else {0.0}).sum()
        };
        out.push(w(0,3));
        out.push(w(3,6));
        out.push(w(6,8));
    }
    out
}

#[wasm_bindgen]
pub fn bytes_halves_features_hex(x_hex: &str) -> Vec<f64> {
    // Returns: [sum(0..64), sum(64..128), sum(128..192), sum(0..128), sum(128..256)]
    let bits = hex_bits_256(x_hex);
    let sum = |lo: usize, hi: usize| -> f64 {
        (lo..hi).map(|k| if bits[k] {1.0} else {0.0}).sum()
    };
    vec![
        sum(0,64), sum(64,128), sum(128,192),
        sum(0,128), sum(128,256),
    ]
}

#[wasm_bindgen]
pub fn coords3_from_sig(r_hex: &str, s_hex: &str) -> Vec<f64> {
    // A deterministic 3D projection for scatter/triage (no secrets needed).
    // x = popcount(r[0..128]); y = popcount(s[128..256]) / 128; z = top-peak WHT index of r (scaled)
    let rb = hex_bits_256(r_hex);
    let sb = hex_bits_256(s_hex);
    let x = (0..128).map(|i| if rb[i]{1.0}else{0.0}).sum::<f64>();
    let y = (128..256).map(|i| if sb[i]{1.0}else{0.0}).sum::<f64>() / 128.0;
    let mut w = rb.iter().map(|&b| if b { 1.0 } else { -1.0 }).collect::<Vec<f64>>();
    hadamard_in_place(&mut w);
    let n2 = (w.len() as f64).powi(2);
    let mut best_idx = 0usize;
    let mut best_val = -1.0;
    for (i, c) in w.iter().enumerate() {
        let p = (c*c)/n2;
        if p > best_val {
            best_val = p; best_idx = i;
        }
    }
    let z = best_idx as f64 / 255.0;
    vec![x, y, z]
}

#[derive(Serialize, Deserialize)]
pub struct HexList { pub items: Vec<String> }

#[wasm_bindgen]
pub fn duplicate_r_count(rs: JsValue) -> u32 {
    let v: HexList = from_value(rs).unwrap_or(HexList { items: vec![] });
    use std::collections::HashMap;
    let mut map: HashMap<String, u32> = HashMap::new();
    for r in v.items {
        let key = normalize_hex(&r);
        *map.entry(key).or_insert(0) += 1;
    }
    map.values().filter(|&&c| c>1).count() as u32
}

#[wasm_bindgen]
pub fn top_wht_peaks_hex(x_hex: &str, k: usize) -> Vec<f64> {
    let bits = hex_bits_256(x_hex);
    let mut v: Vec<f64> = bits.iter().map(|&b| if b { 1.0 } else { -1.0 }).collect();
    hadamard_in_place(&mut v);
    let n2 = (v.len() as f64).powi(2);
    let mut idxp: Vec<(usize, f64)> = v.into_iter().enumerate().map(|(i,c)| (i,(c*c)/n2)).collect();
    idxp.sort_by(|a,b| b.1.partial_cmp(&a.1).unwrap());
    idxp.iter().take(k).flat_map(|(i,p)| vec![*i as f64, *p]).collect()
}

// -------- Spherical Harmonics Functions --------

#[wasm_bindgen]
pub fn sh_leakage_score_hex(bytes_hex: &str, lmax: u32, warp: &str) -> f64 {
    let bytes = hex_to_32(bytes_hex);
    let warp_type = spherical_harmonics::WarpType::from_str(warp)
        .unwrap_or(spherical_harmonics::WarpType::Hopf4);

    let directions = spherical_harmonics::apply_warp(&bytes, warp_type);
    if directions.is_empty() {
        return 0.0;
    }

    let coeffs = spherical_harmonics::estimate_coefficients(&directions, lmax);
    let powers = spherical_harmonics::degree_powers(&coeffs, lmax);
    spherical_harmonics::leakage_score(&powers, directions.len())
}

#[wasm_bindgen]
pub fn sh_degree_powers_hex(bytes_hex: &str, lmax: u32, warp: &str) -> Vec<f64> {
    let bytes = hex_to_32(bytes_hex);
    let warp_type = spherical_harmonics::WarpType::from_str(warp)
        .unwrap_or(spherical_harmonics::WarpType::Hopf4);

    let directions = spherical_harmonics::apply_warp(&bytes, warp_type);
    if directions.is_empty() {
        return vec![0.0; (lmax + 1) as usize];
    }

    let coeffs = spherical_harmonics::estimate_coefficients(&directions, lmax);
    spherical_harmonics::degree_powers(&coeffs, lmax)
}

#[wasm_bindgen]
pub fn sh_coefficients_hex(bytes_hex: &str, lmax: u32, warp: &str) -> Vec<f64> {
    let bytes = hex_to_32(bytes_hex);
    let warp_type = spherical_harmonics::WarpType::from_str(warp)
        .unwrap_or(spherical_harmonics::WarpType::Hopf4);

    let directions = spherical_harmonics::apply_warp(&bytes, warp_type);
    spherical_harmonics::estimate_coefficients(&directions, lmax)
}

#[wasm_bindgen]
pub fn sh_entropy_hex(bytes_hex: &str, lmax: u32, warp: &str) -> f64 {
    let bytes = hex_to_32(bytes_hex);
    let warp_type = spherical_harmonics::WarpType::from_str(warp)
        .unwrap_or(spherical_harmonics::WarpType::Hopf4);

    let directions = spherical_harmonics::apply_warp(&bytes, warp_type);
    if directions.is_empty() {
        return 0.0;
    }

    let coeffs = spherical_harmonics::estimate_coefficients(&directions, lmax);
    let powers = spherical_harmonics::degree_powers(&coeffs, lmax);
    spherical_harmonics::degree_entropy(&powers, 1)
}

#[wasm_bindgen]
pub fn sh_dipole_axis_hex(bytes_hex: &str, warp: &str) -> Vec<f64> {
    let bytes = hex_to_32(bytes_hex);
    let warp_type = spherical_harmonics::WarpType::from_str(warp)
        .unwrap_or(spherical_harmonics::WarpType::Hopf4);

    let directions = spherical_harmonics::apply_warp(&bytes, warp_type);
    if directions.is_empty() {
        return vec![0.0, 0.0];
    }

    let coeffs = spherical_harmonics::estimate_coefficients(&directions, 1);
    let (theta, phi) = spherical_harmonics::dipole_axis(&coeffs);
    vec![theta, phi]
}

#[derive(Serialize, Deserialize)]
pub struct SHReconstructResult {
    pub grid: Vec<f64>,
    pub theta: Vec<f64>,
    pub phi: Vec<f64>,
}

#[wasm_bindgen]
pub fn sh_reconstruct_field_hex(bytes_hex: &str, lmax: u32, warp: &str, resolution: u32) -> JsValue {
    let bytes = hex_to_32(bytes_hex);
    let warp_type = spherical_harmonics::WarpType::from_str(warp)
        .unwrap_or(spherical_harmonics::WarpType::Hopf4);

    let directions = spherical_harmonics::apply_warp(&bytes, warp_type);
    let coeffs = spherical_harmonics::estimate_coefficients(&directions, lmax);

    let n_theta = resolution as usize;
    let n_phi = (2 * resolution) as usize;

    let mut grid = Vec::new();
    let mut theta_vals = Vec::new();
    let mut phi_vals = Vec::new();

    use std::f64::consts::PI;

    for it in 0..n_theta {
        let theta = (PI * (it as f64 + 0.5)) / n_theta as f64;
        for ip in 0..n_phi {
            let phi = (2.0 * PI * (ip as f64 + 0.5)) / n_phi as f64;

            let mut field = 0.0;
            for l in 1..=lmax {
                for m in -(l as i32)..=(l as i32) {
                    let idx = ((l * l) as i32 + l as i32 + m) as usize;
                    if idx < coeffs.len() {
                        field += coeffs[idx] * spherical_harmonics::spherical_harmonic_real(l, m, theta, phi);
                    }
                }
            }

            grid.push(field);
            theta_vals.push(theta);
            phi_vals.push(phi);
        }
    }

    let result = SHReconstructResult {
        grid,
        theta: theta_vals,
        phi: phi_vals,
    };

    serde_wasm_bindgen::to_value(&result).unwrap_or(JsValue::NULL)
}

#[derive(Serialize, Deserialize)]
pub struct SHSingularity {
    pub theta: f64,
    pub phi: f64,
    pub value: f64,
    pub contrast: f64,
}

#[wasm_bindgen]
pub fn sh_singularities_hex(bytes_hex: &str, lmax: u32, warp: &str, threshold: f64) -> JsValue {
    let bytes = hex_to_32(bytes_hex);
    let warp_type = spherical_harmonics::WarpType::from_str(warp)
        .unwrap_or(spherical_harmonics::WarpType::Hopf4);

    let directions = spherical_harmonics::apply_warp(&bytes, warp_type);
    let coeffs = spherical_harmonics::estimate_coefficients(&directions, lmax);

    // Reconstruct field on coarse grid
    let n_theta = 48;
    let n_phi = 96;
    let mut field = vec![vec![0.0; n_phi]; n_theta];

    use std::f64::consts::PI;

    for it in 0..n_theta {
        let theta = (PI * (it as f64 + 0.5)) / n_theta as f64;
        for ip in 0..n_phi {
            let phi = (2.0 * PI * (ip as f64 + 0.5)) / n_phi as f64;

            let mut f = 0.0;
            for l in 1..=lmax {
                for m in -(l as i32)..=(l as i32) {
                    let idx = ((l * l) as i32 + l as i32 + m) as usize;
                    if idx < coeffs.len() {
                        f += coeffs[idx] * spherical_harmonics::spherical_harmonic_real(l, m, theta, phi);
                    }
                }
            }
            field[it][ip] = f;
        }
    }

    // Find local maxima
    let mut mags: Vec<f64> = field.iter().flat_map(|row| row.iter().map(|&v| v.abs())).collect();
    mags.sort_by(|a, b| a.partial_cmp(b).unwrap());
    let median = if mags.len() % 2 == 0 {
        (mags[mags.len() / 2 - 1] + mags[mags.len() / 2]) / 2.0
    } else {
        mags[mags.len() / 2]
    };

    let mut singularities = Vec::new();

    for it in 0..n_theta {
        for ip in 0..n_phi {
            let mag = field[it][ip].abs();
            if mag <= median * threshold {
                continue;
            }

            // Check if local maximum (8-neighbors on sphere with periodic phi)
            let mut is_max = true;
            for dt in -1i32..=1 {
                for dp in -1i32..=1 {
                    if dt == 0 && dp == 0 {
                        continue;
                    }

                    let jt = (it as i32 + dt).max(0).min((n_theta - 1) as i32) as usize;
                    let jp = ((ip as i32 + dp + n_phi as i32) % n_phi as i32) as usize;

                    if field[jt][jp].abs() >= mag {
                        is_max = false;
                        break;
                    }
                }
                if !is_max {
                    break;
                }
            }

            if is_max {
                let theta = (PI * (it as f64 + 0.5)) / n_theta as f64;
                let phi = (2.0 * PI * (ip as f64 + 0.5)) / n_phi as f64;
                singularities.push(SHSingularity {
                    theta,
                    phi,
                    value: field[it][ip],
                    contrast: mag / (median + 1e-12),
                });
            }
        }
    }

    // Sort by absolute value descending
    singularities.sort_by(|a, b| b.value.abs().partial_cmp(&a.value.abs()).unwrap());

    serde_wasm_bindgen::to_value(&singularities).unwrap_or(JsValue::NULL)
}

// -------- internals --------

fn normalize_hex(h: &str) -> String {
    let mut s = h.trim().to_lowercase();
    if let Some(stripped) = s.strip_prefix("0x") {
        s = stripped.to_string();
    }
    let mut out = String::new();
    for ch in s.chars() {
        if ch.is_ascii_hexdigit() { out.push(ch); }
    }
    out
}

fn hex_to_32(h: &str) -> [u8; 32] {
    let s = normalize_hex(h);
    let mut bytes = vec![];
    let mut buf = String::new();
    let pad = if s.len() % 2 == 1 { "0".to_string() + &s } else { s };
    let chars: Vec<char> = pad.chars().collect();
    for i in (0..chars.len()).step_by(2) {
        buf.clear();
        buf.push(chars[i]); buf.push(chars[i+1]);
        let b = u8::from_str_radix(&buf, 16).unwrap_or(0);
        bytes.push(b);
    }
    if bytes.len() > 32 {
        let start = bytes.len() - 32;
        let mut arr = [0u8;32];
        arr.copy_from_slice(&bytes[start..]);
        arr
    } else {
        let mut arr = [0u8;32];
        let off = 32 - bytes.len();
        for (i, b) in bytes.iter().enumerate() {
            arr[off + i] = *b;
        }
        arr
    }
}

fn hex_bits_256(h: &str) -> Vec<bool> {
    let bytes = hex_to_32(h);
    let mut out = vec![false; 256];
    for (i, b) in bytes.iter().enumerate() {
        for j in 0..8 {
            out[i*8 + (7-j)] = ((b >> j) & 1) == 1;
        }
    }
    out
}

fn hadamard_in_place(a: &mut [f64]) {
    let n = a.len();
    assert!(n.is_power_of_two() && n == 256);
    let mut h = 1;
    while h < n {
        let step = h << 1;
        let mut i = 0;
        while i < n {
            for j in 0..h {
                let x = a[i + j];
                let y = a[i + j + h];
                a[i + j] = x + y;
                a[i + j + h] = x - y;
            }
            i += step;
        }
        h <<= 1;
    }
}
