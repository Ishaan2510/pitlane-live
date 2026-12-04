<template>
  <!-- Decorative: hidden from assistive tech, focus is never moved here. -->
  <div v-if="visible" class="intro" :class="['is-' + phase, 'v-' + introVersion]" :style="timing" aria-hidden="true">

    <svg v-if="introVersion === 'full'" class="gantry" viewBox="0 0 232 56">
      <rect class="g-frame" x="0.5" y="0.5" width="231" height="55" />
      <g v-for="i in 5" :key="i">
        <circle class="g-lamp" :cx="i * 40 - 4" cy="28" r="14" />
        <circle class="g-lit" :cx="i * 40 - 4" cy="28" r="14" :style="{ '--i': i - 1 }" />
      </g>
    </svg>

    <div class="stage">
      <template v-if="outline">
        <svg ref="svgEl" class="outline" viewBox="0 0 400 240" :style="dash">
          <path class="o-draw" :d="outline" />
          <path class="o-pulse" :d="outline" />
        </svg>
        <div class="intro-name">{{ raceName }}</div>
      </template>
      <div v-else class="intro-name wordmark">PITLANE<span class="dot">.</span></div>
    </div>

    <button class="intro-skip" type="button" tabindex="-1">SKIP</button>
  </div>
</template>

<script setup>
import { ref, nextTick, onMounted, onBeforeUnmount } from 'vue'
import { introVersion, introPlays, introFinished } from '@/services/intro'
import { getSchedule } from '@/services/schedule'
import { getManifest, getCircuit } from '@/services/data'
import { trackPath } from '@/lib/trackProjection'

// Timelines in ms. Full: five lights come on one by one and go out together, the
// outline draws (the race name fades in meanwhile), the finished track holds with one
// pulse along the stroke, the overlay fades: about 4.3 s. Short: the same without the
// lights, drawn and held faster: under 2 s. The CSS below reads draw and hold from
// --draw and --hold, and fades over --dur-slow (full) or --dur-base (short).
const TIMELINES = {
  full:  { lightsOut: 1500, draw: 1800, hold: 700, fade: 320 },   // fade: var(--dur-slow)
  short: { lightsOut: 0,    draw: 1200, hold: 400, fade: 200 },   // fade: var(--dur-base)
}
const FETCH_BUDGET = 600    // per request; anything slower and the full intro shows the wordmark
const CACHE = 'pitlane-intro-outline'   // localStorage: last outline drawn, for the short intro

const W = 400, H = 240, PAD = 16   // outline viewBox

const t = TIMELINES[introVersion] || TIMELINES.full
const timing = { '--draw': t.draw + 'ms', '--hold': t.hold + 'ms' }

const visible  = ref(introPlays)
const phase    = ref(introVersion === 'short' ? 'go' : 'lights')   // lights -> go -> out
const outline  = ref('')
const raceName = ref('')
const svgEl    = ref(null)
const dash     = ref({})

let loaded = null   // { d, name } once the circuit is in hand
let timers = []

const within = (promise, ms) => Promise.race([
  promise,
  new Promise((_, reject) => setTimeout(() => reject(new Error('slow')), ms)),
])

// Most recent event at the next race's venue. Two rounds of requests at 600 ms each
// finish before lights out, so the full intro never waits on them. The result is kept
// for the short intro, which has no lights to load behind and draws the cached one.
async function loadOutline() {
  const [races, manifest] = await Promise.all([
    within(getSchedule(new Date().getFullYear()), FETCH_BUDGET),
    within(getManifest(), FETCH_BUDGET),
  ])
  const next  = races.find(r => r.is_next)
  // by name too: the schedule and the race data can spell a venue differently (Yas Marina / Yas Island)
  const event = next && manifest.events.find(e => e.location === next.location || e.name === next.name)
  if (!event) return
  const circuit = await within(getCircuit(event.year, event.round), FETCH_BUDGET)
  if (circuit?.points?.length > 1) {
    loaded = { d: trackPath(circuit, W, H, PAD), name: next.name }
    try { localStorage.setItem(CACHE, JSON.stringify(loaded)) } catch (e) { /* storage full or blocked */ }
  }
}

function cachedOutline() {
  try { return JSON.parse(localStorage.getItem(CACHE)) } catch (e) { return null }
}

// The stroke is non-scaling, so Chrome lays its dashes out in screen pixels: a dash sized
// with pathLength (user units) falls short whenever the outline is drawn larger than its
// viewBox (83% of the lap at 480 px). The dashes use the measured on-screen length instead.
function measureDash() {
  const path = svgEl.value?.querySelector('path')
  if (!path) return
  const len = path.getTotalLength() * svgEl.value.getScreenCTM().a + 2   // +2: the joins at the close
  dash.value = { '--len': `${len}px`, '--pulse-on': `${len * 0.12}px`, '--pulse-off': `${len * 0.88}px` }
}

function lightsOut() {
  if (loaded) {
    outline.value  = loaded.d
    raceName.value = loaded.name
    nextTick(measureDash)   // after the path is in the DOM, before it paints
  }
  phase.value = 'go'
}

function fadeOut() {
  phase.value = 'out'
  introFinished(false)   // hero entrance starts as the overlay lifts
}

const SKIP_ON = ['keydown', 'pointerdown', 'wheel', 'touchmove', 'scroll']

function end(skipped) {
  if (!visible.value) return
  timers.forEach(clearTimeout)
  SKIP_ON.forEach(type => window.removeEventListener(type, skip))
  visible.value = false
  if (skipped) introFinished(true)
}

function skip() {
  if (phase.value !== 'out') end(true)
}

onMounted(() => {
  if (!visible.value) return
  loadOutline().catch(() => {})   // no outline: the wordmark shows (short: refreshes the cache)
  if (introVersion === 'short') {
    loaded = cachedOutline()
    lightsOut()
  } else {
    timers.push(setTimeout(lightsOut, t.lightsOut))
  }
  const fadeAt = t.lightsOut + t.draw + t.hold
  timers.push(
    setTimeout(fadeOut, fadeAt),
    setTimeout(() => end(false), fadeAt + t.fade),
  )
  SKIP_ON.forEach(type => window.addEventListener(type, skip, { passive: true }))
})

onBeforeUnmount(() => end(false))
</script>

<style scoped>
.intro {
  position: fixed;
  inset: 0;
  z-index: 10000;   /* above the cold-start overlay, which may be waiting underneath */
  background: var(--bg-primary);
  display: grid;
  place-items: center;
  transition: opacity var(--dur-slow) var(--ease);
}
.intro.v-short { transition-duration: var(--dur-base); }
.intro.is-out { opacity: 0; pointer-events: none; }

.gantry, .stage { grid-area: 1 / 1; }

/* ── Start lights ── */
.gantry {
  width: min(232px, 64vw);
  overflow: visible;
  transition: opacity 200ms var(--ease);
}
.g-frame, .g-lamp {
  fill: none;
  stroke: var(--border-secondary);
  stroke-width: 1;
  vector-effect: non-scaling-stroke;
}
.g-lit { fill: var(--accent); opacity: 0; }
.is-lights .g-lit {
  animation: lamp-on 60ms linear both;
  animation-delay: calc(200ms + var(--i) * 280ms);
}
@keyframes lamp-on { to { opacity: 1; } }
.is-go .gantry, .is-out .gantry { opacity: 0; }

/* ── Circuit outline and name ── */
.stage {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1.25rem;
  padding: 0 1.5rem;
  opacity: 0;
}
.is-go .stage, .is-out .stage { opacity: 1; }

.outline { width: min(480px, 78vw); }
.outline path {
  fill: none;
  stroke: var(--accent);
  stroke-width: 2;
  stroke-linejoin: round;
  vector-effect: non-scaling-stroke;
}
/* --len is the outline's measured length on screen (measureDash); until then it is hidden */
.o-draw { stroke-dasharray: var(--len, 100000px); stroke-dashoffset: var(--len, 100000px); }
.is-go .o-draw, .is-out .o-draw { animation: draw var(--draw) var(--ease) forwards; }
@keyframes draw { to { stroke-dashoffset: 0; } }

/* The held frame: one brighter stretch of accent runs once round the finished track */
.o-pulse {
  stroke: var(--accent-hover);
  stroke-width: 4;
  stroke-linecap: round;
  stroke-dasharray: var(--pulse-on, 0) var(--pulse-off, 100000px);
  opacity: 0;
}
.is-go .o-pulse { animation: pulse var(--hold) var(--ease) var(--draw) both; }
@keyframes pulse {
  from { stroke-dashoffset: var(--pulse-on, 0); opacity: 0; }
  30%  { opacity: 0.9; }
  to   { stroke-dashoffset: calc(-1 * var(--pulse-off, 0px)); opacity: 0; }
}

.intro-name {
  font-family: 'Bebas Neue', sans-serif;
  font-size: clamp(2rem, 5vw, 3.5rem);
  line-height: 0.95;
  color: var(--text-primary);
  text-align: center;
  opacity: 0;
}
/* fades in while the outline draws */
.is-go .intro-name, .is-out .intro-name { animation: name-in calc(var(--draw) / 3) var(--ease) calc(var(--draw) / 6) forwards; }
@keyframes name-in { to { opacity: 1; } }

.wordmark { font-size: clamp(2.8rem, 9vw, 5rem); letter-spacing: 4px; }
.dot { color: var(--accent); }

.intro-skip {
  position: absolute;
  right: 1.5rem;
  bottom: 1.5rem;
  min-width: 88px;
  min-height: 44px;   /* a real tap target */
  padding: 0 1.25rem;
  background: none;
  border: 1px solid var(--border-secondary);
  font-family: 'DM Mono', monospace;
  font-size: 11px;
  letter-spacing: 2px;
  text-transform: uppercase;
  color: var(--text-secondary);
  cursor: pointer;
  transition: border-color var(--dur-base) var(--ease), color var(--dur-base) var(--ease);
}
.intro-skip:hover { border-color: var(--accent); color: var(--text-primary); }
</style>
