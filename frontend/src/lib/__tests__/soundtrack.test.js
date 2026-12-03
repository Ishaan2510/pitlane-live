// The playlist in services/soundtrack.js, against a fake YouTube player: plays in order,
// wraps after the last song, skips songs YouTube refuses, gives up when none play, and
// remembers the song for the session.
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { tracks } from '@/config/soundtrack'

function storage() {
  const m = new Map()
  return { getItem: k => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: k => m.delete(k) }
}

let yt   // the fake player's event handlers and the videos it was asked to load
async function fresh(session = storage()) {
  vi.resetModules()
  yt = { loaded: [] }
  const win = {
    sessionStorage: session,
    localStorage: storage(),
    location: { origin: 'http://localhost' },
    matchMedia: () => ({ matches: false }),
    YT: {
      PlayerState: { ENDED: 0, PLAYING: 1, PAUSED: 2, BUFFERING: 3, CUED: 5 },
      Player: class {
        constructor(el, opts) { yt.events = opts.events; yt.loaded.push(opts.videoId); queueMicrotask(() => opts.events.onReady()) }
        setVolume() {} playVideo() {} pauseVideo() {} stopVideo() {} isMuted() { return false } destroy() {}
        loadVideoById({ videoId }) { yt.loaded.push(videoId) }
      },
    },
  }
  vi.stubGlobal('window', win)
  vi.stubGlobal('document', { createElement: () => ({}) })
  const mod = await import('@/services/soundtrack')
  mod.setHost({ appendChild() {} })
  mod.toggle()                       // first click: opens the dock and builds the player
  await Promise.resolve()
  return mod
}

describe('soundtrack playlist', () => {
  beforeEach(() => vi.useFakeTimers())

  it('has the new songs, no duplicates', () => {
    expect(tracks.length).toBe(13)
    expect(new Set(tracks.map(t => t.videoId)).size).toBe(tracks.length)
    expect(tracks.every(t => t.title && t.artist)).toBe(true)
  })

  it('plays the next song when one ends, and wraps after the last', async () => {
    const { sound } = await fresh()
    for (let i = 1; i < tracks.length; i++) yt.events.onStateChange({ data: 0 })
    expect(sound.index).toBe(tracks.length - 1)
    yt.events.onStateChange({ data: 0 })
    expect(sound.index).toBe(0)
    expect(yt.loaded.at(-1)).toBe(tracks[0].videoId)
  })

  it('previous wraps back to the last song', async () => {
    const { sound, previous } = await fresh()
    previous()
    expect(sound.index).toBe(tracks.length - 1)
  })

  it('skips a song YouTube will not embed, and never comes back to it', async () => {
    const { sound, next } = await fresh()
    yt.events.onError({ data: 150 })
    expect(sound.index).toBe(1)
    for (let i = 0; i < tracks.length - 1; i++) next()
    expect(sound.index).toBe(1)        // went round without landing on song 0 again
  })

  it('closes with a message when every song fails', async () => {
    const { sound } = await fresh()
    for (let i = 0; i < tracks.length; i++) yt.events.onError({ data: 101 })
    expect(sound.open).toBe(false)
    expect(sound.available).toBe(false)
    expect(sound.message).toMatch(/none of the songs/)
  })

  it('resumes on the same song for the rest of the session', async () => {
    const session = storage()
    const first = await fresh(session)
    first.next(); first.next()
    const again = await fresh(session)  // a reload: new module, same sessionStorage
    expect(again.sound.index).toBe(2)
    expect(yt.loaded[0]).toBe(tracks[2].videoId)
  })
})
