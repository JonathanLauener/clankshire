import { test } from "node:test";
import assert from "node:assert/strict";
import { byDepth, depthY } from "../../mod/clankshire/src/pure/sort.js";

test("byDepth: by y of the anchor, then by id", () => {
  const items = [
    { id: "feuer", at_px: [960, 590] },
    { id: "mira", pos: [100, 600] },
    { id: "bruno", pos: [300, 590] },
    { id: "player", y: 10 },
    { id: "anselm", pos: [5, 600] },
  ];
  const ids = items.slice().sort(byDepth).map((x) => x.id);
  assert.deepEqual(ids, ["player", "bruno", "feuer", "anselm", "mira"]);
  assert.equal(byDepth({ id: "a", y: 1 }, { id: "a", y: 1 }), 0);
  assert.ok(byDepth({ id: 2, y: 1 }, { id: 10, y: 1 }) > 0, "ids compare as strings");
  assert.equal(depthY(null), 0);
  assert.equal(depthY({}), 0);
  // Stable under any input order.
  const rev = items.slice().reverse().sort(byDepth).map((x) => x.id);
  assert.deepEqual(rev, ids);
});
