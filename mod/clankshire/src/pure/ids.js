// ids.js - addresses, ids and project keys (Spec 02 §14, Spec 05 §2).
//
//   splitAddress("burg/t7")      -> { machine: "burg", id: "t7" }
//   splitAddress("t7")           -> { machine: null, id: "t7" }
//   stripMachine("burg/sp3")     -> "sp3"
//   terminalNumber("t12")        -> 12   (trailing digits, Infinity if none)
//   projectKey(space, client)    -> "<realm>:<space id without machine prefix>"
//
// projectKey: space = { id, machine } (machine null = this computer; a "machine/" prefix on the id also counts),
// client = client.json ({ shared_core: "self" | "<machine name>" | null }).
// realm is "shared" when the space lives on the shared core (machine == shared_core, or machine is null and
// shared_core is "self"), otherwise "local". shared_core null (no multiplayer) always gives "local".
// Pure: no imports outside pure/, no side effects.

export function splitAddress(address) {
  const s = address == null ? "" : String(address);
  const i = s.indexOf("/");
  if (i < 0) return { machine: null, id: s };
  return { machine: s.slice(0, i) || null, id: s.slice(i + 1) };
}

export function stripMachine(address) {
  return splitAddress(address).id;
}

export function terminalNumber(id) {
  const m = /(\d+)$/.exec(stripMachine(id));
  return m ? Number(m[1]) : Infinity;
}

// Natural order of addresses: machine (local first), terminal number, then the plain string.
export function compareAddress(a, b) {
  const A = splitAddress(a), B = splitAddress(b);
  const ma = A.machine == null ? "" : A.machine, mb = B.machine == null ? "" : B.machine;
  if (ma !== mb) return ma < mb ? -1 : 1;
  const na = terminalNumber(A.id), nb = terminalNumber(B.id);
  if (na !== nb) return na < nb ? -1 : 1;
  return A.id < B.id ? -1 : A.id > B.id ? 1 : 0;
}

export function realmOf(space, client) {
  const core = client && client.shared_core != null ? client.shared_core : null;
  if (core == null || core === "") return "local";
  let machine = null;
  if (space && typeof space === "object") {
    machine = space.machine != null && space.machine !== "" ? space.machine : splitAddress(space.id).machine;
  } else {
    machine = splitAddress(space).machine;
  }
  if (machine == null) return core === "self" ? "shared" : "local";
  return machine === core ? "shared" : "local";
}

export function projectKey(space, client) {
  const id = space && typeof space === "object" ? space.id : space;
  return realmOf(space, client) + ":" + stripMachine(id);
}
