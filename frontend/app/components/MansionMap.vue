<script setup lang="ts">
import { COLS, NEIGHBOURS, ROWS, SERGEANT, START, THINGS, TILE, cellsOf, findPath, floorAt, mansionImage, spriteBox, suspectSpot, walkable, type MansionTarget } from '~/utils/mansion'
import { sfx } from '~/utils/sfx'

const props = defineProps<{
  suspects: { id: string, name: string, role: string }[]
  talked: string[]
  searched: string[]
  speaking: string | null
  frozen: boolean
}>()
const emit = defineEmits<{ act: [target: MansionTarget], room: [floor: string] }>()

const WIDTH = COLS * TILE
const HEIGHT = ROWS * TILE
const STEP_MS = 140
const sergeant = SERGEANT

const wrap = ref<HTMLElement | null>(null)
const scale = ref(2)
const mapUrl = ref('')
const player = reactive({ x: START[0], y: START[1] })
const moving = ref(false)
const flash = ref(false)
let path: [number, number][] = []
let pending: MansionTarget | null = null
let held: [number, number] | null = null
let taps: [number, number][] = []
let lastStep = 0
let stopTimer: ReturnType<typeof setTimeout> | null = null
let loop: ReturnType<typeof setInterval> | null = null
let storm: ReturnType<typeof setTimeout> | null = null
let observer: ResizeObserver | null = null

const spots = computed(() => Object.fromEntries(props.suspects.map((s, i) => [s.id, suspectSpot(s.id, i)])) as Record<string, [number, number]>)
const occupied = computed(() => new Set([...Object.values(spots.value), SERGEANT].map(([x, y]) => `${x},${y}`)))
const targets = computed<{ target: MansionTarget, cells: [number, number][] }[]>(() => [
  ...props.suspects.map(s => ({ target: { kind: 'suspect', id: s.id } as MansionTarget, cells: cellsOf({ kind: 'suspect', id: s.id }, spots.value) })),
  ...THINGS.filter(t => t.target).map(t => ({ target: t.target!, cells: cellsOf(t.target!, spots.value) })),
])
const hotspots = computed(() => THINGS.filter(t => t.target).map(t => ({ thing: t, box: spriteBox(t) })))
const markers = computed(() => props.searched.map((room, index) => {
  const thing = THINGS.find(t => t.target?.kind === 'search' && t.target.room === room)
  return thing ? { room, n: index + 1, left: thing.x * TILE + 2, top: thing.y * TILE - 6 } : null
}).filter(Boolean) as { room: string, n: number, left: number, top: number }[])

const adjacent = (cells: [number, number][]) => cells.some(([x, y]) => Math.abs(x - player.x) + Math.abs(y - player.y) === 1)
const nearby = computed(() => targets.value.find(t => adjacent(t.cells)) ?? null)
const floor = computed(() => floorAt(player.x, player.y))
watch(floor, value => emit('room', value), { immediate: true })

function nameOf(target: MansionTarget) {
  if (target.kind === 'suspect') return props.suspects.find(s => s.id === target.id)?.name ?? 'someone'
  if (target.kind === 'files') return 'the case files'
  return THINGS.find(t => t.target?.kind === 'search' && t.target.room === target.room)?.label ?? 'this room'
}
const prompt = computed(() => {
  const near = nearby.value?.target
  if (!near) return ''
  return near.kind === 'suspect' ? `Talk to ${nameOf(near)}` : near.kind === 'files' ? 'Read the case files' : `Search ${nameOf(near)}`
})
defineExpose({ prompt, walkTo })

function step(x: number, y: number) {
  player.x = x
  player.y = y
  lastStep = Date.now()
  moving.value = true
  if (stopTimer) clearTimeout(stopTimer)
  stopTimer = setTimeout(() => { moving.value = false }, STEP_MS + 60)
  sfx.step()
}

function tryStep(dx: number, dy: number) {
  const x = player.x + dx
  const y = player.y + dy
  if (walkable(x, y, occupied.value)) step(x, y)
  else if (Date.now() - lastStep > 250) {
    lastStep = Date.now()
    sfx.bump()
  }
}

function tick() {
  if (props.frozen) {
    path = []
    held = null
    taps = []
    return
  }
  if (taps.length) {
    tryStep(...taps.shift()!)
    return
  }
  if (path.length) {
    const [x, y] = path.shift()!
    if (walkable(x, y, occupied.value)) step(x, y)
    else path = []
    if (!path.length && pending) {
      const target = pending
      pending = null
      setTimeout(() => emit('act', target), STEP_MS)
    }
    return
  }
  if (held && Date.now() - lastStep >= STEP_MS - 10) tryStep(...held)
}

function walkTo(target: MansionTarget) {
  if (props.frozen) return
  const cells = cellsOf(target, spots.value)
  if (adjacent(cells)) return emit('act', target)
  const goals = new Set<string>()
  for (const [x, y] of cells) for (const [dx, dy] of NEIGHBOURS) if (walkable(x + dx, y + dy, occupied.value)) goals.add(`${x + dx},${y + dy}`)
  const route = findPath([player.x, player.y], goals, occupied.value)
  if (route === null) return emit('act', target)
  path = route
  pending = target
  sfx.select()
}

function clickMap(event: MouseEvent) {
  if (props.frozen || !wrap.value) return
  const box = wrap.value.getBoundingClientRect()
  const x = Math.floor((event.clientX - box.left) / scale.value / TILE)
  const y = Math.floor((event.clientY - box.top) / scale.value / TILE)
  const hit = targets.value.find(t => t.cells.some(([cx, cy]) => cx === x && cy === y))
  if (hit) return walkTo(hit.target)
  if (!walkable(x, y, occupied.value)) return
  const route = findPath([player.x, player.y], new Set([`${x},${y}`]), occupied.value)
  if (route) {
    path = route
    pending = null
  }
}

const KEYS: Record<string, [number, number]> = {
  ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0],
  w: [0, -1], s: [0, 1], a: [-1, 0], d: [1, 0], W: [0, -1], S: [0, 1], A: [-1, 0], D: [1, 0],
}
function typing(event: KeyboardEvent) {
  const element = event.target as HTMLElement | null
  return !!element && (['INPUT', 'TEXTAREA', 'SELECT'].includes(element.tagName) || element.isContentEditable)
}
function onKeyDown(event: KeyboardEvent) {
  if (props.frozen || typing(event) || event.ctrlKey || event.metaKey || event.altKey) return
  const direction = KEYS[event.key]
  if (direction) {
    event.preventDefault()
    path = []
    pending = null
    if (!held || held[0] !== direction[0] || held[1] !== direction[1]) {
      held = direction
      if (Date.now() - lastStep >= STEP_MS - 30 && !taps.length) tryStep(...direction)
      else if (taps.length < 3) taps.push(direction)
    }
    return
  }
  const onButton = (event.target as HTMLElement | null)?.tagName === 'BUTTON' && !(event.target as HTMLElement).classList.contains('mansion-key')
  if (['e', 'E'].includes(event.key) || (!onButton && (event.key === 'Enter' || event.key === ' '))) {
    if (nearby.value) {
      event.preventDefault()
      emit('act', nearby.value.target)
    }
  }
}
function onKeyUp(event: KeyboardEvent) {
  const direction = KEYS[event.key]
  if (direction && held && held[0] === direction[0] && held[1] === direction[1]) held = null
}

function thunder() {
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  storm = setTimeout(() => {
    if (!calm && !document.hidden) {
      flash.value = true
      setTimeout(() => { flash.value = false }, 450)
      setTimeout(() => sfx.thunder(), 350)
    }
    thunder()
  }, 9000 + Math.random() * 9000)
}

onMounted(() => {
  mapUrl.value = mansionImage()
  observer = new ResizeObserver(([entry]) => { scale.value = Math.max(0.5, (entry?.contentRect.width ?? WIDTH) / WIDTH) })
  if (wrap.value) observer.observe(wrap.value)
  loop = setInterval(tick, STEP_MS)
  window.addEventListener('keydown', onKeyDown)
  window.addEventListener('keyup', onKeyUp)
  thunder()
})
onBeforeUnmount(() => {
  observer?.disconnect()
  if (loop) clearInterval(loop)
  if (storm) clearTimeout(storm)
  if (stopTimer) clearTimeout(stopTimer)
  window.removeEventListener('keydown', onKeyDown)
  window.removeEventListener('keyup', onKeyUp)
})

const at = (x: number, y: number) => ({ left: `${x * TILE}px`, top: `${y * TILE - 4}px`, zIndex: y * 10 + 5 })
const light = computed(() => ({ transform: `translate(${player.x * TILE + TILE / 2 - WIDTH}px, ${player.y * TILE + TILE / 2 - HEIGHT}px)` }))
const bubbleAt = computed(() => {
  const cells = nearby.value?.cells
  if (!cells?.length) return null
  const top = Math.min(...cells.map(([, y]) => y))
  const xs = cells.filter(([, y]) => y === top).map(([x]) => x)
  return { left: `${((Math.min(...xs) + Math.max(...xs) + 1) / 2) * TILE - 5}px`, top: `${top * TILE - 16}px` }
})
</script>

<template>
  <div ref="wrap" class="mansion" :style="{ height: `${HEIGHT * scale}px` }" @click="clickMap">
    <div class="world" :style="{ width: `${WIDTH}px`, height: `${HEIGHT}px`, transform: `scale(${scale})`, backgroundImage: mapUrl ? `url(${mapUrl})` : undefined }">
      <PixelSprite v-for="m in markers" :key="m.room" name="marker" class="marker" :style="{ left: `${m.left}px`, top: `${m.top}px` }" />

      <button
        v-for="h in hotspots" :key="h.thing.label" type="button" class="hotspot mansion-key"
        :style="{ left: `${h.box.left}px`, top: `${h.box.top}px`, width: `${h.box.width}px`, height: `${h.box.height}px` }"
        :aria-label="h.thing.target?.kind === 'files' ? 'Walk to the case files' : `Walk to ${h.thing.label} and search it`"
        @click.stop="walkTo(h.thing.target!)"
      />

      <button
        v-for="s in suspects" :key="s.id" type="button" class="actor npc mansion-key" :style="at(...spots[s.id]!)"
        :aria-label="`Walk to ${s.name}, ${s.role}, and talk`" @click.stop="walkTo({ kind: 'suspect', id: s.id })"
      >
        <PixelSprite :name="`char:${s.id}`" :anim="speaking === s.id ? 'talk' : ''" :class="{ idle: speaking !== s.id }" />
        <PixelSprite v-if="!talked.includes(s.name)" name="icon:bubbleQ" anim="float" class="above" />
      </button>

      <button type="button" class="actor npc mansion-key" :style="at(...sergeant)" aria-label="Walk to the sergeant and read the case files" @click.stop="walkTo({ kind: 'files' })">
        <PixelSprite name="char:sergeant" class="idle" />
      </button>

      <div class="actor player" :style="at(player.x, player.y)" aria-hidden="true">
        <PixelSprite name="char:detective" :anim="moving ? 'walk' : ''" />
      </div>

      <PixelSprite v-if="bubbleAt && !frozen" name="icon:bubbleBang" anim="float" class="prompt" :style="bubbleAt" />
      <div class="light" :style="light" aria-hidden="true" />
      <div class="flash" :class="{ on: flash }" aria-hidden="true" />
    </div>
  </div>
</template>

<style scoped>
.mansion { position: relative; width: 100%; overflow: clip; background: #0b0818; cursor: pointer; user-select: none; }
.world { position: absolute; left: 0; top: 0; transform-origin: 0 0; background-size: 100% 100%; image-rendering: pixelated; }
.actor { position: absolute; width: 16px; height: 20px; padding: 0; border: 0; background: none; cursor: pointer; transition: left .14s linear, top .14s linear; }
.player { pointer-events: none; }
.actor :deep(.px-holder) { position: absolute; left: 0; bottom: 0; }
.actor .above { position: absolute; left: 4px; top: -11px; bottom: auto; }
.idle :deep(.px-sprite) { animation: breathe 1.6s steps(1) infinite; }
@keyframes breathe { 50% { translate: 0 1px; } }
.npc:hover :deep(.px-sprite), .npc:focus-visible :deep(.px-sprite) { filter: brightness(1.35) drop-shadow(0 0 1px #ffd23f); }
.hotspot { position: absolute; padding: 0; border: 0; background: transparent; cursor: pointer; z-index: 2; }
.hotspot:hover, .hotspot:focus-visible { background: rgba(255, 210, 63, .14); outline: 1px dashed #ffd23f; outline-offset: 0; }
.npc:focus-visible { outline: 1px dashed #ffd23f; outline-offset: 1px; }
.marker { position: absolute; z-index: 3; }
.prompt { position: absolute; z-index: 400; pointer-events: none; }
.light {
  position: absolute; left: 0; top: 0; width: 864px; height: 480px; pointer-events: none; z-index: 300;
  background: radial-gradient(circle at 50% 50%, rgba(10, 6, 30, 0) 30px, rgba(10, 6, 30, .32) 70px, rgba(10, 6, 30, .62) 150px);
  transition: transform .14s linear;
}
.flash { position: absolute; inset: 0; pointer-events: none; z-index: 310; background: #e8f4ff; opacity: 0; }
.flash.on { animation: lightning .45s steps(1); }
@keyframes lightning { 0% { opacity: .75; } 15% { opacity: .1; } 30% { opacity: .6; } 60%, 100% { opacity: 0; } }
</style>
