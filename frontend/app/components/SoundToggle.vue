<script setup lang="ts">
import { setSoundOn, sfx, soundOn } from '~/utils/sfx'
const on = ref(true)
onMounted(() => { on.value = soundOn() })
function toggle() {
  on.value = !on.value
  setSoundOn(on.value)
  if (on.value) sfx.select()
}
</script>

<template>
  <button class="btn ghost small icon-btn" :aria-pressed="on" :title="on ? 'Sound is on' : 'Sound is off'" @click="toggle">
    <PixelSprite :name="on ? 'icon:speaker' : 'icon:mute'" :scale="2" />
    <span class="sr-only">{{ on ? 'Turn sound off' : 'Turn sound on' }}</span>
  </button>
</template>
