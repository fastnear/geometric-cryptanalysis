mod analyzer;
mod generator;
mod types;

use analyzer::analyze_corpus;
use clap::{Parser, Subcommand};
use generator::generate_corpus;
use std::fs::File;
use std::io::{self, BufRead, BufReader, BufWriter};
use types::{Signature, SignatureMode};

#[derive(Parser)]
#[command(name = "message_fingerprint")]
#[command(about = "Test H₁ (message fingerprinting) and H₂ (R vs S separation) in ECDSA signatures", long_about = None)]
struct Cli {
    #[command(subcommand)]
    command: Commands,
}

#[derive(Subcommand)]
enum Commands {
    /// Generate signature corpus
    Generate {
        /// Number of keys
        #[arg(short = 'k', long, default_value_t = 512)]
        keys: usize,

        /// Number of messages per key
        #[arg(short = 'm', long, default_value_t = 8)]
        messages: usize,

        /// Signature mode: real or simplified
        #[arg(long, default_value = "simplified")]
        mode: String,

        /// Output file (JSONL format)
        #[arg(short, long, default_value = "corpus.jsonl")]
        output: String,

        /// Random seed for reproducibility
        #[arg(long, default_value_t = 42)]
        seed: u64,
    },

    /// Analyze existing corpus
    Analyze {
        /// Input corpus file (JSONL format)
        input: String,

        /// Chunk size for 3D projection (default: 16 bits)
        #[arg(long, default_value_t = 16)]
        chunk: usize,

        /// Number of permutations for significance testing
        #[arg(long, default_value_t = 1000)]
        perms: usize,

        /// Output directory for results
        #[arg(short, long, default_value = "results")]
        output_dir: String,

        /// Random seed for permutation tests
        #[arg(long, default_value_t = 42)]
        seed: u64,
    },
}

fn main() -> io::Result<()> {
    let cli = Cli::parse();

    match cli.command {
        Commands::Generate {
            keys,
            messages,
            mode,
            output,
            seed,
        } => {
            let sig_mode = match mode.as_str() {
                "real" => SignatureMode::Real,
                "simplified" => SignatureMode::Simplified,
                _ => {
                    eprintln!("Error: mode must be 'real' or 'simplified'");
                    std::process::exit(1);
                }
            };

            let file = File::create(&output)?;
            let mut writer = BufWriter::new(file);

            generate_corpus(&mut writer, keys, messages, sig_mode, seed)?;

            eprintln!("\n✓ Corpus written to: {}", output);
        }

        Commands::Analyze {
            input,
            chunk,
            perms,
            output_dir,
            seed,
        } => {
            // Create output directory
            std::fs::create_dir_all(&output_dir)?;

            // Load signatures from JSONL
            eprintln!("Loading signatures from: {}", input);
            let signatures = load_signatures(&input)?;
            eprintln!("✓ Loaded {} signatures", signatures.len());

            // Run analysis
            let summary = analyze_corpus(&signatures, chunk, perms, seed, &output_dir)?;

            // Write summary JSON
            let summary_path = format!("{}/summary.json", output_dir);
            let summary_file = File::create(&summary_path)?;
            serde_json::to_writer_pretty(summary_file, &summary)?;
            eprintln!("\n✓ Analysis complete! Results written to: {}", output_dir);

            // Print interpretation
            print_interpretation(&summary);
        }
    }

    Ok(())
}

/// Load signatures from JSONL file
fn load_signatures(path: &str) -> io::Result<Vec<Signature>> {
    let file = File::open(path)?;
    let reader = BufReader::new(file);
    let mut signatures = Vec::new();

    for line in reader.lines() {
        let line = line?;
        if line.trim().is_empty() {
            continue;
        }

        let sig: Signature = serde_json::from_str(&line)
            .map_err(|e| io::Error::new(io::ErrorKind::InvalidData, e))?;
        signatures.push(sig);
    }

    Ok(signatures)
}

/// Print interpretation of results
fn print_interpretation(summary: &types::AnalysisSummary) {
    println!("\n{}", "=".repeat(70));
    println!("HYPOTHESIS TESTING RESULTS");
    println!("{}", "=".repeat(70));

    // H₁: Message Fingerprinting Test
    println!("\n📊 H₁: MESSAGE FINGERPRINTING (S-manifold)");
    println!("   Accuracy: {:.2}% (baseline: {:.2}%)",
             summary.s_analysis.classification_accuracy * 100.0,
             100.0 / summary.n_messages as f64);
    println!("   P-value:  {:.4}", summary.s_analysis.p_value);

    let baseline = 1.0 / summary.n_messages as f64;
    if summary.s_analysis.classification_accuracy < 2.0 * baseline && summary.s_analysis.p_value > 0.05 {
        println!("   Verdict:  ❌ FALSIFIED - No message fingerprinting detected");
        println!("   Interpretation: Same-message signatures do NOT cluster across keys");
    } else if summary.s_analysis.p_value < 0.01 {
        println!("   Verdict:  ⚠️  SIGNAL DETECTED - Message fingerprinting possible");
        println!("   Interpretation: Same-message signatures may cluster across keys");
        println!("   ⚠️  WARNING: Needs cross-curve replication and conformance battery");
    } else {
        println!("   Verdict:  ⚙️  INCONCLUSIVE - Weak signal or underpowered");
    }

    // H₂: R vs S Separation Test
    println!("\n📊 H₂: R VS S SEPARATION");
    println!("   R-manifold W/B ratio: {:.4}", summary.r_analysis.wb_ratio);
    println!("   S-manifold W/B ratio: {:.4}", summary.s_analysis.wb_ratio);

    let ratio_diff = (summary.s_analysis.wb_ratio - summary.r_analysis.wb_ratio).abs();
    if ratio_diff < 0.1 {
        println!("   Verdict:  ❌ FALSIFIED - No R vs S advantage");
        println!("   Interpretation: R and S manifolds have similar separability");
    } else if summary.s_analysis.wb_ratio < summary.r_analysis.wb_ratio {
        println!("   Verdict:  ⚠️  S-ONLY ADVANTAGE DETECTED");
        println!("   Interpretation: S-manifold shows tighter clustering than R");
        println!("   ⚠️  WARNING: Needs investigation and replication");
    } else {
        println!("   Verdict:  ⚠️  R-ONLY ADVANTAGE DETECTED");
        println!("   Interpretation: R-manifold shows tighter clustering than S");
        println!("   ⚠️  WARNING: Needs investigation and replication");
    }

    // Nonce Reuse Check
    if !summary.duplicate_r.is_empty() {
        println!("\n🔴 CRITICAL: NONCE REUSE DETECTED");
        println!("   {} duplicate r-values found", summary.duplicate_r.len());
        println!("   ⚠️  Private key recovery may be possible!");
    }

    // Summary Statistics
    println!("\n📈 SUMMARY STATISTICS");
    println!("   Signatures: {}", summary.n_signatures);
    println!("   Keys: {}", summary.n_keys);
    println!("   Messages: {}", summary.n_messages);
    println!("   R accuracy: {:.2}%", summary.r_analysis.classification_accuracy * 100.0);
    println!("   S accuracy: {:.2}%", summary.s_analysis.classification_accuracy * 100.0);

    println!("\n{}", "=".repeat(70));
    println!("📄 Full results: results/summary.json");
    println!("📊 3D coordinates: results/r_3d.csv, results/s_3d.csv");
    println!("{}", "=".repeat(70));
}
