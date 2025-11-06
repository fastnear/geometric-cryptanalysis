#!/usr/bin/env node
/**
 * spherical_harmonics_probe.mjs
 *
 * Spherical Harmonics ECDSA Leakage Probe
 *
 * Analyzes ECDSA signature datasets for geometric anisotropy using
 * spherical harmonic decomposition. Detects non-uniform distributions
 * in signature byte space that may indicate RNG vulnerabilities.
 *
 * Usage:
 *   node spherical_harmonics_probe.mjs --in sigs.csv --lmax 12 --warp hopf4 --out report.json
 *
 * Tests Five Falsifiable Hypotheses:
 *   H7: SH leakage uniformity (leakage ≈ 0 for random)
 *   H8: Per-degree power distribution (C_l decays for random)
 *   H9: Warp sensitivity (xyz3 vs hopf4 vs hadamard4)
 *   H10: Dipole axis stability (axis shouldn't drift)
 *   H11: Singularity detection (no hotspots for random)
 *
 * Public-key-only. No private keys used or required.
 */

import fs from 'fs';
import readline from 'readline';

const TAU = Math.PI * 2;
const SQRT_2 = Math.SQRT2;

// ================================
// Command-line Argument Parsing
// ================================

function helpExit() {
  console.log(`
Spherical Harmonics ECDSA Leakage Probe

Usage:
  node spherical_harmonics_probe.mjs --in <file.csv> [options]

Options:
  --in <path>         Input CSV file (r,s columns)
  --out <path>        Output JSON report (default: stdout)
  --lmax <N>          Maximum spherical harmonic degree (default: 12)
  --warp <type>       Warp function: xyz3, hopf4, hadamard4 (default: hopf4)
  --sample <N>        Max signatures to process (default: all)
  --curve <name>      Curve: secp256k1, p256 (default: secp256k1)
  --help, -h          Show this help

Input CSV Format:
  r,s
  0x1234...,0x5678...

Hypotheses Tested:
  H7: SH leakage uniformity - leakage should be ≈ 0 for random sigs
  H8: Degree power decay - C_l should decrease with l for random
  H9: Warp independence - all warps should agree on randomness
  H10: Dipole stability - axis shouldn't drift across cohorts
  H11: Singularity sparsity - no concentrated hotspots for random

Output: JSON report with verdicts and numeric scores
`);
  process.exit(0);
}

function parseArgs(argv) {
  const args = {
    in: null,
    out: null,
    lmax: 12,
    warp: 'hopf4',
    sample: Infinity,
    curve: 'secp256k1'
  };

  for (let i = 2; i < argv.length; i++) {
    const k = argv[i];
    if (k === '--help' || k === '-h') helpExit();
    else if (k === '--in') args.in = argv[++i];
    else if (k === '--out') args.out = argv[++i];
    else if (k === '--lmax') args.lmax = parseInt(argv[++i], 10);
    else if (k === '--warp') args.warp = argv[++i];
    else if (k === '--sample') args.sample = parseInt(argv[++i], 10);
    else if (k === '--curve') args.curve = argv[++i];
    else {
      console.error(`Unknown argument: ${k}`);
      process.exit(1);
    }
  }

  if (!args.in) {
    console.error('Error: --in <file.csv> required');
    helpExit();
  }

  return args;
}

// ================================
// Spherical Harmonics Math
// ================================

function factorial(n) {
  let result = 1;
  for (let i = 2; i <= n; i++) result *= i;
  return result;
}

function factorialRatio(l, m) {
  // (l-m)! / (l+m)!
  if (m > l) return 0;
  let num = 1, den = 1;
  for (let k = 1; k <= m; k++) {
    num *= (l - k + 1);
    den *= (l + k);
  }
  return num / den;
}

// Associated Legendre polynomial P_l^m(x) via recurrence
function associatedLegendre(l, m, x) {
  if (m > l) return 0;
  x = Math.max(-1, Math.min(1, x)); // Clamp to [-1, 1]

  // Base case: P_m^m(x)
  let p_mm = 1.0;
  if (m > 0) {
    const somx2 = Math.sqrt(Math.max(0, (1 - x) * (1 + x)));
    let fact = 1.0;
    for (let i = 1; i <= m; i++) {
      p_mm *= -fact * somx2;
      fact += 2.0;
    }
  }

  if (l === m) return p_mm;

  // Case: P_{m+1}^m(x)
  let p_mp1 = x * (2 * m + 1) * p_mm;
  if (l === m + 1) return p_mp1;

  // Recurrence
  let p_ll = 0.0;
  for (let ll = m + 2; ll <= l; ll++) {
    p_ll = ((2 * ll - 1) * x * p_mp1 - (ll + m - 1) * p_mm) / (ll - m);
    p_mm = p_mp1;
    p_mp1 = p_ll;
  }

  return p_ll;
}

// Real spherical harmonic Y_l^m(θ, φ)
function sphericalHarmonicReal(l, m, theta, phi) {
  const absM = Math.abs(m);
  const k_lm = Math.sqrt(((2 * l + 1) / (4 * Math.PI)) * factorialRatio(l, absM));
  const p_lm = associatedLegendre(l, absM, Math.cos(theta));

  if (m > 0) return SQRT_2 * k_lm * p_lm * Math.cos(absM * phi);
  if (m < 0) return SQRT_2 * k_lm * p_lm * Math.sin(absM * phi);
  return k_lm * p_lm;
}

// Cartesian to spherical (θ, φ)
function cartesianToSpherical(x, y, z) {
  const r = Math.hypot(x, y, z);
  if (r < 1e-12) return [0, 0];

  const theta = Math.acos(Math.max(-1, Math.min(1, z / r)));
  let phi = Math.atan2(y, x);
  if (phi < 0) phi += TAU;

  return [theta, phi];
}

// Normalize 3D vector
function normalize3(x, y, z) {
  const r = Math.hypot(x, y, z);
  return r < 1e-12 ? null : [x / r, y / r, z / r];
}

// ================================
// Byte-to-Sphere Warps
// ================================

function hexToBytes(hex) {
  const s = hex.startsWith('0x') ? hex.slice(2) : hex;
  const out = new Uint8Array(s.length / 2);
  for (let i = 0; i < out.length; i++) {
    out[i] = parseInt(s.slice(2 * i, 2 * i + 2), 16);
  }
  return out;
}

// xyz3 warp: 3 bytes → (x,y,z) → normalize
function warpXyz3(bytes) {
  const dirs = [];
  const len = bytes.length - (bytes.length % 3);

  for (let i = 0; i < len; i += 3) {
    const x = (bytes[i] / 255) * 2 - 1;
    const y = (bytes[i + 1] / 255) * 2 - 1;
    const z = (bytes[i + 2] / 255) * 2 - 1;

    const v = normalize3(x, y, z);
    if (v) dirs.push(cartesianToSpherical(...v));
  }

  return dirs;
}

// hopf4 warp: 4 bytes → S³ → Hopf map → S²
function warpHopf4(bytes) {
  const dirs = [];
  const len = bytes.length - (bytes.length % 4);

  for (let i = 0; i < len; i += 4) {
    const ar = (bytes[i] / 255) * 2 - 1;
    const ai = (bytes[i + 1] / 255) * 2 - 1;
    const br = (bytes[i + 2] / 255) * 2 - 1;
    const bi = (bytes[i + 3] / 255) * 2 - 1;

    const ab_r = ar * br + ai * bi;
    const ab_i = ai * br - ar * bi;
    const na = ar * ar + ai * ai;
    const nb = br * br + bi * bi;
    const denom = na + nb || 1e-12;

    const x = (2 * ab_r) / denom;
    const y = (2 * ab_i) / denom;
    const z = (na - nb) / denom;

    const v = normalize3(x, y, z);
    if (v) dirs.push(cartesianToSpherical(...v));
  }

  return dirs;
}

// hadamard4 warp: 4 bytes → WHT → S³ → Hopf → S²
function warpHadamard4(bytes) {
  const dirs = [];
  const len = bytes.length - (bytes.length % 4);

  for (let i = 0; i < len; i += 4) {
    const t0 = (bytes[i] / 255) * 2 - 1;
    const t1 = (bytes[i + 1] / 255) * 2 - 1;
    const t2 = (bytes[i + 2] / 255) * 2 - 1;
    const t3 = (bytes[i + 3] / 255) * 2 - 1;

    // H4 transform
    const a = (t0 + t1 + t2 + t3) * 0.5;
    const b = (t0 - t1 + t2 - t3) * 0.5;
    const c = (t0 + t1 - t2 - t3) * 0.5;
    const d = (t0 - t1 - t2 + t3) * 0.5;

    // Hopf map
    const ar = a, ai = b, br = c, bi = d;
    const ab_r = ar * br + ai * bi;
    const ab_i = ai * br - ar * bi;
    const na = ar * ar + ai * ai;
    const nb = br * br + bi * bi;
    const denom = na + nb || 1e-12;

    const x = (2 * ab_r) / denom;
    const y = (2 * ab_i) / denom;
    const z = (na - nb) / denom;

    const v = normalize3(x, y, z);
    if (v) dirs.push(cartesianToSpherical(...v));
  }

  return dirs;
}

function applyWarp(bytes, warp) {
  if (warp === 'xyz3') return warpXyz3(bytes);
  if (warp === 'hadamard4') return warpHadamard4(bytes);
  return warpHopf4(bytes); // default
}

// ================================
// Spherical Harmonics Analysis
// ================================

function coefficientIndex(l, m) {
  return l * l + l + m;
}

function estimateCoefficients(directions, lmax) {
  const nCoeffs = (lmax + 1) * (lmax + 1);
  const coeffs = new Array(nCoeffs).fill(0);

  if (directions.length === 0) return coeffs;

  const n = directions.length;

  for (const [theta, phi] of directions) {
    for (let l = 0; l <= lmax; l++) {
      for (let m = -l; m <= l; m++) {
        const idx = coefficientIndex(l, m);
        coeffs[idx] += sphericalHarmonicReal(l, m, theta, phi);
      }
    }
  }

  return coeffs.map(c => c / n);
}

function degreePowers(coeffs, lmax) {
  const powers = new Array(lmax + 1).fill(0);

  for (let l = 0; l <= lmax; l++) {
    let sum = 0;
    for (let m = -l; m <= l; m++) {
      const idx = coefficientIndex(l, m);
      if (idx < coeffs.length) {
        sum += coeffs[idx] ** 2;
      }
    }
    powers[l] = sum / (2 * l + 1);
  }

  return powers;
}

function leakageScore(powers, nSamples) {
  if (powers.length === 0 || nSamples === 0) return 0;

  const noise = 1 / (4 * Math.PI * nSamples);
  const total = powers.reduce((a, b) => a + b, 0) || 1;

  let leakNum = 0;
  for (let l = 1; l < powers.length; l++) {
    leakNum += Math.max(0, powers[l] - noise);
  }

  return Math.max(0, Math.min(1, leakNum / total));
}

function degreeEntropy(powers, startL = 1) {
  const slice = powers.slice(startL);
  const total = slice.reduce((a, b) => a + b, 0) || 1;

  let entropy = 0;
  for (const c of slice) {
    if (c > 0) {
      const p = c / total;
      entropy -= p * Math.log(p);
    }
  }

  return entropy;
}

function dipoleAxis(coeffs) {
  const idx_10 = coefficientIndex(1, 0);
  const idx_11 = coefficientIndex(1, 1);
  const idx_1m1 = coefficientIndex(1, -1);

  const a10 = coeffs[idx_10] || 0;
  const a11 = coeffs[idx_11] || 0;
  const a1m1 = coeffs[idx_1m1] || 0;

  const v = normalize3(a11, a1m1, a10);
  return v ? cartesianToSpherical(...v) : [0, 0];
}

// ================================
// Statistical Tests
// ================================

function chiSquaredTest(observed, expected) {
  let chi2 = 0;
  for (let i = 0; i < observed.length; i++) {
    const e = expected[i] || 1e-12;
    chi2 += ((observed[i] - e) ** 2) / e;
  }
  // Degrees of freedom = observed.length - 1
  // For simplicity, return chi2 statistic (higher = more anisotropic)
  return chi2;
}

function mean(arr) {
  return arr.reduce((a, b) => a + b, 0) / (arr.length || 1);
}

function variance(arr) {
  const m = mean(arr);
  return arr.reduce((acc, x) => acc + (x - m) ** 2, 0) / (arr.length || 1);
}

// ================================
// Hypothesis Tests
// ================================

function testH7_LeakageUniformity(signatures, lmax, warp) {
  // H7: SH leakage should be near 0 for random signatures
  const leakages = signatures.map(sig => {
    const rBytes = hexToBytes(sig.r);
    const sBytes = hexToBytes(sig.s);
    const allBytes = new Uint8Array(rBytes.length + sBytes.length);
    allBytes.set(rBytes, 0);
    allBytes.set(sBytes, rBytes.length);

    const dirs = applyWarp(allBytes, warp);
    if (dirs.length === 0) return 0;

    const coeffs = estimateCoefficients(dirs, lmax);
    const powers = degreePowers(coeffs, lmax);
    return leakageScore(powers, dirs.length);
  });

  const avgLeakage = mean(leakages);
  const varLeakage = variance(leakages);

  // Verdict: PASS if avg leakage < 0.05, FAIL otherwise
  const verdict = avgLeakage < 0.05 ? 'PASS' : 'FAIL';

  return {
    hypothesis: 'H7: SH Leakage Uniformity',
    description: 'Leakage score should be ≈0 for cryptographically random signatures',
    avg_leakage: avgLeakage,
    var_leakage: varLeakage,
    threshold: 0.05,
    verdict,
    interpretation: verdict === 'PASS'
      ? 'No significant spherical harmonic structure detected (expected for random)'
      : 'High leakage detected - potential RNG vulnerability'
  };
}

function testH8_DegreePowerDecay(signatures, lmax, warp) {
  // H8: Per-degree power should decay with l for random
  const allPowers = [];

  for (const sig of signatures) {
    const rBytes = hexToBytes(sig.r);
    const sBytes = hexToBytes(sig.s);
    const allBytes = new Uint8Array(rBytes.length + sBytes.length);
    allBytes.set(rBytes, 0);
    allBytes.set(sBytes, rBytes.length);

    const dirs = applyWarp(allBytes, warp);
    if (dirs.length === 0) continue;

    const coeffs = estimateCoefficients(dirs, lmax);
    const powers = degreePowers(coeffs, lmax);
    allPowers.push(powers);
  }

  // Average powers across all signatures
  const avgPowers = new Array(lmax + 1).fill(0);
  for (const powers of allPowers) {
    for (let l = 0; l <= lmax; l++) {
      avgPowers[l] += powers[l] / allPowers.length;
    }
  }

  // Check if power generally decreases (ratio of high-l to low-l)
  const lowLPower = mean(avgPowers.slice(1, 4)); // l=1,2,3
  const highLPower = mean(avgPowers.slice(lmax - 3, lmax + 1)); // last 3 degrees

  const ratio = highLPower / (lowLPower || 1e-12);
  const verdict = ratio < 1.5 ? 'PASS' : 'FAIL'; // High-l shouldn't dominate

  return {
    hypothesis: 'H8: Degree Power Decay',
    description: 'High-degree power should not dominate low-degree for random',
    avg_powers: avgPowers,
    low_l_power: lowLPower,
    high_l_power: highLPower,
    ratio,
    threshold: 1.5,
    verdict,
    interpretation: verdict === 'PASS'
      ? 'Power distribution consistent with random (no anomalous high-degree structure)'
      : 'Anomalous high-degree power detected - possible structured bias'
  };
}

function testH9_WarpSensitivity(signatures, lmax) {
  // H9: All warps should agree on randomness
  const warps = ['xyz3', 'hopf4', 'hadamard4'];
  const results = {};

  for (const warp of warps) {
    const leakages = signatures.slice(0, Math.min(100, signatures.length)).map(sig => {
      const rBytes = hexToBytes(sig.r);
      const sBytes = hexToBytes(sig.s);
      const allBytes = new Uint8Array(rBytes.length + sBytes.length);
      allBytes.set(rBytes, 0);
      allBytes.set(sBytes, rBytes.length);

      const dirs = applyWarp(allBytes, warp);
      if (dirs.length === 0) return 0;

      const coeffs = estimateCoefficients(dirs, lmax);
      const powers = degreePowers(coeffs, lmax);
      return leakageScore(powers, dirs.length);
    });

    results[warp] = mean(leakages);
  }

  // All warps should agree (variance should be low)
  const scores = Object.values(results);
  const varAcrossWarps = variance(scores);

  const verdict = varAcrossWarps < 0.01 ? 'PASS' : 'FAIL';

  return {
    hypothesis: 'H9: Warp Independence',
    description: 'All warp functions should agree on randomness',
    warp_scores: results,
    variance: varAcrossWarps,
    threshold: 0.01,
    verdict,
    interpretation: verdict === 'PASS'
      ? 'All warps agree - robust detection'
      : 'Warps disagree - warp-dependent artifact detected'
  };
}

function testH10_DipoleStability(signatures, lmax, warp) {
  // H10: Dipole axis shouldn't drift significantly for random
  const axes = [];

  for (const sig of signatures.slice(0, Math.min(200, signatures.length))) {
    const rBytes = hexToBytes(sig.r);
    const sBytes = hexToBytes(sig.s);
    const allBytes = new Uint8Array(rBytes.length + sBytes.length);
    allBytes.set(rBytes, 0);
    allBytes.set(sBytes, rBytes.length);

    const dirs = applyWarp(allBytes, warp);
    if (dirs.length === 0) continue;

    const coeffs = estimateCoefficients(dirs, 1); // Only need l=1
    axes.push(dipoleAxis(coeffs));
  }

  // Measure angular variance
  const thetas = axes.map(a => a[0]);
  const phis = axes.map(a => a[1]);

  const thetaVar = variance(thetas);
  const phiVar = variance(phis);

  const verdict = (thetaVar + phiVar) > 0.5 ? 'PASS' : 'FAIL'; // High variance = random

  return {
    hypothesis: 'H10: Dipole Axis Stability',
    description: 'Dipole axis should wander randomly for unbiased signatures',
    theta_variance: thetaVar,
    phi_variance: phiVar,
    combined_variance: thetaVar + phiVar,
    threshold: 0.5,
    verdict,
    interpretation: verdict === 'PASS'
      ? 'Dipole axis wanders randomly (expected for random)'
      : 'Dipole axis is stable - systematic bias detected'
  };
}

function testH11_SingularitySparsity(signatures, lmax, warp) {
  // H11: Should not have concentrated singularities for random
  let totalSingularities = 0;
  let maxContrast = 0;

  for (const sig of signatures.slice(0, Math.min(50, signatures.length))) {
    const rBytes = hexToBytes(sig.r);
    const sBytes = hexToBytes(sig.s);
    const allBytes = new Uint8Array(rBytes.length + sBytes.length);
    allBytes.set(rBytes, 0);
    allBytes.set(sBytes, rBytes.length);

    const dirs = applyWarp(allBytes, warp);
    if (dirs.length === 0) continue;

    const coeffs = estimateCoefficients(dirs, lmax);

    // Reconstruct on coarse grid
    const nTheta = 24;
    const nPhi = 48;
    const field = [];

    for (let it = 0; it < nTheta; it++) {
      const theta = (Math.PI * (it + 0.5)) / nTheta;
      for (let ip = 0; ip < nPhi; ip++) {
        const phi = (TAU * (ip + 0.5)) / nPhi;

        let f = 0;
        for (let l = 1; l <= lmax; l++) {
          for (let m = -l; m <= l; m++) {
            const idx = coefficientIndex(l, m);
            if (idx < coeffs.length) {
              f += coeffs[idx] * sphericalHarmonicReal(l, m, theta, phi);
            }
          }
        }
        field.push(Math.abs(f));
      }
    }

    const mags = field.slice().sort((a, b) => a - b);
    const median = mags[Math.floor(mags.length / 2)];

    // Count peaks above 2× median
    const peaks = field.filter(m => m > median * 2.0);
    totalSingularities += peaks.length;

    const max = Math.max(...field);
    if (max / (median + 1e-12) > maxContrast) {
      maxContrast = max / (median + 1e-12);
    }
  }

  const avgSingularities = totalSingularities / Math.min(50, signatures.length);

  const verdict = (avgSingularities < 5 && maxContrast < 3.0) ? 'PASS' : 'FAIL';

  return {
    hypothesis: 'H11: Singularity Sparsity',
    description: 'Random signatures should not have concentrated hotspots',
    avg_singularities: avgSingularities,
    max_contrast: maxContrast,
    singularity_threshold: 5,
    contrast_threshold: 3.0,
    verdict,
    interpretation: verdict === 'PASS'
      ? 'No significant hotspots detected (expected for random)'
      : 'Concentrated singularities detected - possible geometric vulnerability'
  };
}

// ================================
// Main Analysis
// ================================

async function loadSignatures(filepath, sampleLimit) {
  const signatures = [];
  const rl = readline.createInterface({
    input: fs.createReadStream(filepath),
    crlfDelay: Infinity
  });

  let isFirstLine = true;

  for await (const line of rl) {
    if (isFirstLine) {
      isFirstLine = false;
      continue; // Skip header
    }

    if (signatures.length >= sampleLimit) break;

    const parts = line.split(',');
    if (parts.length >= 2) {
      signatures.push({
        r: parts[0].trim(),
        s: parts[1].trim()
      });
    }
  }

  return signatures;
}

async function main() {
  const args = parseArgs(process.argv);

  console.error(`Loading signatures from ${args.in}...`);
  const signatures = await loadSignatures(args.in, args.sample);
  console.error(`Loaded ${signatures.length} signatures`);

  console.error(`Running spherical harmonics analysis (lmax=${args.lmax}, warp=${args.warp})...`);

  const report = {
    metadata: {
      tool: 'spherical_harmonics_probe.mjs',
      version: '1.0.0',
      timestamp: new Date().toISOString(),
      input_file: args.in,
      n_signatures: signatures.length,
      lmax: args.lmax,
      warp: args.warp,
      curve: args.curve
    },
    hypotheses: {
      H7: testH7_LeakageUniformity(signatures, args.lmax, args.warp),
      H8: testH8_DegreePowerDecay(signatures, args.lmax, args.warp),
      H9: testH9_WarpSensitivity(signatures, args.lmax),
      H10: testH10_DipoleStability(signatures, args.lmax, args.warp),
      H11: testH11_SingularitySparsity(signatures, args.lmax, args.warp)
    },
    summary: {}
  };

  // Summary
  const verdicts = Object.values(report.hypotheses).map(h => h.verdict);
  const passCount = verdicts.filter(v => v === 'PASS').length;
  const failCount = verdicts.filter(v => v === 'FAIL').length;

  report.summary = {
    total_tests: verdicts.length,
    passed: passCount,
    failed: failCount,
    overall_verdict: failCount === 0 ? 'PASS' : 'FAIL',
    conclusion: failCount === 0
      ? 'No spherical harmonic anomalies detected. Signatures appear cryptographically random.'
      : `${failCount} test(s) failed. Potential geometric vulnerability detected.`
  };

  const output = JSON.stringify(report, null, 2);

  if (args.out) {
    fs.writeFileSync(args.out, output);
    console.error(`Report written to ${args.out}`);
  } else {
    console.log(output);
  }

  process.exit(failCount === 0 ? 0 : 1);
}

main().catch(err => {
  console.error('Fatal error:', err);
  process.exit(1);
});
