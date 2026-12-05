<script setup lang="ts">
const route = useRoute()
const game = computed(() => gameByKey(String(route.params.game)))
if (!game.value) throw createError({ statusCode: 404, statusMessage: 'No such game' })
useHead({ title: `${game.value.name} leaderboard · AI Arcade` })
</script>

<template>
  <div v-if="game">
    <NuxtLink to="/" class="back">&lt; Back to games</NuxtLink>
    <h1 class="titled" :style="{ color: game.colour }"><PixelSprite :name="game.icon" :scale="3" anim="float" />{{ game.name }} leaderboard</h1>
    <p class="muted">Ranking: {{ game.ranking }}. Top 10 players, plus your own place.</p>
    <div class="panel"><Leaderboard :game="game.key" /></div>
    <div class="spacer" />
    <NuxtLink class="btn" :style="{ '--accent': game.colour }" :to="`/games/${game.key}`">Play {{ game.name }}</NuxtLink>
  </div>
</template>

<style scoped>
.titled { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
</style>
