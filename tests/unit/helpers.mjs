// Shared test data: a small map in the spirit of `testfeld` (20 x 12, one place of every kind,
// an interior, a gate) and a matching theme. Self-made for the tests, independent of content/.

export const TESTFELD_ROWS = [
  "####################", // 0
  "#........#.........#", // 1
  "#........#.........#", // 2
  "#........#.........#", // 3
  "#....###...###.....#", // 4
  "#..................#", // 5
  "#..................#", // 6
  "#....####.####.....#", // 7
  "#....#.......#.....#", // 8
  "#....#.......#.....#", // 9
  "#..................#", // 10
  "####################", // 11
];

export function testfeld() {
  return {
    id: "testfeld",
    tile: 16,
    size: [20, 12],
    collision: TESTFELD_ROWS.slice(),
    spawns: { default: [9, 5, "down"], tor: [1, 5, "right"] },
    places: [
      { id: "schmiede", kind: "forge", sign: [3, 1], spots: [{ at: [2, 2], face: "up" }, { at: [4, 2], face: "up" }] },
      { id: "tisch", kind: "table", sign: [13, 1], spots: [{ at: [12, 2], face: "down" }, { at: [14, 2], face: "down" }] },
      { id: "platz", kind: "training", sign: [16, 4], spots: [{ at: [16, 5], face: "left" }] },
      { id: "turm", kind: "lookout", sign: [17, 2], spots: [{ at: [17, 1], face: "up" }] },
      { id: "lager", kind: "supply", sign: [2, 8], spots: [{ at: [2, 9], face: "left", anim: "work.kisten" }] },
      { id: "feuer", kind: "campfire", sign: [9, 8], spots: [{ at: [8, 9], face: "up" }, { at: [10, 9], face: "up" }] },
      { id: "bett", kind: "bed", sign: [16, 8], spots: [{ at: [16, 9], face: "down" }] },
    ],
    portals: [{ at: [6, 1], kind: "door", to: "testfeld/zelt", spawn: "tuer" }, { at: [1, 5], kind: "gate" }],
    points: { stroll: [[5, 6], [15, 6]] },
    residents: ["edda", "bruno", "mira"],
    homes: { edda: [3, 6] },
  };
}

export function zelt() {
  return {
    id: "testfeld/zelt",
    tile: 16,
    size: [6, 5],
    collision: ["######", "#....#", "#....#", "#....#", "######"],
    spawns: { default: [2, 3, "up"], tuer: [2, 3, "up"] },
    places: [{ id: "kommando", kind: "command", sign: [2, 1], spots: [{ at: [2, 2], face: "up" }] }],
    portals: [{ at: [2, 3], kind: "door", to: "testfeld", spawn: "default" }],
    residents: [],
    homes: {},
  };
}

export const THEME = {
  id: "test",
  cast: ["edda", "bruno", "mira"],
  leader: "edda",
  fallback_character: "platzhalter",
  activity_places: {
    code: "forge", read: "table", plan: "table", test: "training",
    research: "lookout", shell: "supply", delegate: "command", rest: "campfire",
  },
};

// Deterministic pseudo random numbers (mulberry32).
export function rng(seed) {
  let a = seed >>> 0;
  return function () {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function agent(over) {
  return Object.assign({
    id: "t1", address: "t1", machine: null, project: "shared:sp1", spaceName: "Teichner", tab: "tb1",
    tabName: "1", char: null, role: null, task: null, activity: null, status: "idle", kind: null, msg: null,
    progress: null, last: null, starting: false, turn: 0, statusMs: 0, parent: null, cwd: null,
    program: "claude", created: 0,
  }, over || {});
}
