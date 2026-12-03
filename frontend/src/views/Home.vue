<template>
  <div class="home">

    <!-- ════════════════════════════════════════════
         HERO — Next Race Countdown
    ════════════════════════════════════════════ -->
    <section class="hero" :class="`enter-${heroEntrance}`" v-if="nextRace">
      <div class="hero-inner">

        <!-- Left: meta -->
        <div class="hero-meta">
          <div class="hero-label">NEXT RACE</div>
          <div class="hero-round">RD {{ nextRace.round }}</div>
        </div>

        <!-- Centre: race name + countdown -->
        <div class="hero-main">
          <h1 class="hero-title">{{ nextRace.name }}</h1>
          <div class="hero-location">
            {{ nextRace.location }}&nbsp;&nbsp;·&nbsp;&nbsp;{{ nextRace.country }}&nbsp;&nbsp;·&nbsp;&nbsp;{{ formatDate(nextRace.date) }}
            <span v-if="nextRace.is_sprint" class="sprint-badge">SPRINT</span>
          </div>

          <div class="countdown" v-if="countdown.total > 0">
            <template v-for="(unit, idx) in countdownUnits" :key="unit.label">
              <div class="cd-unit">
                <div class="cd-digits">
                  <span
                    v-for="(digit, i) in unit.digits"
                    :key="i"
                    class="cd-digit"
                    :class="{ flip: digit.flip }"
                  >{{ digit.char }}</span>
                </div>
                <div class="cd-label">{{ unit.label }}</div>
              </div>
              <div v-if="idx < countdownUnits.length - 1" class="cd-sep">:</div>
            </template>
          </div>
          <div class="countdown-live" v-else>
            <span class="live-dot-hero"></span> RACE DAY
          </div>
        </div>

        <!-- Right: quick nav -->
        <div class="hero-actions">
          <router-link to="/live" class="hero-btn primary">Race Weekend</router-link>
          <router-link
            v-if="predictCta.show"
            :to="predictCta.to"
            class="hero-btn"
            :class="predictCta.cls"
          >
            {{ predictCta.label }}
          </router-link>
          <router-link to="/replay" class="hero-btn secondary">Replays</router-link>
          <router-link to="/standings" class="hero-btn ghost">Standings</router-link>
        </div>

      </div>

      <div class="ticker" v-if="upcomingRaces.length > 1">
        <div class="ticker-label">UP NEXT</div>
        <div class="ticker-items">
          <span
            v-for="race in upcomingRaces.slice(1, 5)"
            :key="race.round"
            class="ticker-item"
          >
            RD {{ race.round }} — {{ race.name }} — {{ formatDate(race.date) }}
          </span>
        </div>
      </div>
    </section>

    <section class="hero hero-loading" v-else-if="loading">
      <div class="skeleton-title"></div>
      <div class="skeleton-sub"></div>
      <div class="skeleton-countdown"></div>
    </section>

    <!-- ════════════════════════════════════════════
         CALENDAR
    ════════════════════════════════════════════ -->
    <section class="calendar">
      <div class="cal-header">
        <h2 class="cal-title">{{ selectedYear }} SEASON</h2>
        <div class="year-toggle">
          <button
            v-for="y in availableYears"
            :key="y"
            class="year-btn"
            :class="{ active: selectedYear === y }"
            @click="switchYear(y)"
          >{{ y }}</button>
        </div>
      </div>

      <div v-if="loading" class="cal-loading">
        <div class="cal-skeleton" v-for="i in 12" :key="i"></div>
      </div>

      <div v-else class="cal-list">
        <div
          v-for="(race, i) in races"
          :key="race.round"
          v-reveal="(i % 8) * 30"
          class="cal-row"
          :class="{
            completed: race.status === 'completed',
            upcoming:  race.status === 'upcoming',
            live:      race.status === 'live',
            next:      race.is_next,
          }"
          :tabindex="isLink(race) ? 0 : null"
          :role="isLink(race) ? 'link' : null"
          @click="navigateToRace(race)"
          @keydown.enter="navigateToRace(race)"
        >
          <div class="cr-round">
            <span class="cr-rd">RD</span>
            <span class="cr-num">{{ String(race.round).padStart(2, '0') }}</span>
          </div>

          <div class="cr-status-col">
            <span v-if="race.status === 'live'"            class="status-pip live-pip"></span>
            <span v-else-if="race.status === 'completed'"  class="status-pip done-pip">✓</span>
            <span v-else-if="race.is_next"                 class="status-pip next-pip">▶</span>
            <span v-else                                    class="status-pip"></span>
          </div>

          <div class="cr-info">
            <div class="cr-name">{{ race.name }}</div>
            <div class="cr-loc">{{ race.location }}, {{ race.country }}
              <span v-if="race.is_sprint" class="sprint-tag">SPRINT</span>
            </div>
          </div>

          <div class="cr-date">{{ formatDateLong(race.date) }}</div>

          <div class="cr-action">
            <span v-if="race.status === 'live'"            class="cr-cta live-cta">LIVE <span class="cr-arrow">→</span></span>
            <span v-else-if="race.status === 'completed'"  class="cr-cta replay-cta">REPLAY <span class="cr-arrow">→</span></span>
            <span v-else-if="race.is_next"                 class="cr-cta next-cta">UPCOMING <span class="cr-arrow">→</span></span>
            <span v-else                                    class="cr-cta muted-cta">{{ daysUntil(race.date) }}</span>
          </div>
        </div>
      </div>
    </section>

  </div>
</template>

<script>
import { apiUrl } from '@/services/apiBase'
import { getSchedule } from '@/services/schedule'
import { heroEntrance } from '@/services/intro'

const CURRENT_YEAR = new Date().getFullYear()

export default {
  name: 'Home',

  data() {
    return {
      races:          [],
      loading:        true,
      selectedYear:   CURRENT_YEAR,
      availableYears: [CURRENT_YEAR - 1, CURRENT_YEAR],
      countdown:      { days: 0, hours: 0, minutes: 0, seconds: 0, total: 0 },
      countdownTimer: null,
      digits:         null,   // { days: '08', ... } as last shown
      flips:          {},     // { seconds: [false, true] }: which digits changed this tick
      flipTimer:      null,
      predictionWindow: null,
    }
  },

  computed: {
    heroEntrance() { return heroEntrance.value },
    nextRace() {
      return this.races.find(r => r.is_next) || null
    },
    upcomingRaces() {
      return this.races.filter(r => r.status === 'upcoming' || r.status === 'live')
    },
    countdownUnits() {
      const unit = (label, key) => ({
        label,
        digits: [...(this.digits?.[key] || '00')].map((char, i) => ({ char, flip: !!this.flips[key]?.[i] })),
      })
      return [unit('DAYS', 'days'), unit('HRS', 'hours'), unit('MIN', 'minutes'), unit('SEC', 'seconds')]
    },
    predictCta() {
      // Show CTA only if we have a next race AND we've loaded its window state
      if (!this.nextRace || !this.predictionWindow) {
        return { show: false }
      }
      const to = `/predict/${this.nextRace.year}/${this.nextRace.round}`
      const state = this.predictionWindow.state

      if (state === 'window_open') {
        return { show: true, to, label: 'Predict Now', cls: 'predict-open' }
      }
      if (state === 'pre_quali') {
        return { show: true, to, label: 'Predictions Soon', cls: 'predict-soon' }
      }
      if (state === 'locked') {
        return { show: true, to, label: 'View Your Pick', cls: 'predict-locked' }
      }
      if (state === 'race_finished') {
        return { show: true, to, label: 'View Results', cls: 'predict-finished' }
      }
      return { show: false }
    },
  },

  async mounted() {
    await this.loadSchedule()
    await this.loadPredictionWindow()
    this.startCountdown()
  },

  beforeUnmount() {
    clearInterval(this.countdownTimer)
    clearTimeout(this.flipTimer)
  },

  methods: {
    async loadSchedule() {
      this.loading = true
      try {
        this.races = await getSchedule(this.selectedYear)
      } catch (e) {
        console.error('Failed to load schedule:', e)
        this.races = []
      } finally {
        this.loading = false
      }
    },

    async loadPredictionWindow() {
      if (!this.nextRace) return
      try {
        const res  = await fetch(apiUrl(`/race-predictions/window/${this.nextRace.year}/${this.nextRace.round}`))
        const data = await res.json()
        if (!data.error) this.predictionWindow = data
      } catch (e) {
        // Silent — CTA just won't appear
      }
    },

    async switchYear(year) {
      if (year === this.selectedYear) return
      this.selectedYear = year
      this.predictionWindow = null
      clearInterval(this.countdownTimer)
      await this.loadSchedule()
      await this.loadPredictionWindow()
      this.startCountdown()
    },

    startCountdown() {
      this.tickCountdown()
      this.countdownTimer = setInterval(this.tickCountdown, 1000)
    },

    tickCountdown() {
      if (!this.nextRace) return
      let raceDate
      if (this.nextRace.race_time_utc) {
        const utcStr = this.nextRace.race_time_utc.endsWith('Z')
          ? this.nextRace.race_time_utc
          : this.nextRace.race_time_utc + 'Z'
        raceDate = new Date(utcStr)
      } else {
        raceDate = new Date(this.nextRace.date + 'T12:00:00Z')
      }

      const diff = raceDate - new Date()

      if (diff <= 0) {
        this.countdown = { days: 0, hours: 0, minutes: 0, seconds: 0, total: 0 }
        return
      }

      const days    = Math.floor(diff / 86400000)
      const hours   = Math.floor((diff % 86400000) / 3600000)
      const minutes = Math.floor((diff % 3600000)  / 60000)
      const seconds = Math.floor((diff % 60000)    / 1000)

      // Flip only the digits whose character changed since the last tick
      const values = { days, hours, minutes, seconds }
      const digits = {}
      const flips  = {}
      for (const key in values) {
        digits[key] = String(values[key]).padStart(2, '0')
        flips[key]  = [...digits[key]].map((char, i) => !!this.digits && this.digits[key][i] !== char)
      }
      this.digits    = digits
      this.flips     = flips
      this.countdown = { ...values, total: diff }

      // Drop the class once the 350 ms animation is over, so the next change can retrigger it
      clearTimeout(this.flipTimer)
      this.flipTimer = setTimeout(() => { this.flips = {} }, 400)
    },

    isLink(race) {
      return race.status === 'live' || race.status === 'completed'
    },

    navigateToRace(race) {
      if (race.status === 'live')           this.$router.push('/live')
      else if (race.status === 'completed') this.$router.push('/replay')
    },

    formatDate(dateStr) {
      return new Date(dateStr).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
    },
    formatDateLong(dateStr) {
      return new Date(dateStr).toLocaleDateString('en-US', { day: 'numeric', month: 'short' })
    },
    daysUntil(dateStr) {
      const d = Math.ceil((new Date(dateStr) - new Date()) / 86400000)
      if (d <= 0)  return 'TODAY'
      if (d === 1) return 'TOMORROW'
      return `IN ${d}D`
    }
  }
}
</script>

<style scoped>
.home {
  min-height: 100vh;
  background: var(--bg-primary);
  font-family: 'Work Sans', sans-serif;
}

/* ════════════════════════════════════════════════════
   HERO
════════════════════════════════════════════════════ */
.hero {
  border-bottom: 1px solid var(--bg-hover);
  position: relative;
  overflow: hidden;
}
.hero::before {
  content: '';
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(225,6,0,0.03) 1px, transparent 1px),
    linear-gradient(90deg, rgba(225,6,0,0.03) 1px, transparent 1px);
  background-size: 60px 60px;
  pointer-events: none;
}
.hero::after {
  content: '';
  position: absolute;
  left: 0; top: 0; bottom: 0;
  width: 3px;
  background: linear-gradient(to bottom, var(--accent), transparent);
}

.hero-inner {
  display: grid;
  grid-template-columns: 120px 1fr 180px;
  gap: 0;
  padding: 4rem 5rem 2.5rem;
  align-items: start;
}

.hero-meta { padding-top: 0.5rem; }
.hero-label {
  font-size: 0.62rem;
  letter-spacing: 0.18em;
  color: var(--accent);
  font-weight: 700;
  margin-bottom: 0.4rem;
}
.hero-round {
  font-family: 'Bebas Neue', sans-serif;
  font-size: 3.5rem;
  color: var(--border-secondary);
  line-height: 1;
}

.hero-main { padding: 0 3rem; }
.hero-title {
  font-family: 'Bebas Neue', sans-serif;
  font-size: clamp(2.8rem, 5vw, 5rem);
  line-height: 0.95;
  color: var(--text-primary);
  margin-bottom: 0.75rem;
}
.hero-location {
  font-size: 0.8rem;
  color: var(--text-muted);
  font-weight: 500;
  letter-spacing: 0.04em;
  margin-bottom: 2.5rem;
  display: flex;
  align-items: center;
  gap: 0.3rem;
  flex-wrap: wrap;
}
.sprint-badge {
  background: rgba(255,160,0,0.15);
  border: 1px solid rgba(255,160,0,0.3);
  color: #ffaa00;
  font-size: 0.6rem;
  font-weight: 800;
  padding: 0.15rem 0.45rem;
  letter-spacing: 0.1em;
  border-radius: 2px;
}

/* ── Countdown ── */
.countdown {
  display: flex;
  align-items: flex-end;
  gap: 0;
}

.cd-unit {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.4rem;
  margin: 0 6px;
}
.cd-unit:first-child { margin-left: 0; }

.cd-sep {
  font-family: 'Bebas Neue', sans-serif;
  font-size: 2.4rem;
  color: var(--border-secondary);
  line-height: 1;
  padding-bottom: 22px;
  flex-shrink: 0;
  user-select: none;
}

.cd-digits {
  display: flex;
  gap: 3px;
}

.cd-digit {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 64px;
  background: var(--bg-secondary);
  border: 1px solid var(--border-primary);
  font-family: 'Bebas Neue', sans-serif;
  font-size: 2.8rem;
  color: var(--text-primary);
  position: relative;
  overflow: hidden;
}
.cd-digit::after {
  content: '';
  position: absolute;
  left: 0; right: 0; top: 50%;
  height: 1px;
  background: rgba(0,0,0,0.3);
}
.cd-digit.flip { animation: flip-digit 0.35s ease; }
@keyframes flip-digit {
  0%   { transform: rotateX(0);      color: var(--text-primary); }
  40%  { transform: rotateX(-90deg); color: var(--accent); }
  60%  { transform: rotateX(-90deg); color: var(--accent); }
  100% { transform: rotateX(0);      color: var(--text-primary); }
}

.cd-label {
  font-size: 0.58rem;
  letter-spacing: 0.14em;
  color: var(--text-muted);
  font-weight: 700;
}

.countdown-live {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  font-family: 'Bebas Neue', sans-serif;
  font-size: 2.5rem;
  letter-spacing: 0.08em;
  color: var(--accent);
}
.live-dot-hero {
  width: 10px; height: 10px;
  background: var(--accent);
  border-radius: 50%;
  animation: pulse-hero 1s ease infinite;
}
@keyframes pulse-hero {
  0%, 100% { transform: scale(1);   opacity: 1; }
  50%       { transform: scale(1.8); opacity: 0.5; }
}

/* Actions */
.hero-actions {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  padding-top: 0.5rem;
}
.hero-btn {
  display: block;
  padding: 0.6rem 1rem;
  font-size: 0.78rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-decoration: none;
  text-align: center;
  border-radius: 2px;
  transition: all 0.15s;
  white-space: nowrap;
}
.hero-btn.primary   { background: var(--accent); color: var(--text-inverse); border: 1px solid var(--accent); }
.hero-btn.primary:hover  { background: var(--accent-hover); transform: translateX(2px); }
.hero-btn.secondary { background: transparent; color: var(--text-primary); border: 1px solid var(--border-secondary); }
.hero-btn.secondary:hover { border-color: var(--text-primary); transform: translateX(2px); }
.hero-btn.ghost     { background: transparent; color: var(--text-muted); border: 1px solid var(--border-primary); }
.hero-btn.ghost:hover { color: var(--text-secondary); border-color: var(--border-secondary); }

.hero-btn.predict-open    { background: var(--accent-dim); color: var(--accent); border: 1px solid var(--accent); }
.hero-btn.predict-open:hover { background: var(--accent); color: var(--text-inverse); transform: translateX(2px); }

.hero-btn.predict-soon    { background: transparent; color: var(--text-secondary); border: 1px solid var(--border-primary); }
.hero-btn.predict-soon:hover { border-color: var(--accent); color: var(--accent); }

.hero-btn.predict-locked,
.hero-btn.predict-finished { background: transparent; color: var(--text-muted); border: 1px solid var(--border-primary); }
.hero-btn.predict-locked:hover,
.hero-btn.predict-finished:hover { border-color: var(--text-secondary); color: var(--text-secondary); }

/* Ticker */
.ticker {
  display: flex;
  align-items: center;
  gap: 1.5rem;
  padding: 0.75rem 5rem;
  border-top: 1px solid var(--bg-card);
  overflow: hidden;
}
.ticker-label {
  font-size: 0.58rem;
  letter-spacing: 0.14em;
  color: var(--accent);
  font-weight: 800;
  white-space: nowrap;
  flex-shrink: 0;
}
.ticker-items {
  display: flex;
  gap: 2.5rem;
  overflow: hidden;
}
.ticker-item {
  font-size: 0.72rem;
  color: var(--text-faint);
  font-weight: 600;
  letter-spacing: 0.04em;
  white-space: nowrap;
}

/* Entrance: label, title, location, countdown, buttons rise in turn.
   Held while the intro overlay is up, skipped when the intro was skipped. */
.hero-meta, .hero-title, .hero-location, .countdown, .countdown-live, .hero-actions {
  animation: hero-rise 320ms var(--ease) both;
}
.hero-title    { animation-delay: 60ms; }
.hero-location { animation-delay: 120ms; }
.countdown, .countdown-live { animation-delay: 180ms; }
.hero-actions  { animation-delay: 240ms; }
.enter-hold :is(.hero-meta, .hero-title, .hero-location, .countdown, .countdown-live, .hero-actions) {
  animation-play-state: paused;
}
.enter-none :is(.hero-meta, .hero-title, .hero-location, .countdown, .countdown-live, .hero-actions) {
  animation: none;
}
@keyframes hero-rise {
  from { opacity: 0; transform: translateY(8px); }
  to   { opacity: 1; transform: none; }
}
@media (prefers-reduced-motion: reduce) {
  .hero-meta, .hero-title, .hero-location, .countdown, .countdown-live, .hero-actions { animation: none; }
}

/* Hero skeleton */
.hero-loading { padding: 4rem 5rem; display: flex; flex-direction: column; gap: 1rem; }
.skeleton-title, .skeleton-sub, .skeleton-countdown {
  background: var(--bg-card);
  border-radius: 2px;
  animation: shimmer 1.5s ease infinite;
}
.skeleton-title    { height: 72px; width: 55%; }
.skeleton-sub      { height: 16px; width: 30%; }
.skeleton-countdown { height: 80px; width: 42%; }
/* shimmer keyframes: assets/motion.css */

/* ════════════════════════════════════════════════════
   CALENDAR
════════════════════════════════════════════════════ */
.calendar { max-width: 1400px; margin: 0 auto; padding: 3rem 5rem 6rem; }
.cal-header {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 2rem;
  border-bottom: 1px solid var(--bg-card);
  padding-bottom: 1rem;
}
.cal-title { font-family: 'Bebas Neue', sans-serif; font-size: 1.4rem; letter-spacing: 0.1em; color: var(--text-faint); }
.year-toggle { display: flex; gap: 0.35rem; }
.year-btn {
  padding: 0.3rem 0.85rem;
  background: transparent;
  border: 1px solid var(--border-primary);
  color: var(--text-muted);
  font-size: 0.78rem;
  font-weight: 600;
  cursor: pointer;
  border-radius: 2px;
  transition: all 0.12s;
}
.year-btn:hover  { border-color: var(--border-secondary); color: var(--text-secondary); }
.year-btn.active { background: var(--text-primary); color: var(--bg-primary); border-color: var(--text-primary); }

.cal-loading { display: flex; flex-direction: column; gap: 1px; }
.cal-skeleton { height: 56px; background: var(--bg-secondary); animation: shimmer 1.5s ease infinite; }
.cal-skeleton:nth-child(odd) { animation-delay: 0.15s; }

.cal-list { display: flex; flex-direction: column; }
.cal-row {
  display: grid;
  grid-template-columns: 80px 32px 1fr 160px 110px;
  align-items: center;
  padding: 1.1rem 0;
  border-bottom: 1px solid var(--bg-secondary);
  transition: background 0.12s;
  position: relative;
  cursor: default;
}
.cal-row.completed         { opacity: 0.4; cursor: pointer; }
.cal-row.completed:hover   { opacity: 0.7; background: var(--accent-dim); }
.cal-row.upcoming:hover    { background: var(--accent-dim); cursor: pointer; }
.cal-row.live              { background: rgba(225,6,0,0.04); cursor: pointer; }
.cal-row.live:hover        { background: rgba(225,6,0,0.07); }
.cal-row.next              { border-top: 1px solid rgba(225,6,0,0.25); padding-top: 1.2rem; }
.cal-row.next .cr-name     { color: var(--text-primary); }
.cal-row.next .cr-num      { color: var(--accent); }

.cr-round { display: flex; flex-direction: column; align-items: flex-start; }
.cr-rd  { font-size: 0.52rem; letter-spacing: 0.1em; color: var(--text-faint); font-weight: 700; }
.cr-num { font-family: 'Bebas Neue', sans-serif; font-size: 1.5rem; color: var(--border-secondary); line-height: 1; }

.cr-status-col { display: flex; justify-content: center; }
.status-pip { font-size: 0.65rem; color: var(--border-secondary); width: 16px; text-align: center; font-weight: 700; }
.live-pip   { display: block; width: 8px; height: 8px; background: var(--accent); border-radius: 50%; animation: pulse-hero 1s ease infinite; margin: auto; }
.done-pip   { color: var(--border-secondary); font-size: 0.6rem; }
.next-pip   { color: var(--accent); }

.cr-info    { padding: 0 1rem; }
.cr-name    { font-size: 0.95rem; font-weight: 600; color: var(--text-secondary); margin-bottom: 0.15rem; }
.cr-loc     { font-size: 0.72rem; color: var(--text-faint); display: flex; align-items: center; gap: 0.35rem; }
.sprint-tag { background: rgba(255,160,0,0.12); color: #ffaa00; font-size: 0.55rem; font-weight: 800; padding: 0.05rem 0.3rem; border-radius: 2px; }

.cr-date    { font-family: monospace; font-size: 0.8rem; color: var(--text-faint); font-weight: 600; }
.cal-row.next .cr-date { color: var(--text-secondary); }
.cal-row.live .cr-date { color: var(--text-secondary); }

.cr-cta     { font-size: 0.68rem; font-weight: 800; letter-spacing: 0.08em; display: block; text-align: right; }
.live-cta   { color: var(--accent); }
.replay-cta { color: var(--text-faint); }
.next-cta   { color: var(--accent); opacity: 0.6; }
.muted-cta  { color: var(--border-secondary); font-weight: 600; }
.cal-row.next .next-cta  { opacity: 1; }
.cal-row:hover .replay-cta { color: var(--text-secondary); }

/* Hover and keyboard focus: accent bar grows on the left edge, the arrow nudges right */
.cal-row::before {
  content: '';
  position: absolute;
  left: 0; top: 0; bottom: 0;
  width: 2px;
  background: var(--accent);
  transform: scaleY(0);
  transition: transform var(--dur-base) var(--ease);
}
.cal-row:hover::before,
.cal-row:focus-visible::before { transform: scaleY(1); }
.cr-arrow {
  display: inline-block;
  transition: transform var(--dur-base) var(--ease);
}
.cal-row:hover .cr-arrow,
.cal-row:focus-visible .cr-arrow { transform: translateX(4px); }
.cal-row:focus-visible { background: var(--accent-dim); }
.cal-row.completed:focus-visible { opacity: 0.7; }

/* ════════════════════════════════════════════════════
   MOBILE
════════════════════════════════════════════════════ */
@media (max-width: 768px) {
  .hero-inner {
    grid-template-columns: 1fr;
    padding: 2rem 1.5rem 1.5rem;
    gap: 1.5rem;
  }
  .hero-meta  { display: flex; align-items: center; gap: 1rem; }
  .hero-round { font-size: 2rem; }
  .hero-main  { padding: 0; }
  .hero-title { font-size: clamp(2.2rem, 10vw, 3.5rem); margin-bottom: 0.5rem; }
  .hero-location { margin-bottom: 1.5rem; font-size: 0.72rem; }
  .cd-digit  { width: 36px; height: 50px; font-size: 2.1rem; }
  .cd-sep    { font-size: 1.8rem; padding-bottom: 16px; }
  .cd-unit   { margin: 0 3px; }
  /* 2 x 2 grid: every label gets half the row, so none is clipped by its border.
     An odd last button (no prediction button) takes the full row. */
  .hero-actions { display: grid; grid-template-columns: 1fr 1fr; gap: 0.4rem; }
  .hero-btn  { min-width: 0; padding: 0.55rem 0.5rem; font-size: 0.7rem; }
  .hero-btn:last-child:nth-child(odd) { grid-column: 1 / -1; }
  .ticker    { padding: 0.6rem 1.5rem; gap: 0.75rem; }
  .ticker-items { gap: 1.5rem; }
  .calendar  { padding: 1.5rem 1rem 4rem; }
  .cal-row   { grid-template-columns: 56px 24px 1fr 70px; }
  .cr-date   { display: none; }
  .cr-name   { font-size: 0.82rem; }
  .cr-loc    { font-size: 0.65rem; }
  .cr-cta    { font-size: 0.6rem; }
  .cr-num    { font-size: 1.2rem; }
}

@media (max-width: 480px) {
  .hero-inner { padding: 1.5rem 1rem 1rem; }
  .cd-digit   { width: 30px; height: 42px; font-size: 1.75rem; }
  .cd-sep     { font-size: 1.5rem; padding-bottom: 12px; }
  .countdown  { gap: 0; }
}
</style>