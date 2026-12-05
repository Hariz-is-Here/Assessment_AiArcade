<script setup lang="ts">
import type { KitchenPhase } from '~/utils/stages'
import { sfx } from '~/utils/sfx'
import { foodIcon } from '~/utils/sprites'

definePageMeta({ play: true })
useHead({ title: 'Fridge Wars · AI Arcade' })
const { options, order, error, busy, load, cook, stop } = useKitchen()
const board = ref<{ refresh: () => void } | null>(null)
const items = useState<string[]>('kitchen-items', () => [])
const draft = ref('')
const allergies = ref<string[]>([])
const servings = ref(2)
const shown = ref(0)
const ready = ref(false)
let director: ReturnType<typeof setInterval> | null = null
const sideTab = ref('order')
const ticketBox = ref<HTMLElement | null>(null)

const refresh = () => board.value?.refresh()
const max = computed(() => options.value?.max_ingredients ?? 12)
const pass = computed(() => options.value?.pass_score ?? 7)

onMounted(async () => {
  await load(refresh)
  if (order.value) shown.value = order.value.finished ? order.value.progress.length : Math.max(0, order.value.progress.length - 1)
  ready.value = true
  director = setInterval(() => {
    if (order.value && shown.value < order.value.progress.length) shown.value++
  }, 1400)
})
onBeforeUnmount(() => {
  stop()
  if (director) clearInterval(director)
})

const played = computed(() => order.value?.progress.slice(0, shown.value) ?? [])
const done = computed(() => !!order.value?.finished && shown.value >= order.value.progress.length)

const PATTERNS: [RegExp, KitchenPhase][] = [
  [/sent it back/i, 'redo'], [/critic is tasting/i, 'taste'], [/nutritionist/i, 'review'], [/chef is cooking/i, 'cook'],
  [/not food|set aside/i, 'sort'], [/inspector/i, 'inspect'], [/^served/i, 'served'], [/^refused/i, 'refused'], [/order received/i, 'fridge'],
]
const stage = computed<{ phase: KitchenPhase, line: string }>(() => {
  const o = order.value
  if (!o) return { phase: 'idle', line: '' }
  if (done.value) return { phase: (['served', 'refused', 'failed'].includes(o.status) ? o.status : 'idle') as KitchenPhase, line: '' }
  let found: { phase: KitchenPhase, line: string } = { phase: 'fridge', line: '' }
  for (const line of played.value) {
    const match = PATTERNS.find(([pattern]) => pattern.test(line))
    if (match) found = { phase: match[1], line }
  }
  return found
})
const score = computed(() => {
  const { phase, line } = stage.value
  if (phase === 'redo') return Number(line.match(/gave (\d+)/)?.[1] ?? 0)
  if (phase === 'served') return order.value?.dish?.verdict.score ?? null
  if (phase === 'taste') return 0
  return null
})
const stageItems = computed(() => {
  const o = order.value
  const known = o ? [...(o.usable ?? []), ...(o.set_aside ?? []), ...(o.rejected ?? [])] : []
  const typed = items.value.filter(item => !o?.dropped?.includes(item))
  return [...new Set(o ? (typed.length ? typed : known) : items.value)].slice(0, 12)
})

watch(() => [played.value.length, done.value], async () => {
  await nextTick()
  if (ticketBox.value) ticketBox.value.scrollTop = ticketBox.value.scrollHeight
})

watch(() => stage.value.phase, (phase) => {
  if (!ready.value) return
  const sound: Partial<Record<KitchenPhase, () => void>> = {
    fridge: sfx.open, inspect: sfx.select, sort: sfx.bump, cook: sfx.sizzle, review: sfx.blip, taste: sfx.drum,
    redo: sfx.buzz, served: sfx.success, refused: sfx.fail, failed: sfx.fail,
  }
  sound[phase]?.()
  if (['served', 'refused', 'failed'].includes(phase)) refresh()
})

function addItems() {
  for (const part of draft.value.split(',')) {
    const item = part.trim().toLowerCase().replace(/\s+/g, ' ')
    if (item && item.length <= 30 && !items.value.includes(item) && items.value.length < max.value) {
      items.value.push(item)
      sfx.pop()
    }
  }
  draft.value = ''
}
function toggle(id: string) {
  allergies.value = allergies.value.includes(id) ? allergies.value.filter(a => a !== id) : [...allergies.value, id]
  sfx.select()
}
async function start() {
  if (draft.value.trim()) addItems()
  shown.value = 0
  sideTab.value = 'order'
  sfx.coin()
  await cook(items.value, allergies.value, servings.value, refresh)
}
function again() {
  order.value = null
  shown.value = 0
}
const stars = (n: number) => Array.from({ length: 10 }, (_, i) => i < n)
const sideTabs = computed(() => [
  { id: 'order', label: !order.value ? 'Order' : done.value ? 'Dish' : 'On air' },
  { id: 'top', label: 'Leaderboard' },
])
const CREW = [
  { id: 'inspector', name: 'Inspector', job: 'Checks every item and sets aside your allergies', phases: ['fridge', 'inspect', 'sort'] },
  { id: 'chef', name: 'Chef', job: 'Cooks a recipe from what is left', phases: ['cook', 'redo'] },
  { id: 'nutritionist', name: 'Nutritionist', job: 'Counts the calories', phases: ['review'] },
  { id: 'critic', name: 'Critic', job: 'Tastes the dish and gives a score', phases: ['taste'] },
]
</script>

<template>
  <div class="play" style="--accent: var(--kitchen)">
    <div class="play-bar">
      <NuxtLink to="/" class="back">&lt; Back to games</NuxtLink>
      <h1 style="color: var(--kitchen)"><PixelSprite name="icon:pan" :scale="2" anim="float" />Fridge Wars</h1>
      <div class="row">
        <span class="tag">Pass mark {{ pass }}/10</span>
        <span class="tag">Redos max {{ options?.max_redos ?? 2 }}</span>
      </div>
    </div>
    <div v-if="error" class="banner error" role="alert">{{ error }}</div>

    <div class="play-main">
      <div class="play-stage" style="--below: 150px">
        <div class="fit fit-top" style="--ratio: 2.2857">
          <div class="fit-box stage-frame">
            <KitchenStage :items="stageItems" :rejected="order?.rejected ?? []" :set-aside="order?.set_aside ?? []" :phase="stage.phase" :score="score" :pass-score="pass" />
          </div>
        </div>

        <div class="panel ticket-panel grow">
          <h2>Kitchen ticket</h2>
          <div ref="ticketBox" class="ticket" aria-live="polite">
            <p v-if="!order" class="muted">Your order prints here. Inspect, cook, review, taste: below {{ pass }}/10 the dish goes back, at most {{ options?.max_redos ?? 2 }} times.</p>
            <p v-for="(line, index) in played" :key="index" :class="{ now: index === played.length - 1 && !done }">{{ index === played.length - 1 && !done ? '> ' : '- ' }}{{ line }}</p>
            <template v-if="done && order?.rounds.length">
              <p class="cut">- - - - - - - - - - - -</p>
              <p v-for="r in order.rounds" :key="r.attempt">#{{ r.attempt }} {{ r.title }}: allergy {{ r.allergy_check }}{{ r.score ? `, critic ${r.score}/10` : '' }}</p>
            </template>
          </div>
        </div>
      </div>

      <aside class="play-side">
        <PlayTabs v-model="sideTab" :tabs="sideTabs" label="Kitchen" :class="{ onair: order && !done }">
          <template #order>
            <div v-if="!order">
              <p class="muted">An inspector, a chef, a nutritionist and a critic cook with your leftovers. The allergy check, the pass mark and the redo limit are decided by code, never by the AI.</p>
              <h2>Stock the fridge</h2>
              <form class="row" @submit.prevent="addItems">
                <input v-model="draft" placeholder="rice, chicken, spinach" maxlength="200" style="flex: 1; min-width: 0" aria-label="Leftovers, separated by commas">
                <button class="btn ghost small">Add</button>
              </form>
              <p class="hint">Food words only, up to {{ max }} items. Numbers and instructions are thrown out.</p>
              <div class="chips" style="margin-top: 10px">
                <button v-for="item in items" :key="item" class="chip on food" :title="`Take ${item} out`" :aria-label="`Take ${item} out`" @click="items = items.filter(i => i !== item); sfx.close()">
                  <PixelSprite :name="foodIcon(item)" :scale="2" /> {{ item }} x
                </button>
              </div>

              <h2 style="margin-top: 20px">Allergies</h2>
              <div class="chips">
                <button v-for="a in options?.allergies" :key="a.id" class="chip" :class="{ on: allergies.includes(a.id) }" :aria-pressed="allergies.includes(a.id)" @click="toggle(a.id)">
                  {{ allergies.includes(a.id) ? '[x]' : '[ ]' }} {{ a.label }}
                </button>
              </div>

              <label for="servings">Servings</label>
              <div class="row stepper">
                <button class="btn ghost small" :disabled="servings <= 1" aria-label="One serving fewer" @click="servings--">-</button>
                <input id="servings" v-model.number="servings" type="number" min="1" :max="options?.max_servings ?? 6">
                <button class="btn ghost small" :disabled="servings >= (options?.max_servings ?? 6)" aria-label="One serving more" @click="servings++">+</button>
              </div>
              <div class="next-bar">
                <button class="btn big" :disabled="busy || (!items.length && !draft.trim())" @click="start">Start cooking</button>
              </div>
            </div>

            <div v-else-if="!done">
              <p class="kicker blink">* On air *</p>
              <h2>The crew is cooking</h2>
              <ul class="crew">
                <li v-for="member in CREW" :key="member.id" :class="{ now: member.phases.includes(stage.phase) }">
                  <PixelSprite :name="`char:${member.id}`" :scale="2" :anim="member.phases.includes(stage.phase) ? 'talk' : ''" />
                  <div><b>{{ member.name }}</b><span>{{ member.job }}</span></div>
                </li>
              </ul>
              <p class="muted">The critic only ever sees the finished recipe, never what you typed.</p>
            </div>

            <div v-else>
              <div class="row spread">
                <h2 style="margin: 0">{{ order.status === 'served' ? 'Tonight\'s dish' : 'The verdict' }}</h2>
                <span class="stamp" :class="order.status">{{ order.status.toUpperCase() }}</span>
              </div>
              <p v-if="order.dropped?.length" class="banner info">Left out because they do not look like food words: {{ order.dropped.join(', ') }}</p>
              <div v-if="order.dish" class="recipe">
                <h3 class="dish-title">{{ order.dish.recipe.title }}</h3>
                <div class="stars" :aria-label="`Critic score ${order.dish.verdict.score} out of 10`">
                  <PixelSprite v-for="(lit, i) in stars(order.dish.verdict.score)" :key="i" name="icon:star" :scale="2" :style="{ opacity: lit ? 1 : 0.18 }" />
                  <span class="score">{{ order.dish.verdict.score }}/10</span>
                </div>
                <p><em>"{{ order.dish.verdict.comment }}"</em></p>
                <p class="muted">Critic's tip: {{ order.dish.verdict.improvement }}</p>
                <h3>Ingredients</h3>
                <ul class="plain"><li v-for="i in order.dish.recipe.ingredients" :key="i"><PixelSprite :name="foodIcon(i)" /> {{ i }}</li></ul>
                <h3>Nutrition</h3>
                <p>About {{ order.dish.nutrition.calories_per_serving }} kcal a serving.<br>{{ order.dish.nutrition.tip }}</p>
                <h3>Steps</h3>
                <ol><li v-for="s in order.dish.recipe.steps" :key="s">{{ s }}</li></ol>
              </div>
              <p v-else class="banner" :class="order.status === 'failed' ? 'error' : 'info'">{{ order.reason }}</p>
              <p v-if="order.set_aside?.length" class="hint">Set aside for your allergies: {{ order.set_aside.join(', ') }}</p>
              <p v-if="order.rejected?.length" class="hint">Not food, so it stayed out: {{ order.rejected.join(', ') }}</p>
              <div class="row next-bar"><button class="btn" @click="again">Cook again</button></div>
            </div>
          </template>
          <template #top>
            <Leaderboard ref="board" game="kitchen" compact />
            <NuxtLink to="/games/kitchen/leaderboard" class="hint">Full board &gt;</NuxtLink>
          </template>
        </PlayTabs>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.food { display: inline-flex; align-items: center; gap: 6px; }
.stepper input { width: 80px; text-align: center; }
.kicker { font: .55rem var(--display); color: var(--danger); }
.onair { --frame: var(--danger); }
.crew { list-style: none; padding: 0; margin: 0 0 14px; display: grid; gap: 8px; }
.crew li { display: grid; grid-template-columns: auto 1fr; align-items: center; gap: 12px; padding: 6px 10px; background: rgba(255, 255, 255, .03); opacity: .55; }
.crew li.now { opacity: 1; background: rgba(255, 138, 61, .14); box-shadow: -4px 0 0 0 var(--kitchen); }
.crew b { display: block; font: .55rem/1.8 var(--display); font-weight: 400; color: var(--text); }
.crew li.now b { color: var(--kitchen); }
.crew span { color: var(--muted); }
.recipe { background: #f5e6c8; color: #2a1d14; padding: 14px 16px; margin-top: 12px; box-shadow: 4px 4px 0 0 rgba(0, 0, 0, .4); }
.recipe h3 { color: #8a2b3a; text-shadow: none; margin-top: 14px; }
.recipe h3.dish-title { margin-top: 0; }
.recipe .muted { color: #6b4a2a; }
.recipe ol { padding-left: 22px; margin: 0; }
.dish-title { font-size: .75rem; }
.stars { display: flex; align-items: center; gap: 2px; flex-wrap: wrap; margin-bottom: 10px; }
.stars .score { margin-left: 10px; font-size: .8rem; color: #b8860b; text-shadow: none; }
.plain { list-style: none; padding: 0; margin: 0; }
.plain li { display: flex; align-items: center; gap: 8px; }
.next-bar { position: sticky; bottom: -6px; margin-top: 14px; padding: 10px 0 6px; background: var(--panel); }
.ticket-panel { --frame: #c9c4dc; display: flex; flex-direction: column; padding: 14px 18px 16px; }
.ticket-panel h2 { margin-bottom: 10px; }
.ticket { flex: 1; background: #f7f4ff; color: #2a1d14; padding: 10px 14px; min-height: 90px; max-height: 320px; overflow-y: auto; font-size: 1.1rem; box-shadow: inset 0 -6px 0 0 #e0dcec; }
.ticket p { margin: 0 0 4px; }
.ticket .muted { color: #6b6b78; }
.ticket .now { color: #8a2b3a; }
.ticket .cut { color: #8a8fa6; }
@media (min-width: 980px) and (min-height: 600px) {
  .ticket { max-height: none; }
}
</style>
