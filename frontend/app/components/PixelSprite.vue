<script setup lang="ts">
const props = withDefaults(defineProps<{
  name: string
  scale?: number
  frame?: number
  anim?: '' | 'walk' | 'talk' | 'bob' | 'float'
  flip?: boolean
  label?: string
}>(), { scale: 1, frame: 0, anim: '', flip: false, label: '' })

const info = computed(() => spriteInfo(props.name))
const style = computed(() => {
  const sprite = info.value
  if (!sprite) return { display: 'none' }
  return {
    width: `${sprite.w * props.scale}px`,
    height: `${sprite.h * props.scale}px`,
    backgroundImage: `url(${sprite.url})`,
    backgroundSize: `${sprite.count * 100}% 100%`,
    backgroundPositionX: sprite.count > 1 ? `${(props.frame / (sprite.count - 1)) * 100}%` : '0%',
  }
})
</script>

<template>
  <span class="px-holder" :class="{ flip }">
    <span
      class="px-sprite"
      :class="anim ? `px-${anim}` : ''"
      :style="style"
      :role="label ? 'img' : undefined"
      :aria-label="label || undefined"
      :aria-hidden="label ? undefined : 'true'"
    />
  </span>
</template>
