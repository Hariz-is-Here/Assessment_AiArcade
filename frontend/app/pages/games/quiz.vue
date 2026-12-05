<script setup lang="ts">
import type { QuizPhase } from '~/utils/stages'
import { sfx } from '~/utils/sfx'
import { topicIcon } from '~/utils/sprites'

definePageMeta({ play: true })
useHead({ title: 'Quiz Showdown · AI Arcade' })
const { info, game, busy, error, load, start, next, answer } = useQuiz()
const board = ref<{ refresh: () => void } | null>(null)
const topic = ref('')
const left = ref(0)
const picked = ref<number | null>(null)
const ready = ref(false)
let tick: ReturnType<typeof setInterval> | null = null
let lateTimer: ReturnType<typeof setTimeout> | null = null

const NAMES: Record<string, string> = { you: 'You', rookie: 'Rookie Rina', professor: 'Professor Tan', joker: 'Joker Jay' }
const LETTERS = 'ABCD'
const LATE_WAIT_MS = 3000

const last = computed(() => game.value?.history.at(-1) ?? null)
const seconds = computed(() => game.value?.answer_seconds ?? info.value?.answer_seconds ?? 30)
const phase = computed<QuizPhase>(() => {
  const current = game.value
  if (!current) return 'idle'
  if (current.status === 'finished') return 'finished'
  if (current.question) {
    if (picked.value !== null || current.question.answered) return 'locked'
    return left.value <= 0 ? 'timeup' : 'question'
  }
  if (current.status === 'between' && last.value) return 'reveal'
  return 'ready'
})
const sideTab = ref('show')
const sideTabs = [{ id: 'show', label: 'The show' }, { id: 'top', label: 'Leaderboard' }]
const ranking = computed(() => Object.entries(game.value?.scores ?? {}).sort((a, b) => b[1] - a[1]))
const showReveal = computed(() => !!last.value && (phase.value === 'reveal' || phase.value === 'finished'))
const youWon = computed(() => {
  const top = ranking.value[0]?.[1] ?? 0
  return top > 0 && (game.value?.scores.you ?? 0) === top
})

onMounted(async () => {
  await load()
  ready.value = true
  window.addEventListener('keydown', onKey)
})
onBeforeUnmount(() => {
  stopClock()
  window.removeEventListener('keydown', onKey)
})

function stopClock() {
  if (tick) clearInterval(tick)
  if (lateTimer) clearTimeout(lateTimer)
  tick = null
  lateTimer = null
}

watch(() => game.value?.question?.number, () => {
  stopClock()
  picked.value = null
  const question = game.value?.question
  if (!question) return
  const ends = Date.now() + question.seconds_left * 1000
  left.value = question.seconds_left
  let lastWhole = Math.ceil(left.value)
  if (ready.value) sfx.open()
  tick = setInterval(() => {
    left.value = Math.max(0, (ends - Date.now()) / 1000)
    const whole = Math.ceil(left.value)
    if (whole !== lastWhole) {
      lastWhole = whole
      if (picked.value === null && whole > 0 && whole <= 5) sfx.tick()
    }
    if (left.value <= 0) {
      if (tick) clearInterval(tick)
      tick = null
      if (picked.value === null) {
        sfx.buzz()
        lateTimer = setTimeout(timeUp, LATE_WAIT_MS)
      }
    }
  }, 100)
}, { immediate: true })

function timeUp() {
  lateTimer = null
  if (game.value?.question && picked.value === null && !busy.value) answer(0)
}

watch(() => game.value?.history.length, (length, before) => {
  if (!ready.value || !length || length === before || !last.value) return
  if ((last.value.gained.you ?? 0) > 0) sfx.ding()
  else sfx.bump()
})
watch(() => game.value?.status, (status, before) => {
  if (status !== 'finished' || !before) return
  board.value?.refresh()
  if (ready.value) setTimeout(() => (youWon.value ? sfx.success() : sfx.fail()), 600)
})

function choose(index: number) {
  if (picked.value !== null || busy.value || left.value <= 0 || !game.value?.question) return
  picked.value = index
  sfx.select()
  answer(index)
}
function begin() {
  if (!topic.value) return
  sfx.coin()
  start(topic.value).then(() => { if (game.value && !error.value) next() })
}
function pickTopic(name: string) {
  topic.value = name
  sfx.blip(1.4)
}

function onKey(event: KeyboardEvent) {
  const target = event.target as HTMLElement | null
  if (target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)) return
  if (event.ctrlKey || event.metaKey || event.altKey) return
  if (phase.value === 'question') {
    const key = event.key.toUpperCase()
    const index = '1234'.includes(key) ? Number(key) - 1 : LETTERS.indexOf(key)
    if (key.length === 1 && index >= 0 && index < (game.value?.question?.options.length ?? 0)) {
      event.preventDefault()
      choose(index)
    }
  } else if (event.key === 'Enter' && (phase.value === 'reveal' || phase.value === 'ready') && !busy.value) {
    if (target?.tagName === 'BUTTON' || target?.tagName === 'A') return
    event.preventDefault()
    next()
  }
}

function optionClass(index: number) {
  const round = last.value
  if (!round) return ''
  if (index === round.correct && !round.disputed) return 'right'
  if (round.choices.you === index) return 'wrong'
  return 'dim'
}
const pickText = (choice: number | null | undefined) => (choice === null || choice === undefined ? 'no answer' : LETTERS[choice])
</script>

<template>
  <div class="play" style="--accent: var(--quiz); --stage-edge: #6b3fa0; --side: clamp(360px, 33vw, 500px)">
    <div class="play-bar">
      <NuxtLink to="/" class="back">&lt; Back to games</NuxtLink>
      <h1 style="color: var(--quiz)"><PixelSprite name="icon:bolt" :scale="2" anim="float" />Quiz Showdown</h1>
      <div class="row">
        <span class="tag">{{ info?.rounds ?? 5 }} rounds</span>
        <span class="tag">{{ seconds }} s a question</span>
      </div>
    </div>
    <div v-if="error" class="banner error" role="alert">{{ error }}</div>

    <div class="play-main">
      <div class="play-stage">
        <div class="fit" style="--ratio: 1.7778">
          <div class="fit-box stage-frame">
            <QuizStage
              :phase="phase" :players="game?.players ?? ['you', 'rookie', 'professor', 'joker']" :scores="game?.scores ?? {}"
              :round="game?.question?.number ?? game?.round ?? 0" :total="game?.rounds_total ?? info?.rounds ?? 5" :topic="game?.topic ?? ''"
              :left="left" :seconds="seconds" :picked="picked" :last="last"
            />
          </div>
        </div>
      </div>

      <aside class="play-side">
        <PlayTabs v-model="sideTab" :tabs="sideTabs" label="Quiz Showdown" :class="{ asking: !!game?.question }">
          <template #show>
            <section v-if="game?.question">
              <div class="row spread">
                <span class="tag">Round {{ game.question.number }} of {{ game.rounds_total }} · {{ game.topic }}</span>
                <span class="clock" :class="{ hurry: left <= 5 }" aria-live="off">{{ Math.ceil(left) }}s</span>
              </div>
              <div class="timer" role="progressbar" :aria-valuenow="Math.ceil(left)" aria-valuemin="0" :aria-valuemax="seconds" aria-label="Time left">
                <i :style="{ width: `${(left / seconds) * 100}%` }" :class="{ hurry: left <= 5 }" />
              </div>
              <h2 class="question">{{ game.question.question }}</h2>
              <div class="answers">
                <button
                  v-for="(option, index) in game.question.options" :key="option" class="answer" :class="[`opt-${index}`, { mine: picked === index }]"
                  :disabled="picked !== null || busy || left <= 0" @click="choose(index)"
                >
                  <span class="key">{{ LETTERS[index] }}</span><span>{{ option }}</span>
                </button>
              </div>
              <p v-if="picked !== null" class="hint">Locked in: {{ LETTERS[picked] }}. The panel is answering...</p>
              <p v-else-if="left <= 0" class="banner info">Time is up. Getting the answer from the host...
                <button v-if="!busy && error" class="btn small" @click="answer(0)">See the answer</button>
              </p>
              <p v-else class="hint">Click an answer or press 1-4 (or A-D).</p>
            </section>

            <section v-else-if="game && game.status === 'ready'" class="center">
              <p class="muted">{{ busy ? 'The writer is preparing a question...' : 'The studio is ready.' }}</p>
              <button class="btn big" :disabled="busy" @click="next">{{ game.round ? 'Try the round again' : 'Ask the first question' }}</button>
            </section>

            <section v-if="showReveal && last && game" class="reveal">
              <div class="row spread">
                <span class="tag">Round {{ last.number }} answer</span>
                <span v-if="last.late" class="tag warn">Too late: no points</span>
                <span v-if="last.disputed" class="tag warn">Fact checker disagreed: round void</span>
              </div>
              <div class="host-says">
                <PixelSprite name="char:host" :scale="3" />
                <p class="bubble">{{ last.host || 'And the answer is...' }}</p>
              </div>
              <h2 class="question">{{ last.question }}</h2>
              <div class="answers static">
                <div v-for="(option, index) in last.options" :key="option" class="answer" :class="[`opt-${index}`, optionClass(index)]">
                  <span class="key">{{ LETTERS[index] }}</span><span>{{ option }}</span>
                </div>
              </div>
              <p v-if="last.explanation" class="hint">{{ last.explanation }}</p>
              <ul class="picks">
                <li v-for="player in game.players" :key="player" :class="{ me: player === 'you' }">
                  <PixelSprite :name="`char:${player}`" :scale="2" />
                  <div class="pname">
                    <b>{{ NAMES[player] ?? player }}</b>
                    <span class="pick" :class="(last.choices[player] ?? -1) === last.correct ? 'ok' : 'no'">{{ pickText(last.choices[player]) }}</span>
                    <span v-if="last.reasons[player]" class="muted reason">"{{ last.reasons[player] }}"</span>
                  </div>
                  <span class="gain" :class="{ zero: !(last.gained[player] ?? 0) }">+{{ last.gained[player] ?? 0 }}</span>
                </li>
              </ul>
              <div v-if="game.status === 'between'" class="row next-bar">
                <button class="btn" :disabled="busy" @click="next">{{ busy ? 'Writing the next question...' : 'Next question' }}</button>
                <span class="hint" style="margin: 0">or press Enter</span>
              </div>
            </section>

            <section v-if="!game || game.status === 'finished'">
              <template v-if="game?.status === 'finished'">
                <h2>{{ youWon ? 'You are the champion!' : 'Final standings' }}</h2>
                <ol class="standings">
                  <li v-for="([player, points], place) in ranking" :key="player" :class="[`place-${place + 1}`, { me: player === 'you' }]">
                    <span class="place">{{ place + 1 }}</span>
                    <PixelSprite :name="`char:${player}`" :scale="2" :anim="place === 0 ? 'bob' : ''" />
                    <span class="pname">{{ NAMES[player] ?? player }}</span>
                    <span class="score">{{ points }}</span>
                  </li>
                </ol>
              </template>
              <h2>{{ game ? 'Play again' : 'Pick a topic' }}</h2>
              <p class="muted">You against three AI contestants. A writer agent asks, a fact checker double-checks, and the server keeps the clock and the score: {{ info?.rounds ?? 5 }} rounds, {{ seconds }} seconds a question.</p>
              <div class="topics">
                <button v-for="t in info?.topics" :key="t" class="topic" :class="{ on: topic === t }" :aria-pressed="topic === t" @click="pickTopic(t)">
                  <PixelSprite :name="topicIcon(t)" :scale="3" />
                  <span>{{ t }}</span>
                </button>
              </div>
              <div class="next-bar">
                <button class="btn big" :disabled="busy || !topic" @click="begin">{{ busy ? 'Starting...' : 'Start the show' }}</button>
              </div>
            </section>

            <section v-if="game && game.status !== 'finished'" class="scoreboard">
              <h2>Scoreboard</h2>
              <ul class="scores">
                <li v-for="([player, points], place) in ranking" :key="player" :class="{ me: player === 'you' }">
                  <span class="place">{{ place + 1 }}</span>
                  <PixelSprite :name="`char:${player}`" :scale="2" />
                  <span class="pname">{{ NAMES[player] ?? player }}</span>
                  <span class="pts">{{ points }}</span>
                </li>
              </ul>
            </section>
          </template>
          <template #top>
            <Leaderboard ref="board" game="quiz" compact />
            <NuxtLink to="/games/quiz/leaderboard" class="hint">Full board &gt;</NuxtLink>
          </template>
        </PlayTabs>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.asking { --frame: var(--quiz); }
section + section { margin-top: 18px; padding-top: 16px; box-shadow: 0 -2px 0 0 var(--line); }
.scoreboard h2 { margin-bottom: 4px; }
.next-bar { position: sticky; bottom: -6px; z-index: 2; margin-top: 14px; padding: 10px 0 6px; background: var(--panel); }
.clock { font: 1rem var(--display); color: var(--gold); }
.clock.hurry { color: var(--pink); animation: blink .5s steps(1) infinite; }
.timer { height: 12px; margin: 12px 0 16px; background: var(--ink); box-shadow: 0 0 0 2px var(--line); }
.timer i { display: block; height: 100%; background: repeating-linear-gradient(90deg, var(--lime) 0 8px, #6cc24a 8px 10px); transition: width .1s linear; }
.timer i.hurry { background: repeating-linear-gradient(90deg, var(--pink) 0 8px, #c93a6f 8px 10px); }
.question { font: 1.5rem/1.25 var(--body); text-transform: none; letter-spacing: 0; color: var(--text, #f7f4ff); margin: 6px 0 14px; }
.answers { display: grid; grid-template-columns: 1fr 1fr; gap: 14px 12px; }
.answer { --c: var(--pink); display: flex; align-items: center; gap: 10px; text-align: left; padding: 8px 10px; font: 1.2rem/1.15 var(--body); min-width: 0; overflow-wrap: anywhere; color: #f7f4ff; background: #241a45; border: 0; cursor: pointer; box-shadow: 0 -3px 0 0 var(--c), 0 3px 0 0 var(--c), -3px 0 0 0 var(--c), 3px 0 0 0 var(--c), 0 7px 0 0 var(--ink); transition: translate .05s steps(1); }
.answer:hover:not(:disabled) { background: #2f2358; translate: 0 -2px; }
.answer:active:not(:disabled) { translate: 0 2px; }
.answer:focus-visible { outline: 3px dashed var(--gold); outline-offset: 5px; }
.answer:disabled { cursor: default; opacity: .55; }
.answer.mine { opacity: 1; background: color-mix(in srgb, var(--c) 30%, #241a45); }
.answer .key { flex: none; display: grid; place-items: center; width: 30px; height: 30px; font: .8rem var(--display); color: var(--ink); background: var(--c); }
.opt-1 { --c: var(--cyan); }
.opt-2 { --c: var(--gold); }
.opt-3 { --c: var(--lime); }
.static .answer { cursor: default; position: relative; }
.static .answer::after { position: absolute; top: -9px; right: 8px; padding: 2px 5px; background: var(--ink); }
.static .answer.right { background: color-mix(in srgb, var(--lime) 28%, #241a45); --c: var(--lime); }
.static .answer.right::after { content: 'CORRECT'; font: .5rem var(--display); color: var(--lime); }
.static .answer.wrong { --c: var(--danger); background: color-mix(in srgb, var(--danger) 22%, #241a45); }
.static .answer.wrong::after { content: 'YOURS'; font: .5rem var(--display); color: var(--danger); }
.static .answer.dim { opacity: .5; }
.warn { color: var(--danger); }
.host-says { display: flex; align-items: flex-end; gap: 14px; margin: 14px 0 6px; }
.bubble { position: relative; margin: 0 0 18px; padding: 10px 12px; color: var(--ink); background: #f7f4ff; font-size: 1.2rem; box-shadow: 0 -3px 0 0 var(--ink), 0 3px 0 0 var(--ink), -3px 0 0 0 var(--ink), 3px 0 0 0 var(--ink); }
.bubble::before { content: ''; position: absolute; left: -6px; bottom: 8px; width: 6px; height: 6px; background: #f7f4ff; box-shadow: -3px 0 0 0 var(--ink), 0 3px 0 0 var(--ink), 0 -3px 0 0 var(--ink); }
.picks, .scores, .standings { list-style: none; padding: 0; margin: 14px 0 0; display: grid; gap: 8px; }
.picks li { display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 12px; padding: 6px 8px; background: rgba(255, 255, 255, .03); }
.picks li.me { background: rgba(255, 210, 63, .08); }
.picks .pname { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 10px; min-width: 0; }
.picks .pname b { font-weight: normal; color: #f7f4ff; }
.picks .pick { font: .6rem var(--display); }
.picks .pick.ok { color: var(--lime); }
.picks .pick.no { color: var(--danger); }
.picks .reason { flex-basis: 100%; font-size: 1.05rem; }
.gain { font: .75rem var(--display); color: var(--gold); }
.gain.zero { color: var(--muted); }
.scores li, .standings li { display: grid; grid-template-columns: 22px auto 1fr auto; align-items: center; gap: 10px; padding: 4px 6px; }
.scores li.me, .standings li.me { color: var(--gold); background: rgba(255, 210, 63, .08); }
.place { font: .6rem var(--display); color: var(--muted); }
.place-1 .place { color: var(--gold); }
.place-2 .place { color: #d6dbe8; }
.place-3 .place { color: #e0915a; }
.pts { font: .75rem var(--display); }
.topics { display: grid; grid-template-columns: repeat(auto-fill, minmax(96px, 1fr)); gap: 12px; margin-top: 12px; }
.topic { display: flex; flex-direction: column; align-items: center; gap: 8px; padding: 14px 8px 12px; font: .55rem var(--display); color: #f7f4ff; background: #241a45; border: 0; cursor: pointer; box-shadow: 0 -3px 0 0 var(--line), 0 3px 0 0 var(--line), -3px 0 0 0 var(--line), 3px 0 0 0 var(--line); }
.topic:hover { background: #2f2358; }
.topic:focus-visible { outline: 3px dashed var(--gold); outline-offset: 5px; }
.topic.on { color: var(--ink); background: var(--quiz); box-shadow: 0 -3px 0 0 var(--gold), 0 3px 0 0 var(--gold), -3px 0 0 0 var(--gold), 3px 0 0 0 var(--gold); }
@media (max-width: 420px) {
  .answers { grid-template-columns: 1fr; }
}
</style>
