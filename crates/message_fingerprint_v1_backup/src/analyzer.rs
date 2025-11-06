use crate::types::{AnalysisSummary, ManifoldAnalysis, Signature, WhtOrders};
use num_bigint::BigUint;
use rand::{Rng, SeedableRng};
use rand::rngs::StdRng;
use std::collections::{HashMap, HashSet};
use std::io::{self, Write};

/// Analyze corpus for message fingerprinting and R vs S separation
pub fn analyze_corpus(
    signatures: &[Signature],
    chunk_size: usize,
    num_perms: usize,
    seed: u64,
    output_dir: &str,
) -> io::Result<AnalysisSummary> {
    eprintln!("Analyzing corpus: {} signatures", signatures.len());
    eprintln!("Parameters: chunk_size={}, permutations={}, seed={}", chunk_size, num_perms, seed);

    // Extract unique keys and messages
    let n_keys = signatures.iter().map(|s| s.key_id).collect::<HashSet<_>>().len();
    let n_messages = signatures.iter().map(|s| s.message_id).collect::<HashSet<_>>().len();

    eprintln!("  Keys: {}, Messages: {}", n_keys, n_messages);

    // Parse signatures
    let mut r_values = Vec::new();
    let mut s_values = Vec::new();
    let mut message_labels = Vec::new();

    for sig in signatures {
        let r = parse_hex_to_biguint(&sig.r)?;
        let s = parse_hex_to_biguint(&sig.s)?;
        r_values.push(r);
        s_values.push(s);
        message_labels.push(sig.message_id);
    }

    // Detect duplicate r-values (nonce reuse)
    let duplicate_r = find_duplicates(&signatures.iter().map(|s| s.r.clone()).collect::<Vec<_>>());
    if !duplicate_r.is_empty() {
        eprintln!("⚠️  WARNING: {} duplicate r-values detected (nonce reuse!)", duplicate_r.len());
    }

    // Analyze R-only manifold
    eprintln!("\n[1/2] Analyzing R-only manifold...");
    let r_3d = compute_3d_projection(&r_values, chunk_size);
    let r_analysis = analyze_manifold(&r_3d, &message_labels, num_perms, seed)?;

    // Analyze S-only manifold
    eprintln!("\n[2/2] Analyzing S-only manifold...");
    let s_3d = compute_3d_projection(&s_values, chunk_size);
    let s_analysis = analyze_manifold(&s_3d, &message_labels, num_perms, seed + 1)?;

    // Compute hypercube histograms
    let hypercube_r = compute_hypercube_histogram(&r_values, chunk_size);
    let hypercube_s = compute_hypercube_histogram(&s_values, chunk_size);

    // Write 3D coordinates to CSV
    write_3d_csv(&format!("{}/r_3d.csv", output_dir), &r_3d, &message_labels)?;
    write_3d_csv(&format!("{}/s_3d.csv", output_dir), &s_3d, &message_labels)?;

    let summary = AnalysisSummary {
        n_signatures: signatures.len(),
        n_keys,
        n_messages,
        r_analysis,
        s_analysis,
        duplicate_r,
        hypercube_r,
        hypercube_s,
    };

    Ok(summary)
}

/// Analyze a single manifold (R or S)
fn analyze_manifold(
    coords_3d: &[(f64, f64, f64)],
    labels: &[usize],
    num_perms: usize,
    seed: u64,
) -> io::Result<ManifoldAnalysis> {
    // LOOCV classification accuracy
    let accuracy = loocv_classify(coords_3d, labels);
    eprintln!("  Classification accuracy: {:.2}%", accuracy * 100.0);

    // Permutation test
    let p_value = permutation_test(coords_3d, labels, num_perms, seed);
    eprintln!("  Permutation p-value: {:.4}", p_value);

    // Within/between cluster distances
    let (within, between) = compute_within_between(coords_3d, labels);
    let wb_ratio = within / between.max(1e-10);
    eprintln!("  Within/Between ratio: {:.4}", wb_ratio);

    // WHT analysis (placeholder - requires full 256-bit vectors)
    let top_wht = vec![(0, 0, 0.0); 16]; // TODO: Implement full WHT
    let wht_orders = WhtOrders {
        e1: 0.33,
        e2: 0.33,
        e3: 0.34,
        dominant: "uniform".to_string(),
    };

    Ok(ManifoldAnalysis {
        classification_accuracy: accuracy,
        p_value,
        within_distance: within,
        between_distance: between,
        wb_ratio,
        top_wht,
        wht_orders,
    })
}

/// Compute 3D projection via chunk sums
fn compute_3d_projection(values: &[BigUint], chunk_size: usize) -> Vec<(f64, f64, f64)> {
    values
        .iter()
        .map(|val| {
            let bits = biguint_to_bits(val, 256);
            let chunks = bits.chunks(chunk_size);
            let sums: Vec<f64> = chunks.map(|chunk| chunk.iter().filter(|&&b| b).count() as f64).collect();

            if sums.len() >= 3 {
                (sums[0], sums[1], sums[2])
            } else {
                (sums.get(0).copied().unwrap_or(0.0), sums.get(1).copied().unwrap_or(0.0), sums.get(2).copied().unwrap_or(0.0))
            }
        })
        .collect()
}

/// LOOCV nearest-centroid classification
fn loocv_classify(coords: &[(f64, f64, f64)], labels: &[usize]) -> f64 {
    let mut correct = 0;

    for i in 0..coords.len() {
        // Compute centroids excluding sample i
        let mut centroids: HashMap<usize, (f64, f64, f64, usize)> = HashMap::new();

        for j in 0..coords.len() {
            if i == j {
                continue;
            }

            let label = labels[j];
            let entry = centroids.entry(label).or_insert((0.0, 0.0, 0.0, 0));
            entry.0 += coords[j].0;
            entry.1 += coords[j].1;
            entry.2 += coords[j].2;
            entry.3 += 1;
        }

        // Average to get centroids
        for (_, centroid) in centroids.iter_mut() {
            let count = centroid.3 as f64;
            centroid.0 /= count;
            centroid.1 /= count;
            centroid.2 /= count;
        }

        // Find nearest centroid
        let (x, y, z) = coords[i];
        let mut min_dist = f64::MAX;
        let mut predicted_label = 0;

        for (&label, &(cx, cy, cz, _)) in centroids.iter() {
            let dist = ((x - cx).powi(2) + (y - cy).powi(2) + (z - cz).powi(2)).sqrt();
            if dist < min_dist {
                min_dist = dist;
                predicted_label = label;
            }
        }

        if predicted_label == labels[i] {
            correct += 1;
        }
    }

    correct as f64 / coords.len() as f64
}

/// Permutation test for classification accuracy
fn permutation_test(coords: &[(f64, f64, f64)], labels: &[usize], num_perms: usize, seed: u64) -> f64 {
    let actual_acc = loocv_classify(coords, labels);
    let mut rng = StdRng::seed_from_u64(seed);

    let mut count_as_good = 0;

    for _ in 0..num_perms {
        // Shuffle labels
        let mut shuffled = labels.to_vec();
        for i in (1..shuffled.len()).rev() {
            let j = rng.gen_range(0..=i);
            shuffled.swap(i, j);
        }

        let perm_acc = loocv_classify(coords, &shuffled);
        if perm_acc >= actual_acc {
            count_as_good += 1;
        }
    }

    (count_as_good + 1) as f64 / (num_perms + 1) as f64
}

/// Compute within-cluster and between-cluster distances
fn compute_within_between(coords: &[(f64, f64, f64)], labels: &[usize]) -> (f64, f64) {
    // Group by label
    let mut groups: HashMap<usize, Vec<(f64, f64, f64)>> = HashMap::new();
    for (i, &(x, y, z)) in coords.iter().enumerate() {
        groups.entry(labels[i]).or_default().push((x, y, z));
    }

    // Within-cluster distance (average pairwise distance within each cluster)
    let mut within_sum = 0.0;
    let mut within_count = 0;

    for group in groups.values() {
        for i in 0..group.len() {
            for j in i + 1..group.len() {
                let dist = euclidean_distance(group[i], group[j]);
                within_sum += dist;
                within_count += 1;
            }
        }
    }

    let within = if within_count > 0 {
        within_sum / within_count as f64
    } else {
        0.0
    };

    // Between-cluster distance (average pairwise distance between cluster centroids)
    let centroids: Vec<(usize, f64, f64, f64)> = groups
        .iter()
        .map(|(&label, coords)| {
            let n = coords.len() as f64;
            let cx = coords.iter().map(|c| c.0).sum::<f64>() / n;
            let cy = coords.iter().map(|c| c.1).sum::<f64>() / n;
            let cz = coords.iter().map(|c| c.2).sum::<f64>() / n;
            (label, cx, cy, cz)
        })
        .collect();

    let mut between_sum = 0.0;
    let mut between_count = 0;

    for i in 0..centroids.len() {
        for j in i + 1..centroids.len() {
            let dist = euclidean_distance(
                (centroids[i].1, centroids[i].2, centroids[i].3),
                (centroids[j].1, centroids[j].2, centroids[j].3),
            );
            between_sum += dist;
            between_count += 1;
        }
    }

    let between = if between_count > 0 {
        between_sum / between_count as f64
    } else {
        1.0
    };

    (within, between)
}

/// Euclidean distance between two 3D points
fn euclidean_distance(p1: (f64, f64, f64), p2: (f64, f64, f64)) -> f64 {
    ((p1.0 - p2.0).powi(2) + (p1.1 - p2.1).powi(2) + (p1.2 - p2.2).powi(2)).sqrt()
}

/// Compute hypercube Hamming histogram (chunk-wise Hamming weights)
fn compute_hypercube_histogram(values: &[BigUint], chunk_size: usize) -> Vec<Vec<usize>> {
    let n_chunks = 256 / chunk_size;
    let mut histogram = vec![vec![0; chunk_size + 1]; n_chunks];

    for val in values {
        let bits = biguint_to_bits(val, 256);
        for (chunk_idx, chunk) in bits.chunks(chunk_size).enumerate() {
            let hamming = chunk.iter().filter(|&&b| b).count();
            histogram[chunk_idx][hamming] += 1;
        }
    }

    histogram
}

/// Find duplicate values in a list
fn find_duplicates(values: &[String]) -> Vec<String> {
    let mut seen = HashSet::new();
    let mut duplicates = HashSet::new();

    for val in values {
        if !seen.insert(val.clone()) {
            duplicates.insert(val.clone());
        }
    }

    duplicates.into_iter().collect()
}

/// Convert BigUint to bit vector (LSB first)
fn biguint_to_bits(val: &BigUint, num_bits: usize) -> Vec<bool> {
    let bytes = val.to_bytes_be();
    let mut bits = vec![false; num_bits];

    for (byte_idx, &byte) in bytes.iter().rev().enumerate() {
        for bit_idx in 0..8 {
            if byte_idx * 8 + bit_idx >= num_bits {
                break;
            }
            bits[byte_idx * 8 + bit_idx] = (byte >> bit_idx) & 1 == 1;
        }
    }

    bits
}

/// Parse hex string to BigUint
fn parse_hex_to_biguint(hex: &str) -> io::Result<BigUint> {
    let hex_clean = hex.strip_prefix("0x").unwrap_or(hex);
    BigUint::parse_bytes(hex_clean.as_bytes(), 16)
        .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidData, "Invalid hex string"))
}

/// Write 3D coordinates to CSV
fn write_3d_csv(path: &str, coords: &[(f64, f64, f64)], labels: &[usize]) -> io::Result<()> {
    let mut file = std::fs::File::create(path)?;
    writeln!(file, "x,y,z,message_id")?;

    for (i, &(x, y, z)) in coords.iter().enumerate() {
        writeln!(file, "{},{},{},{}", x, y, z, labels[i])?;
    }

    Ok(())
}
