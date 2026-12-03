<template>
  <!-- A driver's last races (season.json form[]) as small squares: the finishing place, or
       DNF / DNS / DSQ, coloured by result. Each opens that race's Race Room. -->
  <div class="form-row" :class="{ compact }">
    <router-link
      v-for="f in form"
      :key="f.round"
      :to="`/race/${year}/${f.round}`"
      class="form-sq"
      :class="resultClass(f)"
      :title="`${f.name}: ${resultText(f)}, ${f.points} pts`"
      :aria-label="`${short(f)}: ${f.name}, ${resultText(f)}, ${f.points} points. Open the Race Room`"
      @click.stop
    >{{ short(f) }}</router-link>
  </div>
</template>

<script setup>
defineProps({
  form:    { type: Array, required: true },
  year:    { type: Number, required: true },
  compact: { type: Boolean, default: false },   // table rows: fixed small squares
})

// the square's text; the accessible name starts with it
function short(f) { return f.status === 'FIN' ? String(f.position) : f.status }
function resultText(f) {
  return { FIN: `P${f.position}`, DNF: 'retired', DNS: 'did not start', DSQ: 'disqualified' }[f.status]
}
function resultClass(f) {
  if (f.status !== 'FIN') return 'out'
  if (f.position === 1) return 'win'
  if (f.position <= 3) return 'podium'
  return f.position <= 10 ? 'points' : ''
}
</script>

<style scoped>
.form-row { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 0.25rem; }
.form-row.compact { grid-template-columns: repeat(5, 28px); }
.form-sq {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 30px;
  border: 1px solid var(--border-secondary);
  font-family: 'DM Mono', monospace;
  font-size: 0.68rem;
  color: var(--text-secondary);
  text-decoration: none;
  transition: border-color var(--dur-fast) var(--ease), color var(--dur-fast) var(--ease);
}
.compact .form-sq { height: 24px; font-size: 0.62rem; }
.form-sq:hover { border-color: var(--text-primary); color: var(--text-primary); }
.form-sq.win    { color: var(--text-inverse); border-color: var(--text-primary); background: var(--text-primary); }
.form-sq.podium { color: var(--status-sc); border-color: var(--status-sc); }
.form-sq.points { color: var(--status-green); }
.form-sq.out    { color: var(--status-red); font-size: 0.56rem; letter-spacing: 0.04em; }
</style>
