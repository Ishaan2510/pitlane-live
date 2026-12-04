<template>
  <div class="news">

    <!-- ── Header ── -->
    <div class="page-header">
      <div class="header-tag">PADDOCK</div>
      <h1 class="page-title">NEWS</h1>
      <p class="page-sub">The latest F1 headlines, each one linking to the publisher's own story.</p>
    </div>

    <!-- ── Filters: category, team ── -->
    <div class="filter-bar">
      <div class="control-group" role="group" aria-label="Category">
        <button
          v-for="c in CATS"
          :key="c"
          type="button"
          class="filter-btn"
          :class="{ active: cat === c }"
          :aria-pressed="cat === c"
          @click="setQuery({ cat: c === 'ALL' ? null : c.toLowerCase() })"
        >{{ c }}</button>
      </div>
      <div class="control-group chips" role="group" aria-label="Team">
        <button type="button" class="filter-btn" :class="{ active: !team }" :aria-pressed="!team" @click="setQuery({ team: null })">ALL TEAMS</button>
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
    </div>

    <!-- ── Content ── -->
    <div v-if="loading" class="state-wrap" aria-busy="true" aria-label="Loading headlines">
      <div class="skeleton lead-skeleton"></div>
      <div class="skeleton-stack"><div v-for="i in 6" :key="i" class="skeleton row-skeleton"></div></div>
    </div>

    <div v-else-if="error" class="state-wrap">
      <StatePanel label="News unavailable" text="The headlines could not be loaded. Try again in a minute." action="Retry" @action="load(true)" />
    </div>

    <div v-else-if="!shown.length" class="state-wrap">
      <StatePanel
        v-if="cat !== 'ALL' || team"
        label="No headlines"
        text="Nothing in the last seven days matches these filters."
        action="Show all"
        @action="setQuery({ cat: null, team: null })"
      />
      <StatePanel v-else label="No headlines" text="No F1 headlines in the last seven days." />
    </div>

    <template v-else>
      <!-- Lead: the newest race headline -->
      <article v-if="lead" class="lead" :style="teamStyle(lead)">
        <div class="meta">
          <span class="cat">{{ lead.category }}</span>
          <span>{{ lead.publisher }}</span>
          <time :datetime="lead.published_at">{{ relativeTime(lead.published_at, now) }}</time>
        </div>
        <h2 class="lead-title">
          <a :href="lead.url" target="_blank" rel="noopener noreferrer" class="row-link">{{ lead.title }}</a>
        </h2>
        <div class="tags">
          <router-link v-for="d in lead.drivers" :key="d" :to="driverLink(d)" class="tag">{{ d }}</router-link>
          <span v-for="t in lead.teams" :key="t" class="tag team-tag" :style="{ '--team-color': teamColor[t] }">{{ teamName(t) }}</span>
          <router-link v-if="lead.round" :to="roomLink(lead).to" class="tag room-tag">{{ roomLink(lead).label }}</router-link>
        </div>
      </article>

      <!-- Everything else, by day -->
      <section v-for="g in groups" :key="g.label" class="day" :aria-label="g.label">
        <h3 class="day-label">{{ g.label }}</h3>
        <ul class="rows">
          <li v-for="item in g.items" :key="item.id" class="row" :style="teamStyle(item)">
            <time class="row-time" :datetime="item.published_at">{{ clockTime(item.published_at) }}</time>
            <span class="row-pub">{{ item.publisher }}</span>
            <a :href="item.url" target="_blank" rel="noopener noreferrer" class="row-link row-title">{{ item.title }}</a>
            <span v-if="item.drivers.length || item.teams.length || item.round" class="tags">
              <router-link v-for="d in item.drivers" :key="d" :to="driverLink(d)" class="tag">{{ d }}</router-link>
              <span v-for="t in item.teams" :key="t" class="tag team-tag" :style="{ '--team-color': teamColor[t] }">{{ teamName(t) }}</span>
              <router-link v-if="item.round" :to="roomLink(item).to" class="tag room-tag">{{ roomLink(item).label }}</router-link>
            </span>
          </li>
        </ul>
      </section>
    </template>

    <!-- ── Freshness ── -->
    <div v-if="news" class="status-strip" role="status">
      <span v-if="news.stale" class="cached-tag" title="A publisher's feed could not be read on the last check: showing the last headlines it gave">CACHED</span>
      <span>
        Headlines from {{ publishers }} publisher{{ publishers === 1 ? '' : 's' }}.
        Checked {{ relativeTime(news.fetched_at, now) }}.
        Headlines and links only; every story is on the publisher's site.
      </span>
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getRaces, getSeason, getSeasonYears, teamSlug } from '@/services/data'
import { getNews } from '@/services/news'
import { clockTime, groupByDay, relativeTime } from '@/lib/news'
import { teamName } from '@/data/drivers'
import StatePanel from '@/components/StatePanel.vue'

const CATS = ['ALL', 'RACE', 'TECH', 'TEAMS']

const route = useRoute()
const router = useRouter()
const cat = computed(() => (CATS.includes(String(route.query.cat).toUpperCase()) ? String(route.query.cat).toUpperCase() : 'ALL'))
const team = computed(() => (route.query.team ? String(route.query.team) : null))

function setQuery(change) {
  const query = { ...route.query, ...change }
  for (const k of Object.keys(query)) if (query[k] == null) delete query[k]
  router.replace({ query })
}

const news = ref(null)
const loading = ref(true)
const error = ref(false)

async function load(fresh = false) {
  loading.value = true
  error.value = false
  try {
    news.value = await getNews({ fresh })
  } catch {
    error.value = true
  }
  loading.value = false
}
load()

// "12 min ago" stays true while the page is open
const now = ref(Date.now())
const timer = setInterval(() => { now.value = Date.now() }, 60e3)
onBeforeUnmount(() => clearInterval(timer))

// Team chips and colours: the current season's constructors (headlines are tagged from it)
const year = ref(new Date().getFullYear())
const constructors = ref([])
getSeasonYears()
  .then(years => { year.value = years[0]; return getSeason(years[0]) })
  .then(s => { constructors.value = s.data.constructors })
  .catch(() => {})
const teamChips = computed(() => constructors.value.map(c => ({ name: teamName(c.team), slug: teamSlug(c.team) })))
const teamColor = computed(() => Object.fromEntries(constructors.value.map(c => [c.team, c.team_color])))
const teamStyle = item => (item.teams.length ? { '--team-color': teamColor.value[item.teams[0]] } : null)

const shown = computed(() => (news.value?.items || []).filter(i =>
  (cat.value === 'ALL' || i.category === cat.value) &&
  (!team.value || i.teams.some(t => teamSlug(t) === team.value))))
const lead = computed(() => shown.value.find(i => i.category === 'RACE') || null)
const groups = computed(() => groupByDay(shown.value.filter(i => i !== lead.value), now.value))
const publishers = computed(() => new Set((news.value?.items || []).map(i => i.publisher)).size)

// The Race Room once the round is built; before that (the next weekend) the Race Weekend page
const built = ref(new Set())
getRaces().then(races => { built.value = new Set(races.map(r => `${r.year}-${r.round}`)) }).catch(() => {})
const roomLink = item => (built.value.has(`${year.value}-${item.round}`)
  ? { to: `/race/${year.value}/${item.round}`, label: 'RACE ROOM' }
  : { to: '/live', label: 'RACE WEEKEND' })

const driverLink = code => ({ path: '/the-grid', query: { driver: code } })
</script>

<style scoped>
.news {
  min-height: calc(100vh - 56px);
  background: var(--bg-primary);
  font-family: 'Work Sans', sans-serif;
  color: var(--text-primary);
}

/* ── Header (as The Grid) ── */
.page-header { padding: 3rem 3rem 2rem; border-bottom: 1px solid var(--bg-card); }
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
  letter-spacing: 0.04em;
  line-height: 1;
  margin: 0 0 0.5rem;
}
.page-sub { font-size: 0.85rem; color: var(--text-secondary); font-family: 'DM Mono', monospace; }

/* ── Filters (as The Grid) ── */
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
.lead-skeleton { height: 160px; margin-bottom: 1.5rem; }
.row-skeleton { height: 52px; }

/* The headline link covers its whole row or lead; chips sit above it */
.lead, .row { position: relative; }
.row-link { color: inherit; text-decoration: none; }
.row-link::after { content: ''; position: absolute; inset: 0; }
.row-link:focus-visible { outline: none; }
.row-link:focus-visible::after { outline: 1px solid var(--accent); outline-offset: -1px; }
.tags { position: relative; z-index: 1; display: flex; flex-wrap: wrap; gap: 0.3rem; }

/* ── Lead ── */
.lead {
  margin: 2rem 3rem 0;
  padding: 1.75rem 1.75rem 1.5rem;
  border: 1px solid var(--border-primary);
  border-left: 3px solid var(--team-color, var(--accent));
  transition: background var(--dur-base) var(--ease);
}
.lead:hover { background: var(--bg-secondary); }
.lead-title {
  font-family: 'Bebas Neue', sans-serif;
  font-weight: 400;
  font-size: clamp(1.8rem, 3.6vw, 2.9rem);
  letter-spacing: 0.02em;
  line-height: 1.05;
  margin: 0.6rem 0 1rem;
  overflow-wrap: anywhere;
}
.lead:hover .lead-title { color: var(--accent); }
.meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem 1rem;
  font-family: 'DM Mono', monospace;
  font-size: 0.66rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--text-secondary);
}
.cat { color: var(--accent); }

/* ── Day list ── */
.day { padding: 1.75rem 3rem 0; }
.day-label {
  font-family: 'DM Mono', monospace;
  font-weight: 500;
  font-size: 0.62rem;
  letter-spacing: 0.2em;
  color: var(--text-secondary);
  padding-bottom: 0.6rem;
  border-bottom: 1px solid var(--border-primary);
}
.rows { list-style: none; margin: 0; padding: 0; }
.row {
  display: grid;
  grid-template-columns: 3.2rem 8.5rem minmax(0, 1fr) auto;
  align-items: baseline;
  gap: 0.4rem 1rem;
  padding: 0.85rem 0.5rem;
  border-bottom: 1px solid var(--bg-card);
  transition: background var(--dur-base) var(--ease);
}
.row:hover { background: var(--bg-secondary); }
.row:hover .row-title { color: var(--accent); }
.row-time, .row-pub {
  font-family: 'DM Mono', monospace;
  font-size: 0.66rem;
  letter-spacing: 0.08em;
  color: var(--text-secondary);
  white-space: nowrap;
}
.row-pub { text-transform: uppercase; overflow: hidden; text-overflow: ellipsis; }
.row-title { font-size: 0.92rem; line-height: 1.45; overflow-wrap: anywhere; transition: color var(--dur-base) var(--ease); }
.row .tags { justify-content: flex-end; }

.tag {
  font-family: 'DM Mono', monospace;
  font-size: 0.58rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--text-secondary);
  border: 1px solid var(--border-primary);
  padding: 0.12rem 0.4rem;
  text-decoration: none;
  white-space: nowrap;
}
a.tag:hover { color: var(--text-primary); border-color: var(--border-secondary); }
.team-tag { color: var(--team-color, var(--text-secondary)); }
.room-tag { color: var(--accent); }
a.room-tag:hover { color: var(--accent); border-color: var(--accent); }

/* ── Freshness ── */
.status-strip {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.6rem;
  margin-top: 2rem;
  padding: 1.25rem 3rem 2.5rem;
  border-top: 1px solid var(--bg-card);
  font-family: 'DM Mono', monospace;
  font-size: 0.66rem;
  letter-spacing: 0.04em;
  line-height: 1.6;
  color: var(--text-secondary);
}
.cached-tag { border: 1px solid var(--status-sc); color: var(--status-sc); padding: 0.05rem 0.4rem; letter-spacing: 0.14em; }

@media (max-width: 900px) {
  .row { grid-template-columns: 3.2rem minmax(0, 1fr); }
  .row-pub { grid-column: 2; grid-row: 1; }
  .row-time { grid-row: 1; }
  .row-title, .row .tags { grid-column: 2; }
  .row .tags { justify-content: flex-start; }
}
@media (max-width: 768px) {
  .page-header, .filter-bar, .state-wrap, .day, .status-strip { padding-left: 1.5rem; padding-right: 1.5rem; }
  .lead { margin: 1.5rem 1.5rem 0; }
  .chips { flex-basis: 100%; }
}
@media (max-width: 480px) {
  .page-header, .filter-bar, .state-wrap, .day, .status-strip { padding-left: 1rem; padding-right: 1rem; }
  .lead { margin: 1.25rem 1rem 0; padding: 1.25rem 1rem 1rem; }
  .row { grid-template-columns: 2.8rem minmax(0, 1fr); padding: 0.8rem 0; gap: 0.3rem 0.75rem; }
  /* one swipeable row of team chips, as on The Grid */
  .chips { flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; margin: 0 -1rem; padding: 0 1rem; }
}
</style>
