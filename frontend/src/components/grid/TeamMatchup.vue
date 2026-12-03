<template>
  <!-- Teammate head-to-head from season.json teammates[]: three split bars, the average
       qualifying gap, how many rounds it covers, and the counting rules behind the "i". -->
  <section class="matchup" :style="{ '--team-color': color }" :aria-label="`Teammate matchup, ${a} against ${b}`">
    <header class="mu-head">
      <h3 class="mu-title">TEAMMATE MATCHUP</h3>
      <ChartHelp :help="HELP.matchup" title="teammate matchup" />
    </header>
    <div class="mu-codes"><span>{{ a }}</span><span>{{ b }}</span></div>

    <div v-for="row in rows" :key="row.label" class="mu-row">
      <div class="mu-label">{{ row.label }}<span v-if="row.note" class="mu-note">{{ row.note }}</span></div>
      <div class="mu-bar">
        <span class="mu-val">{{ row.pair[0] }}</span>
        <div class="split" role="img" :aria-label="`${row.label}: ${a} ${row.pair[0]}, ${b} ${row.pair[1]}`">
          <i class="side a" :style="{ flexGrow: row.pair[0] || (row.pair[1] ? 0 : 1) }"></i>
          <i class="side b" :style="{ flexGrow: row.pair[1] || (row.pair[0] ? 0 : 1) }"></i>
        </div>
        <span class="mu-val">{{ row.pair[1] }}</span>
      </div>
    </div>

    <div class="mu-gap">
      <span class="mu-label">AVG QUALI GAP</span>
      <span class="mu-gap-val">{{ gapText }}</span>
    </div>
    <p class="mu-foot">over {{ h.rounds_compared }} round{{ h.rounds_compared === 1 ? '' : 's' }} where both took part</p>
  </section>
</template>

<script setup>
import { computed } from 'vue'
import ChartHelp from '@/components/charts/ChartHelp.vue'
import { HELP } from '@/content/chartHelp'

const props = defineProps({
  h:     { type: Object, required: true },   // season.json teammates[] entry
  color: { type: String, default: '' },      // team colour
})

const a = computed(() => props.h.drivers[0])
const b = computed(() => props.h.drivers[1])

const rows = computed(() => [
  { label: 'POINTS', pair: props.h.points },
  { label: 'QUALIFYING', pair: props.h.quali_h2h, note: `${props.h.quali_compared} counted` },
  { label: 'RACE', pair: props.h.race_h2h, note: `${props.h.race_compared} counted` },
])

const gapText = computed(() => {
  const g = props.h.avg_quali_gap_s
  if (g == null) return 'no comparable laps'
  if (Math.abs(g) < 0.0005) return 'level'
  return `${g < 0 ? a.value : b.value} ${Math.abs(g).toFixed(3)} s quicker`
})
</script>

<style scoped>
.matchup {
  background: var(--bg-primary);
  padding: 1.25rem;
  min-width: 0;
  font-family: 'DM Mono', monospace;
}
.mu-head { display: flex; align-items: center; justify-content: space-between; gap: 0.75rem; }
.mu-title {
  font-family: 'DM Mono', monospace;
  font-weight: 500;
  font-size: 0.62rem;
  letter-spacing: 0.18em;
  color: var(--accent);
}
.mu-codes {
  display: flex;
  justify-content: space-between;
  margin: 0.9rem 0 0.4rem;
  font-family: 'Bebas Neue', sans-serif;
  font-size: 1.2rem;
  letter-spacing: 0.06em;
  color: var(--text-primary);
}
.mu-row { margin-bottom: 0.75rem; }
.mu-label {
  display: flex;
  justify-content: space-between;
  font-size: 0.56rem;
  letter-spacing: 0.14em;
  color: var(--text-secondary);
  margin-bottom: 0.3rem;
}
.mu-note { letter-spacing: 0.08em; text-transform: uppercase; }
.mu-bar { display: grid; grid-template-columns: 2.6rem 1fr 2.6rem; align-items: center; gap: 0.5rem; }
.mu-val { font-size: 0.8rem; color: var(--text-primary); }
.mu-val:last-child { text-align: right; }
.split { display: flex; height: 8px; gap: 2px; }
.side { display: block; flex-basis: 0; min-width: 2px; }
.side.a { background: var(--team-color, var(--text-primary)); }
.side.b { background: color-mix(in srgb, var(--team-color, var(--text-primary)) 38%, transparent); }

.mu-gap {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 0.5rem;
  padding-top: 0.6rem;
  border-top: 1px solid var(--border-primary);
}
.mu-gap .mu-label { margin: 0; }
.mu-gap-val { font-size: 0.72rem; color: var(--text-primary); text-align: right; }
.mu-foot { margin-top: 0.6rem; font-size: 0.62rem; color: var(--text-secondary); letter-spacing: 0.04em; }
</style>
