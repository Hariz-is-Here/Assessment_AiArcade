<script setup lang="ts">
useHead({ title: 'New password · AI Arcade' })
const { load } = useSiteConfig()
const token = ref('')
const password = ref('')
const again = ref('')
const message = ref('')
const error = ref('')
const busy = ref(false)
const rules = ref<{ allMet: boolean } | null>(null)

onMounted(() => {
  load()
  token.value = new URLSearchParams(window.location.hash.slice(1)).get('token') ?? ''
  history.replaceState(null, '', window.location.pathname)
})

async function submit() {
  error.value = ''
  busy.value = true
  try {
    message.value = (await api<{ message: string }>('/api/auth/reset', { method: 'POST', body: { token: token.value, password: password.value, password_again: again.value } })).message
  } catch (failure: any) {
    error.value = failure.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="auth">
    <div class="panel" style="--accent: var(--pink)">
      <h1>Choose a new password</h1>
      <div v-if="message" class="banner ok" role="status">{{ message }} <NuxtLink to="/login">Sign in</NuxtLink></div>
      <p v-else-if="!token" class="banner error">This page needs the link from your email. Ask for a new one on the <NuxtLink to="/forgot-password">Forgot password</NuxtLink> page.</p>
      <form v-else @submit.prevent="submit">
        <label for="password">New password</label>
        <input id="password" v-model="password" type="password" autocomplete="new-password" required maxlength="256">
        <label for="again">Type it again</label>
        <input id="again" v-model="again" type="password" autocomplete="new-password" required maxlength="256">
        <PasswordRules ref="rules" :password="password" :again="again" show-match />
        <div v-if="error" class="banner error" role="alert">{{ error }}</div>
        <div class="spacer" />
        <button class="btn" :disabled="busy || !rules?.allMet">{{ busy ? 'Saving...' : 'Save new password' }}</button>
        <p class="hint">Saving signs you out on every device.</p>
      </form>
    </div>
  </div>
</template>
