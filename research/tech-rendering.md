# Clankshire: tech research, rendering

Topic: what a Herdr mod can draw and animate, read from source. Written 2026-11-10.
Nothing was installed or launched; every statement below comes from reading code or docs.

**Sources (all fetched files are under `research/src/<repo>/<path>`):**

| Repo | Ref | Notes |
|---|---|---|
| `herdrdev/herdr-app` | `master` @ `738fce4ec3` (2026-11-09), app 0.1.14, gpui-shell 0.7.1, gpui-pre 0.3.8 | the app, the vendored UI kit (`vendor/gpui-kit`) and the vendored renderer (`vendor/gpui-pre*`) |
| `herdrdev/herdr-layout-examples` | `main` @ `0ec967640b` | `pasture/` |
| `herdrdev/herdr-core` | `master` @ `513948ae1d` | only the README: "Core draws nothing" (README.md:6), so it has no bearing on this topic |
| gallery mods (GitHub topics `herdr-layout` / `herdr-mod`) | see section 9 | third-party prior art, read as data |

Citations are `repo-relative path:line`. Unless a repo is named, the path is in `herdr-app`.
Confidence words: **confirmed in source** (I read the code that does it), **documented** (only a doc or type file says so),
**inferred** (follows from the code but no code path or example shows exactly this), **unknown**.

## Facts at a glance

- `image(path)` is GPUI's `img` element. PNG, JPEG, GIF, WebP, BMP, ICO, TIFF, TGA, QOI and more decode; SVG is rasterised once. **Animated GIF and animated WebP play natively**; APNG shows its first frame only.
- Textures are sampled **bilinear** (one sampler, linear/linear, no mipmaps). There is **no nearest-neighbour option**, no source-rect, no object-fit, no mirror, no tint for images. Opacity works.
- Crisp pixel art therefore needs **1 texel = 1 device pixel**: pre-scale the art by an integer factor with nearest-neighbour and size the element in device pixels. Layout already snaps every box to whole device pixels, also at 1.25.
- The **display scale (1.25) is not exposed to mods**. Only the app zoom is (`settings().zoom`). The scale must be detected another way (section 5).
- `.transition` / `.spring` animate `opacity | width | height | left | top` natively, are retargetable mid-way, and have **no end callback**. `.frames()` cycles **text only**. `.loop()` is a triangle wave at about 30 fps.
- z-order is child order. There is no z-index. `overflow_hidden()` clips to a rectangle.
- No blend modes, no radial gradient, no per-pixel drawing API. A mod can however **write PNG files at run time** (`fs/promises` + `zlib`, or `exec("magick")`) and show them.
- Shipped and gallery mods already do each piece this project needs, separately: a baked world with a gliding camera and y-sorted walking heroes (World of Codecraft), walking sprites on Linux (Pokemon agents), a keyboard game loop at 60 Hz (Jumpy Critter), a 30 Hz timer with about 350 image elements (shipped Solitaire). None combines them into a keyboard-walked avatar on a scrolling map.

---

## 1. `image(path)`

### Answer

**What it is.** `image(path)` materialises to `gpui::img(source).id(...)` with only the element's style applied. No image-specific option is passed through.

**Formats.** The loader sniffs the file's magic bytes (`image::guess_format`), not the extension:

| Format | Result |
|---|---|
| PNG, JPEG, BMP, ICO, TIFF, TGA, DDS, HDR, EXR, PNM, QOI, farbfeld | static image |
| GIF | animated |
| WebP | static, or animated when the file has animation |
| APNG | **static, first frame only** (PNG goes through the static decoder) |
| SVG | used when no raster format is recognised; rasterised **once at 2x its intrinsic size**, then treated as a bitmap |
| AVIF | listed in `Img::extensions()` but the `avif` feature of the `image` crate is not compiled in, so it should fail (inferred) |

`image()` also accepts an `https://` URL (the app's own test loads a GIF that way).

**Animation.** Native, no script involved. Details:
- Frame timing comes from the file: each frame's own delay (100 ms when a frame has none). The clock is wall time.
- A frame advances inside layout when `elapsed >= frame delay`, at most one frame per redraw. The loop count of the file is ignored: it always loops.
- It only runs while **the OS window is active** and "reduce motion" is off. In an inactive window it freezes on the current frame.
- While an animated image is drawn in an active window it calls `window.request_animation_frame()` on **every** frame. So one visible GIF keeps its whole mod view redrawing at the display's refresh rate.
- No control over phase, start, stop or one-shot play. Frame state is kept per element id and starts at frame 0.

**Sampling.** One atlas sampler for everything: `mag_filter: Linear, min_filter: Linear`, textures have one mip level. An image drawn larger or smaller than its pixel size is bilinear-filtered: enlarged pixel art is blurry. Atlas tiles have `padding: 0` and texture coordinates span exactly the tile, so a scaled image also blends its outermost pixels with whatever sits next to it in the atlas.

**Nearest-neighbour.** No option exists anywhere in the chain (element, scene primitive, shader, sampler). The only way to get crisp pixels is to make filtering a no-op: draw at exactly **1 texel per device pixel**. That means:
1. pre-scale the art by an integer factor N with nearest-neighbour (offline, or at run time, see section 4), and
2. size the element so it lands on exactly `texels` device pixels: `script px = device px / (zoom x display scale)`.
Image bounds are snapped to device pixels before painting, so at 1:1 the bilinear sampler returns the exact texel.
A free special case: an SVG made of `<rect>` pixels is rasterised at 2x, so it is exact when drawn at 1 or 2 device pixels per art pixel (this is how the shipped win98 icons stay crisp at integer scales).

**Showing a region (sprite sheet).**
- No source-rect and no object-fit from JS. GPUI's `img` has `object_fit` (Fill/Contain/Cover/ScaleDown/None) and `grayscale`, but the shell never calls them, so every `image()` is `ObjectFit::Contain`.
- The workable route is a clip window: a parent `div` with `.overflow_hidden()` and the frame's size, and inside it the whole sheet as an absolutely positioned `image()` with negative `left`/`top`. The clip is a content mask that the sprite shader honours, so this should work. The shipped Solitaire clips card images at its table edge the same way. I found no mod that crops a sheet exactly like this, so it is the first thing to test.
- Proven alternative from the gallery (World of Codecraft): one PNG per frame, all frames stacked at the same spot, `opacity(1)` on the current one and `opacity(0)` on the rest.

**Mirror, tint, opacity.**
- Mirror: not possible. No transform is exposed (only `svg().spin()` rotates, and only `svg`). Ship mirrored frames.
- Tint: not possible for `image()`. `svg(path)` is a one-colour mask tinted by `text_color`. Ship graded copies (World of Codecraft ships `-n` night copies) or generate them at run time.
- Opacity: yes, `.opacity(n)` on the image or on any ancestor; it multiplies down the tree. `.opacity` can also be transitioned or looped.
- `.rounded(n)` on an image clips its corners. A rounded container does not clip its children to the curve (the mask is a rectangle).

**Limits.**
- File size: **16 MiB** per asset file (`MAX_ASSET_BYTES`).
- Texture size: one image becomes one atlas tile; atlas pages are 1024x1024 by default and grow to fit a bigger image up to the GPU's `max_texture_dimension_2d` (the device is created with the adapter's real limit). An image larger than that cannot be allocated.
- SVG rasters are capped at 8192 px per side (scaled down beyond that).
- Decoded images that are not currently drawn are kept only up to **128 MiB or 128 images**, most recent first; the rest are dropped and decoded again when shown.
- A GPU tile that is in neither of the last two frames is removed from the atlas and uploaded again when it reappears. An image fully outside the clip is skipped before upload.
- Paths are relative to `~/.config/herdr-app` (`mods/<name>/x.png`, also `data/<mod>/x.png`); `..` is refused; an absolute path is re-rooted under the app home and will not be found.
- Loading is asynchronous: nothing is drawn until the file is decoded, so a swap to a never-shown file can flash empty for a frame or more.

### Evidence

- Materialisation: `vendor/gpui-kit/crates/shell/src/materialize.rs:1486-1495`: `// HERDR: animated images need an identity to retain their frame state.` ... `let mut image = gpui::img(source).id(element_id(id, behavior.key.clone())); image.style().refine(&refinement);`
- No fit/grayscale/transform in the shell: `grep -rn 'object_fit|ObjectFit|grayscale' vendor/gpui-kit/crates/shell/src` finds nothing outside tests; default is `object_fit: ObjectFit::Contain` (`vendor/gpui-pre/src/elements/img.rs:141`).
- Loader: `vendor/gpui-pre/src/elements/img.rs:695-777`: `image::guess_format(&bytes)`; `ImageFormat::Gif => ...`; `ImageFormat::WebP => { ... animated = decoder.has_animation(); ...}`; `_ => decode_static_image(&bytes, format)?`; else `svg_renderer.render_single_frame(&bytes, 1.0)`.
- Static decode is one frame: `vendor/gpui-pre/src/platform.rs:3201-3226` (`DynamicImage::from_decoder` ... `SmallVec::from_elem(Frame::new(data), 1)`).
- Compiled codecs: `vendor/gpui-pre/Cargo.toml:352-371` (`bmp, dds, exr, ff, gif, hdr, ico, jpeg, png, pnm, qoi, rayon, tga, tiff, webp`; no `avif`). Extension list: `img.rs:213-219`.
- Animation: `img.rs:319-323` (`data.has_animation() && !cx.reduce_motion()` loads the remaining frames), `img.rs:330-349` (`if window.is_window_active() { ... let frame_duration = Duration::from(data.delay(state.frame_index)); if elapsed >= frame_duration { state.frame_index = (state.frame_index + 1) % frame_count; ...`), `img.rs:391-397` (`window.request_animation_frame()`), default delay `vendor/gpui-pre/src/assets.rs:175-179`.
- App test for animated images: `src/mods/render_tests.rs:752-831` (`animated_images_advance_with_explicit_and_implicit_ids`, source `image('https://images.example/animation-...gif')`, comment `// GPUI's image clock is wall time, not the test executor's clock.`).
- Herdr's own notes cache "HTTPS images (including animated WebP clips)" and show them with `image(media.path)`: `defaults/AGENTS.md:701`, `defaults/frame/whatsnew/release-notes.js:23`.
- Sampler: `vendor/gpui-pre-wgpu/src/wgpu_renderer.rs:1416-1421`: `label: Some("atlas_sampler"), mag_filter: wgpu::FilterMode::Linear, min_filter: wgpu::FilterMode::Linear, ..Default::default()`. Sprite shader: `vendor/gpui-pre-wgpu/src/shaders.wgsl:1295-1310` (`textureSample(t_sprite, s_sprite, input.tile_position)`), tile coordinates `shaders.wgsl:187-190`. One mip level: `vendor/gpui-pre-wgpu/src/wgpu_atlas.rs:215` (`mip_level_count: 1`). `padding: 0`: `wgpu_atlas.rs:358`.
- Painting: `vendor/gpui-pre/src/window.rs:5031-5131`: `let visible_bounds_snapped = self.snap_bounds(visible_bounds);`, early return when outside the content mask (5052-5054, before the atlas insert at 5060-5062), `let opacity = self.element_opacity();` (5118), primitive carries `content_mask`. Snapping: `window.rs:3189-3199`.
- Clip mask: `vendor/gpui-pre/src/style.rs:638-683` (`overflow_mask`), used in `vendor/gpui-pre/src/elements/div.rs:2547-2548`. Opacity multiplies: `vendor/gpui-pre/src/window.rs:4141-4156`, `div.rs:2544`.
- SVG via `image()`: `vendor/gpui-pre/src/svg_renderer.rs:81` (`SMOOTH_SVG_SCALE_FACTOR: f32 = 2.`), `198-218`, cap `273` (`const MAX_SIZE: f32 = 8192.0;`).
- Limits: `vendor/gpui-kit/crates/shell/src/assets.rs:27` (`MAX_ASSET_BYTES: u64 = 16 * 1024 * 1024`), path rules `assets.rs:74-84`; atlas page size `wgpu_atlas.rs:186-204` (`DEFAULT_ATLAS_SIZE` 1024, `min_size.min(&max_atlas_size).max(&DEFAULT_ATLAS_SIZE)`); device limits `vendor/gpui-pre-wgpu/src/wgpu_context.rs:447-449` (`.using_resolution(adapter.limits())`); idle cache `vendor/gpui-pre/src/app.rs:2906-2940` (`if bytes.saturating_add(size) > 128 * 1024 * 1024 || index >= 128`); tile retirement `vendor/gpui-pre/src/window.rs:3411-3421`.
- Docs: `vendor/gpui-kit/crates/shell/src/typings.rs:2082-2088` ("SVG, PNG, JPEG and other GPUI image formats"), `defaults/AGENTS.md:827-830`.
- Sprite sheet precedent for the clip: `defaults/mods/win98/sol.js:184` (`.relative()...overflow_hidden()` table) with absolutely placed card images (`sol.js:205`, `224`). Frame stack precedent: `world-of-codecraft: mods/world-of-codecraft/place.js:231-237`.

### Confidence

Confirmed in source for formats, animation, sampling, limits and the absence of nearest/crop/mirror/tint options.
Inferred: the clip-window sprite sheet (mechanism confirmed, exact use not seen), AVIF failing, edge bleed when scaled, rect-SVG being exact at 1 and 2 device px per art px (follows from the 2x raster and the sampler maths).

### Test in the spike

1. Clip-window sprite sheet: 8x8 sheet of 32x48 frames, show frame (c, r); check no neighbour frame leaks in, at zoom 1.0 and 1.2.
2. Crispness, judged from `herdr-app shot` (it saves the frame at physical pixel size): (a) 1x PNG at its logical size at scale 1.25 (expect blur), (b) Nx pre-scaled PNG sized in device pixels (expect a pixel-exact match with a nearest-neighbour reference), (c) rect-SVG at 2 device px per art px.
3. Animated GIF and animated WebP: plays at the file's delays; freezes when the window loses focus; flash on first swap to a new file; redraw rate while one GIF is visible (section 7 tooling).
4. Largest single image: 4096x4096, 8192x8192, 16384x8192 PNG; time to first paint and memory.

---

## 2. Native animation

### Answer

Exact signatures (from the generated type file and the JS prelude that validates the arguments):

| Call | Arguments, defaults, limits | What it does |
|---|---|---|
| `.transition(property, policy)` | `property`: `"opacity" \| "width" \| "height" \| "left" \| "top"`. `policy`: a number (duration in ms) or `{ duration = 0, delay = 0, easing = "ease-out" }`. `easing`: `"linear" \| "ease-in" \| "ease-out" \| "ease-in-out"` (cubic curves) | when the element's target value for that property changes in a later render, the drawn value travels there natively |
| `.spring(property, policy?)` | same properties. `{ response = 250 (ms), damping = 1, epsilon = 0.001 }` | same, as a spring; a retarget keeps position **and velocity** |
| `.frames(list, ms)` | `list`: non-empty array of strings. `ms` default 100, **minimum 16** (throws below) | replaces the element's children with one string at a time |
| `.loop(property, policy)` | same properties. `{ from, to, period = 1000 (min 100), easing = "ease-in-out" }` | swings the property from `from` to `to` and back every `period` ms, forever |
| `svg(path).spin(ms)` | `ms` default 1000, **minimum 100** | rotates an `svg` once per `ms` around its centre |

Behaviour that matters:

- **Only five properties** can be animated. No transform, scale, rotation, colour or background position. Length targets must be pixels (a `"50%"` target is left alone).
- **`.frames()` cycles text only.** If a frame list is present, the element's children are replaced by the current string. It cannot swap images or child elements. On an `image()` it does nothing (the image branch ignores children). The step index is `floor(clock / ms) % list.length` on one clock shared by all views, so all `.frames` with the same `ms` are in phase and the phase cannot be chosen.
- **`.loop()`** is a triangle wave (`x` goes 0 to 1 to 0), eased, value `from + (to - from) * eased(x)`. Opacity is clamped to 0..1. It wakes its view about 30 times a second. Two details:
  - It writes the property outright. A loop on `top` of an absolutely positioned element replaces its `top`. For a bob, loop an inner `relative()` wrapper (as pasture and clippy do).
  - Its pixel values are **not multiplied by the app zoom** (`gpui::px(value)`), unlike every other length a script writes.
- **`svg().spin()`** steps every 100 ms (10 fps) in the code, although the type comment says "about 30 fps". It works on `svg` only (one-colour icons).
- **Transition on `left`/`top` of an absolute element: smooth.** While it runs it asks for a frame every display refresh and is sampled natively. The sampled value is then rounded to whole device pixels by layout, so a moving sprite never sits between pixels.
- **Retargeting mid-way: yes.** State is keyed by element identity plus property. "The first value is adopted immediately; later target changes transition from the value sampled at that instant." A retarget starts a new run of the full `duration` from the current position (a reversal back to where it came from is shortened proportionally). Speed is not carried over for `transition`, it is for `spring`.
- **Identity.** The key is the element's `.id("...")`, else its position in the tree. Elements that get re-ordered (y-sorting) need a stable `.id()` or their motion state jumps to another element.
- **First appearance does not animate.** The transition must already be declared in the render before the one that changes the target (World of Codecraft: "Declare `transition` on every render ... adding it with the new target jumps there").
- **No end callback.** There is no `on_transition_end` or animation-frame hook in the API (a test even asserts `on_animation_frame` is absent). The Rust side has `transition_with_status` but the shell calls plain `transition`. The script must keep its own clock (`cx.timer.after(duration, ...)`), and to stop a walker mid-way it must compute the current position itself (`from + (target - from) * progress`).
- **Reduce motion.** `transition`, `spring` and animated images jump or freeze when the system asks for reduced motion (on Linux read from the XDG portal key `org.freedesktop.appearance` `reduced-motion`). `frames`, `loop` and `spin` do not check it.
- All of these stop when the view is not drawn. `herdr-app check` builds them once without scheduling frames.

### Evidence

- Types: `vendor/gpui-kit/crates/shell/src/typings.rs:1873-1892` (method docs), `2037-2060` (`MotionProperty`, `MotionEasing`, `TransitionPolicy`, `LoopPolicy`, `SpringPolicy`).
- JS prelude with defaults and range checks: `vendor/gpui-kit/crates/shell/src/engine/quickjs/mod.rs:5877-5967` (`const easing = policy.easing ?? "ease-out";`, `policy.response ?? 250`, `if (step < 16) throw new RangeError("frames interval must be at least 16 milliseconds");`, `if (period < 100) throw new RangeError("loop period must be at least 100 milliseconds");`).
- `.frames` replaces children with text: `materialize.rs:781` (`let frame_text = apply_loops(...)`) and `805-806` (`let children: Children = if let Some((current, list)) = frame_text { smallvec::smallvec![SharedString::from(list[current].clone()).into_any_element()] }`).
- Loop engine: `materialize.rs:2752-2755` (comment), `2764-2767` (one clock), `2950-2981` (`let x = if phase < 0.5 { phase * 2.0 } else { 2.0 - phase * 2.0 }`, `MotionProperty::Left => refinement.inset.left = Some(gpui::px(value).into())`, `next = next.min(1000.0 / 30.0)`), wake `2915-2946` (`cx.update(|cx| cx.notify(view))`).
- Spin: `materialize.rs:1442-1458` and `2885-2910` (`wake_view_after(Duration::from_millis(100), window, cx)`).
- Pixels only: `materialize.rs:3053-3067` (`let Some(Length::Definite(DefiniteLength::Absolute(AbsoluteLength::Pixels(pixels)))) = *target else { return; };`).
- Transition sampler: `vendor/gpui-kit/crates/base/src/motion.rs:260-362`: doc comment at 262-266, retarget branch at 325-347 (`state.from = sampled.clone(); state.target = target.clone(); state.started_at = now;`), `if cx.reduce_motion() || policy.duration.is_zero()` at 303, `window.request_animation_frame()` at 357-359. Spring: `motion.rs:567-652` ("an interrupted spring is redirected rather than restarted").
- Easing mapping: `materialize.rs:3069-3077` (`ease_in_cubic`, `ease_in_out_cubic`, `ease_out_cubic`).
- Identity: `materialize.rs:2453-2458` and `2466-2491`; `.id()` sets `behavior.key` at `3408-3413`.
- No callback: `grep -n -i 'transition_end|on_transition|on_animation|MotionStatus' typings.rs materialize.rs engine/quickjs/mod.rs` finds only `typings.rs:4868` (`assert!(!declarations.contains("on_animation_frame"));`).
- Reduce motion source: `vendor/gpui-kit/crates/base/src/reduce_motion.rs:18-22`.
- Docs: `vendor/gpui-kit/crates/shell/README.md:260-263` ("Motion is target-based, not a JavaScript frame callback ... length targets are currently pixels"), `defaults/AGENTS.md:922-931`.
- Uses: `herdr-layout-examples: pasture/mods/pasture/main.js:20-23` (`.loop("top", { from: 0, to: -15, period: 850 })`, `.transition("left", { duration: 4200, easing: "ease-in-out" })`), `defaults/mods/win98/clippy.js:75`, `herdr-pokemon-agents: RECIPE.md` ("a stop mid-walk must compute the current position"), `world-of-codecraft: RECIPE.md` (Watch out) and `place.js:218-223`.

### Confidence

Confirmed in source.

### Test in the spike

1. Tile-step walking: chain `left`/`top` transitions with `linear` easing, the next target set by `cx.timer.after(duration)`. Look for a hitch at each step boundary. Compare with one long linear transition to the far end of the corridor, retargeted on key release.
2. Retarget mid-way and reverse mid-way: the position must continue from where it is.
3. Re-order siblings (y-sort) during a transition: with `.id()` the motion must continue.
4. Camera and avatar moving in lockstep (same duration, linear): does the avatar stay on one screen pixel or jitter by 1 device px? Compare with a `spring` camera.
5. Check the reduce-motion flag on the real session: transitions must not jump.

---

## 3. Layout and layering

### Answer

- **Absolute positioning:** `.absolute()` plus `.left(n) .top(n) .right(n) .bottom(n) .inset(n)`, relative to the nearest `.relative()` ancestor. Negative values are fine (`.top(-35)`).
- **z-order:** purely paint order, which is child order: a later sibling is drawn over an earlier one. There is **no z-index** and no layering primitive for ordinary elements. To put a figure in front of another, emit it later. Depth sorting by feet-y is therefore a sort of the children array in `render()`, and a re-render is needed whenever the order has to change (a walker passing behind another figure or a roof).
  - Above everything in the block: Herdr overlays (`openOverlay`: window, dialog, popup) and the kit's own popover/tooltip layers.
- **Clipping:** `.overflow_hidden()` clips descendants to the element's rectangle, borders excluded. The mask is rectangular: `rounded()` on the container does not round the clip.
- **Camera:** a viewport `div().relative().size_full().overflow_hidden()` with one big absolute child (the world) whose `left`/`top` are the negative camera position. Children of the world (map image, figures, name tags) move with it. Putting `.transition("left", ...)`/`.transition("top", ...)` or `.spring(...)` on the world makes the camera glide natively. This is exactly what World of Codecraft does (world 3000x400 logical px). Things outside the viewport are clipped by the GPU; an image entirely outside is skipped.
- **Percentages and fractions:** a number is pixels; a string is `"auto"`, `"50%"`, `"12px"` or `"1rem"`; plus the reflected presets (`size_full()`, `w_full()`, `flex_1()`...). Percentages work for sizes and insets but **cannot be animated** (pixels only).
- **Pixel snapping:** layout runs in device pixels. Authored sizes and insets are rounded to whole device pixels before layout and box edges are snapped again after it. So every box, at any scale including 1.25, starts and ends on a device pixel.
- **Size of the block:** not a prop. `.on_size_change((size, cx) => ...)` on the root reports `{width, height}` in logical px including zoom (divide by `settings().zoom` to get script px).

### Evidence

- Length grammar: `vendor/gpui-kit/crates/shell/src/style.rs:587-613` (`"auto"`, `%`, `rem`, `px`), `README.md:237`; position methods `style.rs:113-118`.
- No z-index: `grep -n -i 'z_index|zindex' vendor/gpui-kit/crates/shell/src/typings.rs vendor/gpui-pre/src/style.rs vendor/gpui-pre/src/styled.rs` finds nothing.
- Child order as z-order in shipped code: `defaults/mods/win98/sol.js:223-224` (dragged cards and trails are appended last so they are on top), `herdr-layout-examples: pasture/mods/pasture/main.js:46-47, 55` (meadow image first, sheep after). Gallery: `world-of-codecraft: place.js:511` (`things.sort((p, q) => p.z - q.z)`) and RECIPE "Depth: units sort by their y position. Front cut-outs of buildings are drawn again above units standing behind them."
- Clip: `vendor/gpui-pre/src/style.rs:638-683`.
- Camera precedent: `world-of-codecraft: place.js:522-523` (`const layer = (id) => div().id(id).absolute().top(worldTop).left(-camX).w(WORLD.w).h(WORLD.h).transition("left", glide).transition("top", glide);`).
- Snapping: `vendor/gpui-pre/src/taffy.rs:45` (`taffy.disable_rounding()`), `283-299` (comment: "We pixel-snap by rounding in device-pixel space ... all authored absolute lengths are rounded in `to_taffy`"), `488-489` (`inset: self.inset.to_taffy(rem_size, scale_factor), size: ...`), `524-526` (`round_to_device_pixel(self.to_pixels(rem_size).0, scale_factor)`), `345-378` (post-layout edge snapping).
- Size reporting: `defaults/AGENTS.md:906-909`; `herdr-jumpy-critter: RECIPE.md` ("`on_size_change` reports window pixels. Divide by `settings().zoom`").

### Confidence

Confirmed in source (z-order by paint order is GPUI's design and is what every example relies on; the absence of z-index is confirmed by search).

### Test in the spike

1. A 4096x3072 world inside a clipped viewport, camera transition across it: smoothness and frame time.
2. One big map image against the same map cut into 1024 px chunks: pan hitching (chunks are uploaded when they enter and dropped two frames after they leave).
3. y-sort re-ordering while figures move (with section 2 test 3).

---

## 4. Drawing

### Answer

- **`window.paint_path(path, background)`** returns an element that fills or strokes vector geometry. `PathBuilder.fill()` or `PathBuilder.stroke(width)`, then `move_to, line_to, curve_to, cubic_bezier_to, arc_to, add_polygon, close, dash_array, build()`. Coordinates are pixels or percentages of the element's box.
- **`Background`:** `solid(color)`, `linear_gradient(angle, from, to)` with exactly **two stops** (`Background.stop(color, percentage)`), `pattern_slash(color, width, interval)`, `checkerboard(color, size)`, plus `.opacity(f)` and `.color_space("srgb" | "oklab")`. **Nothing radial or conic** exists, in the JS API or in the renderer (four background kinds in total).
- `.bg()` takes a colour only (`#rgb`, `#rrggbb`, `#rrggbbaa` or a theme token). A gradient on an element is done by laying a `paint_path` rectangle behind the content (as win98's title bars do).
- **Blend modes:** none. Every pipeline uses normal alpha blending. No multiply, add or screen. Night, light and tint effects must be built from alpha: a translucent dark quad over the scene, pre-rendered glow PNGs (a radial falloff baked into the image), or a night-graded copy of the map cross-faded with `.opacity` (World of Codecraft does the latter).
- **Shadows:** box shadows only, through the nullary presets (`shadow_sm`, `shadow_md`, `shadow_lg`, ...). The general `shadow(...)` is deliberately not bound. No text shadow (section 6). A drop shadow under a figure is a translucent `rounded_full()` div or a small PNG.
- **Opacity on containers:** `.opacity(n)` applies to the element and everything in it. It multiplies into each primitive; it is not a group composite, so overlapping children show through each other when faded.
- **Per-pixel drawing:** no canvas, no pixel buffer, no shader, no `data:` image. Three workarounds exist:
  1. **Generate image files at run time.** The mod runtime has `fs/promises` (`readFile` returns bytes, `writeFile` takes bytes; it may read in the home folder and write under `~/.config/herdr-app`) and `zlib` (`deflateSync`, `inflateSync`), and `exec()` can run ImageMagick (installed here as `/usr/bin/magick`). So a mod can scale, mirror, recolour and composite PNGs itself and then show the result with `image("data/<mod>/...")`. The Pokemon mod does exactly this with `magick ... -scale 200%`.
  2. **Rectangles as pixels.** `div`s snap to device pixels, so a sprite drawn as a list of coloured rectangles is crisp at any scale. Two gallery mods do this (herdr-office, galley). It costs one element per colour run, so it suits small flat art, not 20 detailed chibis.
  3. **Glyphs** (section 6).

### Evidence

- Types: `vendor/gpui-kit/crates/shell/src/typings.rs:2163-2192` (`PathBuilder`, `Background`), `2283-2291` (`paint_path`), `2006-2007` (`PathCoordinate = number | \`${number}%\``).
- Background kinds in the renderer: `vendor/gpui-pre/src/color.rs:745-750` (`Solid = 0, LinearGradient = 1, PatternSlash = 2, Checkerboard = 3`), two stops `color.rs:784` (`colors: [LinearColorStop; 2]`). `grep -n 'radial|conic' color.rs shaders.wgsl` finds nothing.
- `.bg` colour only: `vendor/gpui-kit/crates/shell/src/style.rs:488` (`"bg" => refinement.bg(color!())`).
- Blending: `vendor/gpui-pre-wgpu/src/wgpu_renderer.rs:717-726` (`wgpu::BlendState::PREMULTIPLIED_ALPHA_BLENDING` or `ALPHA_BLENDING`), `819`, `826-849`.
- Shadows: `style.rs:63-65` ("`shadow` — takes a `Vec<BoxShadow>`; the `shadow_*` presets are nullary and already reflected").
- Opacity: `style.rs:161-164` ("Sets the opacity of the element and everything in it, from 0 to 1."), `vendor/gpui-pre/src/window.rs:4141-4156`.
- Gradient layer idiom: `defaults/mods/win98/kit.js:190-200` (`window.paint_path(RECT(), Background.linear_gradient(angle, from, to)).absolute().top(0).left(0).size_full()`).
- No canvas: the exported functions of the type file contain no `canvas` (`grep -n -i 'canvas|shader|webgl' typings.rs` is empty).
- Runtime file and zlib modules: `typings.rs:3768-3773` (`declare module "zlib" { deflateSync ... inflateSync ...}`), `3811-3823` (`readFile(path): Promise<Uint8Array>`, `writeFile(path, contents: string | Uint8Array)`), `defaults/AGENTS.md:1030-1031` ("`import * as fs from "fs/promises"` (read in home, write under `~/.config/herdr-app`)"), capabilities `src/mods.rs:1143-1152`.
- Generated assets shown from `data/`: `herdr-pokemon-agents: mods/pokemon-agents/sprites.js:7-8, 92, 131` (`DATA_REL = "data/pokemon-agents"`, `"-scale", \`${scale * 100}%\``, `path: \`${DATA_REL}/sprites/...\``).
- Night by opacity: `world-of-codecraft: place.js:527` (`image(.../nuit-${tl.k}.png)....opacity(nightK)`).

### Confidence

Confirmed in source. Generating PNGs in pure JS (zlib plus an own PNG writer) is inferred from the declared modules; generating them with ImageMagick is proven by the Pokemon mod.

### Test in the spike

1. Write a PNG from the mod (ImageMagick first, pure JS second) into `data/clankshire/` and show it; change it and check whether the picture updates under the same name or needs a new file name.
2. Night: a translucent quad over the world, and a night copy of the map cross-faded by an `.opacity` transition; check cost and look.

---

## 5. HiDPI

### Answer

- **Units.** A number a script writes is "script px". The shell multiplies it by the app zoom to get GPUI logical px. The window's scale factor then turns logical px into device px:
  `device px = script px x settings().zoom x display scale`.
- **At a display scale of 1.25** (Wayland fractional scale; GPUI takes the exact factor, here `scale / 120`):
  - Layout snaps all boxes to device pixels, so edges and 1 px lines stay sharp.
  - An image whose device size is not exactly its texel size is bilinear-resampled. A 32x48 sprite in a 32x48 box becomes 40x60 device px: soft. An image with no explicit size gets its pixel size in logical px, so it is also scaled by 1.25.
  - Text is rasterised at the device size, so ordinary fonts are sharp; a pixel font is only sharp when its device size is a whole multiple of its design size.
  - **Mods cannot read the display scale.** The `herdr` module's `window()` has platform, title bar, buttons, maximized, fullscreen, active. The kit's `window` global has `rem_size()`, `viewport_size()`, `bounds()`. `herdr-app status` prints zoom but not scale.
- **`settings().zoom`** is the person's app zoom, 0.5 to 3, changed by the zoom keys, written to `settings.json`. It scales terminals, mods and the layout's px sizes. On first start it is picked from the system's text scaling (and 1.15 on a logical width of 2400 or more). It is not the display scale.
- **How win98 stays crisp** (it handles zoom and its own 1x/2x switch, not fractional display scale):
  - `unit()`: `k = scale() / zoom; u(n) = n * k`. Dividing by zoom cancels the multiplication the shell applies, so `u(n)` is always `n x scale()` logical px. `scale()` is the mod's own "Small/Large Fonts" choice (1 or 2) in shared state.
  - Everything is sized through `u()`: bevel borders `u(1)`, text `text_size(u(11))` with `line_height(\`${u(13)}px\`)` in the pixel font at its design size.
  - Layout sizes in the JSON are rewritten for the current zoom by `fitLayout()` (`layout.resize`, `layout.set`); the shipped `win98.json` shows values such as `25.714` and `4.286`, i.e. 18 and 3 divided by a zoom of 0.7.
  - Art comes on its own pixel grids: rect-SVG icons in 32 px, 16 px (`-sm`) and 9 px (`-xs`) versions chosen by size, and `banner.png` (21x110) or `banner@2x.png` (42x220, made with `-filter point -resize 200%`) chosen by `scale()`.
  - Where the kit does not apply zoom, it compensates by hand: `Background.checkerboard(color, u(1) * zoom)`.
  - Its README claim "whole device pixels at any zoom" holds for integer display scales. On 1.25 a Win98 pixel is 1.25 device px, so its icons and fonts are resampled (inferred, not observed).
- **What this project needs:** a device-pixel unit `dp(n) = n / (zoom x displayScale)` and art pre-scaled by an integer N, so that one art pixel is exactly N device pixels. Detecting `displayScale` options:
  1. `exec("hyprctl", ["monitors", "-j"])` (Hyprland is this user's compositor; `/usr/bin/hyprctl` exists),
  2. compositor-independent: `exec("herdr-app", ["shot", file])` and divide the PNG's pixel width by `window.viewport_size().width`,
  3. a manual value in the mod's settings as fallback.

### Evidence

- Zoom to script px: `vendor/gpui-kit/crates/shell/src/value.rs:12-23` (`// HERDR: one app-wide zoom applied to every pixel length a script writes` ... `px(value * f32::from_bits(PIXEL_SCALE.load(...)))`), set by `src/settings.rs:712` (`gpui_shell::set_pixel_scale(s.zoom)`); range `src/settings.rs:641-642`; first start `src/settings.rs:718-725`; docs `defaults/AGENTS.md:666-667`.
- Fractional scale: `vendor/gpui-pre-linux/src/linux/wayland/window.rs:1204-1209` (`self.rescale(scale as f32 / 120.0)`).
- Intrinsic image size in logical px: `vendor/gpui-pre/src/assets.rs:81` (`scale_factor: 1.0`), `169-172`, `vendor/gpui-pre/src/elements/img.rs:357-389`.
- Nothing exposes the scale: `defaults/herdr.d.ts:249-259` (`window()` fields), `vendor/gpui-kit/crates/shell/src/typings.rs:2303-2314` (`rem_size`, `viewport_size`, `bounds`), `src/window.rs:3782-3796` (status fields: `zoom`, `font_size`, `ui_font_size`, ...). `grep -n scale_factor src/mods.rs vendor/gpui-kit/crates/shell/src/engine/quickjs/window_api.rs` is empty.
- win98: `defaults/mods/win98/kit.js:4-6` ("Win98 is drawn in whole device pixels. `unit()` gives u(n): n Win98 pixels in layout px, so a 1 px bevel stays one crisp pixel at any zoom"), `40-51` (`scale()`, `unit()`), `78-80` (`root`), `198-200` (dither), `205-208` (`icon`), `444-479` (`fitLayout`); `defaults/mods/win98/menu.js:206` (`banner${scale() === 2 ? "@2x" : ""}.png`); `defaults/mods/win98/art/generate.ts:18` (rect SVG, `shape-rendering="crispEdges"`), `39`, `118`; `defaults/layouts/win98.json` (`"height": 25.714`, `"width": 4.286`, `"font_size": 22.857`); `defaults/mods/win98/README.md`.
- Shot is physical size: `defaults/AGENTS.md:65-71` ("at the window’s physical pixel size"), `src/control.rs:149-152` (`window.render_to_image()`).

### Confidence

Confirmed in source for the unit chain, the missing scale API and the win98 mechanics. Inferred: win98 being soft at 1.25.

### Test in the spike

1. Detect the scale both ways (hyprctl; shot width / viewport width) and compare.
2. Pixel-exactness at 1.25 with `dp()` sizing, at zoom 1.0 and after pressing the zoom keys.
3. Move the window to a monitor with another scale: does the mod get a size change to re-detect on?
4. Shipped Herdr 98 layout at 1.25 as a reference for "what happens if you do nothing".

---

## 6. Text

### Answer

- **Custom fonts:** `.ttf`, `.otf` and `.ttc` files in `~/.config/herdr-app/fonts/` or in any mod's `fonts/` folder are loaded at start and again when the look changes (layout switch, settings change). A file is loaded once per path: replacing a font file under the same name is not picked up until the app restarts.
- **Using them:** `.font_family("Family Name")` on any element (inherited by children), `.text_size(n)` (px, follows zoom), `.line_height(n)` (a bare number is a multiplier, a string such as `"13px"` is a length), `.font_weight(100..900)`, `italic()`, `underline()`, `line_through()`, `text_color(c)`, `text_bg(c)`, alignment and truncation presets. The layout's `ui_font` sets the default family for its mods. `fonts()` from the `herdr` module lists the installed families.
- **Text shadow or outline:** none. The text style has colour, background, underline, strikethrough, weight and style only. For a name tag: a translucent dark plate behind light text (the Minecraft look), or the same text drawn again one device pixel offset in a dark colour underneath.
- **Colour fonts:** on Linux a glyph is drawn in colour when its font has a **COLRv1** glyph for it (or the font's PostScript name is exactly `NotoColorEmoji`). COLRv1 is rendered by Herdr's own renderer with limits (2048 px per side, about 1 MP, 4096 paint nodes per glyph). A COLRv0-only or bitmap-only (CBDT/sbix) custom font is not detected as colour and is drawn as plain outlines in the text colour (inferred from the detection code).
- **Monochrome bitmap strikes** are used when the font has one at exactly the requested pixel size.
- **Pixel fonts:** rasterised at `font size x display scale` with hinting. They are crisp when that is a whole multiple of the design size, so set `text_size(dp(designPx x N))`.
- **Sprite frames as glyphs + `.frames()`** (the idea in the handoff): technically possible with a COLRv1 font, and it would animate with no script. I do not recommend it as the main route: the font is only reloaded at start or on a look change (bad for "add a character while running"), the build pipeline is harder than PNG sheets, and `.frames` cannot vary frame times or phase.

### Evidence

- Loading: `src/settings.rs:776-803` (`dirs = vec![home.join("fonts")]; dirs.extend(... mods/*/fonts)`, `matches!(e..., "ttf" | "otf" | "ttc")`, `if font && !loaded.contains(&path)`), called at `src/main.rs:165` and `src/window.rs:851-855`; docs `defaults/AGENTS.md:342-345`.
- Style methods: `vendor/gpui-kit/crates/shell/src/style.rs:147-160`, `488-494`; `fonts()` at `src/mods.rs:934`.
- No shadow: `vendor/gpui-pre/src/style.rs:438-478` (`TextStyle` fields); `grep -n 'text_shadow|TextShadow' style.rs styled.rs` is empty.
- Colour detection: `vendor/gpui-pre-wgpu/src/cosmic_text_system.rs:1188-1196` (`let is_emoji = loaded_font.is_known_emoji_font || crate::colr::has_glyph(...)`), `1599-1602` (`postscript_name == "NotoColorEmoji"`), `vendor/gpui-pre-wgpu/src/colr.rs:146-152` (`get_with_format(GlyphId::new(glyph), ColorGlyphFormat::ColrV1)`), limits `colr.rs:21-24`, raster sources `cosmic_text_system.rs:652-660` (`Source::ColorOutline(0), Source::ColorBitmap(StrikeWith::BestFit), Source::Outline` for colour glyphs; `Source::Bitmap(StrikeWith::ExactSize), Source::Outline` otherwise), size `cosmic_text_system.rs:614` (`pixels_per_em = (pixel_size * params.scale_factor) as u16`), hinting `649`.
- COLR tests: `tests/colrv1.rs`, `vendor/gpui-pre-wgpu/test-assets/README.md`.
- win98 pixel fonts: `defaults/mods/win98/kit.js:34-35, 78-80`, `defaults/mods/win98/README.md`.

### Confidence

Confirmed in source for loading, style surface, the missing shadow and COLRv1. Inferred: COLRv0 and bitmap colour fonts not rendering in colour for a custom font; pixel-font crispness rule.

### Test in the spike

1. A pixel font (Silkscreen, Pixelify Sans from `assets/fonts/`) in `mods/<name>/fonts/`: crisp at `dp(8 x N)`? Blurry when the tag text is centred in a wider box (prefer a shrink-wrapped tag)?
2. Name tag legibility: plate versus doubled text.
3. Optional: a tiny COLRv1 test font with two glyphs and `.frames([...], 120)`.

---

## 7. Cost model and limits

### Answer

**When `render()` runs:**
- after `cx.notify()` (from an event handler, a timer or a task),
- when live Herdr data **that this copy has read** changes (`agents()`, `spaces()`, `panes()`, `terminals()`, `focused()`, `layout()`, `window()`, shared state...): reads are tracked per copy and only readers are refreshed,
- on hot reload and on a theme change.
It does **not** run per frame. Native animation never enters the script.

**What a redraw costs.** Three levels:
1. A clean frame replays cached output: no script, no rebuild.
2. A native wake of the mod's view (a transition frame, a `.loop`/`.frames` step, an animated image frame) rebuilds that view's elements from the stored description, lays them out and paints them. No script.
3. `cx.notify()` adds the script `render()` in front of level 2.
In all cases the window's own root render runs and the whole window is presented again (this is what the guide means by "every redraw of a mod redraws the whole window"); other mods and terminals are cached and are not rebuilt.

**Numbers found in the sources** (none measured here):
- The kit's own budget for describing a 40x5 grid panel (a few hundred nodes) from script is 1.5 ms in a release build.
- A view that redraws on every frame cost "around 60% of a core on an idle window" for the kit's old FPS HUD.
- World of Codecraft reports about 27% of a core with animations on and about 10% with them off, on an M2 Pro.

**Hard limits in code:**
- `render()` and layout callbacks are interrupted after **50 ms**; event and task handlers after 500 ms; module evaluation after 5 s.
- JS heap 256 MiB, stack 1 MiB per runtime.
- Asset file 16 MiB; idle decoded images 128 MiB / 128 images (section 1).
- Asset change scanning stops at 2000 files per changed mod folder.
- No element-count limit was found. Unknown where it starts to hurt.

**Guidance in the docs:** "Animate natively, never with a timer ... Timers are for data (a clock, a fetch), and only as often as what they show changes." The stated reason is battery, not correctness.

**Are 10 to 60 Hz timers viable for a few moving sprites? Yes.**
- `cx.timer.every(ms)` has no minimum interval; the interval is measured from the end of one call (no pile-up); timers keep running while the mod is hidden, so the mod must stop them itself.
- Shipped code does it: win98 Solitaire's win animation runs `cx.timer.every(33, ...)` with `cx.notify()` on each tick and up to 300 trail cards plus the deck as absolutely positioned images.
- Gallery code does it: Jumpy Critter runs its game loop at `cx.timer.every(16, ...)`; World of Codecraft uses one shared 100 ms timer that notifies only when a visible frame index changed.
- Rough ordering of the animation routes by wake rate: a shared script timer at 8 to 10 Hz (8 to 10 redraws a second, only while something animates) is the cheapest; `.loop` wakes at about 30 Hz; an animated GIF or a running transition wakes at the display's refresh rate.

**Measuring tools:**
- `HERDR_APP_BENCH=<file>` makes the app append one JSON line per second: `scripts`, `script_ms`, `materialize`, `materialize_ms`, `window` (draws), `window_ms`, `frame_ms`, and terminal counters.
- The FPS HUD: `import { show_fps_monitor, hide_fps_monitor } from "gpui-fps"`; `show_fps_monitor({ anchor, frame_budget })` from `init`, an event handler or a task. It shows MAX FPS, FRAME ms, P95, dropped frames, GPU, CPU and memory. No shipped Herdr mod uses it, so its availability inside Herdr is by code reading only.
- `herdr-app shot` for pixel checks; `herdr-app status` for mod errors.

### Evidence

- Render triggers: `defaults/AGENTS.md:894-897`; `src/mods.rs:631-665` (`LiveReads`, `snapshot_changed`), `src/window.rs:1675-1688`.
- Three levels: `vendor/gpui-kit/crates/shell/src/view.rs:1-23` (diagram: "dirty view render -> snapshot still valid? -> materialize (no VM)"), `287-309`; caching `vendor/gpui-kit/crates/shell/src/root.rs:886-899` and `src/window.rs:4188-4190, 4493-4497` ("A view drawn again only when it changed: a terminal's output then redraws that terminal, not every mod and pane in the window"); README `vendor/gpui-kit/crates/shell/README.md:291-295`.
- Budget: `vendor/gpui-kit/crates/shell/src/tests/benchmark.rs:312-313` ("the doc's 1.5 ms budget is for a release build").
- 60% figure: `vendor/gpui-kit/crates/fps/README.md:139-147` ("Why there is no `continuous` option": "a HUD driving the frame loop was paying a full layout and paint per frame — around 60% of a core on an idle window").
- 27% / 10%: `world-of-codecraft: RECIPE.md` ("about 10 % of a core instead of 27 % on an M2 Pro").
- Limits: `vendor/gpui-kit/crates/shell/src/engine/quickjs/sandbox.rs:407-409` (256 MiB), `417-419` (1 MiB), `436-443` (`render: Duration::from_millis(50), event: Duration::from_millis(500), detached: Duration::from_secs(5)`), installed at `engine/quickjs/mod.rs:1726-1728`; `src/window.rs:5007` (`const MAX_FILES: usize = 2000`).
- Timers: `vendor/gpui-kit/crates/shell/src/engine/quickjs/scheduler.rs:616-700` (no clamp; "this implementation keeps ticking"); `defaults/AGENTS.md:821-824` ("Its timers keep running while hidden, so poll gently").
- Timer precedents: `defaults/mods/win98/sol.js:113-128` (`this.anim = cx.timer.every(33, cx => { ... if (this.trails.length > 300) this.trails.shift(); ... cx.notify(); })`), `herdr-jumpy-critter: mods/jumpycritter/main.js:19, 69` (`this.ticker = cx.timer.every(16, (c) => this.tick(c));`), `world-of-codecraft: place.js:279-283`.
- Guidance: `defaults/AGENTS.md:922-931`.
- Bench: `src/bench.rs:1-2, 63-90`. FPS: `vendor/gpui-kit/crates/shell/src/typings.rs:3656-3687`, module registered at `engine/quickjs/mod.rs:1306`, `vendor/gpui-kit/crates/fps/README.md`.

### Confidence

Confirmed in source for triggers, levels, limits and timers. The cost figures are documented claims by others, not measurements. Element-count ceiling: unknown.

### Test in the spike

With `HERDR_APP_BENCH` and the FPS HUD, on the real monitor, for a scene of 1 map + 20 figures + 20 name tags:
1. idle, nothing animating: `window` draws per second must be about 0;
2. all 20 figures cycling frames from one shared timer at 8, 10, 15, 30 and 60 Hz: `script_ms`, `materialize_ms`, `frame_ms`, process CPU;
3. the same with 20 animated GIFs instead of the timer;
4. 5 figures walking by transition plus a gliding camera;
5. the same scene with 100 and 300 figures to find where frame time passes 4 ms;
6. the same with a terminal overlay window open on top.

---

## 8. Sound

### Answer

- **`playSound(sound)`** takes `"done"`, `"blocked"` (the attention sounds, or the files `settings.json` names) or a file path, absolute or relative to `~/.config/herdr-app`. It returns at once.
- **How it plays on Linux:** a new thread starts an external player with the file as its only argument, trying in order `paplay`, `pw-play`, `ffplay -nodisp -autoexit -loglevel quiet`, `mpg123 -q`, `mpv --no-video --really-quiet`, until one exits successfully. All five are installed on this machine, so `paplay` is used.
- **Formats:** documented as MP3. In practice it is whatever the first working player decodes; `paplay` uses libsndfile (1.2.2 here, which reads MP3, WAV, OGG, FLAC). Non-MP3 is inferred, not documented.
- **Overlap:** yes. Every call is its own thread and process, nothing is queued or cancelled.
- **Loop, volume, stop:** no parameters for any of them.
- **Length limit:** a player still running after **15 s** is killed, and because that counts as a failure the next player in the list is then tried with the same file, so a long file would start over (up to five times here). `playSound` is for short effects only.
- `playSound` does not check `settings().sounds.enabled`; a mod must check it itself (win98's `sfx()` does). `HERDR_APP_NO_SOUND` mutes everything.
- **Latency:** one process spawn per sound. Unknown in ms; test.
- **Other audio paths:** only running a player yourself.
  - `exec("paplay", ["--volume=32768", file])` gives volume control. `exec` kills its child at the timeout (30 s by default, 10 min at most).
  - Looping music needs a process that outlives `exec`: a detached shell command, or a terminal started through herdr-core (`hc run -- mpv --loop ...`), stopped by the mod on `close()`.
  - There is no audio API in the JS runtime (no Web Audio).

### Evidence

- API: `defaults/herdr.d.ts:41-43`; binding `src/mods.rs:1015-1018`.
- Implementation: `src/sound.rs:15-27` (`PLAYERS`, `PLAYER_LIMIT: Duration = Duration::from_secs(15)`), `30-51` (`play`: `std::thread::spawn(move || { ... play_file(&path) ...})`, `HERDR_APP_NO_SOUND`), `96-105` (`for (program, args) in PLAYERS { match run(program, args, path) { Ok(()) => return Ok(()), Err(e) => errors.push(...) } }`), `107-131` (`Ok(None) if start.elapsed() > PLAYER_LIMIT => { let _ = child.kill(); ... return Err("took too long".into()); }`).
- This machine: `command -v paplay pw-play ffplay mpg123 mpv` all resolve under `/usr/bin`; `libsndfile 1.2.2-4`.
- win98 usage: `defaults/mods/win98/kit.js:406-413` (checks `settings()?.sounds?.enabled` and its own mute, then `playSound(\`${ASSETS}/sounds/${name}.mp3\`)`); sounds are MP3 files of 2 to 49 KB (`defaults/mods/win98/sounds/`).
- `exec` timeout and kill: `src/mods.rs:754-765`, `767-803` (`let _ = child.kill();` at 794, `"{command} took longer than {} s and was stopped"` at 796).

### Confidence

Confirmed in source for the mechanism, overlap, the 15 s limit and the missing loop/volume. Inferred: non-MP3 formats, the restart-with-next-player effect in practice. Unknown: latency.

### Test in the spike

1. Time from key press to sound for a 100 ms step or blip effect.
2. Three sounds fired within 100 ms: all audible?
3. OGG and WAV through `playSound`.
4. A 20 s file: confirm it is cut and restarted, then rule it out.
5. Music through a detached `mpv` or an `hc run` terminal: start, volume, stop on `close()` and on layout switch.

---

## 9. Prior art

### Answer

**Shipped: Herdr 98 (`defaults/mods/win98`).**
- Moving things by absolute position: cards are `image()` elements at `.absolute().left(u(x)).top(u(y))` inside a `.relative()...overflow_hidden()` table.
- Timer-driven animation: the Solitaire win cascade recomputes positions every 33 ms and re-renders (`cx.timer.every(33, ...)`, up to 300 trail cards).
- Native loops for small motion: Clippy bobs with `.loop("top", { from: 0, to: u(-5), period: 800 })`; badges blink with `.loop("opacity", ...)`.
- Crispness: `u()` unit, per-size pixel grids, `@2x` PNG (section 5).
- Sounds: short MP3s through `playSound`.

**Example: pasture (`herdr-layout-examples/pasture`).**
- Scene: `div().relative().size_full().overflow_hidden()` with `image("mods/pasture/meadow.svg").absolute().size_full()` as the background, then one absolutely positioned element per agent.
- Motion: every sheep has `.id(\`sheep-${a.address}\`)` and `.transition("left", { duration: 4200, easing: "ease-in-out" })`; a 4.2 s timer only changes the target x. Bouncing and grazing are `.loop("top", ...)` on an inner `relative()` body. Poses are three static SVGs chosen by status.
- Its recipe states the rules: "Animate natively ... The drift timer changes data, not frames" and "Key sheep by the agent's address, not its index".

**Gallery** (repos with the topics `herdr-layout` / `herdr-mod`, which is what herdr.dev/layouts and /mods list). Sprite-heavy or game-like entries, with what I read in their files:

| Repo | What it shows | Technique |
|---|---|---|
| `kevinpardo/world-of-codecraft` | isometric pixel village, every agent a hero that walks to a place per activity; camera glides and follows; minimap; day and night | **Closest to this project.** World baked into 1000 px wide PNG tiles, night copies overlaid with `.opacity`; world layer with `.transition("left"/"top")` as camera; heroes y-sorted, building "front cut-outs" drawn again above them; each walk leg a native linear `left`/`top` transition; frames as stacked PNGs with opacity 0/1; one shared 100 ms timer that only notifies when a frame changes; an "Animations" toggle. Art at 2x. 3372 PNG files. |
| `mathieucroset/herdr-pokemon-agents` | a strip where every agent is a sprite walking back and forth | Animated GIFs played by `image()`, made at run time with ImageMagick (`-scale 200%`, nearest); walking by `.transition("left", { duration: walk time, easing: "linear" })`; a 250 ms logic timer; `.frames(["z","zZ","zZz","zZ"], 700)` for sleep bubbles. Tested on Linux, app 0.1.12. |
| `franky5440-afk/herdr-traveler` | "Pixel RPG layout": agents as party members with animated full-body sprites | 144x192 GIFs shown at 72x96, "that `image()` plays natively, no timer"; map picture as pane background. |
| `adamentwistle/herdr-jumpy-critter` | a one-button flappy game in an overlay | Real-time loop `cx.timer.every(16, ...)` with `cx.notify()` per tick; keyboard via `track_focus` + `on_key_down`, ignoring `event.is_held`; three PNG frames. |
| `DustyPolk/herdr-office`, `zuccs/herdr-office-layout`, `ondrapopik/herdr-galley-layout` | pixel offices and a galley with little workers | Sprites drawn as lists of coloured rectangles (`div`s), sized by a pixel unit; walking by `transition`; `loop` and `frames` for small motion. |
| `Jiqize/herdr-kaiju` | isometric city, agents as monsters | PNG frames, one-shot `cx.timer.after` only, `.loop()` for shaking and blinking; own 7 MB pixel font in `fonts/`. |
| `mukiwu/herdr-crew-rpg`, `adamentwistle/herdr-territory`, `adamentwistle/herdr-woolhill`, `TwoD97/neon-borough`, `izerozlu/herdr-critters`, `pilmokim/herdr-pixel-spaces` | RPG battlefield, repo as a live map with agents moving, idle game, town, critters, 8x8 sprites | descriptions only, files not read (crew-rpg and territory recipes were fetched but not analysed in depth) |

Going by the descriptions and the files I read, none of them has a **keyboard-walked avatar on a scrolling map**. The pieces exist separately (camera and walking heroes in World of Codecraft, keyboard game loop in Jumpy Critter).

**Lessons they wrote down** (their recipes' "Watch out" sections):
- Give every moving element a stable `.id()`; declare its `transition` on every render, also while standing.
- To stop a walker mid-way, compute its current position in the script.
- Do not reference an image before its file exists (older app versions cached the miss; the current guide says a later save repairs it).
- Image paths are relative to the Herdr home; World of Codecraft says images and hot reload fail through symlinks (the current source follows links for assets, `src/main.rs:158`; hot reload through a symlink is untested).
- `on_size_change` reports zoomed px: divide by `settings().zoom`.
- Dozens of hot reloads can exhaust the mod's JS heap; restart the window (0.1.14's changelog fixed one such leak).
- `herdr-app check` does not catch everything; look at the window.

### Evidence

- win98: `defaults/mods/win98/sol.js:113-128, 143, 184, 205, 223-224`; `clippy.js:75`; `taskbar.js:305, 420`; `kit.js:406-413`.
- pasture: `herdr-layout-examples: pasture/mods/pasture/main.js:9-12, 13-29, 46-47`; `pasture/RECIPE.md` (Built from, Watch out).
- Gallery list: `gh search repos --topic herdr-layout` and `--topic herdr-mod` (2026-11-10); `defaults/AGENTS.md:432-464` for how the gallery is fed.
- World of Codecraft: `world-of-codecraft: RECIPE.md` (lines 45, 69-73, 194-196, 214-232), `mods/world-of-codecraft/place.js:218-223, 231-237, 279-283, 511, 514-527`.
- Pokemon agents: `herdr-pokemon-agents: RECIPE.md` (Built from: Motion, Art; Watch out), `mods/pokemon-agents/main.js:113, 302, 320, 332`, `sprites.js:86-95`.
- Traveler: `herdr-traveler: RECIPE.md` (Built from, `traveler-agents`).
- Jumpy Critter: `herdr-jumpy-critter: mods/jumpycritter/main.js:19, 53-70, 87-90`, `view.js` (`hero()`), `RECIPE.md`.
- Office, galley, kaiju: `herdr-office: RECIPE.md:18, 91-92, 101`, `herdr-galley-layout: galley/RECIPE.md:100`, `herdr-kaiju: RECIPE.md:71-73`.

### Confidence

Confirmed in source (read from the files). The gallery rows marked "descriptions only" are documented by their repo description only.

### Test in the spike

Install nothing from the gallery. If a reference is wanted, read World of Codecraft's `place.js` side by side while building the spike; it is the nearest working design.

---

## Verdict

**Yes.** A top-down map with a baked map image, about 20 animated 32x48 sprites, name tags and a keyboard-driven avatar can be built inside one mod. Each piece has a working precedent in shipped or gallery code, and nothing in the renderer forbids it. Richly detailed scenes cost nothing extra because the map is one baked picture; the chibis are small images. Plan B (an own game window on herdr-core) is not needed for rendering reasons.

Four things are not given and must be designed around:
1. **Crisp pixels at 1.25 take work**: no nearest-neighbour sampling and no display-scale API.
2. **No mirror, tint, blend modes or radial gradients**: bake the variants (offline or at run time).
3. **No transition-end callback and no z-index**: the script keeps the clock and sorts the children.
4. **Always-on animation has a cost that nobody has measured for this scene**; the cheapest route is a slow shared timer, and animated images freeze when the window is not focused.

### Recommended technique per piece

**Units.** One helper used for every length:

```js
const zoom  = Number(settings()?.zoom) || 1;   // app zoom, the shell multiplies every script px by it
const scale = this.displayScale;               // 1.25 here; not exposed, detect it (section 5)
const dp = (n) => n / (zoom * scale);          // n device pixels, as script px
const N  = 2;                                  // device pixels per art pixel, a whole number
const a  = (n) => dp(n * N);                   // n art pixels, as script px
// .loop() values skip the zoom: use n * N / scale there.
```

On the 1920x1080 monitors at 1.25, N = 2 shows 960x540 art px (30 x 17 tiles of 32 px) and N = 3 shows 640x360 (20 x 11 tiles). N is a per-monitor choice, not a design constant.

**Map.** Bake the scene offline into PNG at 1x art resolution, then produce the Nx version with nearest-neighbour (offline, or in the mod with ImageMagick into `data/<mod>/`). Cut it into chunks of at most 1024 or 2048 px (World of Codecraft uses 1000). Draw each chunk as `image(chunk).absolute().left(a(x)).top(a(y)).w(a(w)).h(a(h))`. Keep a second layer of "front" cut-outs (roofs, tree tops, tent fronts) that is drawn after the figures. Night: a night-graded copy of the chunks on top with `.opacity(k)` and an opacity transition, or one translucent quad.

**Camera.** `div().id("view").relative().size_full().overflow_hidden()` containing `div().id("world").absolute().left(a(-camX)).top(a(-camY)).w(a(MAP_W)).h(a(MAP_H))` with `.transition("left", cam).transition("top", cam)` declared on every render. Either the same linear timing as the avatar (the avatar stays fixed on screen) or a `spring` (soft follow). Everything in the world is a child of that element.

**Figures (sprite animation).** Route A first, B as the proven fallback:
- **A. One sheet per character + clip window + one shared timer.**
  ```js
  div().id(`fig-${id}`).absolute().left(a(x - 16)).top(a(y - 46)).w(a(32)).h(a(48))
    .transition("left", { duration: ms, easing: "linear" }).transition("top", { duration: ms, easing: "linear" })
    .child(div().absolute().left(0).top(0).w(a(32)).h(a(48)).overflow_hidden()
      .child(image(sheet).id(`sheet-${id}`).absolute().left(a(-col * 32)).top(a(-row * 48)).w(a(SHEET_W)).h(a(SHEET_H))))
    .child(nameTag)
  ```
  One timer for the whole world at 100 to 125 ms advances frame indices and calls `cx.notify()` only when a visible frame index changed; it is cancelled when nothing animates, when the mod is hidden and when `window().active` is false. Sheets hold left and right rows (no mirroring exists). 20 sheets stay loaded and inside every cache limit.
- **B. One PNG per frame, stacked, `opacity` 1 on the current frame** (World of Codecraft). Same timer. More files, more quads, but proven.
- **Not recommended as the main route:** animated GIF/WebP per animation (zero script, proven by two gallery mods, but it redraws at the refresh rate for as long as it is visible, freezes when the window is unfocused, cannot be phased or played once, and still needs pre-scaling); COLRv1 sprite font with `.frames()` (section 6).
- Small ambient motion (a "!" bubble, a pulsing ring, breathing by 1 px) is fine as `.loop()`.

**Movement.** Stable `.id()` per figure. Agents: one transition per path leg, `linear`, duration = distance / speed; the script stores `from`, `to`, start time. Avatar: on key down set the target to the last free tile in that direction with a matching duration; on key release retarget to the next tile boundary computed from elapsed time (ignore `event.is_held` repeats; `on_key_up` exists). No per-tile script work while walking.

**Depth.** Sort world children by feet-y in `render()`; re-render when the order has to change (the script knows every walker's position at any time).

**Name tags.** A child of the figure, so it moves with it: a shrink-wrapped `div` with a translucent dark background and a pixel font at `dp(designPx * N)`. No text shadow exists.

**Crisp scaling.** Art pre-scaled by whole N; every size and offset through `a()`; nothing drawn at a non-integer art scale. Regenerate the Nx set when the detected scale or the chosen N changes. Use content-hashed file names for generated files so a changed picture is never confused with a cached one.

**Sound.** `playSound` for effects under a few seconds (MP3). Music through an own player process with a stop in `close()`.

### What the hands-on spike must measure

Set up: an isolated home (`HERDR_APP_HOME`), `HERDR_APP_BENCH=<file>`, the FPS HUD, `herdr-app shot` for pixel checks, the real 1.25 monitor.

| # | Question | How | Pass |
|---|---|---|---|
| 1 | Does the clip-window sprite sheet work? | section 1 test 1 | right frame, no bleed, at zoom 1.0 and 1.2 |
| 2 | Is Nx art sized with `dp()` pixel-exact at 1.25? | shot versus nearest-neighbour reference, also mid-transition | zero differing pixels |
| 3 | Can the mod find the display scale? | hyprctl versus shot/viewport ratio; move to another monitor; press zoom keys | same value both ways, re-detected after a move |
| 4 | Frame cost of the target scene | 1 map + 20 figures + 20 tags: idle, 8/10/15/30/60 Hz timer, 20 GIFs, 5 walkers + camera | idle draws about 0 per second; 10 Hz timer well under 5% of a core; frame time under 4 ms |
| 5 | Where is the element ceiling? | 100 and 300 figures | note the count where frame time passes 4 ms |
| 6 | Walking feel | chained linear steps versus one long retargeted transition; camera lockstep versus spring | no visible hitch at tile boundaries, no 1 px avatar jitter |
| 7 | Motion state under y-sort | re-order siblings during a transition | motion continues |
| 8 | Map size | single 4096x3072 and 8192-wide image versus 1024 chunks; pan across | loads, no pan hitching, memory noted |
| 9 | Reduce-motion and focus | is the portal flag set on this session; what freezes when the window loses focus | transitions animate; behaviour when unfocused written down |
| 10 | Run-time baking | ImageMagick and pure JS PNG write into `data/<mod>/`; same-name update | new file shows without restart |
| 11 | Fonts and tags | pixel font from `mods/<name>/fonts/` at `dp()` sizes; centred versus shrink-wrapped | crisp glyphs |
| 12 | Sound | latency, overlap, OGG/WAV, music process | effect audible within about 100 ms; music stops on `close()` |
| 13 | Overlay on top | terminal window overlay over the running world | world cost while covered written down; decide whether to pause it |
| 14 | Hot reload hygiene | 50 saves in a row; symlinked mod folder | no "out of memory"; note whether a symlink reloads |
