<script setup lang="ts">
const props = defineProps<{ width: number, height: number, backdrop?: string }>()
const wrap = ref<HTMLElement | null>(null)
const scale = ref(3)
let observer: ResizeObserver | null = null
onMounted(() => {
  observer = new ResizeObserver(([entry]) => { scale.value = Math.max(0.5, (entry?.contentRect.width ?? props.width) / props.width) })
  if (wrap.value) observer.observe(wrap.value)
})
onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <div ref="wrap" class="scaled" :style="{ height: `${height * scale}px` }">
    <div class="world" :style="{ width: `${width}px`, height: `${height}px`, transform: `scale(${scale})`, backgroundImage: backdrop ? `url(${backdrop})` : undefined }">
      <slot />
    </div>
  </div>
</template>

<style scoped>
.scaled { position: relative; width: 100%; overflow: clip; background: #0b0818; }
.world { position: absolute; left: 0; top: 0; transform-origin: 0 0; background-size: 100% 100%; image-rendering: pixelated; }
</style>
