import { test } from "node:test";
import assert from "node:assert/strict";
import { createHmac, createHash } from "node:crypto";
import { sha256, hmacSha256Hex, hex, utf8Bytes, utf8Text } from "../../mod/clankshire/src/pure/hmac.js";

const h = (s) => Uint8Array.from(s.match(/../g).map((x) => parseInt(x, 16)));
const rep = (b, n) => new Uint8Array(n).fill(b);

// RFC 4231 §4.2–§4.8 (HMAC-SHA-256); case 5 (truncated output) checks the first 128 bits.
const CASES = [
  [rep(0x0b, 20), utf8Bytes("Hi There"), "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7"],
  [utf8Bytes("Jefe"), utf8Bytes("what do ya want for nothing?"), "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"],
  [rep(0xaa, 20), rep(0xdd, 50), "773ea91e36800e46854db8ebd09181a72959098b3ef8c122d9635514ced565fe"],
  [h("0102030405060708090a0b0c0d0e0f10111213141516171819"), rep(0xcd, 50), "82558a389a443c0ea4cc819899f2083a85f0faa3e578f8077a2e3ff46729665b"],
  [rep(0xaa, 131), utf8Bytes("Test Using Larger Than Block-Size Key - Hash Key First"), "60e431591ee0b67f0d8a26aacbf5b77f8e0bc6213728c5140546040f0ee37f54"],
  [rep(0xaa, 131), utf8Bytes("This is a test using a larger than block-size key and a larger than block-size data. The key needs to be hashed before being used by the HMAC algorithm."), "9b09ffa71b942fcb27635fbcd5b0e944bfdc63644f0713938a7f51535c3a35e2"],
];

test("HMAC-SHA256: RFC 4231 test cases 1-4, 6, 7", () => {
  for (const [k, m, want] of CASES) assert.equal(hmacSha256Hex(k, m), want);
});

test("HMAC-SHA256: RFC 4231 test case 5 (first 128 bits)", () => {
  assert.equal(hmacSha256Hex(rep(0x0c, 20), utf8Bytes("Test With Truncation")).slice(0, 32), "a3b6167473100ee06e0c796c2955552b");
});

test("SHA-256: empty, abc, two blocks, and agreement with node:crypto", () => {
  assert.equal(hex(sha256("")), "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
  assert.equal(hex(sha256("abc")), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  assert.equal(hex(sha256("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq")),
    "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1");
  for (const n of [55, 56, 63, 64, 65, 119, 120, 1000]) {
    const s = "x".repeat(n);
    assert.equal(hex(sha256(s)), createHash("sha256").update(s).digest("hex"), `length ${n}`);
  }
});

test("relay login: secret and nonce as text, the same answer as node:crypto and relay/clankshire_relay.py", () => {
  const secret = "f1-test-secret-0123456789abcdef0123", nonce = "0123456789abcdef0123456789abcdef";
  assert.equal(hmacSha256Hex(secret, nonce), createHmac("sha256", secret).update(nonce).digest("hex"));
  // the value tests/tools/test_relay.py checks against clankshire_relay.auth_of
  assert.equal(hmacSha256Hex("key", "The quick brown fox jumps over the lazy dog"),
    "f7bc83f430538424b13298e6aa6fb143ef4d59a14946175997479dbc2d1a3cd8");
});

test("UTF-8: round trip, umlauts, astral characters, broken bytes", () => {
  for (const s of ["", "Lau", "Jürg", "\u{1F3F0} clankshire", "aé中"]) {
    assert.deepEqual(Array.from(utf8Bytes(s)), Array.from(Buffer.from(s, "utf8")));
    assert.equal(utf8Text(utf8Bytes(s)), s);
  }
  assert.equal(utf8Text(Uint8Array.from([0x4a, 0xc3])), "J�");          // cut inside a character
  assert.equal(utf8Text(Uint8Array.from([0xff, 0x41])), "�A");
  assert.equal(utf8Text(Uint8Array.from([0xc0, 0x80])), "��");      // overlong
});
