<template>
  <div class="app" :class="{ 'dock-open': sound.open && sound.showDock }">
    <IntroSequence />
    <ColdStartOverlay />
    <Navbar />
    <main>
      <router-view v-slot="{ Component }">
        <transition name="fade" mode="out-in">
          <component :is="Component" />
        </transition>
      </router-view>
    </main>
    <footer class="site-footer">
      Data: <a href="https://openf1.org" target="_blank" rel="noopener">OpenF1</a>,
      <a href="https://jolpi.ca" target="_blank" rel="noopener">Jolpica</a> and FastF1.
      Music played via YouTube. Not affiliated with Formula 1.
    </footer>
    <SoundDock />
  </div>
</template>

<script>
import Navbar from '@/components/Navbar.vue'
import ColdStartOverlay from '@/components/ColdStartOverlay.vue'
import IntroSequence from '@/components/IntroSequence.vue'
import SoundDock from '@/components/SoundDock.vue'
import { sound } from '@/services/soundtrack'
export default {
  name: 'App',
  components: { Navbar, ColdStartOverlay, IntroSequence, SoundDock },
  setup() { return { sound } }
}
</script>

<style scoped>
.app { min-height: 100vh; }
/* The page fills the screen before its route has loaded, so the footer starts below the
   fold instead of painting first and jumping down (it was the largest paint and a layout shift). */
.app > main { min-height: 100vh; }
main { padding-top: 56px; }
.site-footer {
  padding: 0.5rem 1rem;
  text-align: center;
  font-size: 0.72rem;
  color: var(--text-secondary);
}
.site-footer a { color: inherit; text-decoration: underline; }
/* While the dock is on screen the page ends above it, so it never covers the last row.
   SoundDock measures itself into --dock-space. */
.app.dock-open { padding-bottom: var(--dock-space, 0px); }
.fade-enter-active, .fade-leave-active { transition: opacity var(--dur-base) var(--ease); }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>