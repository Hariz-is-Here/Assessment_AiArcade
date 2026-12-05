<script setup lang="ts">
useHead({ title: 'Account · AI Arcade' })
const { me, logout } = useAuth()
const { load } = useSiteConfig()
onMounted(load)

const newName = ref('')
const nameCurrent = ref('')
const current = ref('')
const next = ref('')
const again = ref('')
const deletePassword = ref('')
const confirmDelete = ref(false)
const note = ref<{ kind: 'ok' | 'error', text: string } | null>(null)
const rules = ref<{ allMet: boolean } | null>(null)

async function run(action: () => Promise<any>, done?: () => void) {
  note.value = null
  try {
    const result = await action()
    note.value = { kind: 'ok', text: result?.message ?? 'Saved.' }
    if (result?.user) me.value = result.user
    done?.()
  } catch (failure: any) {
    note.value = { kind: 'error', text: failure.message }
  }
}

const changeName = () => run(() => api('/api/account/username', { method: 'POST', body: { current_password: nameCurrent.value, username: newName.value } }), () => { nameCurrent.value = '' })
const changePassword = () => run(() => api('/api/account/password', { method: 'POST', body: { current_password: current.value, new_password: next.value, password_again: again.value } }), () => { current.value = next.value = again.value = '' })
async function remove() {
  note.value = null
  try {
    await api('/api/account/delete', { method: 'POST', body: { password: deletePassword.value } })
    me.value = null
    await navigateTo('/login')
  } catch (failure: any) {
    note.value = { kind: 'error', text: failure.message }
  }
}
</script>

<template>
  <div>
    <NuxtLink to="/" class="back">&lt; Back to games</NuxtLink>
    <h1>Your account</h1>
    <div v-if="note" class="banner" :class="note.kind" role="status">{{ note.text }}</div>
    <div class="grid two">
      <div>
        <div class="panel">
          <h2>Details</h2>
          <p>Username: <strong>{{ me?.username }}</strong><br>Game ID: <span class="tag">{{ me?.game_id }}</span><br>Email: {{ me?.email }}</p>
          <p class="hint">Leaderboards show your username and Game ID only.</p>
        </div>
        <form class="panel" @submit.prevent="changeName">
          <h2>Change username</h2>
          <label for="new-name">New username</label>
          <input id="new-name" v-model="newName" required pattern="[A-Za-z0-9_]{3,20}" maxlength="20">
          <label for="name-pass">Current password</label>
          <input id="name-pass" v-model="nameCurrent" type="password" autocomplete="current-password" required>
          <div class="spacer" />
          <button class="btn small">Change username</button>
        </form>
        <form class="panel" @submit.prevent="changePassword">
          <h2>Change password</h2>
          <label for="cur">Current password</label>
          <input id="cur" v-model="current" type="password" autocomplete="current-password" required>
          <label for="new">New password</label>
          <input id="new" v-model="next" type="password" autocomplete="new-password" required maxlength="256">
          <label for="again">Type it again</label>
          <input id="again" v-model="again" type="password" autocomplete="new-password" required maxlength="256">
          <PasswordRules ref="rules" :password="next" :again="again" :email="me?.email" :username="me?.username" show-match />
          <div class="spacer" />
          <button class="btn small" :disabled="!rules?.allMet">Change password</button>
          <p class="hint">Other devices are signed out when you change it.</p>
        </form>
      </div>
      <div>
        <div class="panel">
          <h2>Sessions</h2>
          <p class="muted">Signed in on a computer you no longer use?</p>
          <button class="btn ghost small" @click="logout(true)">Sign out everywhere</button>
        </div>
        <div class="panel">
          <h2>Delete account</h2>
          <p class="muted">Removes your account, your saved games and your places on every leaderboard. This cannot be undone.</p>
          <label class="check"><input v-model="confirmDelete" type="checkbox"> I understand</label>
          <label for="del-pass">Password</label>
          <input id="del-pass" v-model="deletePassword" type="password" autocomplete="current-password">
          <div class="spacer" />
          <button class="btn danger small" :disabled="!confirmDelete || !deletePassword" @click="remove">Delete my account</button>
        </div>
      </div>
    </div>
  </div>
</template>
