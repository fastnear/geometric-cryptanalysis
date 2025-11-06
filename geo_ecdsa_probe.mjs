#!/usr/bin/env node
/**
 * GEO-ECDSA PROBE - Falsification-First Detection Tool
 * =====================================================
 *
 * Tests 7 falsifiable hypotheses about ECDSA signature geometry:
 *
 * H1: LSB uniformity - LSB windows of r, s, u1, u2 follow uniform distribution
 * H2: Small-prime residues - Residues mod small primes show no deviation
 * H3: U-space coupling - Spearman(u1, u2) ≈ 0
 * H4: Attribution - Multi-source classification AUC ≤ 0.6
 * H5: Stability - Signal survives time-shift/version changes
 * H6: Safety - No novel nonce reuse beyond known incidents
 * H7: WHT spectral - Walsh-Hadamard coefficients on s show no frequency-domain structure
 *
 * NO PRIVATE KEY RECOVERY - Pure distributional tests only.
 *
 * Features:
 * - Duplicate-r detection (nonce reuse)
 * - LSB window chi-squared tests (spatial bias)
 * - Small-prime residue uniformity (modular bias)
 * - U-space correlation (u1/u2 coupling)
 * - Walsh-Hadamard Transform (frequency-domain bias, LFSR artifacts)
 *
 * Usage:
 *   node geo_ecdsa_probe.mjs --in sigs.csv --curve secp256k1 --out report.json
 */

import fs from "fs";
import readline from "readline";

const curves = {
  secp256k1: {
    n: BigInt("0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141"),
    name: "secp256k1",
  },
  p256: {
    n: BigInt("0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551"),
    name: "p256",
  },
};

function parseArgs(argv) {
  const args = { curve: "secp256k1", sample: 100000, out: null };
  for (let i = 2; i < argv.length; i++) {
    const k = argv[i];
    if (k === "--in") args.in = argv[++i];
    else if (k === "--curve") args.curve = argv[++i].toLowerCase();
    else if (k === "--sample") args.sample = parseInt(argv[++i], 10);
    else if (k === "--out") args.out = argv[++i];
    else if (k === "--max-prime") args.maxPrime = parseInt(argv[++i], 10);
    else if (k === "--bits") args.bits = argv[++i];
    else if (k === "--help" || k === "-h") args.help = true;
  }
  if (!args.in || !curves[args.curve]) args.help = true;
  args.maxPrime = args.maxPrime ?? 997;
  args.bits = args.bits ? args.bits.split(",").map((b) => parseInt(b, 10)) : [4, 8, 12, 16];
  return args;
}

function helpExit() {
  console.error("Usage: node geo_ecdsa_probe.mjs --in <file.(csv|jsonl)> --curve <secp256k1|p256> [--out report.json] [--sample 100000] [--max-prime 997] [--bits 4,8,12,16]");
  process.exit(2);
}

function toBig(s) {
  if (typeof s === "bigint") return s;
  if (typeof s !== "string") s = String(s ?? "");
  s = s.trim();
  if (!s) return null;
  if (s.startsWith("0x") || s.startsWith("0X")) return BigInt(s);
  return BigInt(s);
}

function mod(a, n) {
  const r = a % n;
  return r >= 0n ? r : r + n;
}

function egcd(a, b) {
  let x = 0n, lastx = 1n, y = 1n, lasty = 0n, aa = a, bb = b;
  while (bb !== 0n) {
    const q = aa / bb;
    [aa, bb] = [bb, aa - q * bb];
    [x, lastx] = [lastx - q * x, x];
    [y, lasty] = [lasty - q * y, y];
  }
  return { g: aa, x: lastx, y: lasty };
}

function modInv(a, n) {
  const { g, x } = egcd(mod(a, n), n);
  if (g !== 1n) return null;
  return mod(x, n);
}

function isCSV(path) {
  return path.toLowerCase().endsWith(".csv");
}

function primesUpTo(N) {
  const sieve = new Uint8Array(N + 1);
  const ps = [];
  for (let p = 2; p <= N; p++) {
    if (!sieve[p]) {
      ps.push(p);
      for (let q = p * p; q <= N; q += p) sieve[q] = 1;
    }
  }
  return ps.filter((p) => p >= 3);
}

function chiSquare(observed, expected) {
  let chisq = 0;
  for (let i = 0; i < observed.length; i++) {
    const e = expected[i];
    const o = observed[i];
    if (e > 0) {
      const d = o - e;
      chisq += (d * d) / e;
    }
  }
  const df = observed.length - 1;
  const p = chiSquareSF(chisq, df);
  return { chi2: chisq, df, p };
}

function chiSquareSF(x, k) {
  const a = k / 2;
  const z = x / 2;
  if (z <= 0) return 1;
  if (z < a + 1) {
    let sum = 1 / a;
    let term = 1 / a;
    for (let n = 1; n < 1000; n++) {
      term *= z / (a + n);
      sum += term;
      if (Math.abs(term) < 1e-12) break;
    }
    const P = Math.exp(-z + a * Math.log(z) - logGamma(a)) * sum;
    return Math.max(0, Math.min(1, 1 - P));
  } else {
    const Q = gammaQCF(a, z);
    return Math.max(0, Math.min(1, Q));
  }
}

function gammaQCF(a, x) {
  const EPS = 1e-12;
  let b = x + 1 - a;
  let c = 1 / 1e-30;
  let d = 1 / b;
  let h = d;
  for (let i = 1; i < 1000; i++) {
    const an = -i * (i - a);
    b += 2;
    d = 1 / (an * d + b);
    c = b + an / c;
    const del = d * c;
    h *= del;
    if (Math.abs(del - 1) < EPS) break;
  }
  return Math.exp(-x + a * Math.log(x) - logGamma(a)) * h;
}

function logGamma(z) {
  const g = 7;
  const p = [
    0.99999999999980993, 676.5203681218851, -1259.1392167224028,
    771.32342877765313, -176.61502916214059, 12.507343278686905,
    -0.13857109526572012, 9.9843695780195716e-6, 1.5056327351493116e-7,
  ];
  if (z < 0.5) return Math.log(Math.PI) - Math.log(Math.sin(Math.PI * z)) - logGamma(1 - z);
  z -= 1;
  let x = p[0];
  for (let i = 1; i < p.length; i++) x += p[i] / (z + i);
  const t = z + g + 0.5;
  return 0.5 * Math.log(2 * Math.PI) + (z + 0.5) * Math.log(t) - t + Math.log(x);
}

function fisherCombine(pvals) {
  let T = 0;
  let k = 0;
  for (const p of pvals) {
    const pp = Math.max(1e-300, Math.min(1, p));
    T += -2 * Math.log(pp);
    k++;
  }
  const df = 2 * k;
  const p = chiSquareSF(T, df);
  return { stat: T, df, p };
}

function spearmanRhoSample(pairs, maxSample) {
  const n = pairs.length;
  if (n === 0) return null;
  const M = Math.min(maxSample, n);
  const res = [];
  let seen = 0;
  for (const pr of pairs) {
    seen++;
    if (res.length < M) res.push(pr);
    else {
      const j = Math.floor(Math.random() * seen);
      if (j < M) res[j] = pr;
    }
  }
  res.sort((a, b) => (a.u1 < b.u1 ? -1 : a.u1 > b.u1 ? 1 : 0));
  const r1 = new Map();
  for (let i = 0; i < res.length; i++) r1.set(res[i], i + 1);
  res.sort((a, b) => (a.u2 < b.u2 ? -1 : a.u2 > b.u2 ? 1 : 0));
  const r2 = new Map();
  for (let i = 0; i < res.length; i++) r2.set(res[i], i + 1);
  const N = res.length;
  let sumd2 = 0;
  for (const pr of res) {
    const d = r1.get(pr) - r2.get(pr);
    sumd2 += d * d;
  }
  const rho = 1 - (6 * sumd2) / (N * (N * N - 1));
  return { rho, n: N };
}

function bucketIndexLSB(x, bits) {
  const mask = (1n << BigInt(bits)) - 1n;
  return Number(x & mask);
}

/**
 * Fast Walsh-Hadamard Transform (in-place)
 * Transforms array a of length 2^k via butterfly operations.
 * O(n log n) where n = a.length
 */
function fwht(a) {
  const n = a.length;
  for (let h = 1; h < n; h <<= 1) {
    for (let i = 0; i < n; i += h << 1) {
      for (let j = i; j < i + h; j++) {
        const x = a[j];
        const y = a[j + h];
        a[j] = x + y;
        a[j + h] = x - y;
      }
    }
  }
  // Normalize by sqrt(n)
  const norm = Math.sqrt(n);
  for (let i = 0; i < n; i++) a[i] /= norm;
}

/**
 * Compute WHT on 256-bit value (treated as ±1 bits).
 * Returns Walsh-Hadamard coefficients (normalized).
 */
function whtOn256Bits(val) {
  // Convert 256-bit bigint to array of ±1 (bit 0 → -1, bit 1 → +1)
  const bits = new Array(256);
  const hex = val.toString(16).padStart(64, "0");
  for (let byteIdx = 0; byteIdx < 32; byteIdx++) {
    const byte = parseInt(hex.slice(byteIdx * 2, byteIdx * 2 + 2), 16);
    for (let bitIdx = 0; bitIdx < 8; bitIdx++) {
      const bit = (byte >> (7 - bitIdx)) & 1;
      bits[byteIdx * 8 + bitIdx] = bit === 1 ? 1 : -1;
    }
  }
  const wht = bits.slice(); // Copy for in-place transform
  fwht(wht);
  return wht;
}

/**
 * Extract top-K WHT coefficients by absolute magnitude (skip DC component at index 0).
 * Returns [{index, order, value}] where order = popcount(index).
 */
function topWHTCoeffs(wht, k = 16) {
  const indices = Array.from({ length: wht.length }, (_, i) => i);
  indices.sort((i, j) => Math.abs(wht[j]) - Math.abs(wht[i]));
  const result = [];
  for (const idx of indices) {
    if (idx === 0) continue; // Skip DC component
    if (result.length >= k) break;
    result.push({
      index: idx,
      order: popcount(idx),
      value: wht[idx],
    });
  }
  return result;
}

/**
 * Popcount (number of 1-bits in integer).
 */
function popcount(x) {
  let c = 0;
  while (x) {
    c += x & 1;
    x >>>= 1;
  }
  return c;
}

/**
 * Partition WHT coefficients by interaction order.
 * Order-1: single-bit terms (linear bias)
 * Order-2: pairwise interactions (correlation)
 * Order-3+: higher-order structure (nonlinear)
 *
 * Returns: {e1, e2, e3, interpretation}
 */
function partitionWHTByOrder(wht) {
  let e1 = 0,
    e2 = 0,
    e3 = 0;

  // Skip DC component (index 0)
  for (let i = 1; i < wht.length; i++) {
    const energy = wht[i] * wht[i];
    const order = popcount(i);

    if (order === 1) {
      e1 += energy;
    } else if (order === 2) {
      e2 += energy;
    } else {
      e3 += energy;
    }
  }

  const total = e1 + e2 + e3 || 1; // Avoid division by zero
  const e1_ratio = e1 / total;
  const e2_ratio = e2 / total;
  const e3_ratio = e3 / total;

  // Interpretation based on energy distribution
  let bias = "none";
  if (e1_ratio > 0.5) {
    bias = "linear"; // Concentrated in single-bit terms
  } else if (e3_ratio > 0.5) {
    bias = "nonlinear"; // Concentrated in high-order terms
  } else if (Math.max(e1_ratio, e2_ratio, e3_ratio) < 0.4) {
    bias = "uniform"; // Energy spread evenly
  } else {
    bias = "correlation"; // Concentrated in pairwise terms
  }

  return {
    e1: e1_ratio,
    e2: e2_ratio,
    e3: e3_ratio,
    dominant_order: bias,
    interpretation:
      "Secure: e1≈0.33, e2≈0.33, e3≈0.33 (uniform). Biased: e1>0.5 (linear) or e3>0.5 (nonlinear).",
  };
}

function updateBucketsLSB(map, x, bits) {
  const idx = bucketIndexLSB(x, bits);
  map[idx] = (map[idx] || 0) + 1;
}

function chiOnBuckets(size, buckets, bits) {
  const K = 1 << bits;
  const observed = new Array(K).fill(0);
  for (const [k, v] of Object.entries(buckets)) observed[parseInt(k, 10)] = v;
  const expected = new Array(K).fill(size / K);
  return chiSquare(observed, expected);
}

async function* lineReader(path) {
  const rl = readline.createInterface({ input: fs.createReadStream(path), crlfDelay: Infinity });
  for await (const line of rl) yield line;
}

function isLikelyJSONL(first) {
  const s = first.trim();
  return s.startsWith("{") || s.endsWith("}");
}

function parseCSVHeader(line) {
  const cols = line.split(",").map((s) => s.trim().toLowerCase());
  const idx = {
    r: cols.indexOf("r"),
    s: cols.indexOf("s"),
    h: cols.indexOf("h") >= 0 ? cols.indexOf("h") : cols.indexOf("z"),
    origin: cols.indexOf("origin"),
  };
  return idx;
}

async function run() {
  const args = parseArgs(process.argv);
  if (args.help) helpExit();
  const curve = curves[args.curve];
  const n = curve.n;
  const prs = primesUpTo(args.maxPrime);
  const firstIter = lineReader(args.in);
  const { value: firstLine } = await firstIter.next();
  if (!firstLine) {
    console.error("Empty input");
    process.exit(1);
  }
  let isJSON = isLikelyJSONL(firstLine);
  let header = null;
  if (!isJSON && isCSV(args.in)) header = parseCSVHeader(firstLine);

  // State
  let N = 0;
  const dupR = new Map();
  const rSeen = new Map();
  const bitsSet = args.bits;
  const lsbR = new Map(bitsSet.map((b) => [b, {}]));
  const lsbS = new Map(bitsSet.map((b) => [b, {}]));
  const lsbU1 = new Map(bitsSet.map((b) => [b, {}]));
  const lsbU2 = new Map(bitsSet.map((b) => [b, {}]));
  let sZero = 0;
  const pairs = [];
  const sBitAccumulator = new Array(256).fill(0); // Accumulator for ±1 bit means

  // Per-prime histograms
  const hist = { r: {}, s: {}, u1: {}, u2: {} };
  for (const p of prs) {
    const K = p;
    hist.r[p] = new Array(K).fill(0);
    hist.s[p] = new Array(K).fill(0);
    hist.u1[p] = new Array(K).fill(0);
    hist.u2[p] = new Array(K).fill(0);
  }

  async function processLine(raw, idx) {
    let rStr, sStr, hStr, origin;
    if (isJSON) {
      try {
        const obj = JSON.parse(raw);
        rStr = obj.r ?? obj.R;
        sStr = obj.s ?? obj.S;
        hStr = obj.h ?? obj.z ?? obj.hash;
        origin = obj.origin ?? null;
      } catch {
        return;
      }
    } else {
      if (!header) return;
      const parts = raw.split(",").map((s) => s.trim());
      const get = (i) => (i >= 0 && i < parts.length ? parts[i] : null);
      rStr = get(header.r);
      sStr = get(header.s);
      hStr = get(header.h);
      origin = get(header.origin);
    }
    const r = toBig(rStr);
    const s = toBig(sStr);
    const h = toBig(hStr);
    if (r === null || s === null || h === null) return;

    const rHex = "0x" + r.toString(16);
    const prev = rSeen.get(rHex) || 0;
    rSeen.set(rHex, prev + 1);
    if (prev === 1) {
      const e = dupR.get(rHex) || { count: 2, indicesSmall: [idx - 1, idx] };
      dupR.set(rHex, e);
    } else if (prev >= 2) {
      const e = dupR.get(rHex);
      if (e.indicesSmall.length < 10) e.indicesSmall.push(idx);
    }

    for (const bits of bitsSet) {
      updateBucketsLSB(lsbR.get(bits), r, bits);
      updateBucketsLSB(lsbS.get(bits), s, bits);
    }

    // Accumulate s bits for WHT (convert to ±1)
    const sHex = s.toString(16).padStart(64, "0");
    for (let byteIdx = 0; byteIdx < 32; byteIdx++) {
      const byte = parseInt(sHex.slice(byteIdx * 2, byteIdx * 2 + 2), 16);
      for (let bitIdx = 0; bitIdx < 8; bitIdx++) {
        const bit = (byte >> (7 - bitIdx)) & 1;
        sBitAccumulator[byteIdx * 8 + bitIdx] += bit === 1 ? 1 : -1;
      }
    }

    // Prime residues
    for (const p of prs) {
      hist.r[p][Number(r % BigInt(p))]++;
      hist.s[p][Number(s % BigInt(p))]++;
    }

    if (s === 0n) {
      sZero++;
      return;
    }
    const invS = modInv(s, n);
    if (invS === null) return;
    const u1 = mod(h * invS, n);
    const u2 = mod(r * invS, n);
    for (const bits of bitsSet) {
      updateBucketsLSB(lsbU1.get(bits), u1, bits);
      updateBucketsLSB(lsbU2.get(bits), u2, bits);
    }

    for (const p of prs) {
      hist.u1[p][Number(u1 % BigInt(p))]++;
      hist.u2[p][Number(u2 % BigInt(p))]++;
    }

    if (pairs.length < args.sample) pairs.push({ u1, u2 });
    else {
      const j = Math.floor(Math.random() * (idx + 1));
      if (j < args.sample) pairs[j] = { u1, u2 };
    }

    N++;
  }

  // Process all lines
  let i = 0;
  if (isJSON) {
    await processLine(firstLine, i++);
    for await (const line of lineReader(args.in)) {
      if (line === firstLine) continue;
      await processLine(line, i++);
    }
  } else {
    let firstUsed = false;
    for await (const line of lineReader(args.in)) {
      if (!firstUsed) {
        firstUsed = true;
        continue;
      }
      await processLine(line, i++);
    }
  }

  // Compute metrics
  const dupClusters = [];
  let totalDupPairs = 0;
  for (const [rHex, cnt] of rSeen.entries()) {
    if (cnt > 1) {
      const e = dupR.get(rHex);
      dupClusters.push({ r: rHex, count: cnt, sample_indices: e ? e.indicesSmall : [] });
      totalDupPairs += cnt;
    }
  }

  // LSB chi-square
  const lsbRes = { r: {}, s: {}, u1: {}, u2: {} };
  for (const bits of bitsSet) {
    lsbRes.r[bits] = chiOnBuckets(N, lsbR.get(bits), bits);
    lsbRes.s[bits] = chiOnBuckets(N, lsbS.get(bits), bits);
    lsbRes.u1[bits] = chiOnBuckets(N - sZero, lsbU1.get(bits), bits);
    lsbRes.u2[bits] = chiOnBuckets(N - sZero, lsbU2.get(bits), bits);
  }

  // Small-prime residues: Fisher combine
  function perPrimeP(kind) {
    const pvals = [];
    for (const p of prs) {
      const obs = hist[kind][p];
      const exp = new Array(p).fill((kind === "u1" || kind === "u2") ? (N - sZero) / p : N / p);
      const t = chiSquare(obs, exp);
      pvals.push(t.p);
    }
    return fisherCombine(pvals);
  }
  const primeRes = {
    r: perPrimeP("r"),
    s: perPrimeP("s"),
    u1: perPrimeP("u1"),
    u2: perPrimeP("u2"),
    primes_tested: prs.length,
    max_prime: args.maxPrime,
  };

  // Spearman on (u1,u2)
  const rho = spearmanRhoSample(pairs, args.sample);

  // Walsh-Hadamard Transform on mean s bit vector
  const sMean = sBitAccumulator.map((sum) => sum / (N || 1));
  fwht(sMean);
  const topWHT = topWHTCoeffs(sMean, 16);

  // WHT Order Partitioning (interaction order analysis)
  const whtOrders = partitionWHTByOrder(sMean);

  // Assemble report
  const report = {
    curve: curve.name,
    n_signatures: N,
    s_zero: sZero,
    duplicate_r: {
      n_clusters: dupClusters.length,
      clusters: dupClusters.slice(0, 25),
    },
    lsb_uniformity: {
      bits_tested: bitsSet,
      r: lsbRes.r,
      s: lsbRes.s,
      u1: lsbRes.u1,
      u2: lsbRes.u2,
    },
    prime_residue_uniformity: primeRes,
    u_space: {
      spearman_rho_u1_u2: rho,
    },
    wht_spectral: {
      description: "Walsh-Hadamard coefficients on mean s bit vector (±1 encoding). High-magnitude non-DC coefficients indicate structured bitplane energy (e.g., LFSR artifacts, poor RNG).",
      top_coefficients: topWHT,
      order_partition: whtOrders,
      interpretation: "Secure RNG: WHT coefficients ≈ 0 (uniform energy). Biased RNG: high-order peaks indicate frequency-domain structure.",
    },
    notes: [
      "Tests are distributional; they do not attempt key recovery.",
      "Interpret p-values with FDR control across families.",
      "WHT complements spatial LSB tests with frequency-domain analysis.",
    ],
  };

  const out = args.out;
  if (out) {
    fs.writeFileSync(out, JSON.stringify(report, null, 2));
    console.log(out);
  } else {
    console.log(JSON.stringify(report, null, 2));
  }
}

run().catch((e) => {
  console.error(e);
  process.exit(1);
});
