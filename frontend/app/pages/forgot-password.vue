<script setup lang="ts">
useHead({ title: 'Forgot password · AI Arcade' })
const { config, load } = useSiteConfig()
onMounted(load)
const email = ref('')
const message = ref('')
const error = ref('')
const busy = ref(false)

async function submit() {
  error.value = ''
  busy.value = true
  try {
    message.value = (await api<{ message: string }>('/api/auth/forgot', { method: 'POST', body: { email: email.value } })).message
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
      <h1>Forgot password</h1>
      <p v-if="config?.reset_enabled === false" class="banner info">Password reset is off on this computer. Ask whoever set up the arcade to add an email account in the settings.</p>
      <template v-else>
        <p class="muted">Type your email. If it has an account, we send a link that works once, for 30 minutes.</p>
        <div v-if="message" class="banner ok" role="status">{{ message }}</div>
        <form v-else @submit.prevent="submit">
          <label for="email">Email</label>
          <input id="email" v-model="email" type="email" autocomplete="email" required maxlength="254">
          <div v-if="error" class="banner error" role="alert">{{ error }}</div>
          <div class="spacer" />
          <button class="btn" :disabled="busy">{{ busy ? 'Sending...' : 'Send the link' }}</button>
        </form>
      </template>
      <p class="hint" style="margin-top: 16px"><NuxtLink to="/login">Back to sign in</NuxtLink></p>
    </div>
  </div>
</template>
