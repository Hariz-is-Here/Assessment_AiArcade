<script setup lang="ts">
import { KITCHEN_H, STAGE_W, backdropUrl, type KitchenPhase } from '~/utils/stages'
import { foodIcon } from '~/utils/sprites'

const props = defineProps<{ items: string[], rejected: string[], setAside: string[], phase: KitchenPhase, score: number | null, passScore: number }>()

const backdrop = ref('')
onMounted(() => { backdrop.value = backdropUrl('kitchen') })

const STATIONS = { fridge: 26, inspector: 74, stove: 146, nutritionist: 212, critic: 278 } as const
const active = computed<keyof typeof STATIONS | null>(() => {
  switch (props.phase) {
    case 'fridge': return 'fridge'
    case 'inspect': case 'sort': return 'inspector'
    case 'cook': case 'redo': return 'stove'
    case 'review': return 'nutritionist'
    case 'taste': case 'served': return 'critic'
    default: return null
  }
})
const bubble = computed(() => ({
  fridge: '', inspect: 'Let me see...', sort: props.rejected.length ? 'Not food!' : 'All good!', cook: 'Cooking!',
  review: 'Healthy?', taste: 'Hmm...', redo: 'Again!', served: 'Bravo!', refused: 'Sorry!', failed: 'Oh no!', idle: '',
}[props.phase]))
const bubbleAt = computed(() => {
  const at = { inspect: [60, 62], sort: [60, 62], cook: [150, 50], redo: [262, 56], review: [196, 60], taste: [228, 66], served: [228, 66], refused: [56, 62], failed: [136, 50] } as Record<string, [number, number]>
  const spot = at[props.phase]
  return spot ? { left: `${spot[0]}px`, top: `${spot[1]}px` } : null
})

const fridgeOpen = computed(() => ['idle', 'fridge'].includes(props.phase))
const cooking = computed(() => props.phase === 'cook' || props.phase === 'redo')
const plateAt = computed(() => {
  switch (props.phase) {
    case 'review': return { left: '201px', top: '98px' }
    case 'taste': case 'served': return { left: '258px', top: '92px' }
    case 'redo': return { left: '130px', top: '86px' }
    default: return null
  }
})

function where(item: string, index: number) {
  const fridge = { left: 11 + (index % 3) * 11, top: 62 + Math.floor(index / 3) % 3 * 20 }
  const table = { left: 57 + (index % 4) * 8, top: 90 - Math.floor(index / 4) * 6 }
  const late = !['idle', 'fridge', 'inspect'].includes(props.phase)
  if (props.phase === 'idle' || props.phase === 'fridge') return { ...fridge, show: true, z: 6 }
  if (props.phase === 'inspect') return { ...table, show: true, z: 12 }
  if (late && props.rejected.includes(item)) return { left: 99 + (index % 2) * 3, top: 94, show: true, z: 4 }
  if (late && props.setAside.includes(item)) return { left: 6 + (props.setAside.indexOf(item) % 4) * 11, top: 32, show: true, z: 6, banned: true }
  if (props.phase === 'sort') return { ...table, show: true, z: 12 }
  return { left: 133, top: 80, show: false, z: 12 }
}
const placed = computed(() => props.items.map((item, index) => ({ item, icon: foodIcon(item), ...where(item, index) })))
const px = (n: number) => `${n}px`
</script>

<template>
  <ScaledStage :width="STAGE_W" :height="KITCHEN_H" :backdrop="backdrop" class="kitchen-stage">
    <div class="sign" :class="{ lit: phase !== 'idle' }">FRIDGE WARS</div>
    <div class="sign-sub">Tonight: your leftovers</div>
    <div v-if="active" class="spot" :style="{ left: px(STATIONS[active] - 34) }" />

    <PixelSprite :name="fridgeOpen ? 'fridgeOpen' : 'fridge'" class="at" :style="{ left: '6px', top: '54px', zIndex: 3 }" />
    <PixelSprite name="char:inspector" class="at" :anim="active === 'inspector' ? 'talk' : ''" :style="{ left: '66px', top: '86px', zIndex: 5 }" />
    <PixelSprite name="inspectTable" class="at" :style="{ left: '56px', top: '100px', zIndex: 10 }" />
    <PixelSprite name="bin" class="at" :style="{ left: '98px', top: '98px', zIndex: 5 }" />

    <PixelSprite name="char:chef" class="at" :anim="active === 'stove' ? 'talk' : ''" :style="{ left: '150px', top: '79px', zIndex: 5 }" />
    <PixelSprite name="kitchenStove" class="at" :style="{ left: '124px', top: '92px', zIndex: 8 }" />
    <PixelSprite name="pot" class="at" :class="{ stir: cooking }" :style="{ left: '128px', top: '80px', zIndex: 11 }" />
    <template v-if="cooking">
      <span v-for="n in 3" :key="`f${n}`" class="flame" :style="{ left: px(130 + n * 4), animationDelay: `${n * 0.13}s` }" />
      <span v-for="n in 3" :key="`s${n}`" class="steam" :style="{ left: px(130 + n * 4), animationDelay: `${n * 0.4}s` }" />
    </template>

    <PixelSprite name="char:nutritionist" class="at" :anim="active === 'nutritionist' ? 'talk' : ''" :style="{ left: '204px', top: '84px', zIndex: 5 }" />
    <PixelSprite name="nutritionDesk" class="at" :style="{ left: '196px', top: '100px', zIndex: 8 }" />
    <PixelSprite name="char:critic" class="at" :anim="active === 'critic' ? 'talk' : ''" :style="{ left: '270px', top: '78px', zIndex: 5 }" />
    <PixelSprite name="judgeTable" class="at" :style="{ left: '246px', top: '96px', zIndex: 8 }" />

    <div v-if="plateAt" class="at plate" :style="{ ...plateAt, zIndex: 13 }">
      <PixelSprite name="plate" class="at" :style="{ left: '0px', top: '4px' }" />
      <PixelSprite name="dish" class="at" :style="{ left: '3px', top: '-1px' }" />
    </div>

    <div
      v-for="p in placed" :key="p.item" class="at item" :class="{ gone: !p.show }"
      :style="{ left: px(p.left), top: px(p.top), zIndex: p.z }" :title="p.item"
    >
      <PixelSprite :name="p.icon" />
      <span v-if="p.banned" class="ban" />
    </div>

    <div v-if="score !== null && ['taste', 'redo', 'served'].includes(phase)" class="card" :class="phase === 'taste' ? 'wait' : score >= passScore ? 'pass' : 'fail'">
      {{ phase === 'taste' ? '?' : score }}
    </div>
    <div v-if="bubble && bubbleAt" class="speech" :style="bubbleAt">{{ bubble }}</div>

    <div v-if="phase === 'served'" class="banner-big good">SERVED!</div>
    <template v-if="phase === 'served'">
      <span v-for="n in 18" :key="`c${n}`" class="confetti" :style="{ left: px(14 + n * 16), animationDelay: `${(n % 6) * 0.18}s`, background: ['#ff4f8b', '#4fe0ff', '#ffd23f', '#8fe06a'][n % 4] }" />
    </template>
    <div v-if="phase === 'refused'" class="banner-big bad">REFUSED</div>
    <template v-if="phase === 'failed'">
      <span v-for="n in 4" :key="`k${n}`" class="smoke" :style="{ left: px(126 + n * 8), animationDelay: `${n * 0.3}s` }" />
      <div class="banner-big bad small">KITCHEN TROUBLE</div>
    </template>
  </ScaledStage>
</template>

<style scoped>
.at { position: absolute; }
.sign { position: absolute; left: 186px; top: 10px; width: 128px; text-align: center; font: 9px/1 var(--display); color: #5a3a4a; letter-spacing: 1px; }
.sign.lit { color: #ff8a3d; text-shadow: 0 0 2px #ff8a3d, 0 0 6px #ff4f8b; animation: neon 3s steps(1) infinite; }
.sign-sub { position: absolute; left: 186px; top: 23px; width: 128px; text-align: center; font: 8px/1 var(--body); color: #b7acdf; }
@keyframes neon { 0%, 46%, 52%, 100% { opacity: 1; } 48% { opacity: .35; } }
.spot { position: absolute; top: 0; width: 68px; height: 120px; z-index: 2; pointer-events: none; transition: left .5s steps(5); background: linear-gradient(180deg, rgba(255, 243, 180, .28), rgba(255, 243, 180, .06)); clip-path: polygon(40% 0, 60% 0, 100% 100%, 0 100%); }
.item { transition: left .6s steps(6), top .6s steps(6), opacity .4s steps(2); line-height: 0; }
.item.gone { opacity: 0; }
.ban { position: absolute; inset: 0; background: linear-gradient(45deg, transparent 44%, #d04648 44% 56%, transparent 56%), linear-gradient(-45deg, transparent 44%, #d04648 44% 56%, transparent 56%); }
.plate { width: 18px; height: 10px; transition: left .7s steps(7), top .7s steps(7); }
.stir { animation: stir .5s steps(2) infinite; }
@keyframes stir { 50% { translate: 1px 0; } }
.flame { position: absolute; top: 93px; width: 3px; height: 3px; background: #ff8a3d; z-index: 9; animation: flame .3s steps(2) infinite; box-shadow: 0 -1px 0 #ffd23f; }
@keyframes flame { 50% { translate: 0 -1px; background: #d04648; } }
.steam { position: absolute; top: 76px; width: 4px; height: 4px; background: rgba(247, 244, 255, .8); z-index: 12; animation: steam 1.2s steps(6) infinite; }
@keyframes steam { 0% { translate: 0 0; opacity: .9; } 100% { translate: 2px -20px; opacity: 0; } }
.card { position: absolute; left: 282px; top: 52px; width: 22px; height: 24px; z-index: 14; display: grid; place-items: center; font: 10px var(--display); background: #f7f4ff; color: #140c1c; box-shadow: 0 -1px 0 #140c1c, 0 1px 0 #140c1c, -1px 0 0 #140c1c, 1px 0 0 #140c1c; animation: raise .4s steps(4); }
.card::after { content: ''; position: absolute; left: 10px; top: 24px; width: 2px; height: 8px; background: #7a4b2a; }
.card.pass { color: #b8860b; background: #fff6c8; }
.card.fail { color: #d04648; }
.card.wait { animation: raise .4s steps(4), wobble .6s steps(2) infinite; }
@keyframes raise { from { translate: 0 10px; } }
@keyframes wobble { 50% { rotate: 6deg; } }
.speech { position: absolute; z-index: 20; padding: 2px 4px; font: 6px/1.2 var(--display); color: #140c1c; background: #f7f4ff; white-space: nowrap; box-shadow: 0 -1px 0 #140c1c, 0 1px 0 #140c1c, -1px 0 0 #140c1c, 1px 0 0 #140c1c; animation: pop .25s steps(3); }
.speech::after { content: ''; position: absolute; left: 6px; bottom: -3px; width: 3px; height: 3px; background: #f7f4ff; }
@keyframes pop { from { scale: .4; } }
.banner-big { position: absolute; left: 0; right: 0; top: 52px; z-index: 30; text-align: center; font: 16px var(--display); text-shadow: 2px 2px 0 #140c1c; animation: pop .4s steps(4); }
.banner-big.good { color: #ffd23f; }
.banner-big.bad { color: #ff5c6c; rotate: -4deg; }
.banner-big.small { font-size: 12px; }
.confetti { position: absolute; top: -4px; width: 3px; height: 3px; z-index: 25; animation: fall 1.8s steps(12) infinite; }
@keyframes fall { to { translate: 0 144px; rotate: 360deg; } }
.smoke { position: absolute; top: 70px; width: 8px; height: 8px; background: rgba(90, 90, 110, .8); z-index: 15; animation: steam 1.6s steps(8) infinite; }
</style>
