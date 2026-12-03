<template>
  <!-- v-show, not v-if: the YouTube iframe lives in here and must survive open/close.
       By default the window is on screen, translucent until hovered or focused; the
       Profile setting can turn it off so only the music plays ("hidden"). -->
  <aside
    v-show="sound.open"
    ref="dock"
    class="dock"
    :class="{ minimised: sound.minimised, hidden: !sound.showDock }"
    :aria-hidden="!sound.showDock"
    :inert="!sound.showDock"
    aria-label="Soundtrack player"
  >

    <!-- The YouTube player itself: always 200 x 200, never covered or clipped. -->
    <div ref="video" class="dock-video"></div>

    <div class="dock-panel">
      <div v-if="!sound.minimised" class="dock-info">
        <div class="dock-label" :class="{ pulsing: waiting }">{{ statusLabel }}</div>
        <div class="dock-title">{{ track.title }}<span v-if="sound.count > 1" class="dock-pos">{{ sound.index + 1 }} / {{ sound.count }}</span></div>
        <div class="dock-artist">{{ track.artist }}</div>
      </div>

      <div class="dock-controls">
        <template v-if="!sound.minimised">
          <button v-if="sound.count > 1" class="dock-btn" type="button" aria-label="Previous track" title="Previous track" @click="previous">
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M13 2.5v11L6 8zM3 3h2v10H3z" /></svg>
          </button>
          <button class="dock-btn" type="button" :aria-label="playing ? 'Pause' : 'Play'" :title="playing ? 'Pause' : 'Play'" @click="toggle">
            <svg v-if="playing" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 3h3v10H4zM9 3h3v10H9z" /></svg>
            <svg v-else viewBox="0 0 16 16" aria-hidden="true"><path d="M4 2.5v11l9-5.5z" /></svg>
          </button>
          <button v-if="sound.count > 1" class="dock-btn" type="button" aria-label="Next track" title="Next track" @click="next">
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 2.5v11l7-5.5zM11 3h2v10h-2z" /></svg>
          </button>
          <button class="dock-btn" type="button" :aria-pressed="sound.muted" :aria-label="sound.muted ? 'Unmute' : 'Mute'" :title="sound.muted ? 'Unmute' : 'Mute'" @click="toggleMute">
            <svg viewBox="0 0 16 16" aria-hidden="true">
              <path d="M2 6h3l4-3v10l-4-3H2z" />
              <path v-if="sound.muted" class="line" d="M11 6l4 4M15 6l-4 4" />
              <path v-else class="line" d="M11.5 5.5a3.5 3.5 0 0 1 0 5" />
            </svg>
          </button>
        </template>
        <!-- Minimised keeps a way to skip the song without opening the player -->
        <button v-if="sound.minimised && sound.count > 1" class="dock-btn" type="button" aria-label="Next track" title="Next track" @click="next">
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 2.5v11l7-5.5zM11 3h2v10h-2z" /></svg>
        </button>
        <button class="dock-btn" type="button" :aria-label="sound.minimised ? 'Expand player' : 'Minimise player'" :title="sound.minimised ? 'Expand' : 'Minimise'" @click="sound.minimised = !sound.minimised">
          <svg viewBox="0 0 16 16" aria-hidden="true">
            <path v-if="sound.minimised" class="line" d="M3 10l5-5 5 5" />
            <path v-else class="line" d="M3 12h10" />
          </svg>
        </button>
        <button class="dock-btn" type="button" aria-label="Close player and stop music" title="Close" @click="close">
          <svg viewBox="0 0 16 16" aria-hidden="true"><path class="line" d="M3 3l10 10M13 3L3 13" /></svg>
        </button>
      </div>
    </div>
  </aside>
  <p v-if="sound.message" class="dock-msg" role="status">{{ sound.message }}</p>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { sound, currentTrack, setHost, toggle, next, previous, toggleMute, close } from '@/services/soundtrack'

const video = ref(null)
const dock  = ref(null)

// The page keeps this much room at the bottom while the dock is open (App.vue reads
// --dock-space), so the dock never covers the last row of content.
let observer = null
function measure() {
  const box = dock.value?.getBoundingClientRect()
  const space = box?.height ? Math.ceil(window.innerHeight - box.top) : 0
  document.documentElement.style.setProperty('--dock-space', space + 'px')
}
onMounted(() => {
  setHost(video.value)
  observer = new ResizeObserver(measure)
  observer.observe(dock.value)
  window.addEventListener('resize', measure)
})
onBeforeUnmount(() => {
  observer?.disconnect()
  window.removeEventListener('resize', measure)
})

const track   = computed(currentTrack)
const playing = computed(() => sound.status === 'playing' || sound.status === 'buffering')
const waiting = computed(() => sound.status === 'loading' || sound.status === 'buffering')
const statusLabel = computed(() => ({
  loading: 'LOADING', buffering: 'BUFFERING', playing: 'NOW PLAYING',
}[sound.status] || 'PAUSED'))
</script>

<style scoped>
.dock {
  position: fixed;
  right: 16px;
  bottom: 16px;
  z-index: 10000;   /* the video must never sit under another layer */
  display: flex;
  gap: 12px;
  padding: 12px;
  background: var(--bg-card);
  border: 1px solid var(--border-primary);
  opacity: 0.3;   /* see-through, so it never hides what is under it */
  transition: opacity var(--dur-base) var(--ease);
}
.dock:hover, .dock:focus-within { opacity: 1; }
/* Music only: the player stays in the page (it has to, to play) but cannot be seen or clicked */
.dock.hidden { opacity: 0; pointer-events: none; }

.dock-video {
  width: 200px;
  height: 200px;
  flex-shrink: 0;
  background: var(--bg-secondary);
}
.dock-video :deep(iframe) { display: block; width: 200px; height: 200px; border: 0; }

.dock-panel {
  width: 176px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 12px;
  min-width: 0;
}
.minimised .dock-panel { width: 32px; justify-content: flex-start; }

.dock-label {
  font-family: 'DM Mono', monospace;
  font-size: 10px;
  letter-spacing: 2px;
  text-transform: uppercase;
  color: var(--text-secondary);
  margin-bottom: 8px;
}
.dock-label.pulsing { animation: dock-pulse 900ms var(--ease) infinite alternate; }
@keyframes dock-pulse { to { opacity: 0.35; } }

.dock-title {
  font-family: 'Bebas Neue', sans-serif;
  font-size: 1.5rem;
  line-height: 1;
  color: var(--text-primary);
  overflow-wrap: anywhere;
}
.dock-pos {
  margin-left: 0.5em;
  font-family: 'DM Mono', monospace;
  font-size: 10px;
  letter-spacing: 1px;
  color: var(--text-secondary);
  white-space: nowrap;
}
.dock-msg {
  position: fixed;
  right: 16px;
  bottom: 16px;
  z-index: 10000;
  max-width: calc(100vw - 32px);
  padding: 8px 12px;
  background: var(--bg-card);
  border: 1px solid var(--border-primary);
  font-family: 'DM Mono', monospace;
  font-size: 10px;
  letter-spacing: 1px;
  text-transform: uppercase;
  color: var(--text-secondary);
}
.dock-artist {
  margin-top: 6px;
  font-size: 0.72rem;
  color: var(--text-secondary);
  overflow-wrap: anywhere;
}

.dock-controls { display: flex; flex-wrap: wrap; gap: 4px; }
.minimised .dock-controls { flex-direction: column; }

.dock-btn {
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: none;
  border: 1px solid var(--border-primary);
  color: var(--text-secondary);
  cursor: pointer;
  transition: border-color 200ms var(--ease), color 200ms var(--ease);
}
.dock-btn:hover { border-color: var(--accent); color: var(--accent); }
.dock-btn:focus-visible { outline: 1px solid var(--accent); outline-offset: 2px; }
.dock-btn[aria-pressed="true"] { color: var(--accent); }
.dock-btn svg { width: 14px; height: 14px; fill: currentColor; }
.dock-btn .line { fill: none; stroke: currentColor; stroke-width: 1.5; }

/* Phones. Expanded: one row along the bottom, the 200 x 200 video on the left and the
   song and controls on the right (about 220 px tall). Minimised: the video alone in the
   bottom-right corner with next, expand and close in a column beside it. */
@media (max-width: 480px) {
  .dock { left: 8px; right: 8px; bottom: 8px; gap: 8px; padding: 8px; }
  .dock-panel { width: auto; flex: 1; gap: 8px; }
  .minimised.dock { left: auto; }
  .minimised .dock-panel { flex: none; width: 32px; }
  .dock-label { margin-bottom: 4px; }
  .dock-title {
    font-size: 1.15rem;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }
  .dock-pos {
  margin-left: 0.5em;
  font-family: 'DM Mono', monospace;
  font-size: 10px;
  letter-spacing: 1px;
  color: var(--text-secondary);
  white-space: nowrap;
}
.dock-msg {
  position: fixed;
  right: 16px;
  bottom: 16px;
  z-index: 10000;
  max-width: calc(100vw - 32px);
  padding: 8px 12px;
  background: var(--bg-card);
  border: 1px solid var(--border-primary);
  font-family: 'DM Mono', monospace;
  font-size: 10px;
  letter-spacing: 1px;
  text-transform: uppercase;
  color: var(--text-secondary);
}
.dock-artist { margin-top: 4px; }
}

@media (prefers-reduced-motion: reduce) {
  .dock-label.pulsing { animation: none; }
}
</style>
