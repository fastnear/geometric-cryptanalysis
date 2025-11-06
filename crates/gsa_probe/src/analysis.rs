use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::f64::consts::PI;

#[derive(Debug, Deserialize)]
pub struct Input {
    signatures: Vec<Sig>,
}
#[derive(Debug, Deserialize)]
struct Sig {
    r: String,        // hex
    s: String,        // hex
    #[serde(default)]
    label: Option<u8> // 0 or 1 optional (e.g., 0=robust, 1=flawed)
}

#[derive(Debug, Serialize)]
struct Summary {
    // classification-esque metrics (cheap LOOCV-kNN on lenses)
    classification: ClassSummary,
    // separability ratios (within/between)
    separability: SepSummary,
    // dup-r cluster sizes
    dup_r_clusters: Vec<usize>,
    // WHT DC-less means for R and S (length 255)
    wht_mean_r: Vec<f64>,
    wht_mean_s: Vec<f64>,
    // hypercube histograms
    hypercube_r: Cube,
    hypercube_s: Cube,
    // complex-plane invariants (dataset means)
    complex_invariants: ComplexInv,
    // cliff's delta (S hypercube arc-length vs. labels), with bootstrap 95% CI
    cliffs_delta: Option<DeltaCI>,
}

#[derive(Debug, Serialize, Default)]
struct ClassSummary {
    acc_r_bits: Option<f64>,
    acc_s_bits: Option<f64>,
    acc_r_wht:  Option<f64>,
    acc_s_wht:  Option<f64>,
    p_r_bits:   Option<f64>,
    p_s_bits:   Option<f64>,
    p_r_wht:    Option<f64>,
    p_s_wht:    Option<f64>,
}
#[derive(Debug, Serialize, Default)]
struct SepSummary {
    wb_ratio_r: Option<f64>,
    wb_ratio_s: Option<f64>,
}
#[derive(Debug, Serialize)]
struct Cube { hist: Vec<Vec<f64>> } // [chunk=0..31][weight=0..8]
#[derive(Debug, Serialize)]
struct ComplexInv {
    r_arc_len_mean: f64, s_arc_len_mean: f64,
    r_wind_mean: f64,    s_wind_mean: f64,
    r_curv_var: f64,     s_curv_var: f64,
}
#[derive(Debug, Serialize)]
struct DeltaCI { delta: f64, ci_low: f64, ci_high: f64 }

fn hex_to_bytes_32(hex: &str) -> Option<[u8; 32]> {
    let h = hex.trim_start_matches("0x");
    if h.len() != 64 { return None; }
    let mut out = [0u8; 32];
    for i in 0..32 {
        out[i] = u8::from_str_radix(&h[2*i..2*i+2], 16).ok()?;
    }
    Some(out)
}
fn bits256(b: &[u8;32]) -> [i8;256] {
    let mut out = [0i8;256];
    for (i, byte) in b.iter().enumerate() {
        for k in 0..8 { out[i*8 + (7-k)] = if (byte >> k) & 1 == 1 {1} else {0}; }
    }
    out
}
// lens: 3D chunk sums (three 64-bit bins → sums)
fn lens_chunk3(b: &[i8;256]) -> [f64;3] {
    let s = |a:usize, l:usize| -> f64 { (a..a+l).map(|i| b[i] as f64).sum() };
    [s(0,64), s(64,64), s(128,64)]
}
// bits ±1 projection (for WHT)
fn bits_pm1(b: &[i8;256]) -> [f64;256] {
    let mut v=[0.0;256];
    for i in 0..256 { v[i] = if b[i]==1 { 1.0 } else { -1.0 }; }
    v
}
// fast Walsh-Hadamard (in-place), N=256
fn fwt(a: &mut [f64]) {
    let mut len = 1;
    while len < a.len() {
        let step = len<<1;
        for i in (0..a.len()).step_by(step) {
            for j in 0..len {
                let u = a[i+j];
                let v = a[i+j+len];
                a[i+j] = u + v;
                a[i+j+len] = u - v;
            }
        }
        len <<= 1;
    }
}
// order bands by Hamming weight of index
fn order_bands_energy(spec: &[f64]) -> (f64,f64,f64) {
    // drop DC at idx=0
    let mut e1=0.0; let mut e2=0.0; let mut e3p=0.0;
    for (i,&v) in spec.iter().enumerate().skip(1) {
        let w = (i as u32).count_ones();
        let vv = v*v;
        if w==1 { e1 += vv; }
        else if w==2 { e2 += vv; }
        else { e3p += vv; }
    }
    (e1,e2,e3p)
}
// hypercube heatmap
fn hypercube_hist(bv: &Vec<[i8;256]>) -> Cube {
    let mut hist = vec![vec![0.0;9]; 32];
    for b in bv {
        for chunk in 0..32 {
            let start = chunk*8;
            let w = (0..8).map(|k| b[start+k] as usize).sum::<usize>();
            hist[chunk][w] += 1.0;
        }
    }
    // normalize to probabilities per chunk
    for row in hist.iter_mut() {
        let s: f64 = row.iter().sum();
        if s>0.0 { for v in row.iter_mut() { *v /= s; } }
    }
    Cube { hist }
}
// duplicate-r cluster sizes
fn dup_r_clusters(rs: &Vec<[u8;32]>) -> Vec<usize> {
    let mut map: HashMap<[u8;32], usize> = HashMap::new();
    for r in rs { *map.entry(*r).or_insert(0) += 1; }
    let mut sizes: Vec<usize> = map.values().cloned().filter(|&c| c>1).collect();
    sizes.sort_unstable_by(|a,b| b.cmp(a));
    sizes
}
// simple within/between ratio on lens
fn wb_ratio(points: &Vec<[f64;3]>, labels: &Vec<u8>) -> Option<f64> {
    if points.is_empty() || labels.iter().all(|&l| l==labels[0]) { return None; }
    let mean = {
        let (sx,sy,sz) = points.iter().fold((0.0,0.0,0.0), |acc,p| (acc.0+p[0],acc.1+p[1],acc.2+p[2]));
        [sx/(points.len() as f64), sy/(points.len() as f64), sz/(points.len() as f64)]
    };
    let mut within=0.0; let mut between=0.0;
    for (i,p) in points.iter().enumerate() {
        // class mean
        let cls = labels[i];
        let cls_mean = {
            let mut sx=0.0; let mut sy=0.0; let mut sz=0.0; let mut c=0.0;
            for (j,q) in points.iter().enumerate() {
                if labels[j]==cls { sx+=q[0]; sy+=q[1]; sz+=q[2]; c+=1.0; }
            }
            [sx/c, sy/c, sz/c]
        };
        let d_within = ((p[0]-cls_mean[0]).powi(2)+(p[1]-cls_mean[1]).powi(2)+(p[2]-cls_mean[2]).powi(2)).sqrt();
        let d_between = ((cls_mean[0]-mean[0]).powi(2)+(cls_mean[1]-mean[1]).powi(2)+(cls_mean[2]-mean[2]).powi(2)).sqrt();
        within += d_within;
        between += d_between;
    }
    if between==0.0 { None } else { Some(within/between) }
}
// tiny kNN LOOCV (k=3) on lens
fn knn_loocv(points:&Vec<[f64;3]>, labels:&Vec<u8>) -> Option<f64> {
    if points.len()<5 { return None; }
    let k=3usize;
    let mut correct=0usize;
    for i in 0..points.len() {
        let mut d: Vec<(f64,u8)> = Vec::with_capacity(points.len()-1);
        for j in 0..points.len() {
            if i==j { continue; }
            let dd=((points[i][0]-points[j][0]).powi(2)+(points[i][1]-points[j][1]).powi(2)+(points[i][2]-points[j][2]).powi(2)).sqrt();
            d.push((dd, labels[j]));
        }
        d.sort_by(|a,b| a.0.partial_cmp(&b.0).unwrap());
        let mut c0=0; let mut c1=0;
        for t in 0..k { if d[t].1==0 { c0+=1 } else { c1+=1 } }
        let pred = if c1>c0 {1} else {0};
        if pred==labels[i] { correct+=1; }
    }
    Some(correct as f64 / points.len() as f64)
}
// permutation p-value for accuracy
fn perm_p_value(acc: f64, points:&Vec<[f64;3]>, labels:&Vec<u8>, iters: usize) -> Option<f64> {
    use rand::seq::SliceRandom;
    use rand::SeedableRng;
    if acc.is_nan() { return None; }
    let mut rng = rand::rngs::StdRng::from_entropy();
    let mut ge=0usize;
    for _ in 0..iters {
        let mut shuf = labels.clone();
        shuf.shuffle(&mut rng);
        if let Some(a) = knn_loocv(points, &shuf) {
            if a >= acc { ge+=1; }
        }
    }
    Some((ge as f64 + 1.0)/ (iters as f64 + 1.0))
}

// complex-plane features from 32-byte stream: pair bytes → (x,y) in [-1,1], 16 steps (or use all 32 with magnitude/phase)
fn complex_walk_features(bytes: &[u8;32]) -> (f64,f64,f64) {
    // use 16 points from consecutive pairs
    let mut pts: Vec<(f64,f64)> = Vec::with_capacity(16);
    for i in (0..32).step_by(2) {
        let x = (bytes[i] as f64 / 255.0) * 2.0 - 1.0;
        let y = (bytes[i+1] as f64 / 255.0) * 2.0 - 1.0;
        pts.push((x,y));
    }
    // arc length
    let mut arc=0.0;
    for i in 0..pts.len()-1 {
        let dx = pts[i+1].0 - pts[i].0;
        let dy = pts[i+1].1 - pts[i].1;
        arc += (dx*dx + dy*dy).sqrt();
    }
    // winding number about origin
    let mut wind = 0.0;
    for i in 0..pts.len()-1 {
        let ang1 = pts[i].1.atan2(pts[i].0);
        let ang2 = pts[i+1].1.atan2(pts[i+1].0);
        let mut d = ang2 - ang1;
        if d >  PI { d -= 2.0*PI; }
        if d < -PI { d += 2.0*PI; }
        wind += d;
    }
    wind /= 2.0*PI;
    // curvature variance via turning angle changes
    let mut turns: Vec<f64> = Vec::new();
    for i in 1..pts.len()-1 {
        let v1 = (pts[i].0-pts[i-1].0, pts[i].1-pts[i-1].1);
        let v2 = (pts[i+1].0-pts[i].0, pts[i+1].1-pts[i].1);
        let a1 = v1.1.atan2(v1.0);
        let a2 = v2.1.atan2(v2.0);
        let mut d = a2 - a1;
        if d >  PI { d -= 2.0*PI; }
        if d < -PI { d += 2.0*PI; }
        turns.push(d);
    }
    let mean = if turns.is_empty(){0.0}else{ turns.iter().sum::<f64>()/(turns.len() as f64) };
    let var  = if turns.is_empty(){0.0}else{ turns.iter().map(|t|(t-mean)*(t-mean)).sum::<f64>()/(turns.len() as f64) };
    (arc, wind, var)
}

// Cliff's delta (X vs Y) + bootstrap CI
fn cliffs_delta_ci(x:&[f64], y:&[f64], boot:usize) -> DeltaCI {
    fn delta(x:&[f64], y:&[f64]) -> f64 {
        let mut gt=0i64; let mut lt=0i64;
        for &a in x { for &b in y {
            if a>b { gt+=1; } else if a<b { lt+=1; }
        }}
        (gt - lt) as f64 / (x.len() as f64 * y.len() as f64)
    }
    use rand::seq::SliceRandom;
    use rand::SeedableRng;
    let d0 = delta(x,y);
    let mut rng = rand::rngs::StdRng::from_entropy();
    let mut boots: Vec<f64> = Vec::with_capacity(boot);
    for _ in 0..boot {
        let mut bx = Vec::with_capacity(x.len());
        let mut by = Vec::with_capacity(y.len());
        for _ in 0..x.len() { bx.push(*x.choose(&mut rng).unwrap()); }
        for _ in 0..y.len() { by.push(*y.choose(&mut rng).unwrap()); }
        boots.push(delta(&bx,&by));
    }
    boots.sort_by(|a,b| a.partial_cmp(&b).unwrap());
    let lo = boots[(0.025 * boot as f64) as usize];
    let hi = boots[(0.975 * boot as f64) as usize];
    DeltaCI { delta: d0, ci_low: lo, ci_high: hi }
}

pub fn run_analysis(input_str: &str) -> Result<String, String> {
    let inp: Input = serde_json::from_str(input_str).map_err(|e| format!("parse error: {}", e))?;

    // decode & collect
    let mut r_bytes: Vec<[u8;32]> = Vec::new();
    let mut s_bytes: Vec<[u8;32]> = Vec::new();
    let mut labels: Vec<u8> = Vec::new();
    for sig in &inp.signatures {
        if let (Some(r), Some(s)) = (hex_to_bytes_32(&sig.r), hex_to_bytes_32(&sig.s)) {
            r_bytes.push(r); s_bytes.push(s);
            labels.push(sig.label.unwrap_or(0));
        }
    }
    // bit views
    let r_bits: Vec<[i8;256]> = r_bytes.iter().map(|b| bits256(b)).collect();
    let s_bits: Vec<[i8;256]> = s_bytes.iter().map(|b| bits256(b)).collect();

    // 3D lenses (chunk sums)
    let r_lens: Vec<[f64;3]> = r_bits.iter().map(|b| lens_chunk3(b)).collect();
    let s_lens: Vec<[f64;3]> = s_bits.iter().map(|b| lens_chunk3(b)).collect();

    // LOOCV kNN acc + permutation p (small n guard)
    let acc_r_bits = knn_loocv(&r_lens, &labels);
    let acc_s_bits = knn_loocv(&s_lens, &labels);
    let p_r_bits = acc_r_bits.and_then(|a| perm_p_value(a, &r_lens, &labels, 499));
    let p_s_bits = acc_s_bits.and_then(|a| perm_p_value(a, &s_lens, &labels, 499));

    // WHT: DC-less mean spectra (order-banded energies are implied; we return mean coeffs for UI)
    let mut r_mean = vec![0.0f64; 255];
    let mut s_mean = vec![0.0f64; 255];
    for b in &r_bits {
        let mut v = bits_pm1(b);
        fwt(&mut v);
        let len = (v.len() as f64).sqrt(); for x in v.iter_mut(){ *x /= len; } // orthonormal-ish
        for i in 1..256 { r_mean[i-1] += v[i]; }
    }
    for b in &s_bits {
        let mut v = bits_pm1(b);
        fwt(&mut v);
        let len = (v.len() as f64).sqrt(); for x in v.iter_mut(){ *x /= len; }
        for i in 1..256 { s_mean[i-1] += v[i]; }
    }
    if !r_mean.is_empty() { for x in r_mean.iter_mut(){ *x /= r_bits.len().max(1) as f64; } }
    if !s_mean.is_empty() { for x in s_mean.iter_mut(){ *x /= s_bits.len().max(1) as f64; } }

    // simple W/B ratios on chunk lens
    let wb_r = wb_ratio(&r_lens, &labels);
    let wb_s = wb_ratio(&s_lens, &labels);

    // dup-r clustering
    let dup_clusters = dup_r_clusters(&r_bytes);

    // hypercubes
    let cube_r = hypercube_hist(&r_bits);
    let cube_s = hypercube_hist(&s_bits);

    // complex-plane invariants
    let mut r_arc=Vec::new(); let mut r_w=Vec::new(); let mut r_cv=Vec::new();
    let mut s_arc=Vec::new(); let mut s_w=Vec::new(); let mut s_cv=Vec::new();
    for b in &r_bytes { let (a,w,cv) = complex_walk_features(b); r_arc.push(a); r_w.push(w); r_cv.push(cv); }
    for b in &s_bytes { let (a,w,cv) = complex_walk_features(b); s_arc.push(a); s_w.push(w); s_cv.push(cv); }
    let mean = |v:&Vec<f64>| if v.is_empty(){0.0}else{ v.iter().sum::<f64>()/(v.len() as f64) };
    let inv = ComplexInv {
        r_arc_len_mean: mean(&r_arc), s_arc_len_mean: mean(&s_arc),
        r_wind_mean: mean(&r_w),      s_wind_mean: mean(&s_w),
        r_curv_var: mean(&r_cv),      s_curv_var: mean(&s_cv),
    };

    // Cliff's Δ on one invariant (choose S arc length vs labels=0/1)
    let (mut x, mut y) = (Vec::new(), Vec::new());
    for (i, val) in s_arc.iter().enumerate() {
        if labels[i]==0 { x.push(*val); } else { y.push(*val); }
    }
    let delta_ci = if !x.is_empty() && !y.is_empty() {
        Some(cliffs_delta_ci(&x, &y, 2000))
    } else { None };

    let class = ClassSummary {
        acc_r_bits, acc_s_bits, acc_r_wht: None, acc_s_wht: None,
        p_r_bits,   p_s_bits,   p_r_wht:  None, p_s_wht:  None,
    };
    let sep = SepSummary { wb_ratio_r: wb_r, wb_ratio_s: wb_s };

    let out = Summary {
        classification: class,
        separability: sep,
        dup_r_clusters: dup_clusters,
        wht_mean_r: r_mean,
        wht_mean_s: s_mean,
        hypercube_r: cube_r,
        hypercube_s: cube_s,
        complex_invariants: inv,
        cliffs_delta: delta_ci,
    };
    serde_json::to_string_pretty(&out).map_err(|e| format!("serialize error: {}", e))
}
