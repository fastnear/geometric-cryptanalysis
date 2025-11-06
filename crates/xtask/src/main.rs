use std::process::{Command, Stdio};
use anyhow::{bail, Context, Result};
use clap::{Parser, Subcommand};

#[derive(Parser)]
#[command(name = "xtask")]
#[command(about = "Developer tasks for geometric-cryptanalysis")]
struct Cli {
    #[command(subcommand)]
    command: Cmd,
}

#[derive(Subcommand)]
enum Cmd {
    /// Check formatting, lint, and run tests (fast local CI mirror)
    Verify,
    /// rustfmt + clippy (deny warnings)
    Lint,
    /// Run tests with nextest if available, else cargo test
    Test,
    /// Run security audits (cargo-deny + cargo-audit if installed)
    Audit,
    /// Lint web/ with eslint + prettier --check
    Web,
    /// Lint python with ruff + pytest -q
    Py,
}

fn main() -> Result<()> {
    let cli = Cli::parse();
    match cli.command {
        Cmd::Verify => {
            fmt_check()?;
            clippy()?;
            test()?;
        }
        Cmd::Lint => {
            fmt_check()?;
            clippy()?;
        }
        Cmd::Test => test()?,
        Cmd::Audit => audit()?,
        Cmd::Web => web()?,
        Cmd::Py => py()?,
    }
    Ok(())
}

fn run(cmd: &str, args: &[&str]) -> Result<()> {
    let status = Command::new(cmd)
        .args(args)
        .stdin(Stdio::null())
        .stdout(Stdio::inherit())
        .stderr(Stdio::inherit())
        .status()
        .with_context(|| format!("failed to spawn {cmd}"))?;
    if !status.success() {
        bail!("{cmd} {:?} exited with {}", args, status);
    }
    Ok(())
}

fn fmt_check() -> Result<()> {
    run("cargo", &["fmt", "--all", "--", "--check"])
}

fn clippy() -> Result<()> {
    run("cargo", &["clippy", "--workspace", "--all-targets", "--all-features", "--", "-D", "warnings"])
}

fn test() -> Result<()> {
    if Command::new("cargo-nextest").arg("--version").stdout(Stdio::null()).stderr(Stdio::null()).status().is_ok() {
        run("cargo", &["nextest", "run", "--workspace", "--all-features", "--no-fail-fast", "--status-level=all"])
    } else {
        run("cargo", &["test", "--workspace", "--all-features", "--", "--nocapture"])
    }
}

fn audit() -> Result<()> {
    if Command::new("cargo-deny").arg("--version").stdout(Stdio::null()).stderr(Stdio::null()).status().is_ok() {
        run("cargo", &["deny", "check", "all"])?;
    }
    if Command::new("cargo-audit").arg("--version").stdout(Stdio::null()).stderr(Stdio::null()).status().is_ok() {
        run("cargo", &["audit", "-D", "warnings"])?;
    }
    Ok(())
}

fn web() -> Result<()> {
    if Command::new("npm").arg("--version").stdout(Stdio::null()).stderr(Stdio::null()).status().is_ok() {
        run("npm", &["--prefix", "web", "install"])?;
        run("npm", &["--prefix", "web", "run", "lint"])?;
        run("npm", &["--prefix", "web", "run", "format:check"])?;
    }
    Ok(())
}

fn py() -> Result<()> {
    if Command::new("ruff").arg("--version").stdout(Stdio::null()).stderr(Stdio::null()).status().is_ok() {
        run("ruff", &["check", "."])?;
        run("ruff", &["format", "--check", "."])?;
    }
    if Command::new("pytest").arg("--version").stdout(Stdio::null()).stderr(Stdio::null()).status().is_ok() {
        run("pytest", &["-q", "--maxfail=1", "--disable-warnings"])?;
    }
    Ok(())
}
