// faulty.js - a deliberately broken test system (A3 acceptance): its tick always throws. The engine records
// every error in world.errors and switches it off after three (Spec 02 §5); the world keeps running.
// Added by the debug command debug:system:faulty, never listed in registry.js.
export default {
  id: "faulty",
  init(ctx) {
    this.calls = 0;
  },
  tick(world, now) {
    this.calls++;
    throw new Error(`deliberate test error ${this.calls}`);
  },
  dump(world) {
    return { calls: this.calls };
  },
};
