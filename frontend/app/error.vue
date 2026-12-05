<script setup lang="ts">
const props = defineProps<{ error: { statusCode?: number, message?: string } }>()
const lost = computed(() => props.error?.statusCode === 404)
</script>

<template>
  <main class="shell">
    <div class="panel auth center game-over">
      <PixelSprite :name="lost ? 'char:detective' : 'char:chef'" :scale="5" anim="bob" />
      <h1 class="title">{{ lost ? 'GAME OVER' : 'GLITCH!' }}</h1>
      <p class="muted">{{ lost ? 'That page is not in the arcade. Even the detective could not find it.' : 'Something went wrong on this screen.' }}</p>
      <p class="continue blink">CONTINUE?</p>
      <button class="btn big" @click="clearError({ redirect: '/' })">Back to the games</button>
    </div>
  </main>
</template>

<style scoped>
.game-over { margin-top: 12vh; }
.title { margin: 18px 0 10px; font-size: 1.6rem; color: var(--danger); }
.continue { font: .7rem var(--display); color: var(--gold); margin: 18px 0; }
</style>
