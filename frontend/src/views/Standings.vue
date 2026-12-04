<template>
  <div class="standings">

    <div class="page-header">
      <div class="header-inner">
        <div class="header-label">{{ tab === 'fan-league' ? 'FAN LEAGUE' : `${year} SEASON` }}</div>
        <h1 class="page-title">STANDINGS</h1>
        <p class="page-sub">
          <template v-if="tab === 'fan-league'">Top predictors on the grid</template>
          <template v-else-if="season">Championship standings after round {{ season.through_round }} of {{ season.rounds_total }}</template>
          <template v-else>Championship standings</template>
        </p>
      </div>
    </div>

    <nav class="tabs" aria-label="Standings">
      <router-link
        v-for="t in TABS"
        :key="t.id"
        :to="tabLink(t.id)"
        class="tab"
        :class="{ active: t.id === tab }"
        :aria-current="t.id === tab ? 'page' : undefined"
      >{{ t.label }}</router-link>
    </nav>

    <div class="standings-wrap">

      <!-- ── Drivers and constructors ── -->
      <template v-if="tab !== 'fan-league'">
        <div class="season-bar" role="group" aria-label="Season">
          <button
            v-for="y in years"
            :key="y"
            type="button"
            class="season-btn"
            :class="{ active: y === year }"
            :aria-pressed="y === year"
            @click="setSeason(y)"
          >{{ y }}</button>
        </div>

        <div v-if="seasonLoading" class="skeleton-stack" aria-busy="true" aria-label="Loading standings">
          <div class="skeleton" v-for="i in 8" :key="i"></div>
        </div>
        <StatePanel v-else-if="seasonError" label="Standings unavailable" :text="`The ${year} standings could not be loaded.`" action="Retry" @action="loadSeason" />
        <StatePanel v-else-if="!season.drivers.length" label="No races yet" :text="`No ${year} race has been run yet.`" />

        <template v-else-if="tab === 'drivers'">
          <PointsChart :season="season" class="chart" />

          <div class="table-wrap">
            <table class="table">
              <thead>
                <tr>
                  <th class="c-pos" scope="col">POS</th>
                  <th class="c-name" scope="col">DRIVER</th>
                  <th class="c-pts" scope="col">PTS</th>
                  <th scope="col">TEAM</th>
                  <th scope="col">GAP</th>
                  <th scope="col">WINS</th>
                  <th scope="col">PODIUMS</th>
                  <th scope="col">LAST 5</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="d in season.drivers" :key="d.code" class="row" @click="openDriver(d.code)">
                  <td class="c-pos"><span class="pos-num">{{ d.position }}</span></td>
                  <td class="c-name">
                    <router-link :to="driverLink(d.code)" class="name-link" @click.stop>
                      <span class="num" :style="{ color: d.team_color }">{{ d.number }}</span>
                      <span class="name"><span class="first">{{ d.first_name }}&nbsp;</span>{{ d.last_name }}</span>
                    </router-link>
                  </td>
                  <td class="c-pts">{{ d.points }}</td>
                  <td class="team"><i class="team-dot" :style="{ background: d.team_color }"></i>{{ teamName(d.team) }}</td>
                  <td class="mono">{{ gap(d.points, season.drivers[0].points) }}</td>
                  <td class="mono">{{ d.wins }}</td>
                  <td class="mono">{{ d.podiums }}</td>
                  <td><FormSquares :form="d.form" :year="year" compact /></td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>

        <div v-else class="table-wrap">
          <table class="table">
            <thead>
              <tr>
                <th class="c-pos" scope="col">POS</th>
                <th class="c-name" scope="col">TEAM</th>
                <th class="c-pts" scope="col">PTS</th>
                <th scope="col">GAP</th>
                <th scope="col">WINS</th>
                <th scope="col">DRIVER POINTS</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="c in season.constructors" :key="c.team" class="row">
                <td class="c-pos"><span class="pos-num">{{ c.position }}</span></td>
                <td class="c-name">
                  <router-link :to="teamLink(c.team)" class="name-link">
                    <i class="team-bar" :style="{ background: c.team_color }"></i>
                    <span class="name">{{ teamName(c.team) }}</span>
                  </router-link>
                </td>
                <td class="c-pts">{{ c.points }}</td>
                <td class="mono">{{ gap(c.points, season.constructors[0].points) }}</td>
                <td class="mono">{{ c.wins }}</td>
                <td class="share-cell">
                  <div class="share" role="img" :aria-label="shareLabel(c)" :style="{ '--team-color': c.team_color }">
                    <i
                      v-for="(entry, i) in shares(c)"
                      :key="entry.code"
                      class="share-seg"
                      :style="{ flexGrow: entry.points || (c.points ? 0 : 1), opacity: [1, 0.55, 0.32, 0.2][i] ?? 0.2 }"
                    ></i>
                  </div>
                  <div class="share-key">
                    <span v-for="entry in shares(c)" :key="entry.code">{{ entry.code }} {{ entry.points }}</span>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <p v-if="season" class="status-strip" role="status">
          <span v-if="seasonCached" class="cached-tag" title="The latest file could not be loaded: showing the last copy this browser saw">CACHED</span>
          Data through round {{ season.through_round }}, {{ season.through_name }}. Updated {{ formatDate(season.built_at) }}.
          Points as published in each race's results; ties broken on wins, then second places, and so on.
        </p>
      </template>

      <!-- ── Fan league ── -->
      <template v-else>
        <div v-if="leagueLoading" class="skeleton-stack" aria-busy="true" aria-label="Loading the fan league">
          <div class="skeleton" v-for="i in 6" :key="i"></div>
        </div>
        <StatePanel v-else-if="leagueError" label="Fan league" text="The fan league is taking a pit stop. Try again in a minute." action="Retry" @action="loadLeague" />
        <StatePanel
          v-else-if="!leaders.length"
          label="The league starts with the next race"
          :text="nextText"
          :action="nextRace ? 'Make your prediction' : ''"
          :to="nextRace ? `/predict/${nextRace.year}/${nextRace.round}` : null"
        />
        <div v-else class="table-wrap">
          <table class="table">
            <thead>
              <tr>
                <th class="c-pos" scope="col">RANK</th>
                <th class="c-name" scope="col">USER</th>
                <th class="c-pts" scope="col">PTS</th>
                <th scope="col">ACCURACY</th>
                <th scope="col">PREDICTIONS</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="u in leaders" :key="u.username" class="row" :class="{ 'is-me': isMe(u) }">
                <td class="c-pos"><span class="pos-num">{{ u.rank }}</span></td>
                <td class="c-name">
                  <span class="name">{{ u.username }}</span>
                  <span v-if="isMe(u)" class="you-tag">YOU</span>
                </td>
                <td class="c-pts">{{ u.totalPoints.toLocaleString() }}</td>
                <td class="mono">{{ u.accuracy }}%</td>
                <td class="mono">{{ u.predictionsCount }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { apiUrl } from '@/services/apiBase'
import { getSchedule } from '@/services/schedule'
import { getSeason, getSeasonYears, teamSlug } from '@/services/data'
import StatePanel from '@/components/StatePanel.vue'
import { teamName } from '@/data/drivers'
import FormSquares from '@/components/grid/FormSquares.vue'
import PointsChart from '@/components/charts/PointsChart.vue'

const TABS = [
  { id: 'drivers', label: 'Drivers' },
  { id: 'constructors', label: 'Constructors' },
  { id: 'fan-league', label: 'Fan League' },
]

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const tab = computed(() => route.params.tab || 'drivers')
const years = ref([2026, 2025, 2024])
getSeasonYears().then(list => { if (list.length) years.value = list })
const year = computed(() => parseInt(route.query.season, 10) || years.value[0])

function tabLink(id) {
  const query = id === 'fan-league' ? {} : { ...route.query }
  return { path: id === 'drivers' ? '/standings' : `/standings/${id}`, query }
}
function setSeason(y) {
  router.replace({ query: y === years.value[0] ? {} : { season: y } })
}

// ── Championship (season.json) ──
const season = ref(null)
const seasonCached = ref(false)
const seasonLoading = ref(true)
const seasonError = ref(false)

async function loadSeason() {
  const wanted = year.value
  seasonLoading.value = true
  seasonError.value = false
  try {
    const { data, cached } = await getSeason(wanted)
    if (wanted !== year.value) return
    season.value = data
    seasonCached.value = cached
  } catch {
    if (wanted !== year.value) return
    season.value = null
    seasonError.value = true
  }
  seasonLoading.value = false
}
watch([year, tab], () => { if (tab.value !== 'fan-league' && season.value?.year !== year.value) loadSeason() }, { immediate: true })

const gap = (pts, leader) => (pts === leader ? '–' : `-${+(leader - pts).toFixed(1)}`)
const driverLink = code => ({ path: '/the-grid', query: { ...(year.value !== years.value[0] && { season: year.value }), driver: code } })
const teamLink = team => ({ path: '/the-grid', query: { ...(year.value !== years.value[0] && { season: year.value }), team: teamSlug(team) } })
const openDriver = code => router.push(driverLink(code))

const shares = c => Object.entries(c.driver_points || {}).map(([code, points]) => ({ code, points }))
const shareLabel = c => `Points by driver: ${shares(c).map(s => `${s.code} ${s.points}`).join(', ')}`

function formatDate(iso) {
  return new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
}

// ── Fan league (the prediction game's backend) ──
const leaders = ref([])
const leagueLoading = ref(true)
const leagueError = ref(false)
const nextRace = ref(null)
const nextWindow = ref(null)

async function loadLeague() {
  leagueLoading.value = true
  leagueError.value = false
  try {
    const res = await fetch(apiUrl('/leaderboard'))
    const data = await res.json()
    if (!res.ok || !Array.isArray(data)) throw new Error('Leaderboard request failed')
    leaders.value = data
    if (!data.length) await loadNextRace()
  } catch (e) {
    console.error(e)
    leagueError.value = true
  } finally {
    leagueLoading.value = false
  }
}

// When nobody has a scored prediction: which race the league starts with, and when its window opens
async function loadNextRace() {
  try {
    const now = new Date().getFullYear()
    let races = await getSchedule(now)
    let race = Array.isArray(races) ? races.find(r => r.status === 'upcoming') : null
    if (!race) {
      races = await getSchedule(now + 1)
      race = Array.isArray(races) ? races.find(r => r.status === 'upcoming') : null
    }
    if (!race) return
    nextRace.value = race
    const res = await fetch(apiUrl(`/race-predictions/window/${race.year}/${race.round}`))
    if (res.ok) nextWindow.value = await res.json()
  } catch { /* the panel falls back to a general line */ }
}

const nextText = computed(() => {
  const race = nextRace.value
  if (!race) return 'Predictions for each race open after its qualifying session. Check back on race weekend.'
  const w = nextWindow.value
  const when = iso => new Date(iso).toLocaleString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
  if (w?.state === 'window_open' && w.lockout_at) return `Predictions for the ${race.name} are open until ${when(w.lockout_at)}.`
  if (w?.quali_end) return `It starts with the ${race.name}. Predictions open after qualifying, ${when(w.quali_end)}.`
  return `It starts with the ${race.name}. Predictions open after qualifying.`
})

watch(tab, t => { if (t === 'fan-league' && leagueLoading.value) loadLeague() }, { immediate: true })

const isMe = u => auth.user && u.username === auth.user.username
</script>

<style scoped>
.standings {
  min-height: 100vh;
  background: var(--bg-primary);
  font-family: 'Work Sans', sans-serif;
}

.page-header {
  border-bottom: 1px solid var(--bg-hover);
  padding: 3rem 5rem 2rem;
  position: relative;
}
.page-header::after {
  content: '';
  position: absolute;
  left: 0; top: 0; bottom: 0;
  width: 3px;
  background: linear-gradient(to bottom, var(--accent), transparent);
}
.header-label {
  font-size: 0.62rem;
  letter-spacing: 0.18em;
  color: var(--accent);
  font-weight: 700;
  margin-bottom: 0.4rem;
}
.page-title {
  font-family: 'Bebas Neue', sans-serif;
  font-size: 4rem;
  letter-spacing: 0.05em;
  color: var(--text-primary);
  margin: 0 0 0.4rem;
}
.page-sub { font-size: 0.82rem; color: var(--text-secondary); }

/* Tabs: the Race Room's tab row */
.tabs {
  display: flex;
  gap: 1.5rem;
  padding: 0 5rem;
  border-bottom: 1px solid var(--border-primary);
  overflow-x: auto;
}
.tab {
  padding: 0.85rem 0 0.7rem;
  border-bottom: 2px solid transparent;
  font-family: 'DM Mono', monospace;
  font-size: 0.68rem;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: var(--text-secondary);
  text-decoration: none;
  white-space: nowrap;
  transition: color var(--dur-base) var(--ease), border-color var(--dur-base) var(--ease);
}
.tab:hover  { color: var(--text-primary); }
.tab.active { color: var(--text-primary); border-bottom-color: var(--accent); }

.standings-wrap {
  max-width: 1100px;
  margin: 0 auto;
  padding: 2rem 5rem 6rem;
}

.season-bar { display: flex; gap: 0.4rem; margin-bottom: 1.25rem; }
.season-btn {
  background: transparent;
  border: 1px solid var(--border-primary);
  color: var(--text-secondary);
  padding: 0.3rem 0.75rem;
  font-family: 'DM Mono', monospace;
  font-size: 0.62rem;
  letter-spacing: 0.08em;
  cursor: pointer;
  transition: all 0.15s;
}
.season-btn:hover  { border-color: var(--border-secondary); color: var(--text-primary); }
.season-btn.active { border-color: var(--accent); color: var(--accent); background: var(--accent-dim); }

.skeleton-stack { display: grid; gap: 1px; }
.skeleton-stack .skeleton { height: 48px; }

.chart { margin-bottom: 1.25rem; }

/* Table: position, name and points stay put; the rest scrolls inside the frame */
.table-wrap { border: 1px solid var(--bg-card); overflow-x: auto; }
.table { width: 100%; border-collapse: collapse; white-space: nowrap; }
.table th {
  padding: 0.6rem 0.75rem;
  background: var(--bg-secondary);
  border-bottom: 1px solid var(--bg-card);
  font-size: 0.6rem;
  letter-spacing: 0.12em;
  color: var(--text-secondary);
  font-weight: 700;
  text-align: left;
}
.table td {
  padding: 0.7rem 0.75rem;
  border-bottom: 1px solid var(--bg-secondary);
  background: var(--bg-primary);
  color: var(--text-primary);
  font-size: 0.85rem;
  vertical-align: middle;
}
.row { cursor: pointer; }
.row:hover td { background: var(--bg-secondary); }
.row.is-me td { background: color-mix(in srgb, var(--accent) 10%, var(--bg-primary)); }
.c-pos, .c-name, .c-pts { position: sticky; z-index: 1; box-sizing: border-box; }
.c-pos  { left: 0; width: 3rem; min-width: 3rem; max-width: 3rem; }
.c-name { left: 3rem; width: 13rem; min-width: 13rem; max-width: 13rem; overflow: hidden; text-overflow: ellipsis; }
.c-pts  { left: 16rem; width: 4.5rem; min-width: 4.5rem; box-shadow: 1px 0 0 var(--border-primary); }
th.c-pos, th.c-name, th.c-pts { z-index: 2; }

.pos-num { font-family: 'Bebas Neue', sans-serif; font-size: 1.2rem; color: var(--text-secondary); }
td.c-pts { font-family: 'Bebas Neue', sans-serif; font-size: 1.25rem; letter-spacing: 0.03em; }
.name-link { display: inline-flex; align-items: center; gap: 0.6rem; color: inherit; text-decoration: none; }
.name-link:hover .name { color: var(--accent); }
.num { font-family: 'Bebas Neue', sans-serif; font-size: 1.15rem; min-width: 1.6rem; }
.name { font-weight: 600; transition: color var(--dur-fast) var(--ease); }
.first { font-weight: 400; color: var(--text-secondary); }
.team { color: var(--text-secondary); font-size: 0.78rem; }
.team-dot { display: inline-block; width: 8px; height: 8px; margin-right: 0.5rem; vertical-align: middle; }
.team-bar { display: inline-block; width: 3px; height: 1.1rem; }
.mono { font-family: 'DM Mono', monospace; font-size: 0.78rem; color: var(--text-secondary); }

.share-cell { min-width: 220px; }
.share { display: flex; gap: 2px; height: 8px; }
.share-seg { display: block; flex-basis: 0; min-width: 2px; background: var(--team-color); }
.share-key { display: flex; gap: 0.75rem; margin-top: 0.3rem; font-family: 'DM Mono', monospace; font-size: 0.62rem; color: var(--text-secondary); }

.you-tag {
  margin-left: 0.5rem;
  font-size: 0.6rem;
  font-weight: 800;
  letter-spacing: 0.1em;
  color: var(--accent);
  background: var(--accent-dim);
  border: 1px solid rgba(225,6,0,0.2);
  padding: 0.1rem 0.35rem;
}

.status-strip {
  margin-top: 1rem;
  font-family: 'DM Mono', monospace;
  font-size: 0.64rem;
  line-height: 1.6;
  color: var(--text-secondary);
}
.cached-tag {
  margin-right: 0.4rem;
  border: 1px solid var(--status-sc);
  color: var(--status-sc);
  padding: 0.05rem 0.4rem;
  letter-spacing: 0.14em;
}

@media (max-width: 768px) {
  .page-header { padding: 2rem 1.25rem 1.5rem; }
  .page-title { font-size: 3rem; }
  .tabs { padding: 0 1.25rem; }
  .standings-wrap { padding: 1.25rem 1rem 4rem; }
  .table th, .table td { padding: 0.6rem 0.5rem; }
  .first { display: none; }
  .c-pos  { width: 2.25rem; min-width: 2.25rem; max-width: 2.25rem; }
  .c-name { left: 2.25rem; width: 8.5rem; min-width: 8.5rem; max-width: 8.5rem; }
  .c-pts  { left: 10.75rem; width: 3.5rem; min-width: 3.5rem; }
}
</style>
