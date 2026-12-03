// Decides once per page load whether the lights-out intro plays, and in which version,
// and tells Home how its hero should enter: 'hold' (hidden behind the intro), 'run'
// (staggered entrance) or 'none' (intro skipped, or reduced motion: show it at once).
//
//   full   the first visit ever on this browser (lights, then the track)
//   short  the first page load of each later browser session (the track only)
//   none   navigation inside the site, a reload in the same session, reduced motion,
//          or a first page that is not Home
import { ref } from 'vue'

const EVER    = 'pitlane-intro-ever'   // localStorage: the full intro has played here
const SESSION = 'pitlane-intro-seen'   // sessionStorage: this session has had its intro

function pick() {
  try {
    if (sessionStorage.getItem(SESSION)) return 'none'
    sessionStorage.setItem(SESSION, '1')
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return 'none'
    if (window.location.pathname !== '/') return 'none'
    if (localStorage.getItem(EVER)) return 'short'
    localStorage.setItem(EVER, '1')
    return 'full'
  } catch (e) {
    return 'none'   // storage blocked: never risk replaying the intro on every load
  }
}

const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches

export const introVersion = pick()
export const introPlays = introVersion !== 'none'
export const heroEntrance = ref(introPlays ? 'hold' : reducedMotion ? 'none' : 'run')

export function introFinished(skipped) {
  heroEntrance.value = skipped ? 'none' : 'run'
}
