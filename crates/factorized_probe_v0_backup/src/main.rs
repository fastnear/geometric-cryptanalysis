use anyhow::Context;
use csv::StringRecord;
use num_bigint::BigUint;
use num_traits::Zero;
use rand::{Rng, prelude::StdRng, SeedableRng, seq::SliceRandom};
use rayon::prelude::*;
use serde::Serialize;
use std::{collections::HashMap, env, fs, path::Path};
use sha2::{Digest, Sha256};

#[derive(Clone)]
struct Row {
    r: BigUint,
    s: BigUint,
    h: BigUint,               // label (message hash or derived)
    origin: Option<String>,
}

#[derive(Serialize)]
struct Summary {
    rows_total: usize,
    rows_used: usize,
    labels: usize,
    chunk_bits: usize,
    label_source: String,
    classification: ClassReport,
    separability: SepReport,
    dup_r_clusters: Vec<usize>,
    wht_mean_r: Vec<f64>,     // DC removed
    wht_mean_s: Vec<f64>,
    hypercube_r: Heat,
    hypercube_s: Heat,
}

#[derive(Serialize)]
struct ClassReport {
    acc_s_bits: f64, p_s_bits: f64,
    acc_r_bits: f64, p_r_bits: f64,
    acc_s_wht:  f64, p_s_wht:  f64,
    acc_r_wht:  f64, p_r_wht:  f64,
    chance: f64,
}

#[derive(Serialize)]
struct SepReport { wb_ratio_s: f64, wb_ratio_r: f64 }

#[derive(Serialize)]
struct Heat { chunk_bits: usize, hist: Vec<Vec<u32>> } // [chunk][weight]

fn main() -> anyhow::Result<()> {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 { usage(); std::process::exit(2); }
    let input = args[1].clone();

    let mut chunk_bits: usize = 16;
    let mut perms: usize = 2000;
    let mut seed: u64 = 42;
    let mut subs: usize = 0;
    let mut outdir = String::from(".");
    let mut label_pref = String::from("h"); // "h" | "message" | "origin"

    let mut i = 2;
    while i < args.len() {
        match args[i].as_str() {
            "--chunk" => { i+=1; chunk_bits = val(&args, i, 16); }
            "--perms" => { i+=1; perms      = val(&args, i, 2000); }
            "--seed"  => { i+=1; seed       = val(&args, i, 42); }
            "--sub"   => { i+=1; subs       = val(&args, i, 0); }
            "--out"   => { i+=1; outdir     = args.get(i).cloned().unwrap_or_else(|| ".".into()); }
            "--label" => { i+=1; label_pref = args.get(i).cloned().unwrap_or_else(|| "h".into()); }
            _ => {}
        } i+=1;
    }
    if 256 % chunk_bits != 0 { anyhow::bail!("--chunk must divide 256"); }
    let mut rng = StdRng::seed_from_u64(seed);

    let text = fs::read_to_string(&input).with_context(|| format!("read {}", input))?;
    let rows0 = if text.trim_start().starts_with('{') { parse_jsonl(&text, &label_pref)? } else { parse_csv(&text, &label_pref)? };
    if rows0.is_empty() { anyhow::bail!("no rows parsed"); }

    // subsample if requested
    let rows: Vec<Row> = if subs>0 && subs<rows0.len() {
        let mut out = Vec::with_capacity(subs);
        for (idx,row) in rows0.iter().cloned().enumerate() {
            if idx<subs { out.push(row); }
            else {
                let j = rng.gen_range(0..=idx);
                if j<subs { out[j] = row; }
            }
        }
        out
    } else { rows0.clone() };

    // label set
    let (labels, classes, label_source) = label_index(&rows, &label_pref);

    // build bit arrays & coords for R/S
    let mut bits_r = Vec::<[u8;256]>::with_capacity(rows.len());
    let mut bits_s = Vec::<[u8;256]>::with_capacity(rows.len());
    let mut coords_r = Vec::<[f64;3]>::with_capacity(rows.len());
    let mut coords_s = Vec::<[f64;3]>::with_capacity(rows.len());

    for r in rows.iter() {
        let br = bits256_be(&r.r);
        let bs = bits256_be(&r.s);
        coords_r.push(chunk_sums(&br, chunk_bits, [0,1,2]));
        coords_s.push(chunk_sums(&bs, chunk_bits, [0,1,2]));
        bits_r.push(br);
        bits_s.push(bs);
    }

    // features
    let x_s_bits: Vec<Vec<f64>> = bits_s.iter().map(|b| plus_minus(b)).collect();
    let x_r_bits: Vec<Vec<f64>> = bits_r.iter().map(|b| plus_minus(b)).collect();
    let x_s_wht:  Vec<Vec<f64>> = x_s_bits.iter().map(|pm1| wht_orders(pm1).to_vec()).collect();
    let x_r_wht:  Vec<Vec<f64>> = x_r_bits.iter().map(|pm1| wht_orders(pm1).to_vec()).collect();

    // LOOCV accuracies
    let acc_s_bits = centroid_accuracy(&x_s_bits, &labels, classes);
    let acc_r_bits = centroid_accuracy(&x_r_bits, &labels, classes);
    let acc_s_wht  = centroid_accuracy(&x_s_wht , &labels, classes);
    let acc_r_wht  = centroid_accuracy(&x_r_wht , &labels, classes);

    // permutation p-values (parallel)
    let p_s_bits = perm_pval_parallel(&x_s_bits, &labels, classes, perms, acc_s_bits, seed);
    let p_r_bits = perm_pval_parallel(&x_r_bits, &labels, classes, perms, acc_r_bits, seed.wrapping_add(1));
    let p_s_wht  = perm_pval_parallel(&x_s_wht , &labels, classes, perms, acc_s_wht , seed.wrapping_add(2));
    let p_r_wht  = perm_pval_parallel(&x_r_wht , &labels, classes, perms, acc_r_wht , seed.wrapping_add(3));

    // separability (3D coords)
    let wb_s = within_between_ratio(&coords_s, &labels);
    let wb_r = within_between_ratio(&coords_r, &labels);

    // outputs
    let outdirp = Path::new(&outdir);
    fs::create_dir_all(outdirp).ok();

    write_csv(outdirp.join("s_3d.csv"), &coords_s, &labels)?;
    write_csv(outdirp.join("r_3d.csv"), &coords_r, &labels)?;

    let dup = duplicate_r(&rows);
    let sum = Summary {
        rows_total: rows0.len(),
        rows_used: rows.len(),
        labels: classes,
        chunk_bits,
        label_source,
        classification: ClassReport {
            acc_s_bits, p_s_bits,
            acc_r_bits, p_r_bits,
            acc_s_wht,  p_s_wht,
            acc_r_wht,  p_r_wht,
            chance: 1.0/(classes as f64),
        },
        separability: SepReport { wb_ratio_s: wb_s, wb_ratio_r: wb_r },
        dup_r_clusters: dup,
        wht_mean_r: mean_wht(&bits_r),
        wht_mean_s: mean_wht(&bits_s),
        hypercube_r: hypercube_hist(&bits_r, chunk_bits.min(8)),
        hypercube_s: hypercube_hist(&bits_s, chunk_bits.min(8)),
    };
    fs::write(outdirp.join("summary.json"), serde_json::to_string_pretty(&sum)?.as_bytes())?;

    println!("Wrote {}/summary.json, r_3d.csv, s_3d.csv", outdirp.display());
    Ok(())
}

// ---------- CLI helpers ----------
fn usage() {
    eprintln!("Usage: factorized_probe <input.csv|jsonl> [--chunk 16] [--perms 2000] [--seed 42] [--sub 0] [--out outdir] [--label h|message|origin]");
    eprintln!("Input expects r,s and one of h|hash|z or message|origin (hex or decimal). Labels default to h/hash.");
}
fn val<T: std::str::FromStr>(args:&[String], i:usize, def:T) -> T {
    args.get(i).and_then(|s| s.parse().ok()).unwrap_or(def)
}

// ---------- parsing ----------
fn parse_csv(text:&str, label_pref:&str) -> anyhow::Result<Vec<Row>> {
    let mut rdr = csv::Reader::from_reader(text.as_bytes());
    let headers = rdr.headers()?.clone();
    let idx_r = index_of(&headers, &["r","R"]).ok_or_else(|| anyhow::anyhow!("missing r"))?;
    let idx_s = index_of(&headers, &["s","S"]).ok_or_else(|| anyhow::anyhow!("missing s"))?;
    let idx_h = index_of_opt(&headers, &["h","z","hash"]);
    let idx_m = index_of_opt(&headers, &["message","msg","m"]);
    let idx_o = index_of_opt(&headers, &["origin","src"]);

    let mut out = Vec::new();
    for rec in rdr.records() {
        let rec = rec?;
        let r = parse_int(rec.get(idx_r).unwrap_or_default()).unwrap_or_else(BigUint::zero);
        let s = parse_int(rec.get(idx_s).unwrap_or_default()).unwrap_or_else(BigUint::zero);
        let mut h = idx_h.and_then(|i| rec.get(i)).and_then(parse_int).unwrap_or_else(BigUint::zero);
        if h.is_zero() {
            if let Some(mi) = idx_m {
                if let Some(ms) = rec.get(mi) {
                    h = bytes_to_big(&Sha256::digest(ms.as_bytes()));
                }
            } else if label_pref.eq_ignore_ascii_case("origin") {
                if let Some(oi) = idx_o {
                    if let Some(os) = rec.get(oi) {
                        h = bytes_to_big(&Sha256::digest(os.as_bytes()));
                    }
                }
            }
        }
        let origin = idx_o.and_then(|i| rec.get(i)).map(|s| s.to_string());
        out.push(Row{ r,s,h,origin });
    }
    Ok(out)
}

fn parse_jsonl(text:&str, label_pref:&str) -> anyhow::Result<Vec<Row>> {
    let mut out = Vec::new();
    for ln in text.lines() {
        let t = ln.trim(); if t.is_empty() { continue; }
        let v: serde_json::Value = serde_json::from_str(t)?;
        let r = v.get("r").or_else(|| v.get("R")).and_then(|x| x.as_str()).and_then(parse_int).unwrap_or_else(BigUint::zero);
        let s = v.get("s").or_else(|| v.get("S")).and_then(|x| x.as_str()).and_then(parse_int).unwrap_or_else(BigUint::zero);

        let mut h = v.get("h").or_else(|| v.get("z")).or_else(|| v.get("hash")).and_then(|x| x.as_str()).and_then(parse_int).unwrap_or_else(BigUint::zero);
        if h.is_zero() {
            if let Some(ms) = v.get("message").and_then(|x| x.as_str()) {
                h = bytes_to_big(&Sha256::digest(ms.as_bytes()));
            } else if label_pref.eq_ignore_ascii_case("origin") {
                if let Some(os) = v.get("origin").and_then(|x| x.as_str()) {
                    h = bytes_to_big(&Sha256::digest(os.as_bytes()));
                }
            }
        }
        let origin = v.get("origin").and_then(|x| x.as_str()).map(|s| s.to_string());
        out.push(Row{ r,s,h,origin });
    }
    Ok(out)
}

fn index_of(headers:&StringRecord, keys:&[&str]) -> Option<usize> {
    for (i,h) in headers.iter().enumerate() {
        let hh = h.trim().to_lowercase();
        if keys.iter().any(|k| hh==*k) { return Some(i); }
    } None
}
fn index_of_opt(headers:&StringRecord, keys:&[&str]) -> Option<usize> {
    for (i,h) in headers.iter().enumerate() {
        let hh = h.trim().to_lowercase();
        if keys.iter().any(|k| hh==*k) { return Some(i); }
    } None
}

fn parse_int(s: &str) -> Option<BigUint> {
    let t = s.trim();
    if t.is_empty() { return None; }
    if t.starts_with("0x") || t.starts_with("0X") {
        let h = &t[2..];
        let hh = if h.len()%2==1 { format!("0{}", h) } else { h.to_string() };
        let bytes = hex_to_bytes(&hh)?;
        Some(BigUint::from_bytes_be(&bytes))
    } else { BigUint::parse_bytes(t.as_bytes(), 10) }
}
fn hex_to_bytes(s: &str) -> Option<Vec<u8>> {
    let bs = s.as_bytes(); if bs.len()%2!=0 { return None; }
    let mut out = Vec::with_capacity(bs.len()/2);
    let mut i=0; while i<bs.len() {
        out.push((from_hex(bs[i])?<<4) | from_hex(bs[i+1])?); i+=2;
    } Some(out)
}
fn from_hex(b:u8)->Option<u8>{ match b{
    b'0'..=b'9'=>Some(b-b'0'), b'a'..=b'f'=>Some(b-b'a'+10), b'A'..=b'F'=>Some(b-b'A'+10), _=>None }}

// ---------- labeling ----------
fn label_index(rows:&Vec<Row>, pref:&str) -> (Vec<usize>, usize, String) {
    // Map distinct h values to class ids. If pref=="origin", classes reflect origin groups (via hashed labels).
    let mut uniq = Vec::<String>::new();
    let mut idx  = HashMap::<String, usize>::new();
    let mut y    = Vec::<usize>::new();
    for r in rows.iter() {
        let key = format!("0x{}", r.h.to_str_radix(16));
        let id = if let Some(&k)=idx.get(&key){k}else{ let k=uniq.len(); uniq.push(key.clone()); idx.insert(key, k); k };
        y.push(id);
    }
    let lab = if pref.eq_ignore_ascii_case("origin") {"origin"} else if pref.eq_ignore_ascii_case("message") {"message"} else {"h"};
    (y, uniq.len().max(1), lab.into())
}

// ---------- math ----------
fn bits256_be(v: &BigUint) -> [u8;256] {
    let mut out = [0u8;256];
    let mut bytes = v.to_bytes_be();
    if bytes.len() > 32 { bytes = bytes[bytes.len()-32..].to_vec(); }
    let mut buf = vec![0u8; 32 - bytes.len()];
    buf.extend_from_slice(&bytes);
    for i in 0..32 {
        let byte = buf[i];
        for b in 0..8 { out[i*8 + b] = (byte >> (7-b)) & 1; }
    }
    out
}
fn bytes_to_big(b:&[u8]) -> BigUint { BigUint::from_bytes_be(b) }
fn plus_minus(bits:&[u8;256]) -> Vec<f64> { bits.iter().map(|&b| if b==1 {1.0} else {-1.0}).collect() }

fn fwht(a:&mut [f64]) {
    let mut h=1; while h<a.len() {
        let step=h<<1; let n=a.len(); let mut i=0;
        while i<n { for j in i..i+h { let x=a[j]; let y=a[j+h]; a[j]=x+y; a[j+h]=x-y; } i+=step; }
        h<<=1;
    }
}
fn popcnt(mut x:usize)->u32{ let mut c=0; while x!=0{ x&=x-1; c+=1; } c }
fn wht_orders(bits_pm1:&[f64]) -> [f64;3] {
    let mut a = bits_pm1.to_vec(); fwht(&mut a);
    let l=(a.len() as f64).sqrt(); for x in a.iter_mut(){ *x/=l; }
    let mut e1=0.0; let mut e2=0.0; let mut e3=0.0;
    for i in 1..a.len() {
        let e=a[i]*a[i]; let k=popcnt(i);
        if k==1 { e1+=e; } else if k==2 { e2+=e; } else { e3+=e; }
    }
    let tot=(e1+e2+e3).max(1e-12); [e1/tot, e2/tot, e3/tot]
}

fn chunk_sums(bits:&[u8;256], cbits:usize, idx:[usize;3])->[f64;3]{
    let nch=256/cbits; let mut sums=vec![0f64;nch];
    for ch in 0..nch { let mut s=0; for j in 0..cbits { s += if bits[ch*cbits+j]==1 {1} else {-1}; } sums[ch]=s as f64/(cbits as f64); }
    [sums.get(idx[0]).copied().unwrap_or(0.0), sums.get(idx[1]).copied().unwrap_or(0.0), sums.get(idx[2]).copied().unwrap_or(0.0)]
}

// ---------- metrics ----------
fn cosine(a:&[f64], b:&[f64])->f64{
    let (mut dot,mut na,mut nb)=(0.0,0.0,0.0);
    for i in 0..a.len(){ dot+=a[i]*b[i]; na+=a[i]*a[i]; nb+=b[i]*b[i]; }
    dot / ((na.sqrt()*nb.sqrt()).max(1e-12))
}
fn centroid_accuracy(x:&Vec<Vec<f64>>, y:&Vec<usize>, classes:usize)->f64{
    let n=x.len(); if n==0 {return 0.0;} let d=x[0].len(); let mut correct=0usize;
    for hold in 0..n {
        let mut sum=vec![vec![0f64;d]; classes]; let mut cnt=vec![0usize;classes];
        for i in 0..n { if i==hold {continue;} let c=y[i]; for j in 0..d { sum[c][j]+=x[i][j]; } cnt[c]+=1; }
        for c in 0..classes { let k=cnt[c].max(1) as f64; for j in 0..d { sum[c][j]/=k; } }
        let (mut best_c, mut best_sc)=(0usize,f64::NEG_INFINITY);
        for c in 0..classes { let sc=cosine(&x[hold],&sum[c]); if sc>best_sc{best_sc=sc; best_c=c;} }
        if best_c==y[hold]{ correct+=1; }
    } (correct as f64)/(n as f64)
}
fn perm_pval_parallel(x:&Vec<Vec<f64>>, y:&Vec<usize>, classes:usize, iters:usize, observed:f64, seed:u64)->f64{
    // Split into shards, each shard does a block of permutations; aggregate count
    let shards = rayon::current_num_threads().max(1);
    let per = (iters + shards - 1)/shards;
    let better: usize = (0..shards).into_par_iter().map(|k|{
        let mut rng = StdRng::seed_from_u64(seed.wrapping_add(k as u64));
        let mut ycopy = y.clone(); let mut cnt=0usize;
        for _ in 0..per {
            ycopy.shuffle(&mut rng);
            let acc = centroid_accuracy(x, &ycopy, classes);
            if acc >= observed { cnt+=1; }
        }
        cnt
    }).sum();
    ((better + 1) as f64) / ((per*shards + 1) as f64)
}
fn within_between_ratio(coords:&[[f64;3]], labels:&[usize])->f64{
    let n=coords.len(); if n==0 {return 1.0;}
    let mut by=HashMap::<usize,(f64,f64,f64,usize)>::new();
    for i in 0..n { let c=labels[i]; let e=by.entry(c).or_insert((0.0,0.0,0.0,0)); e.0+=coords[i][0]; e.1+=coords[i][1]; e.2+=coords[i][2]; e.3+=1; }
    let mut mu=HashMap::<usize,[f64;3]>::new();
    for (c,(sx,sy,sz,k)) in by.into_iter(){ let kf=(k as f64).max(1.0); mu.insert(c,[sx/kf, sy/kf, sz/kf]); }
    let mut w=0.0; let mut nw=0.0;
    for i in 0..n { let m=mu.get(&labels[i]).unwrap(); let p=coords[i]; let d=((p[0]-m[0]).powi(2)+(p[1]-m[1]).powi(2)+(p[2]-m[2]).powi(2)).sqrt(); w+=d; nw+=1.0; }
    let mus:Vec<[f64;3]> = mu.values().cloned().collect();
    let mut b=0.0; let mut nb=0.0;
    for a in 0..mus.len(){ for bidx in a+1..mus.len(){ let d=((mus[a][0]-mus[bidx][0]).powi(2)+(mus[a][1]-mus[bidx][1]).powi(2)+(mus[a][2]-mus[bidx][2]).powi(2)).sqrt(); b+=d; nb+=1.0; } }
    let W=if nw>0.0{w/nw}else{1.0}; let B=if nb>0.0{b/nb}else{1.0}; W/B.max(1e-12)
}

// ---------- spectra & heat ----------
fn mean_wht(all_bits:&Vec<[u8;256]>) -> Vec<f64> {
    if all_bits.is_empty(){ return vec![]; }
    let n=all_bits.len(); let mut mean=vec![0f64;256];
    for b in all_bits.iter(){ for i in 0..256 { mean[i]+= if b[i]==1 {1.0} else {-1.0}; } }
    for i in 0..256 { mean[i]/=n as f64; }
    fwht(&mut mean); let l=(256f64).sqrt(); for i in 0..256 { mean[i]/=l; }
    mean[1..].to_vec()
}
fn hypercube_hist(bits_arr:&Vec<[u8;256]>, chunk_bits:usize)->Heat{
    let cb=chunk_bits.clamp(2,8); let nch=256/cb; let mut hist=vec![vec![0u32; cb+1]; nch];
    for bits in bits_arr.iter(){ for ch in 0..nch{ let mut w=0usize; for j in 0..cb { w += bits[ch*cb+j] as usize; } hist[ch][w]+=1; } }
    Heat{chunk_bits:cb, hist}
}

// ---------- dup-r ----------
fn duplicate_r(rows:&Vec<Row>) -> Vec<usize> {
    let mut m: HashMap<String, usize> = HashMap::new();
    for row in rows { let k = format!("0x{}", row.r.to_str_radix(16)); *m.entry(k).or_insert(0) += 1; }
    let mut clusters: Vec<usize> = m.values().copied().filter(|&c| c>1).collect();
    clusters.sort_by(|a,b| b.cmp(a)); clusters
}

// ---------- IO ----------
fn write_csv(path:impl AsRef<Path>, coords:&Vec<[f64;3]>, labels:&Vec<usize>) -> anyhow::Result<()> {
    let mut s = String::from("x,y,z,label\n");
    for i in 0..coords.len(){ let p=coords[i]; s.push_str(&format!("{:.6},{:.6},{:.6},{}\n", p[0],p[1],p[2],labels[i])); }
    fs::write(path, s)?; Ok(())
}
