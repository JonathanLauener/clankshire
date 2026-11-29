import { test } from "node:test";
import assert from "node:assert/strict";
import { resolveAnim, frameAt, slotChain } from "../../mod/clankshire/src/pure/anim.js";

// Manifest-style sprite (Spec 01 §7): anims[slot][dir] = { row, frames, fps, loop }.
const FULL = {
  anims: {
    idle: { down: { row: 0, frames: 2, fps: 2, loop: true }, left: { row: 1, frames: 2, fps: 2 }, right: { row: 2, frames: 2, fps: 2 }, up: { row: 3, frames: 2, fps: 2 } },
    walk: { down: { row: 4, frames: 4, fps: 8 }, left: { row: 5, frames: 4, fps: 8 }, right: { row: 6, frames: 4, fps: 8 }, up: { row: 7, frames: 4, fps: 8 } },
    work: { up: { row: 8, frames: 3, fps: 6 } },
    "work.forge": { up: { row: 9, frames: 4, fps: 8 } },
    sit: { down: { row: 10, frames: 1 } },
    need: { down: { row: 11, frames: 4, fps: 8 } },
    cheer: { down: { row: 12, frames: 2, fps: 4, loop: false, durations: [200, 400] } },
  },
};

test("slotChain", () => {
  assert.deepEqual(slotChain("walk"), ["walk", "idle"]);
  assert.deepEqual(slotChain("work.forge"), ["work.forge", "work", "idle"]);
  assert.deepEqual(slotChain("sleep"), ["sleep", "sit", "idle"]);
  assert.deepEqual(slotChain("wonder"), ["wonder", "need", "idle"]);
  assert.deepEqual(slotChain("unbekannt"), ["unbekannt", "idle"]);
  assert.deepEqual(slotChain("idle"), ["idle"]);
  assert.deepEqual(slotChain(null), ["idle"]);
});

test("present slots and directions are used as they are", () => {
  assert.deepEqual(resolveAnim(FULL, "walk", "left"),
    { row: 5, col: 0, frames: 4, fps: 8, loop: true, durations: null, slot: "walk", dir: "left" });
  assert.deepEqual(resolveAnim(FULL, "work.forge", "up").row, 9);
  assert.deepEqual(resolveAnim(FULL, "cheer", "down"),
    { row: 12, col: 0, frames: 2, fps: 4, loop: false, durations: [200, 400], slot: "cheer", dir: "down" });
});

test("every fallback chain of Spec 01 §3", () => {
  const cases = [
    // slot, dir, expected slot, expected row
    ["work.table", "up", "work", 8],          // work.<kind> -> work
    ["work.table", "down", "work", 8],        // ... with direction fallback (only "up" exists)
    ["sleep", "left", "sit", 10],             // sleep -> sit
    ["wonder", "right", "need", 11],          // wonder -> need
    ["talk", "left", "idle", 1],              // talk -> idle
  ];
  for (const [slot, dir, s, row] of cases) {
    const r = resolveAnim(FULL, slot, dir);
    assert.equal(r.slot, s, slot);
    assert.equal(r.row, row, slot + "/" + dir);
  }
  const noWork = { anims: { idle: FULL.anims.idle } };
  assert.equal(resolveAnim(noWork, "work.forge", "up").slot, "idle", "work.<kind> -> work -> idle");
  assert.equal(resolveAnim(noWork, "work.forge", "up").row, 3);
  assert.equal(resolveAnim(noWork, "walk", "right").row, 2, "walk -> idle");
  assert.equal(resolveAnim(noWork, "sit", "down").slot, "idle", "sit -> idle");
  assert.equal(resolveAnim(noWork, "sleep", "down").slot, "idle", "sleep -> sit -> idle");
  assert.equal(resolveAnim(noWork, "need", "down").slot, "idle", "need -> idle");
  assert.equal(resolveAnim(noWork, "wonder", "down").slot, "idle", "wonder -> need -> idle");
  assert.equal(resolveAnim(noWork, "cheer", "down").slot, "idle", "cheer -> idle");
});

test("missing direction: down, else the first present", () => {
  const s = { anims: { idle: { down: { row: 0, frames: 1 } }, walk: { right: { row: 2, frames: 4 }, up: { row: 3, frames: 4 } } } };
  assert.equal(resolveAnim(s, "idle", "up").dir, "down");
  const w = resolveAnim(s, "walk", "left");
  assert.equal(w.dir, "right", "no left, no down: first present in down, left, right, up order");
  assert.equal(w.row, 2);
  const odd = { anims: { idle: { side: { row: 4, frames: 1 } } } };
  assert.equal(resolveAnim(odd, "idle", "down").dir, "side");
});

test("figure with only one image", () => {
  const one = { anims: { idle: { down: { row: 0, frames: 1 } } } };
  for (const slot of ["idle", "walk", "work.forge", "work", "sit", "sleep", "need", "wonder", "cheer", "talk"]) {
    for (const dir of ["down", "left", "right", "up"]) {
      const a = resolveAnim(one, slot, dir);
      assert.deepEqual([a.row, a.col, a.frames, a.slot, a.dir], [0, 0, 1, "idle", "down"]);
      for (const t of [0, 125, 999, 1e7]) assert.equal(frameAt(a, t), 0);
    }
  }
});

test("degenerate sprites", () => {
  const def = { row: 0, col: 0, frames: 1, fps: 8, loop: true, durations: null, slot: "idle", dir: "down" };
  assert.deepEqual(resolveAnim(null, "walk", "up"), def);
  assert.deepEqual(resolveAnim({}, "walk", "up"), def);
  assert.deepEqual(resolveAnim({ anims: { walk: {} } }, "walk", "up"), def);
  const flat = resolveAnim({ anims: { idle: { row: 3, frames: 2 } } }, "walk", "left");
  assert.deepEqual([flat.row, flat.slot, flat.dir], [3, "idle", "left"], "entry without directions");
  assert.equal(resolveAnim({ anims: { idle: { down: { row: 0, frames: 0, col: 2 } } } }, "idle", "down").frames, 1);
  assert.equal(resolveAnim({ anims: { idle: { down: { row: 0, frames: 3, col: 2 } } } }, "idle", "down").col, 2);
});

test("frameAt: fps, loop, durations", () => {
  const walk = resolveAnim(FULL, "walk", "down"); // 4 frames, 8 fps
  assert.deepEqual([0, 124, 125, 250, 375, 499, 500, 1125].map((t) => frameAt(walk, t)), [0, 0, 1, 2, 3, 3, 0, 1]);
  assert.equal(frameAt(walk, -50), 0);
  const once = Object.assign({}, walk, { loop: false });
  assert.equal(frameAt(once, 10000), 3);
  const cheer = resolveAnim(FULL, "cheer", "down"); // durations 200, 400, no loop
  assert.deepEqual([0, 199, 200, 599, 600, 5000].map((t) => frameAt(cheer, t)), [0, 0, 1, 1, 1, 1]);
  const looped = Object.assign({}, cheer, { loop: true });
  assert.deepEqual([600, 799, 800].map((t) => frameAt(looped, t)), [0, 0, 1]);
  const partial = { frames: 3, fps: 10, loop: true, durations: [50] }; // missing durations use fps
  assert.deepEqual([0, 49, 50, 149, 150, 249, 250].map((t) => frameAt(partial, t)), [0, 0, 1, 1, 2, 2, 0]);
  assert.equal(frameAt({ frames: 4, fps: 0 }, 1000), 0, "fps 0 stands still");
  assert.equal(frameAt({ frames: 6, fps: 6 }, 1000), 0);
  assert.equal(frameAt({ frames: 6, fps: 6 }, 1000 / 6), 1, "exact boundary");
  assert.equal(frameAt(null, 100), 0);
});
