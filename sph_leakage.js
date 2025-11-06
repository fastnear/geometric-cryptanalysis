/* sph_leakage.js
   Spherical-harmonics leakage lens + singularity scan + null calibration.
   - Browser: window.SphLeakage
   - Node: module.exports
   Inputs: signatures = [{r:hex|Uint8Array, s:hex|Uint8Array}, ...]
*/

(function (global) {
  const TAU = Math.PI * 2;

  // --------------------------
  // Bytes & helpers
  // --------------------------
  function hexToBytes(hex) {
    const s = hex.startsWith('0x') ? hex.slice(2) : hex;
    const out = new Uint8Array(s.length >> 1);
    for (let i = 0; i < out.length; i++) out[i] = parseInt(s.slice(i << 1, (i << 1) + 2), 16);
    return out;
  }
  function norm3(x, y, z) {
    const n = Math.hypot(x, y, z);
    if (n === 0) return null;
    return [x / n, y / n, z / n];
  }
  function clamp01(x) { return x < 0 ? 0 : (x > 1 ? 1 : x); }

  // --------------------------
  // Warps to S^2
  // --------------------------
  // 3 bytes -> [-1,1]^3 -> normalize
  function warp_xyz3(bytes) {
    const dirs = [];
    const L = bytes.length - (bytes.length % 3);
    for (let i = 0; i < L; i += 3) {
      const x = (bytes[i] / 255) * 2 - 1;
      const y = (bytes[i + 1] / 255) * 2 - 1;
      const z = (bytes[i + 2] / 255) * 2 - 1;
      const v = norm3(x, y, z);
      if (v) dirs.push(v);
    }
    return dirs;
  }

  // Hopf: 4 bytes -> (a,b)∈C^2; map S^3 -> S^2
  function warp_hopf4(bytes) {
    const dirs = [];
    const L = bytes.length - (bytes.length % 4);
    for (let i = 0; i < L; i += 4) {
      const ar = (bytes[i] / 255) * 2 - 1,     ai = (bytes[i + 1] / 255) * 2 - 1;
      const br = (bytes[i + 2] / 255) * 2 - 1, bi = (bytes[i + 3] / 255) * 2 - 1;
      const ab_r = ar * br + ai * bi;
      const ab_i = ai * br - ar * bi;
      const na = ar * ar + ai * ai;
      const nb = br * br + bi * bi;
      const denom = na + nb || 1e-12;
      const x = (2 * ab_r) / denom, y = (2 * ab_i) / denom, z = (na - nb) / denom;
      const v = norm3(x, y, z);
      if (v) dirs.push(v);
    }
    return dirs;
  }

  // H4 pre-whiten (Walsh–Hadamard on 4 samples in [-1,1]) + Hopf
  function hadamard4(a, b, c, d) {
    const x0 = (a + b + c + d) * 0.5;
    const x1 = (a - b + c - d) * 0.5;
    const x2 = (a + b - c - d) * 0.5;
    const x3 = (a - b - c + d) * 0.5;
    return [x0, x1, x2, x3];
  }
  function warp_hadamard4_hopf(bytes) {
    const dirs = [];
    const L = bytes.length - (bytes.length % 4);
    for (let i = 0; i < L; i += 4) {
      const t0 = (bytes[i] / 255) * 2 - 1, t1 = (bytes[i + 1] / 255) * 2 - 1;
      const t2 = (bytes[i + 2] / 255) * 2 - 1, t3 = (bytes[i + 3] / 255) * 2 - 1;
      const [a, b, c, d] = hadamard4(t0, t1, t2, t3);
      const ar = a, ai = b, br = c, bi = d;
      const ab_r = ar * br + ai * bi, ab_i = ai * br - ar * bi;
      const na = ar * ar + ai * ai, nb = br * br + bi * bi;
      const denom = na + nb || 1e-12;
      const x = (2 * ab_r) / denom, y = (2 * ab_i) / denom, z = (na - nb) / denom;
      const v = norm3(x, y, z);
      if (v) dirs.push(v);
    }
    return dirs;
  }

  // Quaternion warp: 4 bytes -> (w,x,y,z)∈[-1,1]^4 -> normalize -> rotate ez
  // v' = q * (0,0,0,1) * q^{-1}
  function warp_quat4(bytes) {
    const dirs = [];
    const L = bytes.length - (bytes.length % 4);
    for (let i = 0; i < L; i += 4) {
      let w = (bytes[i] / 255) * 2 - 1;
      let x = (bytes[i + 1] / 255) * 2 - 1;
      let y = (bytes[i + 2] / 255) * 2 - 1;
      let z = (bytes[i + 3] / 255) * 2 - 1;
      const n = Math.hypot(w, x, y, z) || 1;
      w /= n; x /= n; y /= n; z /= n;
      // Rotate ez=(0,0,1): v' = q * (0,0,1) * q^{-1}
      const vx = 2 * (x * z + w * y);
      const vy = 2 * (y * z - w * x);
      const vz = 1 - 2 * (x * x + y * y);
      const v = norm3(vx, vy, vz);
      if (v) dirs.push(v);
    }
    return dirs;
  }

  function bytesToDirections(bytes, warp = 'hopf4') {
    if (warp === 'xyz3') return warp_xyz3(bytes);
    if (warp === 'hadamard4') return warp_hadamard4_hopf(bytes);
    if (warp === 'quat4') return warp_quat4(bytes);
    return warp_hopf4(bytes);
  }

  // --------------------------
  // Real spherical harmonics
  // --------------------------
  function facRatio(l, m) { // (l-m)!/(l+m)! as product to avoid overflow for small Lmax
    let num = 1, den = 1;
    for (let k = 1; k <= m; k++) { num *= (l - k + 1); den *= (l + k); }
    return num / den;
  }
  function P_lm(l, m, x) {
    if (m < 0 || m > l) return 0;
    let pmm = 1.0;
    if (m > 0) {
      const somx2 = Math.sqrt(Math.max(0, (1 - x) * (1 + x)));
      let fact = 1.0;
      for (let i = 1; i <= m; i++) { pmm *= -fact * somx2; fact += 2.0; }
    }
    if (l === m) return pmm;
    let pmmp1 = x * (2 * m + 1) * pmm;
    if (l === m + 1) return pmmp1;
    let pll = 0;
    for (let ll = m + 2; ll <= l; ll++) {
      pll = ((2 * ll - 1) * x * pmmp1 - (ll + m - 1) * pmm) / (ll - m);
      pmm = pmmp1; pmmp1 = pll;
    }
    return pll;
  }
  function Y_real(l, m, theta, phi) {
    const a = Math.abs(m), x = Math.cos(theta);
    const norm = Math.sqrt(((2 * l + 1) / (4 * Math.PI)) * facRatio(l, a));
    const P = P_lm(l, a, x);
    if (m > 0) return Math.SQRT2 * norm * P * Math.cos(a * phi);
    if (m < 0) return Math.SQRT2 * norm * P * Math.sin(a * phi);
    return norm * P;
  }
  function vecToAngles([x, y, z]) {
    const theta = Math.acos(Math.max(-1, Math.min(1, z)));
    let phi = Math.atan2(y, x); if (phi < 0) phi += TAU;
    return [theta, phi];
  }
  function coefficientIndex(l, m) { return l * l + l + m; } // 0..(Lmax+1)^2-1

  // --------------------------
  // Coefficients & power
  // --------------------------
  function estimateCoefficients(dirs, Lmax) {
    const M = (Lmax + 1) * (Lmax + 1);
    const a = new Float64Array(M);
    const N = dirs.length || 1;
    for (const v of dirs) {
      const [theta, phi] = vecToAngles(v);
      for (let l = 0; l <= Lmax; l++) {
        for (let m = -l; m <= l; m++) {
          a[coefficientIndex(l, m)] += Y_real(l, m, theta, phi);
        }
      }
    }
    for (let i = 0; i < a.length; i++) a[i] /= N;
    return a;
  }
  function degreePowers(a, Lmax) {
    const C = new Float64Array(Lmax + 1);
    for (let l = 0; l <= Lmax; l++) {
      let sum = 0;
      for (let m = -l; m <= l; m++) sum += a[coefficientIndex(l, m)] ** 2;
      C[l] = sum / (2 * l + 1);
    }
    return C;
  }
  function shEntropy(C, startL = 1) {
    const S = Array.from(C.slice(startL));
    const tot = S.reduce((x, y) => x + y, 0) || 1;
    const p = S.map(v => (v > 0 ? v / tot : 0));
    let H = 0; for (const q of p) if (q > 0) H -= q * Math.log(q);
    return H;
  }

  // --------------------------
  // Field reconstruction + peaks (with Laplacian classification)
  // --------------------------
  function reconstructField(a, Lmax, nTheta = 48, nPhi = 96) {
    const grid = [];
    const field = new Float64Array(nTheta * nPhi);
    const idx = (it, ip) => it * nPhi + ip;
    for (let it = 0; it < nTheta; it++) {
      const theta = (Math.PI * (it + 0.5)) / nTheta;
      for (let ip = 0; ip < nPhi; ip++) {
        const phi = (TAU * (ip + 0.5)) / nPhi;
        let F = 0;
        for (let l = 1; l <= Lmax; l++) {
          for (let m = -l; m <= l; m++) {
            F += a[coefficientIndex(l, m)] * Y_real(l, m, theta, phi);
          }
        }
        field[idx(it, ip)] = F;
        grid.push([theta, phi, F]);
      }
    }
    // magnitude & median
    const mags = Array.from(field, Math.abs);
    const sorted = mags.slice().sort((x, y) => x - y);
    const med = sorted.length % 2 ? sorted[(sorted.length / 2) | 0]
                                  : 0.5 * (sorted[(sorted.length / 2) - 1] + sorted[sorted.length / 2]);

    // classify local maxima using 8-neigh & discrete Laplacian
    const neigh = [[1,0],[-1,0],[0,1],[0,-1],[1,1],[1,-1],[-1,1],[-1,-1]];
    const peaks = [];
    for (let it = 0; it < nTheta; it++) {
      for (let ip = 0; ip < nPhi; ip++) {
        const i0 = idx(it, ip);
        const m0 = Math.abs(field[i0]);
        if (m0 <= med * 1.5) continue;
        let isMax = true;
        for (const [dt, dp] of neigh) {
          let jt = it + dt; if (jt < 0 || jt >= nTheta) { isMax = false; break; }
          let jp = (ip + dp + nPhi) % nPhi;
          if (Math.abs(field[idx(jt, jp)]) >= m0) { isMax = false; break; }
        }
        if (!isMax) continue;
        // Discrete Laplacian (wrap in phi)
        const up = it > 0 ? idx(it - 1, ip) : i0;
        const dn = it + 1 < nTheta ? idx(it + 1, ip) : i0;
        const lf = idx(it, (ip - 1 + nPhi) % nPhi);
        const rt = idx(it, (ip + 1) % nPhi);
        const lap = field[up] + field[dn] + field[lf] + field[rt] - 4 * field[i0];
        const theta = (Math.PI * (it + 0.5)) / nTheta;
        const phi = (TAU * (ip + 0.5)) / nPhi;
        peaks.push({
          theta, phi, value: field[i0],
          contrast: m0 / (med + 1e-12),
          type: lap < 0 ? 'max' : (lap > 0 ? 'min' : 'saddle')
        });
      }
    }
    peaks.sort((a, b) => Math.abs(b.value) - Math.abs(a.value));
    return { grid, peaks };
  }

  // --------------------------
  // Null calibration (bootstrap)
  // --------------------------
  function lcg(seed) { let s = seed >>> 0; return () => (s = (1664525 * s + 1013904223) >>> 0) / 2 ** 32; }
  function shuffleInPlace(u8, rnd) {
    for (let i = u8.length - 1; i > 0; i--) {
      const j = (rnd() * (i + 1)) | 0;
      const t = u8[i]; u8[i] = u8[j]; u8[j] = t;
    }
    return u8;
  }
  function randomizeBytesCat(rBytes, sBytes, mode, rnd) {
    const all = new Uint8Array(rBytes.length + sBytes.length);
    all.set(rBytes, 0); all.set(sBytes, rBytes.length);
    if (mode === 'shuffle') {
      return shuffleInPlace(all, rnd);
    }
    if (mode === 'xormask') {
      for (let i = 0; i < all.length; i++) {
        const mask = (rnd() * 256) | 0;
        all[i] = all[i] ^ mask;
      }
      return all;
    }
    return all; // identity
  }

  // --------------------------
  // Public API
  // --------------------------
  function computeLeakage(signatures, opts = {}) {
    const {
      Lmax = 6,
      warp = 'hopf4',            // 'xyz3' | 'hopf4' | 'hadamard4' | 'quat4'
      combine = 'concat'         // 'concat' | 'separate'
    } = opts;

    let dirs = [];
    for (const sig of signatures) {
      const rBytes = typeof sig.r === 'string' ? hexToBytes(sig.r) : sig.r;
      const sBytes = typeof sig.s === 'string' ? hexToBytes(sig.s) : sig.s;
      if (combine === 'separate') {
        dirs = dirs.concat(bytesToDirections(rBytes, warp));
        dirs = dirs.concat(bytesToDirections(sBytes, warp));
      } else {
        const all = new Uint8Array(rBytes.length + sBytes.length);
        all.set(rBytes, 0); all.set(sBytes, rBytes.length);
        dirs = dirs.concat(bytesToDirections(all, warp));
      }
    }
    const N = dirs.length || 1;
    const a = estimateCoefficients(dirs, Lmax);
    const C = degreePowers(a, Lmax);

    // finite-sample noise floor for uniform: E[C_l] ≈ 1/(4πN)
    const noise = 1 / (4 * Math.PI * N);
    const total = C.reduce((x, y) => x + y, 0) || 1;
    let leakNum = 0; for (let l = 1; l <= Lmax; l++) leakNum += Math.max(0, C[l] - noise);
    const leakage = clamp01(leakNum / total);

    // dipole axis from l=1
    const a10 = a[coefficientIndex(1, 0)];
    const a11c = a[coefficientIndex(1, 1)];
    const a1m1s = a[coefficientIndex(1, -1)];
    const dip = norm3(a11c, a1m1s, a10) || [0, 0, 1];
    const [thetaDip, phiDip] = vecToAngles(dip);

    // entropy across degrees (excl l=0)
    const entropy = shEntropy(C, 1);

    // dominant degree
    let lPeak = 1, cPeak = C[1];
    for (let l = 2; l <= Lmax; l++) if (C[l] > cPeak) { cPeak = C[l]; lPeak = l; }

    return {
      N, Lmax, warp, combine,
      leakage,
      degree_power: Array.from(C),
      entropy_l: entropy,
      l_peak: lPeak,
      dipole_axis: { theta: thetaDip, phi: phiDip },
      coefficients: Array.from(a)
    };
  }

  function nullCalibrate(signatures, opts = {}) {
    const {
      Lmax = 6, warp = 'hopf4', combine = 'concat',
      trials = 200, mode = 'shuffle', seed = 0xC0FFEE
    } = opts;
    const rng = lcg(seed);
    const leaks = new Float64Array(trials);
    for (let t = 0; t < trials; t++) {
      const rnd = lcg((rng() * 2 ** 32) | 0);
      const randomized = signatures.map(sig => {
        const rBytes = typeof sig.r === 'string' ? hexToBytes(sig.r) : sig.r;
        const sBytes = typeof sig.s === 'string' ? hexToBytes(sig.s) : sig.s;
        const cat = randomizeBytesCat(new Uint8Array(rBytes), new Uint8Array(sBytes), mode, rnd);
        if (combine === 'separate') {
          // split back evenly if possible; otherwise take halves
          const mid = (cat.length / 2) | 0;
          return { r: cat.slice(0, mid), s: cat.slice(mid) };
        }
        return { r: cat, s: new Uint8Array(0) };
      });
      leaks[t] = computeLeakage(randomized, { Lmax, warp, combine }).leakage;
    }
    const mu = leaks.reduce((a, b) => a + b, 0) / trials;
    const sd = Math.sqrt(leaks.reduce((a, b) => a + (b - mu) ** 2, 0) / Math.max(1, trials - 1));
    return { mean: mu, std: sd, trials, samples: Array.from(leaks) };
  }

  function zToP(z) {
    // two-sided p from z (normal)
    const cdf = 0.5 * (1 + erf(z / Math.SQRT2));
    return 2 * (1 - cdf);
  }
  function erf(x) {
    // Abramowitz-Stegun 7.1.26
    const a1=0.254829592,a2=-0.284496736,a3=1.421413741,a4=-1.453152027,a5=1.061405429,p=0.3275911;
    const s = Math.sign(x), ax = Math.abs(x);
    const t = 1 / (1 + p * ax);
    const y = 1 - (((((a5 * t + a4) * t) + a3) * t + a2) * t + a1) * t * Math.exp(-ax * ax);
    return s * y;
  }

  // Exports
  const API = { computeLeakage, reconstructField, nullCalibrate, bytesToDirections, erf, zToP };
  if (typeof module !== 'undefined' && module.exports) module.exports = API;
  else global.SphLeakage = API;

})(typeof window !== 'undefined' ? window : globalThis);
