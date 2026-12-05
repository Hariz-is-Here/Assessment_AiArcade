<script setup lang="ts">
useHead({ title: 'Pick a game · AI Arcade' })
const { me } = useAuth()
const health = ref<Record<string, boolean>>({})
onMounted(async () => {
  health.value = (await api<{ games: Record<string, boolean> }>('/api/health').catch(() => ({ games: {} }))).games
})
</script>

<template>
  <div>
    <h1>Pick a game, {{ me?.username }}</h1>
    <p class="muted">Each game is its own AI service with its own leaderboard. Come back here any time; you stay signed in.</p>
    <div class="spacer" />
    <div class="grid three cabinets">
      <article v-for="game in GAMES" :key="game.key" class="cabinet" :class="{ down: health[game.key] === false }" :style="{ '--card': game.colour }">
        <header class="marquee">
          <PixelSprite :name="game.icon" :scale="2" anim="float" />
          <h2>{{ game.name }}</h2>
        </header>
        <div class="screen" :class="game.key" aria-hidden="true">
          <div class="scene">
            <PixelSprite :name="game.props[0]" :scale="2" />
            <span class="walker"><PixelSprite :name="game.hero" :scale="2" :anim="game.key === 'mystery' ? 'walk' : 'talk'" /></span>
            <PixelSprite :name="game.props[1]" :scale="2" />
          </div>
          <div v-if="health[game.key] === false" class="out">OUT OF ORDER</div>
        </div>
        <div class="deck">
          <div class="framework">Built with {{ game.framework }}</div>
          <p>{{ game.rules }}</p>
          <p v-if="health[game.key] === false" class="banner error">This game is not running right now.</p>
          <div class="actions">
            <NuxtLink class="btn" :to="`/games/${game.key}`">Play</NuxtLink>
            <NuxtLink class="btn ghost small" :to="`/games/${game.key}/leaderboard`">Leaderboard</NuxtLink>
          </div>
        </div>
      </article>
    </div>
  </div>
</template>

<style scoped>
.cabinets { align-items: stretch; }
.cabinet { --accent: var(--card); display: flex; flex-direction: column; background: var(--panel); box-shadow: 0 -4px 0 0 var(--ink), 0 4px 0 0 var(--ink), -4px 0 0 0 var(--ink), 4px 0 0 0 var(--ink), 0 0 0 8px var(--card), 8px 12px 0 4px rgba(0, 0, 0, .45); margin: 8px; }
.marquee { display: flex; align-items: center; justify-content: center; gap: 12px; padding: 14px 10px; background: repeating-linear-gradient(90deg, rgba(255, 255, 255, .06) 0 4px, transparent 4px 8px), var(--ink); box-shadow: inset 0 -4px 0 0 var(--card); }
.marquee h2 { margin: 0; color: var(--card); font-size: .8rem; text-shadow: 0 0 6px var(--card), 3px 3px 0 #000; }
.screen { position: relative; height: 160px; margin: 16px 16px 0; overflow: hidden; background: #0b0818; box-shadow: 0 0 0 4px #000, 0 0 0 8px #2a2147; }
.screen::after { content: ''; position: absolute; inset: 0; pointer-events: none; background: repeating-linear-gradient(180deg, rgba(0, 0, 0, .22) 0 2px, transparent 2px 4px); }
.screen.mystery { background: linear-gradient(180deg, #1b1535 0 78%, #3d2a5c 78%); }
.screen.kitchen { background: linear-gradient(180deg, transparent 0 78%, #8a2b3a 78%), repeating-linear-gradient(90deg, #e6dcc0 0 14px, #b8b2c8 14px 16px), #e6dcc0; }
.screen.quiz { background: radial-gradient(circle, rgba(255, 255, 255, .1) 1px, transparent 1.5px) 0 0 / 10px 10px, linear-gradient(180deg, #1b1535 0 80%, #30283f 80%); }
.scene { position: absolute; left: 0; right: 0; bottom: 18px; display: flex; align-items: flex-end; justify-content: center; gap: 14px; }
.walker { display: inline-block; animation: pace 6s steps(24) infinite alternate; }
.mystery .walker { animation-duration: 4s; }
@keyframes pace { from { translate: -14px 0; } to { translate: 14px 0; } }
.out { position: absolute; left: 50%; top: 50%; z-index: 2; translate: -50% -50%; rotate: -8deg; padding: 6px 10px; font: .6rem var(--display); color: var(--ink); background: var(--gold); box-shadow: 0 0 0 3px var(--ink); white-space: nowrap; }
.down .scene { filter: grayscale(1) brightness(.5); }
.deck { display: flex; flex-direction: column; flex: 1; padding: 18px 18px 20px; }
.deck p { margin: 10px 0 0; }
.framework { font: .5rem var(--display); color: var(--card); }
.actions { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-top: auto; padding-top: 18px; }
@media (prefers-reduced-motion: reduce) { .walker { animation: none; } }
</style>
