#!/usr/bin/env node
// forge_claim_validator.mjs
import fs from "fs";
import crypto from "crypto";

// ---- secp256k1 constants ----
const P  = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2Fn;
const A  = 0n;
const B  = 7n;
const N  = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141n;
const Gx = 55066263022277343669578718895168534326250603453777594175500187360389116729240n;
const Gy = 32670510020758816978083085130507043184471273380659243275938904335757337482424n;
const G  = [Gx, Gy];
const O  = null;  // point at infinity

// ---- basic bigint utils ----
function mod(a, m) { const r = a % m; return r >= 0n ? r : r + m; }
function egcd(a, b) {
  let x = 0n, lastx = 1n, y = 1n, lasty = 0n, aa = a, bb = b;
  while (bb !== 0n) { const q = aa / bb; [aa, bb] = [bb, aa - q * bb]; [x, lastx] = [lastx - q * x, x]; [y, lasty] = [lasty - q * y, y]; }
  return { g: aa, x: lastx, y: lasty };
}
function invMod(a, m) { const { g, x } = egcd(mod(a, m), m); if (g !== 1n) return null; return mod(x, m); }
function assertOnCurve(Pt) { if (!isOnCurve(Pt)) throw new Error("Point not on curve"); }
function isOnCurve(Pt) { if (!Pt) return true; const [x, y] = Pt; return mod(y*y - (x*x*x + A*x + B), P) === 0n; }
function add(P1, P2) {
  if (!P1) return P2; if (!P2) return P1;
  const [x1,y1] = P1, [x2,y2] = P2;
  if (x1 === x2 && mod(y1 + y2, P) === 0n) return null;
  let s;
  if (x1 === x2 && y1 === y2) {
    const inv = invMod(mod(2n*y1, P), P); if (!inv) return null;
    s = mod((3n*x1*x1 + A) * inv, P);
  } else {
    const inv = invMod(mod(x2 - x1, P), P); if (!inv) return null;
    s = mod((y2 - y1) * inv, P);
  }
  const x3 = mod(s*s - x1 - x2, P);
  const y3 = mod(s*(x1 - x3) - y1, P);
  return [x3, y3];
}
function mul(k, P0) {
  if (!P0 || k % N === 0n) return null;
  let k1 = k % N, R = null, Q = P0;
  while (k1 > 0n) { if (k1 & 1n) R = add(R, Q); Q = add(Q, Q); k1 >>= 1n; }
  return R;
}
function sha256Bytes(bytes) { return crypto.createHash("sha256").update(bytes).digest(); }
function intFromBytes(b) { return BigInt("0x" + Buffer.from(b).toString("hex")); }
function hexToBig(x) { x = String(x).trim(); return x.startsWith("0x")||x.startsWith("0X")? BigInt(x): BigInt(x); }
function bigToHex(x) { let s = x.toString(16); if (s.length % 2) s = "0" + s; return "0x" + s; }

// ---- ECDSA verify / implied k ----
function pubFromPriv(d) { return mul(mod(d, N), G); }
function verifyECDSA(msgBytes, r, s, Q) {
  if (r <= 0n || r >= N || s <= 0n || s >= N) return false;
  const h = intFromBytes(sha256Bytes(msgBytes));
  const w = invMod(s, N); if (!w) return false;
  const u1 = mod(h * w, N), u2 = mod(r * w, N);
  const X = add(mul(u1, G), mul(u2, Q)); if (!X) return false;
  const v = mod(X[0], N);
  return v === r;
}
function impliedK(msgBytes, r, s, d) {
  const h = intFromBytes(sha256Bytes(msgBytes));
  const invs = invMod(s, N); if (!invs) return null;
  return mod(invs * mod(h + mod(r * d, N), N), N);
}

// ---- Built-in check for your two posted cases ----
function runPostedCases() {
  const cases = [
    {
      msg: Buffer.from("AUTONOMOUS_FORGE_TEST", "ascii"),
      d: 0x2433b40f45724b14ae8e6dff6f3e7b8c1234567890abcdefn,
      r: 0x90d154c5c1311bb6f4713c97d4cd66d37e3e5ee21fa68c4eda35d0d7e06cb813n,
      s: 0x2c5a66c4612045f715064c69379b82cf91d7cfbaa4e203188c5bfa4e9b538b0dn,
    },
    {
      msg: Buffer.from("VERIFICATION_TEST_123", "ascii"),
      d: 0xdeadbeefcafebabe1234567890abcdefn,
      r: 0x2da03950e493f806db17f7dab550606d899ba3e9871c040d18093dd4baf38f79n,
      s: 0xd25e7babe5d11e75209cac87a6e36bb6652a26ace1eb90749c49f1e416ad0a1cn,
    },
  ];
  for (let i = 0; i < cases.length; i++) {
    const { msg, d, r, s } = cases[i];
    const Q = pubFromPriv(d); assertOnCurve(Q);
    const ok = verifyECDSA(msg, r, s, Q);
    const k = impliedK(msg, r, s, d);
    const rCheck = mod(mul(k, G)[0], N);
    const rMinus1000 = mod(mul(mod(k - 1000n, N), G)[0], N);
    console.log(JSON.stringify({
      case: i + 1,
      verifies: ok,
      implied_k_hex: bigToHex(k),
      x_kG_matches_r: rCheck === r,
      x_kMinus1000G_matches_r: rMinus1000 === r
    }, null, 2));
  }
}

// ---- Public-key-only challenge generator ----
function challenge(count = 5, seed = 1n) {
  // Linear-congruential for demo determinism; NOT crypto RNG.
  let s = BigInt(seed) & ((1n<<62n)-1n);
  const next = () => { s = (6364136223846793005n * s + 1n) & ((1n<<62n)-1n); return s; };
  const pub = [], secret = [];
  for (let i = 0; i < count; i++) {
    let d = mod(next() << 128n ^ next() << 64n ^ next(), N-1n) + 1n;
    const Q = pubFromPriv(d);
    const msg = Buffer.from("CHALLENGE_MSG_" + String(Number(next() % 1_000_000n)));
    pub.push({ Qx: bigToHex(Q[0]), Qy: bigToHex(Q[1]), msg: msg.toString("hex") });
    secret.push({ d: bigToHex(d), msg_hex: msg.toString("hex") });
  }
  return { public: pub, secret: secret };
}

// ---- CLI ----
function parseArgs(argv) {
  const out = { _: [] };
  for (let i = 2; i < argv.length; i++) {
    const a = argv[i];
    if (a.startsWith("--")) {
      const k = a.slice(2);
      const v = (i+1 < argv.length && !argv[i+1].startsWith("--")) ? argv[++i] : "true";
      out[k] = v;
    } else out._.push(a);
  }
  return out;
}

async function main() {
  const args = parseArgs(process.argv);
  const cmd = args._[0] || "posted";
  if (cmd === "posted") {
    runPostedCases();
    return;
  }
  if (cmd === "verify") {
    const msg = Buffer.from(args.msg ?? "", "utf8");
    const r = hexToBig(args.r), s = hexToBig(args.s);
    const Qx = hexToBig(args.Qx), Qy = hexToBig(args.Qy);
    const ok = verifyECDSA(msg, r, s, [Qx, Qy]);
    console.log(JSON.stringify({ verifies: ok }, null, 2));
    return;
  }
  if (cmd === "challenge") {
    const count = Number(args.count ?? "5");
    const seed = BigInt(args.seed ?? "1");
    const ch = challenge(count, seed);
    const pubPath = args.public ?? "challenge_public.json";
    const secPath = args.secret ?? "challenge_secret.json";
    fs.writeFileSync(pubPath, JSON.stringify(ch.public, null, 2));
    fs.writeFileSync(secPath, JSON.stringify(ch.secret, null, 2));
    console.log(JSON.stringify({ public: pubPath, secret: secPath }, null, 2));
    return;
  }
  if (cmd === "implied-k") {
    const msg = Buffer.from(args.msg ?? "", "utf8");
    const r = hexToBig(args.r), s = hexToBig(args.s), d = hexToBig(args.d);
    const k = impliedK(msg, r, s, d);
    if (k === null) { console.log(JSON.stringify({ error: "noninvertible s" })); return; }
    const rOK = mod(mul(k, G)[0], N);
    const rM = mod(mul(mod(k - 1000n, N), G)[0], N);
    console.log(JSON.stringify({ implied_k: bigToHex(k), x_kG_matches_r: rOK===r, x_kMinus1000G_matches_r: rM===r }, null, 2));
    return;
  }
  console.log("Usage:");
  console.log("  node forge_claim_validator.mjs                     # run built-in posted-case checks");
  console.log("  node forge_claim_validator.mjs verify --msg 'TXT' --Qx 0x.. --Qy 0x.. --r 0x.. --s 0x..");
  console.log("  node forge_claim_validator.mjs implied-k --msg 'TXT' --d 0x.. --r 0x.. --s 0x..");
  console.log("  node forge_claim_validator.mjs challenge [--count 5] [--seed 1] [--public pub.json] [--secret sec.json]");
}
main().catch(e => { console.error(e); process.exit(1); });
