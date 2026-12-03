// The one place that turns circuit.json coordinates into screen coordinates.
//
// Track x/y have y pointing up; screen y points down. So: rotate by the circuit's
// `rotation` (degrees, FastF1 / MultiViewer convention, which puts the map in its usual
// orientation), then flip y. Every component that draws a circuit or a car goes through
// this, so the intro outline and the replay map are always the same shape.

/**
 * @param {{ points: {x:number,y:number}[], rotation?: number|null }} circuit
 * @param {{ width?: number, height?: number, padding?: number }} [box]
 *   Fit the rotated track into this box, centred. Without a box the result is in track
 *   units (rotated and flipped, not scaled or moved).
 * @returns {{ toScreen: (x:number, y:number, zoom?:number) => {x:number,y:number},
 *             bounds: {minX:number,maxX:number,minY:number,maxY:number},
 *             scale: number, inward: 1|-1 }}
 *   `zoom` scales about the centre of the box. `inward` turns the screen normal
 *   (-dy, dx) of a direction (dx, dy) along the track into one that points to the inside
 *   of the circuit: the flip reverses winding, so this is worked out after projecting.
 */
export function trackProjection({ points = [], rotation = 0 }, { width = 0, height = 0, padding = 0 } = {}) {
  const a = (rotation || 0) * Math.PI / 180
  const cos = Math.cos(a), sin = Math.sin(a)
  const rotate = (x, y) => [x * cos - y * sin, -(x * sin + y * cos)]

  const pts = points.map(p => rotate(p.x, p.y))
  const bounds = { minX: Infinity, maxX: -Infinity, minY: Infinity, maxY: -Infinity }
  for (const [x, y] of pts) {
    if (x < bounds.minX) bounds.minX = x
    if (x > bounds.maxX) bounds.maxX = x
    if (y < bounds.minY) bounds.minY = y
    if (y > bounds.maxY) bounds.maxY = y
  }
  const spanX = (bounds.maxX - bounds.minX) || 1, spanY = (bounds.maxY - bounds.minY) || 1
  const scale = width && height ? Math.min((width - 2 * padding) / spanX, (height - 2 * padding) / spanY) : 1
  const midX = (bounds.minX + bounds.maxX) / 2, midY = (bounds.minY + bounds.maxY) / 2
  const cx = width ? width / 2 : midX, cy = height ? height / 2 : midY

  const toScreen = (x, y, zoom = 1) => {
    const [rx, ry] = rotate(x, y)
    return { x: cx + (rx - midX) * scale * zoom, y: cy + (ry - midY) * scale * zoom }
  }
  return { toScreen, bounds, scale, inward: signedArea(pts) >= 0 ? 1 : -1 }
}

/**
 * Shoelace area of a closed polygon given as [x, y] pairs. On screen (y down) a positive
 * area means the points run clockwise as you look at them; in track coordinates (y up),
 * anticlockwise.
 */
export function signedArea(pts) {
  let sum = 0
  for (let i = 0; i < pts.length; i++) {
    const [x1, y1] = pts[i], [x2, y2] = pts[(i + 1) % pts.length]
    sum += x1 * y2 - x2 * y1
  }
  return sum / 2
}

/** SVG path of the circuit fitted into a width x height box (the intro outline). */
export function trackPath(circuit, width, height, padding = 0) {
  const { toScreen } = trackProjection(circuit, { width, height, padding })
  return 'M' + circuit.points
    .map(p => { const s = toScreen(p.x, p.y); return `${s.x.toFixed(1)} ${s.y.toFixed(1)}` })
    .join('L') + 'Z'
}
