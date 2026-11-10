// input.js - keyboard focus, held keys, modes and the key map (Spec 02 §10). Package A4 fills this in with
// the focus pattern of spike/s2/mods/focuslab/. A3 only provides the hook points main.js calls; none of them
// moves anything or takes the keyboard yet.
//
//   createInput(view) -> input
//     init(cx)              once in the world's init (A4: focus handle, Tab binding, focus at once and after 300 ms)
//     decorate(root)        the root element gets the focus handle and key handlers
//     focused()             whether the map has the keyboard (dump field "focused")
//     command(verb, rest, cx) commands from outside: focus, tab, key:down|up:<key>, … -> true if handled
//     clear(why)            empties the set of held keys (panel or terminal opens)
//     focusMap()            the keyboard back to the map (ctx.focusMap of panels and systems, Spec 02 §9)
//     render(cx)            called at the start of every render (A4: focused() comparison); an error thrown here
//                           lands in world.errors (once per distinct message)
// Keys reach panels and systems through view.engine.key(e) (engine.js): the open panel first, else key(e, world)
// of the systems in registry order until one returns true. e carries e.key and e.action (the key map, Spec 02
// §10, Spec 04 §1); keys that nobody uses stay with the input (walking, E). The focus target of the paths in
// Spec 02 §10 is view.engine.panelFocus() (the open panel's text field) if not null, else the map's handle.
export const KEY_CONTEXT = "CastleMap";

export function createInput(view) {
  return {
    handle: null,
    held: [],
    init(cx) {
      this.handle = cx.focus_handle();
    },
    decorate(root) {
      if (!this.handle) return root;
      return root.track_focus(this.handle).key_context(KEY_CONTEXT)
        .on_key_down((e, cx) => this.keyDown(e, cx))
        .on_key_up((e, cx) => this.keyUp(e, cx));
    },
    focused() {
      return this.handle ? this.handle.is_focused() : null;
    },
    keyDown(e, cx) {
      // A4: keys -> actions (e.action), then view.engine.key(e): the open panel first, else the systems.
    },
    keyUp(e, cx) {},
    command(verb, rest, cx) {
      return false;
    },
    clear(why) {
      this.held = [];
    },
    focusMap() {
      if (this.handle) this.handle.focus();
    },
    render(cx) {},
  };
}
