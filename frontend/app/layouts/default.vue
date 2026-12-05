<script setup lang="ts">
const { me, logout } = useAuth()
const route = useRoute()
</script>

<template>
  <div class="site" :class="{ 'site-play': route.meta.play }">
    <header class="site-header">
      <NuxtLink to="/" class="logo" aria-label="AI Arcade, back to the game picker">
        <PixelSprite name="icon:pad" :scale="3" />
        AI <span>Arcade</span>
      </NuxtLink>
      <div class="who">
        <template v-if="me">
          <span>Playing as <strong>{{ me.username }}</strong></span>
          <span class="tag" title="Your Game ID (public, shown on leaderboards)">{{ me.game_id }}</span>
          <NuxtLink to="/account" class="btn ghost small">Account</NuxtLink>
          <button class="btn ghost small" @click="logout()">Sign out</button>
        </template>
        <SoundToggle />
      </div>
    </header>
    <main class="shell">
      <slot />
    </main>
    <footer class="site-footer">
      <span class="blink">PRESS START</span>
      <span>Every sprite is drawn in code: no image files, nothing loaded from other sites.</span>
    </footer>
  </div>
</template>
