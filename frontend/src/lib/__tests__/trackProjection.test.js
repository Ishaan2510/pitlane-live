import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'
import { signedArea, trackPath, trackProjection } from '../trackProjection'

const DATA = fileURLToPath(new URL('../../../public/data/', import.meta.url))
const SRC = fileURLToPath(new URL('../../', import.meta.url))
const circuit = (year, round) => JSON.parse(readFileSync(`${DATA}${year}/${round}/circuit.json`, 'utf8'))

// As drawn on screen (y down): a positive area runs clockwise as you look at it.
const screenArea = (c, box) => {
  const { toScreen } = trackProjection(c, box)
  return signedArea(c.points.map(p => { const s = toScreen(p.x, p.y); return [s.x, s.y] }))
}

describe('trackProjection', () => {
  it('draws Silverstone clockwise and Interlagos anticlockwise, as the cars run', () => {
    const silverstone = circuit(2026, 9), interlagos = circuit(2026, 20)
    expect(silverstone.name).toBe('British Grand Prix')
    expect(screenArea(silverstone, { width: 800, height: 600 })).toBeGreaterThan(0)
    expect(screenArea(interlagos, { width: 800, height: 600 })).toBeLessThan(0)
    // the old replay plotted track y straight down the screen: every map was mirrored
    const raw = c => signedArea(c.points.map(p => [p.x, p.y]))
    expect(raw(silverstone)).toBeLessThan(0)
    expect(raw(interlagos)).toBeGreaterThan(0)
  })

  it('points the inward normal to the inside of the circuit', () => {
    for (const c of [circuit(2026, 9), circuit(2026, 20)]) {
      const box = { width: 800, height: 600, padding: 40 }
      const { toScreen, inward } = trackProjection(c, box)
      const pts = c.points.map(p => toScreen(p.x, p.y))
      // on a long straight, a short step along the inward normal moves towards the centroid
      const cx = pts.reduce((s, p) => s + p.x, 0) / pts.length, cy = pts.reduce((s, p) => s + p.y, 0) / pts.length
      let closer = 0
      for (let i = 0; i < pts.length; i++) {
        const a = pts[i], b = pts[(i + 1) % pts.length]
        const len = Math.hypot(b.x - a.x, b.y - a.y) || 1
        const n = { x: -(b.y - a.y) / len * inward, y: (b.x - a.x) / len * inward }
        if (Math.hypot(a.x + n.x - cx, a.y + n.y - cy) < Math.hypot(a.x - cx, a.y - cy)) closer++
      }
      expect(closer / pts.length).toBeGreaterThan(0.6)
    }
  })

  it('fits the rotated track into the box, centred', () => {
    const c = circuit(2026, 21)
    const { toScreen } = trackProjection(c, { width: 400, height: 240, padding: 16 })
    const s = c.points.map(p => toScreen(p.x, p.y))
    const xs = s.map(p => p.x), ys = s.map(p => p.y)
    const [minX, maxX, minY, maxY] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)]
    expect(minX).toBeGreaterThanOrEqual(15.99); expect(maxX).toBeLessThanOrEqual(384.01)
    expect(minY).toBeGreaterThanOrEqual(15.99); expect(maxY).toBeLessThanOrEqual(224.01)
    expect(Math.min(minX - 16, minY - 16)).toBeLessThan(0.01)          // touches the padding on one axis
    expect((minX + maxX) / 2).toBeCloseTo(200, 6)
    expect((minY + maxY) / 2).toBeCloseTo(120, 6)
  })
})

describe('intro and replay', () => {
  it('both draw through trackProjection', () => {
    expect(readFileSync(SRC + 'components/TrackCanvas.vue', 'utf8')).toMatch(/from '@\/lib\/trackProjection'/)
    expect(readFileSync(SRC + 'components/IntroSequence.vue', 'utf8')).toMatch(/from '@\/lib\/trackProjection'/)
  })

  it('produce the same shape for the same circuit', () => {
    for (const [year, round] of [[2026, 9], [2026, 20], [2026, 21], [2026, 3]]) {
      const c = circuit(year, round)
      // the intro's SVG path at 400 x 240
      const intro = trackPath(c, 400, 240, 16).slice(1, -1).split('L').map(xy => xy.split(' ').map(Number))
      // the replay canvas at 1440 x 900, zoom 1, brought to the intro's scale
      const replay = trackProjection(c, { width: 1440, height: 900, padding: 60 })
      const introScale = trackProjection(c, { width: 400, height: 240, padding: 16 }).scale
      const k = introScale / replay.scale
      c.points.forEach((p, i) => {
        const s = replay.toScreen(p.x, p.y)
        expect((s.x - 720) * k + 200).toBeCloseTo(intro[i][0], 0)
        expect((s.y - 450) * k + 120).toBeCloseTo(intro[i][1], 0)
      })
      expect(Math.sign(signedArea(intro))).toBe(Math.sign(screenArea(c, { width: 1440, height: 900, padding: 60 })))
    }
  })
})
