<template>
  <!-- One driver on The Grid: season numbers first, the last five races, and on MORE the
       career block, the profile, points against the teammate and a Strategy Lab link. -->
  <article :id="`driver-${driver.code}`" class="driver-card" :class="{ expanded }" :style="{ '--team-color': driver.team_color }">
    <div class="card-top">
      <div class="driver-number">{{ driver.number }}</div>
      <div class="driver-info">
        <div class="driver-name">{{ driver.first_name }}<br><span class="driver-surname">{{ driver.last_name }}</span></div>
        <div class="driver-team">{{ teamName(driver.team) }}</div>
      </div>
      <div v-if="driver.country" class="driver-country" :title="bio?.nationality">{{ driver.country }}</div>
    </div>

    <div class="card-stats">
      <div class="stat"><div class="stat-val">P{{ driver.position }}</div><div class="stat-label">CHAMP</div></div>
      <div class="stat"><div class="stat-val">{{ driver.points }}</div><div class="stat-label">POINTS</div></div>
      <div class="stat"><div class="stat-val">{{ driver.wins }}</div><div class="stat-label">WINS</div></div>
      <div class="stat"><div class="stat-val">{{ driver.podiums }}</div><div class="stat-label">PODIUMS</div></div>
    </div>

    <div class="form">
      <div class="form-label">LAST {{ driver.form.length }} RACES</div>
      <FormSquares :form="driver.form" :year="year" />
    </div>

    <div v-if="expanded" class="card-detail">
      <div class="detail-head">
        <span>CAREER</span>
        <span v-if="career?.stale" class="tag" title="Jolpica could not be reached on the last update: these are the previous numbers">STALE</span>
      </div>
      <div v-if="career && career.starts != null" class="career-grid">
        <div v-for="c in careerStats" :key="c.label" class="career-cell">
          <div class="stat-val">{{ c.value ?? '–' }}</div>
          <div class="stat-label">{{ c.label }}</div>
        </div>
      </div>
      <p v-else class="muted">Career totals are not available for this driver yet.</p>

      <template v-if="bio">
        <div class="detail-row"><span class="detail-label">NATIONALITY</span><span class="detail-val">{{ bio.nationality }}</span></div>
        <div class="detail-row"><span class="detail-label">DATE OF BIRTH</span><span class="detail-val">{{ bio.dob }}</span></div>
        <p class="driver-bio">{{ bio.bio }}</p>
      </template>

      <div v-if="teammate && chart" class="mini">
        <div class="detail-head"><span>POINTS THROUGH {{ year }}</span></div>
        <svg viewBox="0 0 300 90" preserveAspectRatio="none" class="mini-svg" role="img"
             :aria-label="`Cumulative points: ${driver.code} ${driver.points}, ${teammate.code} ${teammate.points}`">
          <line class="mini-axis" x1="0" y1="89.5" x2="300" y2="89.5" />
          <polyline class="mini-line mate" :points="chart.mate" :style="{ stroke: teammate.team_color }" />
          <polyline class="mini-line" :points="chart.mine" :style="{ stroke: driver.team_color }" />
        </svg>
        <div class="mini-legend">
          <span><i class="key" :style="{ background: driver.team_color }"></i>{{ driver.code }} {{ driver.points }}</span>
          <span><i class="key dashed" :style="{ color: teammate.team_color }"></i>{{ teammate.code }} {{ teammate.points }}</span>
          <span class="muted">RD {{ rounds[0]?.round }}–{{ rounds.at(-1)?.round }}</span>
        </div>
      </div>

      <div v-if="headlines.length" class="headlines">
        <div class="detail-head"><span>LATEST HEADLINES</span></div>
        <a v-for="h in headlines" :key="h.id" :href="h.url" target="_blank" rel="noopener noreferrer" class="headline">
          <span class="headline-meta">{{ h.publisher }} · {{ relativeTime(h.published_at) }}</span>
          <span class="headline-title">{{ h.title }}</span>
        </a>
      </div>

      <router-link v-if="lastRace" :to="`/race/${year}/${lastRace}/strategy?d=${driver.code}`" class="lab-link">
        Open in Strategy Lab →
      </router-link>
    </div>

    <button type="button" class="card-expand" :aria-expanded="expanded" @click="$emit('toggle', driver.code)">
      {{ expanded ? '▲ LESS' : '▼ MORE' }}
    </button>
  </article>
</template>

<script setup>
import { computed } from 'vue'
import FormSquares from './FormSquares.vue'
import { teamName } from '@/data/drivers'
import { relativeTime } from '@/lib/news'

const props = defineProps({
  driver:   { type: Object, required: true },   // season.json drivers[] entry
  year:     { type: Number, required: true },
  rounds:   { type: Array, required: true },    // season.json rounds
  career:   { type: Object, default: null },    // career.json drivers[code]
  bio:      { type: Object, default: null },    // DRIVER_BIOS[code]
  teammate: { type: Object, default: null },    // the season.json entry to compare points with
  expanded: { type: Boolean, default: false },
  headlines: { type: Array, default: () => [] },  // up to 3 /api/news items naming the driver
})
defineEmits(['toggle'])

const careerStats = computed(() => [
  { label: 'STARTS', value: props.career.starts },
  { label: 'WINS', value: props.career.wins },
  { label: 'PODIUMS', value: props.career.podiums },
  { label: 'POLES', value: props.career.poles },
  { label: 'TITLES', value: props.career.championships },
  { label: 'FIRST SEASON', value: props.career.first_season },
])

// The last race the driver took part in: the strategy tab opens there with them selected
const lastRace = computed(() => props.driver.form.at(-1)?.round)

// Cumulative points of the driver and the teammate, on one 300 x 90 scale
const chart = computed(() => {
  const a = props.driver.points_after, b = props.teammate?.points_after || []
  const max = Math.max(1, ...a.filter(v => v != null), ...b.filter(v => v != null))
  const step = 300 / Math.max(1, a.length - 1)
  const pts = values => values.map((v, i) => (v == null ? null : `${(i * step).toFixed(1)},${(88 - (v / max) * 84).toFixed(1)}`))
    .filter(Boolean).join(' ')
  return a.length > 1 ? { mine: pts(a), mate: pts(b) } : null
})
</script>

<style scoped>
.driver-card {
  background: var(--bg-primary);
  padding: 1.25rem;
  position: relative;
  min-width: 0;
  transition: background var(--dur-base) var(--ease);
}
.driver-card:hover, .driver-card.expanded { background: var(--bg-secondary); }
.driver-card::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 1px;
  background: var(--team-color, transparent);
  opacity: 0;
  transition: opacity var(--dur-base) var(--ease);
}
.driver-card:hover::before, .driver-card.expanded::before { opacity: 1; }

.card-top { display: flex; align-items: flex-start; gap: 0.75rem; margin-bottom: 1rem; }
.driver-number {
  font-family: 'Bebas Neue', sans-serif;
  font-size: 2rem;
  line-height: 1;
  min-width: 48px;
  color: var(--team-color);
}
.driver-name {
  font-family: 'Bebas Neue', sans-serif;
  font-size: 1rem;
  color: var(--text-secondary);
  letter-spacing: 0.04em;
  line-height: 1.1;
}
.driver-surname { font-size: 1.3rem; color: var(--text-primary); }
.driver-team {
  font-size: 0.6rem;
  letter-spacing: 0.1em;
  font-family: 'DM Mono', monospace;
  margin-top: 0.3rem;
  font-weight: 500;
  color: var(--team-color);
  text-transform: uppercase;
}
.driver-country {
  margin-left: auto;
  flex-shrink: 0;
  font-family: 'DM Mono', monospace;
  font-size: 0.66rem;
  letter-spacing: 0.14em;
  color: var(--text-secondary);
  border: 1px solid var(--border-primary);
  padding: 0.15rem 0.35rem;
}

.card-stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 0.25rem; }
.stat, .career-cell {
  background: var(--bg-secondary);
  border: 1px solid var(--border-primary);
  padding: 0.4rem 0.25rem;
  text-align: center;
}
.stat-val {
  font-family: 'Bebas Neue', sans-serif;
  font-size: 1.1rem;
  color: var(--text-primary);
  letter-spacing: 0.03em;
  line-height: 1;
}
.stat-label {
  font-size: 0.52rem;
  color: var(--text-secondary);
  letter-spacing: 0.1em;
  font-family: 'DM Mono', monospace;
  margin-top: 0.15rem;
}

.form { margin-top: 0.9rem; }
.form-label, .detail-head {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-family: 'DM Mono', monospace;
  font-size: 0.56rem;
  letter-spacing: 0.14em;
  color: var(--text-secondary);
  margin-bottom: 0.35rem;
}
.card-detail { margin-top: 1rem; padding-top: 1rem; border-top: 1px solid var(--border-primary); }
.career-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.25rem; margin-bottom: 0.85rem; }
.tag {
  border: 1px solid var(--status-sc);
  color: var(--status-sc);
  padding: 0 0.3rem;
  letter-spacing: 0.12em;
}
.detail-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.35rem 0;
  border-bottom: 1px solid var(--border-primary);
}
.detail-label { font-size: 0.6rem; color: var(--text-secondary); letter-spacing: 0.1em; font-family: 'DM Mono', monospace; }
.detail-val { font-size: 0.75rem; color: var(--text-primary); font-family: 'DM Mono', monospace; }
.driver-bio { margin-top: 0.85rem; font-size: 0.75rem; color: var(--text-secondary); line-height: 1.7; }
.muted { font-size: 0.72rem; color: var(--text-secondary); }

.mini { margin-top: 1rem; }
.mini-svg { display: block; width: 100%; height: 90px; overflow: visible; }
.mini-axis { stroke: var(--border-primary); stroke-width: 1; vector-effect: non-scaling-stroke; }
.mini-line { fill: none; stroke-width: 2; vector-effect: non-scaling-stroke; stroke-linejoin: round; }
.mini-line.mate { stroke-dasharray: 5 3; opacity: 0.8; }
.mini-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem 1rem;
  margin-top: 0.4rem;
  font-family: 'DM Mono', monospace;
  font-size: 0.62rem;
  letter-spacing: 0.08em;
  color: var(--text-primary);
}
.mini-legend .muted { font-size: 0.62rem; margin-left: auto; }
.key { display: inline-block; width: 14px; height: 2px; margin-right: 0.35rem; vertical-align: middle; }
.key.dashed { background: repeating-linear-gradient(90deg, currentColor 0 4px, transparent 4px 6px); }

.headlines { margin-top: 1rem; }
.headline {
  display: block;
  padding: 0.5rem 0;
  border-bottom: 1px solid var(--border-primary);
  text-decoration: none;
  color: var(--text-primary);
}
.headline-meta {
  display: block;
  font-family: 'DM Mono', monospace;
  font-size: 0.56rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--text-secondary);
  margin-bottom: 0.2rem;
}
.headline-title { font-size: 0.78rem; line-height: 1.45; transition: color var(--dur-base) var(--ease); }
.headline:hover .headline-title { color: var(--accent); }

.lab-link {
  display: inline-block;
  margin-top: 0.9rem;
  font-family: 'DM Mono', monospace;
  font-size: 0.62rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--accent);
  text-decoration: none;
}
.lab-link:hover { text-decoration: underline; }

.card-expand {
  display: block;
  margin: 0.85rem 0 0 auto;
  background: none;
  border: none;
  padding: 0.25rem 0;
  font-size: 0.56rem;
  color: var(--text-secondary);
  letter-spacing: 0.12em;
  font-family: 'DM Mono', monospace;
  cursor: pointer;
}
.card-expand:hover { color: var(--text-primary); }
</style>
