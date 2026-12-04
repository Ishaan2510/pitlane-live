<template>
  <div class="the-grid">

    <!-- ── Header ── -->
    <div class="page-header">
      <div class="header-tag">{{ year }} SEASON</div>
      <h1 class="page-title">THE GRID</h1>
      <p class="page-sub">
        <template v-if="season">{{ lineup.drivers }} drivers. {{ lineup.teams }} teams. One championship.</template>
        <template v-else>The drivers and teams of the championship.</template>
      </p>
    </div>

    <!-- ── Controls: season, team chips, view ── -->
    <div class="filter-bar">
      <div class="control-group" role="group" aria-label="Season">
        <button
          v-for="y in years"
          :key="y"
          type="button"
          class="filter-btn"
          :class="{ active: y === year }"
          :aria-pressed="y === year"
          @click="setQuery({ season: y })"
        >{{ y }}</button>
      </div>
      <div class="control-group chips" role="group" aria-label="Team">
        <button type="button" class="filter-btn" :class="{ active: !team }" :aria-pressed="!team" @click="setQuery({ team: null })">ALL</button>
        <button
          v-for="t in teamChips"
          :key="t.slug"
          type="button"
          class="filter-btn"
          :class="{ active: team === t.slug }"
          :aria-pressed="team === t.slug"
          @click="setQuery({ team: t.slug })"
        >{{ t.name }}</button>
      </div>
      <div class="control-group view-switch" role="group" aria-label="View">
        <button type="button" class="filter-btn" :class="{ active: view === 'pairs' }" :aria-pressed="view === 'pairs'" @click="setQuery({ view: null })">TEAM PAIRS</button>
        <button type="button" class="filter-btn" :class="{ active: view === 'order' }" :aria-pressed="view === 'order'" @click="setQuery({ view: 'order' })">CHAMPIONSHIP ORDER</button>
      </div>
    </div>

    <!-- ── Content ── -->
    <div v-if="loading" class="state-wrap" aria-busy="true" aria-label="Loading the grid">
      <div class="skeleton-grid"><div v-for="i in 6" :key="i" class="skeleton grid-skeleton"></div></div>
    </div>

    <div v-else-if="error" class="state-wrap">
      <StatePanel label="Season data unavailable" :text="`The ${year} season could not be loaded.`" action="Retry" @action="load" />
    </div>

    <div v-else-if="!season.drivers.length" class="state-wrap">
      <StatePanel label="No races yet" :text="`No ${year} race has been run yet.`" />
    </div>

    <template v-else>
      <!-- Team pairs: one block per team in constructor order -->
      <div v-if="view === 'pairs'" class="teams">
        <section v-for="block in teamBlocks" :key="block.team" class="team-block" :style="{ '--team-color': block.color }">
          <header class="team-head">
            <span class="team-bar" aria-hidden="true"></span>
            <h2 class="team-name">{{ teamName(block.team) }}</h2>
            <span class="team-meta">P{{ block.position }} · {{ block.points }} PTS</span>
          </header>
          <div class="team-body" :class="{ 'no-matchup': !block.matchup }">
            <div class="team-cards">
              <GridDriverCard
                v-for="d in block.drivers"
                :key="d.code"
                v-bind="cardProps(d)"
                @toggle="toggle"
              />
            </div>
            <TeamMatchup v-if="block.matchup" :h="block.matchup" :color="block.color" />
          </div>
          <!-- Replaced or one-off drivers: their points for this team, not a full card -->
          <div v-if="block.alsoRaced.length" class="also-raced">
            <span class="also-label">ALSO RACED THIS SEASON</span>
            <template v-for="d in block.alsoRaced" :key="d.code">
              <router-link v-if="d.hasCard" class="also-driver" :to="{ query: { ...route.query, driver: d.code } }">
                <span class="also-num">{{ d.number }}</span>{{ d.last_name }}<span class="also-pts">{{ d.teamPoints }} PTS</span>
              </router-link>
              <span v-else :id="`driver-${d.code}`" class="also-driver">
                <span class="also-num">{{ d.number }}</span>{{ d.last_name }}<span class="also-pts">{{ d.teamPoints }} PTS</span>
              </span>
            </template>
          </div>
        </section>
        <div v-if="!teamBlocks.length" class="state-wrap">
          <StatePanel label="No such team" :text="`No team by that name raced in ${year}.`" action="Show all teams" @action="setQuery({ team: null })" />
        </div>
      </div>

      <!-- Championship order: the same cards, one list -->
      <div v-else class="drivers-grid">
        <GridDriverCard v-for="d in orderedDrivers" :key="d.code" v-bind="cardProps(d)" @toggle="toggle" />
      </div>
    </template>

    <!-- ── Data status ── -->
    <div v-if="season" class="status-strip" role="status">
      <span v-if="seasonCached || careerCached" class="cached-tag" title="The latest file could not be loaded: showing the last copy this browser saw">CACHED</span>
      <span>
        Season data through round {{ season.through_round }}, {{ season.through_name }}.
        Updated {{ formatDate(season.built_at) }}.
        <template v-if="career">Career totals from Jolpica.</template>
        <template v-else>Career totals unavailable.</template>
      </span>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { currentLineup, getCareer, getSeason, getSeasonYears, teamSlug } from '@/services/data'
import { DRIVER_BIOS, teamName } from '@/data/drivers'
import { getNews } from '@/services/news'
import StatePanel from '@/components/StatePanel.vue'
import GridDriverCard from '@/components/grid/GridDriverCard.vue'
import TeamMatchup from '@/components/grid/TeamMatchup.vue'

const route = useRoute()
const router = useRouter()

const years = ref([2026, 2025, 2024])
getSeasonYears().then(list => { if (list.length) years.value = list })

// Everything the reader can change lives in the URL: /the-grid?season=2025&team=mclaren&view=order
const year = computed(() => parseInt(route.query.season, 10) || years.value[0])
const team = computed(() => (route.query.team ? String(route.query.team) : null))
const view = computed(() => (route.query.view === 'order' ? 'order' : 'pairs'))

function setQuery(change) {
  const query = { ...route.query, ...change }
  if (change.season) delete query.team   // team names differ between seasons
  if (query.season === years.value[0]) delete query.season
  for (const k of Object.keys(query)) if (query[k] == null) delete query[k]
  router.replace({ query })
}

const season = ref(null)
const career = ref(null)
const seasonCached = ref(false)
const careerCached = ref(false)
const loading = ref(true)
const error = ref(false)
const expanded = ref(null)

async function load() {
  loading.value = true
  error.value = false
  const wanted = year.value
  const [s, c] = await Promise.allSettled([getSeason(wanted), getCareer()])
  if (wanted !== year.value) return          // the reader switched season meanwhile
  if (s.status === 'fulfilled') {
    season.value = s.value.data
    seasonCached.value = s.value.cached
  } else {
    season.value = null
    error.value = true
  }
  career.value = c.status === 'fulfilled' ? c.value.data : null
  careerCached.value = c.status === 'fulfilled' && c.value.cached
  loading.value = false
  openFromQuery()
}
watch(year, load, { immediate: true })

// ?driver=VER (the Standings rows link here): open that card and scroll to it
function openFromQuery() {
  const code = String(route.query.driver || '').toUpperCase()
  if (!code || !season.value?.drivers.some(d => d.code === code)) return
  expanded.value = code
  // after the router's own scroll, which waits 200 ms for the page fade (router.js)
  nextTick(() => setTimeout(() => document.getElementById(`driver-${code}`)?.scrollIntoView({ block: 'center' }), 250))
}
watch(() => route.query.driver, openFromQuery)

// Headlines for the expanded card: fetched on the first expand; the card simply has none if this fails
const news = ref([])
let newsAsked = false
watch(expanded, code => {
  if (!code || newsAsked) return
  newsAsked = true
  getNews({ quiet: true }).then(n => { news.value = n.items }).catch(() => { newsAsked = false })
})

function toggle(code) {
  expanded.value = expanded.value === code ? null : code
}

const byCode = computed(() => Object.fromEntries((season.value?.drivers || []).map(d => [d.code, d])))

const teamChips = computed(() => (season.value?.constructors || []).map(c => ({ name: teamName(c.team), slug: teamSlug(c.team) })))

// The race grid: the drivers of the latest round (the season's others raced part of it)
const lineup = computed(() => {
  const drivers = currentLineup(season.value)
  return { drivers: drivers.length, teams: new Set(drivers.map(d => d.team)).size }
})

// Full cards: the team's pairing (the matchup) and, while the season runs, whoever raced
// for it in the latest round. Everyone else who drove for it is listed under "also raced".
const cardCodes = computed(() => {
  if (!season.value) return {}
  const running = season.value.through_round < season.value.rounds_total
  const latest = running ? currentLineup(season.value) : []
  return Object.fromEntries(season.value.constructors.map(c => {
    const pair = season.value.teammates.find(h => h.team === c.team)?.drivers || []
    const now = latest.filter(d => d.team === c.team).map(d => d.code)
    const codes = [...new Set([...pair, ...now])]
    return [c.team, codes.length ? codes : c.drivers]
  }))
})

const teamBlocks = computed(() => {
  if (!season.value) return []
  const matchups = Object.fromEntries(season.value.teammates.map(h => [h.team, h]))
  return season.value.constructors
    .filter(c => !team.value || teamSlug(c.team) === team.value)
    .map(c => {
      const cards = cardCodes.value[c.team]
      const withCard = new Set(Object.values(cardCodes.value).flat())
      return {
        team: c.team, color: c.team_color, position: c.position, points: c.points,
        matchup: matchups[c.team] || null,
        drivers: cards.map(code => byCode.value[code]).filter(Boolean),
        alsoRaced: c.drivers.filter(code => !cards.includes(code) && byCode.value[code])
          .map(code => ({ ...byCode.value[code], teamPoints: c.driver_points?.[code] ?? 0, hasCard: withCard.has(code) })),
      }
    })
    .filter(b => b.drivers.length)
})

const orderedDrivers = computed(() => (season.value?.drivers || [])
  .filter(d => !team.value || teamSlug(d.team) === team.value))

// The teammate to draw against: the other half of the pair, else the team's best-placed driver
function teammateOf(d) {
  const h = season.value.teammates.find(t => t.drivers.includes(d.code))
  const code = h ? h.drivers.find(c => c !== d.code)
    : season.value.constructors.find(c => c.team === d.team)?.drivers.find(c => c !== d.code)
  return code ? byCode.value[code] : null
}

function cardProps(d) {
  return {
    driver: d,
    year: year.value,
    rounds: season.value.rounds,
    career: career.value?.drivers?.[d.code] || null,
    bio: DRIVER_BIOS[d.code] || null,
    teammate: teammateOf(d),
    expanded: expanded.value === d.code,
    // news is tagged from the current season's drivers
    headlines: year.value === years.value[0] ? news.value.filter(n => n.drivers.includes(d.code)).slice(0, 3) : [],
  }
}

function formatDate(iso) {
  return new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
}
</script>

<style scoped>
.the-grid {
  min-height: calc(100vh - 56px);
  background: var(--bg-primary);
  font-family: 'Work Sans', sans-serif;
  color: var(--text-primary);
}

/* ── Header ── */
.page-header {
  padding: 3rem 3rem 2rem;
  border-bottom: 1px solid var(--bg-card);
}
.header-tag {
  font-size: 0.62rem;
  letter-spacing: 0.2em;
  color: var(--accent);
  font-family: 'DM Mono', monospace;
  font-weight: 500;
  margin-bottom: 0.75rem;
}
.page-title {
  font-family: 'Bebas Neue', sans-serif;
  font-size: clamp(3rem, 7vw, 5.5rem);
  color: var(--text-primary);
  letter-spacing: 0.04em;
  line-height: 1;
  margin: 0 0 0.5rem;
}
.page-sub {
  font-size: 0.85rem;
  color: var(--text-secondary);
  font-family: 'DM Mono', monospace;
}

/* ── Controls ── */
.filter-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem 1.5rem;
  padding: 1rem 3rem;
  border-bottom: 1px solid var(--bg-card);
  background: var(--bg-secondary);
}
.control-group { display: flex; flex-wrap: wrap; gap: 0.4rem; }
.chips { flex: 1 1 360px; }
.filter-btn {
  background: transparent;
  border: 1px solid var(--border-primary);
  color: var(--text-secondary);
  padding: 0.3rem 0.75rem;
  font-family: 'DM Mono', monospace;
  font-size: 0.62rem;
  letter-spacing: 0.08em;
  cursor: pointer;
  border-radius: 2px;
  transition: all 0.15s;
  white-space: nowrap;
}
.filter-btn:hover  { border-color: var(--border-secondary); color: var(--text-primary); }
.filter-btn.active { border-color: var(--accent); color: var(--accent); background: var(--accent-dim); }

/* ── States ── */
.state-wrap { padding: 2rem 3rem; }
.skeleton-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 1px; }
.grid-skeleton { height: 220px; }

/* ── Team pairs ── */
.team-block { border-bottom: 1px solid var(--bg-card); padding: 1.5rem 3rem; }
.team-head { display: flex; align-items: center; gap: 0.75rem; margin-bottom: 0.9rem; }
.team-bar { width: 3px; height: 1.6rem; background: var(--team-color); flex-shrink: 0; }
.team-name {
  font-family: 'Bebas Neue', sans-serif;
  font-weight: 400;
  font-size: 1.7rem;
  letter-spacing: 0.05em;
  line-height: 1;
  color: var(--text-primary);
}
.team-meta {
  margin-left: auto;
  font-family: 'DM Mono', monospace;
  font-size: 0.68rem;
  letter-spacing: 0.12em;
  color: var(--text-secondary);
  white-space: nowrap;
}
.team-body {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(260px, 1fr);
  gap: 1px;
  background: var(--bg-card);
  border: 1px solid var(--bg-card);
  align-items: stretch;
}
.team-body.no-matchup { grid-template-columns: 1fr; }
.team-cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 1px;
  background: var(--bg-card);
}
.also-raced {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0.4rem 1.25rem;
  padding: 0.7rem 1rem;
  border: 1px solid var(--bg-card);
  border-top: none;
  font-family: 'DM Mono', monospace;
  font-size: 0.72rem;
  color: var(--text-secondary);
}
.also-label { font-size: 0.62rem; letter-spacing: 0.14em; }
.also-driver { color: var(--text-primary); text-decoration: none; scroll-margin-top: 6rem; }
a.also-driver:hover { color: var(--team-color); }
.also-num { color: var(--team-color); margin-right: 0.4rem; }
.also-pts { margin-left: 0.5rem; color: var(--text-secondary); letter-spacing: 0.08em; }

/* ── Championship order ── */
.drivers-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 1px;
  background: var(--bg-card);
  align-items: start;
}

/* ── Data status ── */
.status-strip {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.6rem;
  padding: 1.25rem 3rem 2.5rem;
  border-top: 1px solid var(--bg-card);
  font-family: 'DM Mono', monospace;
  font-size: 0.66rem;
  letter-spacing: 0.04em;
  line-height: 1.6;
  color: var(--text-secondary);
}
.cached-tag {
  border: 1px solid var(--status-sc);
  color: var(--status-sc);
  padding: 0.05rem 0.4rem;
  letter-spacing: 0.14em;
}

@media (max-width: 900px) {
  .team-body { grid-template-columns: 1fr; }
}
@media (max-width: 768px) {
  .page-header, .filter-bar, .team-block, .state-wrap, .status-strip { padding-left: 1.5rem; padding-right: 1.5rem; }
  .filter-bar { gap: 0.6rem; }
  .chips { flex-basis: 100%; }
}
@media (max-width: 480px) {
  .page-header, .filter-bar, .team-block, .state-wrap, .status-strip { padding-left: 1rem; padding-right: 1rem; }
  .drivers-grid, .team-cards { grid-template-columns: 1fr; }
  /* one swipeable row of team chips instead of five wrapped rows */
  .chips { flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; margin: 0 -1rem; padding: 0 1rem; }
}
</style>
