import { test } from "node:test";
import assert from "node:assert/strict";
import { splitAddress, stripMachine, terminalNumber, compareAddress, projectKey, realmOf } from "../../mod/clankshire/src/pure/ids.js";

test("splitAddress and stripMachine", () => {
  assert.deepEqual(splitAddress("burg/t7"), { machine: "burg", id: "t7" });
  assert.deepEqual(splitAddress("t7"), { machine: null, id: "t7" });
  assert.deepEqual(splitAddress(""), { machine: null, id: "" });
  assert.deepEqual(splitAddress(null), { machine: null, id: "" });
  assert.equal(stripMachine("burg/sp3"), "sp3");
  assert.equal(stripMachine("sp3"), "sp3");
});

test("terminalNumber and compareAddress", () => {
  assert.equal(terminalNumber("t12"), 12);
  assert.equal(terminalNumber("burg/t3"), 3);
  assert.equal(terminalNumber("x"), Infinity);
  const sorted = ["t10", "burg/t1", "t2", "t1"].sort(compareAddress);
  assert.deepEqual(sorted, ["t1", "t2", "t10", "burg/t1"]);
});

test("projectKey: shared_core = self", () => {
  const c = { shared_core: "self" };
  assert.equal(projectKey({ id: "sp3", machine: null }, c), "shared:sp3");
  assert.equal(projectKey({ id: "sp3", machine: "laptop" }, c), "local:sp3");
  assert.equal(projectKey({ id: "laptop/sp3" }, c), "local:sp3");
});

test("projectKey: shared_core = <machine name>", () => {
  const c = { shared_core: "burg" };
  assert.equal(projectKey({ id: "sp3", machine: "burg" }, c), "shared:sp3");
  assert.equal(projectKey({ id: "burg/sp3", machine: "burg" }, c), "shared:sp3");
  assert.equal(projectKey({ id: "burg/sp3" }, c), "shared:sp3", "machine taken from the id prefix");
  assert.equal(projectKey({ id: "sp3", machine: null }, c), "local:sp3");
  assert.equal(projectKey({ id: "sp3", machine: "other" }, c), "local:sp3");
});

test("projectKey: shared_core = null (no multiplayer)", () => {
  for (const c of [{ shared_core: null }, {}, null, undefined, { shared_core: "" }]) {
    assert.equal(projectKey({ id: "sp3", machine: null }, c), "local:sp3");
    assert.equal(projectKey({ id: "burg/sp3", machine: "burg" }, c), "local:sp3");
  }
  assert.equal(realmOf({ id: "sp1", machine: null }, { shared_core: null }), "local");
  assert.equal(projectKey("burg/sp9", { shared_core: "burg" }), "shared:sp9", "a plain id string works too");
});
