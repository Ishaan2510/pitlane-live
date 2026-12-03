<template>
  <!-- The "i" button of a chart and its help panel (copy: content/chartHelp.js). On
       desktop the panel drops below the button; on phones it is a bottom sheet. It closes
       on a tap or click outside it, on Escape, and on the button again. -->
  <div class="help">
    <button
      ref="button"
      type="button"
      class="help-btn"
      :aria-expanded="open"
      :aria-controls="id"
      :aria-label="`What the ${title} shows`"
      :title="`What the ${title} shows`"
      @click="open = !open"
    >i</button>
    <div v-if="open" class="help-backdrop" aria-hidden="true"></div>
    <div v-if="open" :id="id" ref="panel" class="help-panel" role="dialog" :aria-label="`About the ${title}`">
      <h3 class="help-label">What this shows</h3>
      <p>{{ help.shows }}</p>
      <h3 class="help-label">How to read it</h3>
      <p>{{ help.read }}</p>
      <h3 class="help-label">What to look for</h3>
      <ul>
        <li v-for="(line, i) in help.look" :key="i">{{ line }}</li>
      </ul>
      <router-link v-if="help.source !== null" :to="help.source?.to || '/about/strategy-model'" class="help-src">How the data is made →</router-link>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, onBeforeUnmount } from 'vue'

defineProps({
  help:  { type: Object, required: true },   // { shows, read, look: [], source? } (source: null = no link)
  title: { type: String, required: true },   // the chart's name, for screen readers
})

const id = `chart-help-${Math.random().toString(36).slice(2, 9)}`
const open   = ref(false)
const button = ref(null)
const panel  = ref(null)

function onPointer(e) {
  if (panel.value?.contains(e.target) || button.value?.contains(e.target)) return
  open.value = false
}
function onKey(e) {
  if (e.key !== 'Escape') return
  open.value = false
  button.value?.focus()
}
function listen(on) {
  const method = on ? 'addEventListener' : 'removeEventListener'
  document[method]('pointerdown', onPointer)
  document[method]('keydown', onKey)
}
watch(open, listen)
onBeforeUnmount(() => listen(false))
</script>

<style scoped>
.help { position: relative; }

.help-btn {
  width: 22px;
  height: 22px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: none;
  border: 1px solid var(--border-secondary);
  color: var(--text-secondary);
  font-family: 'DM Mono', monospace;
  font-size: 0.7rem;
  cursor: pointer;
  user-select: none;
  transition: border-color var(--dur-base) var(--ease), color var(--dur-base) var(--ease);
}
.help-btn[aria-expanded="true"], .help-btn:hover { border-color: var(--accent); color: var(--accent); }

.help-panel {
  position: absolute;
  right: 0;
  top: 28px;
  z-index: 5;
  width: min(340px, 82vw);
  padding: 0.8rem 0.9rem 0.7rem;
  background: var(--bg-card);
  border: 1px solid var(--border-secondary);
  font-family: 'Work Sans', sans-serif;
  font-size: 0.78rem;
  line-height: 1.5;
  color: var(--text-primary);
  text-align: left;
}
.help-label {
  margin: 0.7rem 0 0.2rem;
  font-family: 'DM Mono', monospace;
  font-weight: 400;
  font-size: 0.58rem;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: var(--text-secondary);
}
.help-label:first-child { margin-top: 0; }
.help-panel ul { margin: 0; padding-left: 1rem; }
.help-panel li { margin: 0.15rem 0; }
.help-src {
  display: block;
  margin-top: 0.7rem;
  padding-top: 0.5rem;
  border-top: 1px solid var(--border-primary);
  font-family: 'DM Mono', monospace;
  font-size: 0.58rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--text-secondary);
  text-decoration: none;
}
.help-src:hover { color: var(--accent); }

.help-backdrop { display: none; }

/* Phones: a bottom sheet over a dimmed page, above the soundtrack dock */
@media (max-width: 600px) {
  .help-backdrop {
    display: block;
    position: fixed;
    inset: 0;
    z-index: 10001;
    background: color-mix(in srgb, var(--bg-primary) 70%, transparent);
  }
  .help-panel {
    position: fixed;
    left: 0;
    right: 0;
    top: auto;
    bottom: 0;
    z-index: 10002;
    width: auto;
    max-height: 85vh;
    overflow-y: auto;
    padding: 1rem 1.1rem calc(1rem + env(safe-area-inset-bottom));
    border-width: 1px 0 0;
    font-size: 0.86rem;
    animation: sheet-up var(--dur-slow) var(--ease);
  }
  @keyframes sheet-up { from { transform: translateY(16px); opacity: 0; } }
}
</style>
