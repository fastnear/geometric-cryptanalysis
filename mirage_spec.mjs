#!/usr/bin/env node
// Self-contained JS spec that demolishes the "k_implied - 1000" mirage.
// Run: node mirage_spec.mjs

import crypto from "crypto";

// ----- curve constants -----
const P  = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2Fn;
const A  = 0n, B = 7n;
const N  = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141n;
const Gx = 55066263022277343669578718895168534326250603453777594175500187360389116729240n;
const Gy = 32670510020758816978083085130507043184471273380659243275938904335757337482424n;
const G  = [Gx, Gy];

// ----- basic bigint helpers -----
const mod = (a, m) => { const r = a % m; return r >= 0n ? r : r + m; };
function egcd(a, b) {
  let x=0n,lastx=1n,y=1n,lasty=0n,aa=mod(a,b),bb=b;
  while (bb !== 0n) { const q = aa / bb; [aa, bb] = [bb, aa - q*bb]; [x, lastx] = [lastx - q*x, x]; [y, lasty] = [lasty - q*y, y]; }
  return { g: aa, x: lastx, y: lasty };
}
const invMod = (a, m) => { const { g, x } = egcd(mod(a, m), m); return g === 1n ? mod(x, m) : null; };
const sha256 = (bytes) => crypto.createHash("sha256").update(bytes).digest();

// ----- EC ops -----
function isOnCurve(Pt){ if(!Pt) return true; const [x,y]=Pt; return mod(y*y - (x*x*x + A*x + B), P) === 0n; }
function add(P1, P2){
  if(!P1) return P2; if(!P2) return P1;
  const [x1,y1]=P1,[x2,y2]=P2;
  if (x1 === x2 && mod(y1 + y2, P) === 0n) return null;
  let s;
  if (x1 === x2 && y1 === y2){
    const inv = invMod(mod(2n*y1,P), P); if(!inv) return null;
    s = mod((3n*x1*x1 + A) * inv, P);
  } else {
    const inv = invMod(mod(x2 - x1, P), P); if(!inv) return null;
    s = mod((y2 - y1) * inv, P);
  }
  const x3 = mod(s*s - x1 - x2, P);
  const y3 = mod(s*(x1 - x3) - y1, P);
  return [x3, y3];
}
function mul(k, P0){
  if(!P0 || k % N === 0n) return null;
  let R = null, Q = P0, kk = k % N;
  while (kk > 0n){ if (kk & 1n) R = add(R, Q); Q = add(Q, Q); kk >>= 1n; }
  return R;
}

// ----- ECDSA primitives -----
const pubFromPriv = (d) => { const Q = mul(d, G); if(!isOnCurve(Q)) throw new Error("Q off-curve"); return Q; };
const rFromK = (k) => mod(mul(k, G)[0], N);
function sign(d, k, msgBytes){
  const h = BigInt("0x" + sha256(msgBytes).toString("hex"));
  const R = mul(k, G);
  const r = mod(R[0], N);
  const kinv = invMod(k, N);
  const s = mod(kinv * mod(h + mod(r * d, N), N), N);
  return { r, s };
}
function verify(msgBytes, r, s, Q){
  if (r <= 0n || r >= N || s <= 0n || s >= N) return false;
  const h = BigInt("0x" + sha256(msgBytes).toString("hex"));
  const w = invMod(s, N); if(!w) return false;
  const u1 = mod(h * w, N), u2 = mod(r * w, N);
  const X = add(mul(u1, G), mul(u2, Q)); if(!X) return false;
  return mod(X[0], N) === r;
}
const impliedK = (msgBytes, r, s, d) => {
  const h = BigInt("0x" + sha256(msgBytes).toString("hex"));
  const sinv = invMod(s, N); if(!sinv) return null;
  return mod(sinv * mod(h + mod(r * d, N), N), N);
};

// ----- Deterministic RNG (LCG) -----
let S = 0xD1CEC0DE_F00DBAADn;
const next64 = () => { S = (S * 6364136223846793005n + 1n) & ((1n<<64n)-1n); return S; };
const randScalar = () => {
  const b = Buffer.concat([next64_buf(), next64_buf(), next64_buf(), next64_buf()]);
  let x = BigInt("0x" + b.toString("hex")) % N;
  if (x === 0n) x = 1n;
  return x;
};
function next64_buf(){ const v = Buffer.alloc(8); v.writeBigUInt64BE(next64()); return v; }

// ----- Spec -----
(function main(){
  let failures = 0;
  console.log("Running mirage falsification spec (200 trials)...");
  console.log("Testing: For all random signatures, r(k_implied - 1000) != r");
  console.log();

  for (let i = 0; i < 200; i++){
    const d = randScalar();
    const k = randScalar();
    const Q = pubFromPriv(d);
    const msg = Buffer.from(`MIRAGE_TEST_${i}`, "utf8");
    const { r, s } = sign(d, k, msg);
    if (!verify(msg, r, s, Q)) { console.error("sign/verify failed"); process.exit(1); }
    const kImp = impliedK(msg, r, s, d);
    if (kImp === null) continue; // extremely rare
    const rImp = rFromK(kImp);
    const rMinus1000 = rFromK(mod(kImp - 1000n, N));
    if (rImp !== r) { console.error("implied k mismatch"); process.exit(1); }
    if (rMinus1000 === r) { failures++; }

    if ((i + 1) % 50 === 0) {
      console.log(`  Progress: ${i + 1}/200 trials complete`);
    }
  }

  console.log();
  if (failures > 0) {
    console.error(`FAIL: observed ${failures} cases with r(k-1000) == r (expected 0)`);
    process.exit(1);
  }
  console.log("PASS: for 200 trials, r(k_imp - 1000) != r always; no mirage.");
  console.log();
  console.log("Falsification gate PASSED: The 'k - 1000' pattern is an artifact,");
  console.log("not a fundamental property of ECDSA signature space.");
})();
