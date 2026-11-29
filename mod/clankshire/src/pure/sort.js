// sort.js - depth order of the depth layer (Spec 02 §4, §14).
//
//   byDepth(a, b) -> negative | 0 | positive: by y of the anchor point, then by id (string order).
//   depthY(item)  -> y used for sorting: item.y, else item.pos[1] (figures, player), else item.at_px[1] (props).
// Pure: no side effects.

export function depthY(item) {
  if (!item) return 0;
  if (typeof item.y === "number") return item.y;
  if (Array.isArray(item.pos) && typeof item.pos[1] === "number") return item.pos[1];
  if (Array.isArray(item.at_px) && typeof item.at_px[1] === "number") return item.at_px[1];
  return 0;
}

export function byDepth(a, b) {
  const ya = depthY(a), yb = depthY(b);
  if (ya !== yb) return ya < yb ? -1 : 1;
  const ia = a && a.id != null ? String(a.id) : "";
  const ib = b && b.id != null ? String(b.id) : "";
  return ia < ib ? -1 : ia > ib ? 1 : 0;
}
