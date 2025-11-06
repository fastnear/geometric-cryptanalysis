// nonce_viz - ECDSA nonce reuse diagnostic tool
//
// Ground truth: Detects duplicate r-values (nonce reuse) in ECDSA signatures.
// PS3 (2010): Sony reused nonce k → duplicate r → private key recovery
// Android (2013): Weak SecureRandom → predictable nonces → some duplicate r
//
// This tool is DIAGNOSTIC ONLY - it does NOT attempt private key recovery.

use anyhow::*;
use clap::Parser;
use csv::StringRecord;
use serde::Serialize;
use std::{collections::HashMap, fs::File, path::PathBuf};

#[derive(Parser, Debug)]
#[command(
    name = "nonce_viz",
    about = "ECDSA nonce-reuse diagnostic tool (batch CSV analysis)",
    long_about = "Analyzes ECDSA signature datasets for duplicate r-values (nonce reuse).\n\
                  Ground truth: PS3 (2010) and Android CVE-2013-7372 (2013) vulnerabilities.\n\
                  \n\
                  This tool is DIAGNOSTIC ONLY - does NOT recover private keys."
)]
struct Opts {
    /// CSV files (e.g., ps3_signatures.csv, android_signatures.csv)
    #[arg(required = true)]
    inputs: Vec<PathBuf>,

    /// Max groups to emit in 'top_r'
    #[arg(long, default_value_t = 20)]
    top: usize,

    /// Write JSON here (stdout if omitted)
    #[arg(long)]
    out: Option<PathBuf>,

    /// Verbose output
    #[arg(short, long)]
    verbose: bool,
}

#[derive(Serialize, Debug)]
struct GroupEntry {
    r_hex: String,
    count: usize,
    sample_idx: Vec<usize>,
}

#[derive(Serialize, Debug)]
struct FileReport {
    file: String,
    n_rows: usize,
    n_unique_r: usize,
    n_dup_groups: usize,
    max_group_size: usize,
    gini_coefficient: f64,
    dup_hist: Vec<(usize, usize)>, // (group_size, frequency)
    top_r: Vec<GroupEntry>,
    verdict: String,
}

#[derive(Serialize, Debug)]
struct Report {
    files: Vec<FileReport>,
    summary: String,
}

fn main() -> Result<()> {
    let opts = Opts::parse();
    let mut files_out = Vec::new();

    for input in &opts.inputs {
        if opts.verbose {
            eprintln!("Analyzing: {}", input.display());
        }

        let mut rdr = csv::Reader::from_path(input)?;
        let headers = rdr.headers()?.clone();

        // Find r and s columns
        let col_r = guess_col(&headers, &["r", "R", "sig_r", "signature_r", "ecdsa_r", "r_hex"])
            .ok_or_else(|| anyhow!("Could not find r column in {}", input.display()))?;
        let col_s = guess_col(&headers, &["s", "S", "sig_s", "signature_s", "ecdsa_s", "s_hex"])
            .ok_or_else(|| anyhow!("Could not find s column in {}", input.display()))?;

        if opts.verbose {
            eprintln!("  Found columns: r={}, s={}", headers[col_r], headers[col_s]);
        }

        // Group signatures by r-value
        let mut by_r: HashMap<String, Vec<usize>> = HashMap::new();
        let mut n_rows = 0usize;

        for (i, rec) in rdr.records().enumerate() {
            n_rows += 1;
            let rec = rec?;
            let r_hex = clean_hex(&rec[col_r]);

            // Validate s column exists (we don't need its value for duplicate detection)
            let _ = &rec[col_s];

            by_r.entry(r_hex).or_default().push(i);
        }

        if opts.verbose {
            eprintln!("  Processed {} signatures", n_rows);
        }

        // Compute statistics
        let n_unique_r = by_r.len();
        let mut hist: HashMap<usize, usize> = HashMap::new();
        let mut dups: Vec<(String, Vec<usize>)> = Vec::new();
        let mut max_group_size = 1;

        for (r, idxs) in by_r.into_iter() {
            let size = idxs.len();
            *hist.entry(size).or_insert(0) += 1;
            max_group_size = max_group_size.max(size);

            if size > 1 {
                dups.push((r, idxs));
            }
        }

        // Sort duplicates by group size (largest first)
        dups.sort_by_key(|(_, idxs)| std::cmp::Reverse(idxs.len()));

        // Top duplicate groups
        let top_r = dups
            .iter()
            .take(opts.top)
            .map(|(r, idxs)| GroupEntry {
                r_hex: format!("0x{}", r),
                count: idxs.len(),
                sample_idx: idxs.iter().take(8).copied().collect(),
            })
            .collect::<Vec<_>>();

        // Histogram of group sizes
        let mut hist_vec = hist.into_iter().collect::<Vec<_>>();
        hist_vec.sort_by_key(|(k, _)| *k);

        // Gini coefficient (inequality of group sizes)
        let gini = compute_gini(&hist_vec);

        // Verdict
        let verdict = if dups.is_empty() {
            "PASS: No duplicate r-values (secure baseline)".to_string()
        } else if max_group_size > 10 {
            format!(
                "CRITICAL: {} duplicate r-groups detected (max size: {})",
                dups.len(),
                max_group_size
            )
        } else {
            format!(
                "WARNING: {} duplicate r-groups detected (max size: {})",
                dups.len(),
                max_group_size
            )
        };

        if opts.verbose {
            eprintln!("  Verdict: {}", verdict);
            eprintln!("  Unique r: {}, Duplicates: {}, Gini: {:.4}", n_unique_r, dups.len(), gini);
        }

        files_out.push(FileReport {
            file: input.display().to_string(),
            n_rows,
            n_unique_r,
            n_dup_groups: dups.len(),
            max_group_size,
            gini_coefficient: gini,
            dup_hist: hist_vec,
            top_r,
            verdict,
        });
    }

    // Overall summary
    let total_files = files_out.len();
    let total_sigs: usize = files_out.iter().map(|f| f.n_rows).sum();
    let critical_count = files_out.iter().filter(|f| f.verdict.starts_with("CRITICAL")).count();
    let warning_count = files_out.iter().filter(|f| f.verdict.starts_with("WARNING")).count();

    let summary = format!(
        "Analyzed {} files ({} signatures total). Critical: {}, Warning: {}, Pass: {}",
        total_files,
        total_sigs,
        critical_count,
        warning_count,
        total_files - critical_count - warning_count
    );

    let report = Report {
        files: files_out,
        summary,
    };

    // Output JSON
    let json = serde_json::to_string_pretty(&report)?;

    if let Some(out) = &opts.out {
        std::fs::write(out, &json)?;
        if opts.verbose {
            eprintln!("\nWrote report to: {}", out.display());
        }
        println!("{}", summary);
    } else {
        println!("{}", json);
    }

    Ok(())
}

/// Guess column index by name (case-insensitive)
fn guess_col(headers: &StringRecord, names: &[&str]) -> Option<usize> {
    for (i, h) in headers.iter().enumerate() {
        let hl = h.trim().to_ascii_lowercase();
        if names.iter().any(|n| hl == *n) {
            return Some(i);
        }
    }
    None
}

/// Clean hex string (remove 0x prefix, lowercase)
fn clean_hex(s: &str) -> String {
    let t = s.trim();
    if let Some(rest) = t.strip_prefix("0x") {
        rest.to_ascii_lowercase()
    } else {
        t.to_ascii_lowercase()
    }
}

/// Compute Gini coefficient (inequality measure)
/// Gini = 0 means perfect equality (all groups same size)
/// Gini → 1 means high inequality (few large groups, many small groups)
fn compute_gini(hist: &[(usize, usize)]) -> f64 {
    if hist.is_empty() {
        return 0.0;
    }

    // Expand histogram to individual group sizes
    let mut sizes: Vec<usize> = Vec::new();
    for (size, freq) in hist {
        for _ in 0..*freq {
            sizes.push(*size);
        }
    }

    if sizes.len() <= 1 {
        return 0.0;
    }

    sizes.sort_unstable();
    let n = sizes.len() as f64;
    let sum: usize = sizes.iter().sum();
    let mean = sum as f64 / n;

    if mean == 0.0 {
        return 0.0;
    }

    // Gini = (2 * sum(i * x[i]) / (n * sum(x))) - (n + 1) / n
    let weighted_sum: f64 = sizes
        .iter()
        .enumerate()
        .map(|(i, &x)| (i + 1) as f64 * x as f64)
        .sum();

    let gini = (2.0 * weighted_sum) / (n * sum as f64) - (n + 1.0) / n;
    gini.max(0.0).min(1.0) // Clamp to [0, 1]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_clean_hex() {
        assert_eq!(clean_hex("0x1234abcd"), "1234abcd");
        assert_eq!(clean_hex("1234ABCD"), "1234abcd");
        assert_eq!(clean_hex("  0xDEADBEEF  "), "deadbeef");
    }

    #[test]
    fn test_gini_uniform() {
        // All groups size 1 → Gini = 0
        let hist = vec![(1, 100)];
        let gini = compute_gini(&hist);
        assert!(gini < 0.01);
    }

    #[test]
    fn test_gini_unequal() {
        // Mix of group sizes → Gini > 0
        let hist = vec![(1, 50), (2, 20), (10, 5)];
        let gini = compute_gini(&hist);
        assert!(gini > 0.1);
    }
}
