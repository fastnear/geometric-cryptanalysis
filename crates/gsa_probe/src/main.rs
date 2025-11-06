// GSA Probe CLI - uses shared analysis module
use std::io::{self, Read};

mod analysis;

fn main() {
    // Read JSON from stdin if no args; else from file path
    let args: Vec<String> = std::env::args().collect();
    let input_str = if args.len() > 1 {
        std::fs::read_to_string(&args[1]).expect("Failed to read input file")
    } else {
        let mut s = String::new();
        io::stdin().read_to_string(&mut s).expect("Failed to read from stdin");
        s
    };

    // Run analysis via shared module
    match analysis::run_analysis(&input_str) {
        Ok(result) => println!("{}", result),
        Err(e) => {
            eprintln!("Error: {}", e);
            std::process::exit(1);
        }
    }
}
