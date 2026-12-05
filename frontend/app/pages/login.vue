<script setup lang="ts">
useHead({ title: 'Sign in · AI Arcade' })
const route = useRoute()
const { login, register } = useAuth()
const { config, load } = useSiteConfig()
onMounted(load)

const mode = ref<'signin' | 'create'>('signin')
const email = ref('')
const username = ref('')
const password = ref('')
const again = ref('')
const error = ref('')
const busy = ref(false)
const rules = ref<{ allMet: boolean } | null>(null)

const next = computed(() => {
  const target = String(route.query.next ?? '/')
  return target.startsWith('/') && !target.startsWith('//') ? target : '/'
})

async function submit() {
  error.value = ''
  busy.value = true
  try {
    if (mode.value === 'signin') await login(email.value, password.value)
    else await register({ email: email.value, username: username.value, password: password.value, password_again: again.value })
    await navigateTo(next.value)
  } catch (failure: any) {
    error.value = failure.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="auth">
    <div class="center" style="margin-bottom: 18px">
      <div class="lineup" aria-hidden="true">
        <PixelSprite v-for="(who, index) in ['detective', 'chef', 'host', 'critic', 'joker']" :key="who" :name="`char:${who}`" :scale="3" anim="bob" :style="{ animationDelay: `${index * 0.15}s` }" />
      </div>
      <h1>Insert coin</h1>
      <p class="muted">Three AI games, one sign-in. A detective case, a cooking show and a quiz panel.</p>
    </div>
    <div class="panel" style="--accent: var(--pink)">
      <div class="tabs" role="tablist">
        <button role="tab" :class="{ on: mode === 'signin' }" :aria-selected="mode === 'signin'" @click="mode = 'signin'; error = ''">Sign in</button>
        <button role="tab" :class="{ on: mode === 'create' }" :aria-selected="mode === 'create'" @click="mode = 'create'; error = ''">Create account</button>
      </div>
      <form @submit.prevent="submit">
        <label for="email">Email</label>
        <input id="email" v-model="email" type="email" autocomplete="email" required maxlength="254">
        <template v-if="mode === 'create'">
          <label for="username">Username</label>
          <input id="username" v-model="username" autocomplete="username" required minlength="3" maxlength="20" pattern="[A-Za-z0-9_]{3,20}">
          <p class="hint">3 to 20 letters, numbers or underscores. Shown on leaderboards with your Game ID; your email never is.</p>
        </template>
        <label for="password">Password</label>
        <input id="password" v-model="password" type="password" :autocomplete="mode === 'create' ? 'new-password' : 'current-password'" required maxlength="256">
        <template v-if="mode === 'create'">
          <label for="again">Type the password again</label>
          <input id="again" v-model="again" type="password" autocomplete="new-password" required maxlength="256">
          <PasswordRules ref="rules" :password="password" :again="again" :email="email" :username="username" show-match />
        </template>
        <div v-if="error" class="banner error" role="alert">{{ error }}</div>
        <div class="spacer" />
        <button class="btn" style="width: 100%" :disabled="busy || (mode === 'create' && !rules?.allMet)">
          {{ busy ? 'One moment...' : mode === 'signin' ? 'Sign in' : 'Create account and play' }}
        </button>
      </form>
      <p v-if="mode === 'signin'" class="center hint" style="margin-top: 14px">
        <NuxtLink v-if="config?.reset_enabled !== false" to="/forgot-password">Forgot password?</NuxtLink>
        <span v-else>Password reset is off on this computer.</span>
      </p>
    </div>
  </div>
</template>

<style scoped>
.lineup { display: flex; justify-content: center; align-items: flex-end; gap: 10px; margin-bottom: 18px; }
.lineup :deep(.px-sprite) { animation-delay: inherit; }
</style>
