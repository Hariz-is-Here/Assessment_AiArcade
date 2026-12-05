<script setup lang="ts">
const props = defineProps<{ password: string, again?: string, email?: string, username?: string, showMatch?: boolean }>()
const { config } = useSiteConfig()
const min = computed(() => config.value?.rules.min_password ?? 10)
const max = computed(() => config.value?.rules.max_password ?? 256)
const COMMON = ['password', '1234567890', 'qwertyuiop', 'iloveyou', 'letmein', 'welcome', 'abcdefghij']

const checks = computed(() => {
  const p = props.password ?? ''
  const lowered = p.toLowerCase()
  const list = [
    { text: `At least ${min.value} characters`, met: p.length >= min.value },
    { text: `At most ${max.value} characters`, met: p.length > 0 && p.length <= max.value },
    { text: 'Not the same as your email or username', met: p.length > 0 && lowered !== (props.email ?? '').trim().toLowerCase() && lowered !== (props.username ?? '').trim().toLowerCase() },
    { text: 'Not a common password such as password123', met: p.length > 0 && !COMMON.some(word => lowered.startsWith(word)) },
  ]
  if (props.showMatch) list.push({ text: 'Both password boxes match', met: p.length > 0 && p === props.again })
  return list
})
const allMet = computed(() => checks.value.every(check => check.met))
defineExpose({ allMet })
</script>

<template>
  <div>
    <ul class="rules" aria-live="polite">
      <li v-for="check in checks" :key="check.text" :class="{ met: check.met }">{{ check.text }}</li>
    </ul>
    <p v-if="allMet" class="hint" style="color: var(--ok)">Meets the rules.</p>
  </div>
</template>
