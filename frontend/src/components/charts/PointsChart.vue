<template>
  <!-- Championship points after every round for the top six, on the Debrief's line chart.
       Teammates share the team colour and the lower-placed one is dashed, as in the
       position chart. Round 0 is the start of the season. -->
  <LapLineChart
    title="Championship points"
    :caption="`Points after every round of ${season.year} for the top six. Teammates share a colour: the lower-placed one is dashed.`"
    :help="HELP.points"
    :aria-label="`Cumulative championship points by round for the top six drivers of ${season.year}`"
    :drivers="drivers"
    :series="series"
    :y-domain="[top, 0]"
    :y-ticks="ticks"
    :format="v => `${v} PTS`"
    :height="300"
    :start-labels="false"
    :pickable="false"
    x-label="RD"
  />
</template>

<script setup>
import { computed, provide, ref } from 'vue'
import { DEBRIEF } from '@/composables/useChart'
import { HELP } from '@/content/chartHelp'
import LapLineChart from './LapLineChart.vue'

const props = defineProps({
  season: { type: Object, required: true },   // season.json
})

// The chart plumbing expects the Debrief's shared state; here the "laps" are rounds
const highlight = ref(null)
// (a plain object: useChart reads highlight.value, which reactive() would unwrap)
provide(DEBRIEF, {
  get totalLaps() { return props.season.rounds.length },
  bands: [],
  highlight,
  toggleHighlight: code => { highlight.value = highlight.value === code ? null : code },
  replayLink: () => '',
})

const topSix = computed(() => props.season.drivers.slice(0, 6))

const drivers = computed(() => {
  const seen = new Set()
  return topSix.value.map(d => {
    const second = seen.has(d.team)
    seen.add(d.team)
    return { driver: d.code, color: d.team_color, second, label: `${d.code} · ${d.last_name}` }
  })
})

const series = computed(() => Object.fromEntries(topSix.value.map(d => [d.code, [0, ...d.points_after]])))

const top = computed(() => Math.max(10, ...topSix.value.map(d => d.points)) * 1.04)
const ticks = computed(() => {
  const step = top.value > 400 ? 100 : top.value > 160 ? 50 : 25
  const out = []
  for (let v = 0; v <= top.value; v += step) out.push({ value: v, label: String(v) })
  return out
})
</script>
