#!/usr/bin/env node
// sph_cli.mjs - Lightweight spherical harmonics CLI
//
// Quick metrics + peaks analysis for signature datasets
// Complements spherical_harmonics_probe.mjs (full hypothesis testing)
//
// Usage:
//   node sph_cli.mjs --input sigs.json --Lmax 8 --warp quat4 --peaks --null 200

import fs from 'node:fs';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const { computeLeakage, reconstructField, nullCalibrate, erf } = require('./sph_leakage.js');

function parseArgs() {
  const args = process.argv.slice(2);
  const out = { input: null, Lmax: 6, warp: 'hopf4', combine: 'concat', peaks: false, nullTrials: 0, grid: '48x96' };
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    if (a === '--input') out.input = args[++i];
    else if (a === '--Lmax') out.Lmax = parseInt(args[++i], 10);
    else if (a === '--warp') out.warp = args[++i];
    else if (a === '--combine') out.combine = args[++i];
    else if (a === '--peaks') out.peaks = true;
    else if (a === '--null') out.nullTrials = parseInt(args[++i], 10);
    else if (a === '--grid') out.grid = args[++i];
    else if (a === '--help' || a === '-h') {
      console.log(`
Spherical Harmonics Lightweight CLI

Usage:
  node sph_cli.mjs --input <file.json> [options]

Options:
  --input <path>      Input JSON file: [{r:"0x...", s:"0x..."}, ...]
  --Lmax <N>          Maximum spherical harmonic degree (default: 6)
  --warp <type>       Warp: xyz3, hopf4, hadamard4, quat4 (default: hopf4)
  --combine <mode>    Combine r,s: concat or separate (default: concat)
  --peaks             Include singularity/peak detection
  --null <N>          Run null calibration with N bootstrap trials
  --grid <NxM>        Reconstruction grid resolution (default: 48x96)
  --help, -h          Show this help

Output: JSON with {metrics, peaks?, null?}

Examples:
  # Basic analysis
  node sph_cli.mjs --input sigs.json --Lmax 8 --warp hopf4

  # With peak detection
  node sph_cli.mjs --input sigs.json --peaks

  # With null calibration (statistical significance)
  node sph_cli.mjs --input sigs.json --null 500

  # All features
  node sph_cli.mjs --input sigs.json --Lmax 12 --warp quat4 --peaks --null 200
`);
      process.exit(0);
    }
  }
  if (!out.input) {
    console.error('Error: --input required\n');
    console.error('usage: sph_cli.mjs --input signatures.json [--Lmax 6] [--warp hopf4|xyz3|hadamard4|quat4] [--combine concat|separate] [--peaks] [--null 200] [--grid 48x96]');
    console.error('  Use --help for full documentation');
    process.exit(2);
  }
  return out;
}

function main() {
  const cfg = parseArgs();

  // Load signatures
  let sigs;
  try {
    sigs = JSON.parse(fs.readFileSync(cfg.input, 'utf8'));
  } catch (err) {
    console.error(`Error loading ${cfg.input}:`, err.message);
    process.exit(1);
  }

  if (!Array.isArray(sigs) || sigs.length === 0) {
    console.error('Error: Input must be array of signature objects [{r, s}, ...]');
    process.exit(1);
  }

  // Compute metrics
  console.error(`Analyzing ${sigs.length} signatures (Lmax=${cfg.Lmax}, warp=${cfg.warp})...`);
  const lens = computeLeakage(sigs, { Lmax: cfg.Lmax, warp: cfg.warp, combine: cfg.combine });

  // Optional: Peak detection
  let peaksOut = null;
  if (cfg.peaks) {
    console.error('Detecting singularities/peaks...');
    const [nt, np] = cfg.grid.split('x').map(x => parseInt(x, 10));
    const rec = reconstructField(
      Float64Array.from(lens.coefficients),
      cfg.Lmax, nt || 48, np || 96
    );
    peaksOut = rec.peaks.slice(0, 32); // top 32
    console.error(`Found ${rec.peaks.length} peaks (showing top 32)`);
  }

  // Optional: Null calibration
  let nullOut = null;
  if (cfg.nullTrials > 0) {
    console.error(`Running null calibration (${cfg.nullTrials} bootstrap trials)...`);
    const nul = nullCalibrate(sigs, {
      Lmax: cfg.Lmax,
      warp: cfg.warp,
      combine: cfg.combine,
      trials: cfg.nullTrials
    });
    const z = (lens.leakage - nul.mean) / (nul.std || 1e-12);
    // two-sided normal p-value
    const cdf = 0.5 * (1 + erf(z / Math.SQRT2));
    const p = 2 * (1 - cdf);
    nullOut = {
      mean: nul.mean,
      std: nul.std,
      trials: nul.trials,
      z_score: z,
      p_value: p,
      interpretation: p < 0.01 ? 'FAIL (significant anisotropy detected)' :
                     p < 0.05 ? 'WARN (marginal anisotropy)' :
                     'PASS (consistent with random)'
    };
    console.error(`Null calibration: z=${z.toFixed(3)}, p=${p.toExponential(3)} - ${nullOut.interpretation}`);
  }

  // Output JSON
  const out = {
    metadata: {
      tool: 'sph_cli.mjs',
      version: '1.0.0',
      input_file: cfg.input,
      n_signatures: sigs.length,
      Lmax: cfg.Lmax,
      warp: cfg.warp,
      combine: cfg.combine
    },
    metrics: lens,
    peaks: peaksOut,
    null: nullOut
  };

  console.log(JSON.stringify(out, null, 2));

  // Exit code based on null calibration (if run)
  if (nullOut) {
    process.exit(nullOut.p_value < 0.05 ? 1 : 0);
  }
}

main();
