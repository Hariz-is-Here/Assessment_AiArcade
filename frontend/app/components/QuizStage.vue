<script setup lang="ts">
import type { QuizRound } from '~/composables/useQuiz'
import { STAGE_H, STAGE_W, audienceUrl, backdropUrl, type QuizPhase } from '~/utils/stages'

const props = defineProps<{
  phase: QuizPhase, players: string[], scores: Record<string, number>, round: number, total: number, topic: string
  left: number, seconds: number, picked: number | null, last: QuizRound | null
}>()

const backdrop = ref('')
const crowd = ref('')
onMounted(() => {
  backdrop.value = backdropUrl('studio')
  crowd.value = audienceUrl()
})

const SHORT: Record<string, string> = { you: 'YOU', rookie: 'RINA', professor: 'TAN', joker: 'JAY' }
const PODIUM: Record<string, string> = { you: '#b18cff', rookie: '#4fe0ff', professor: '#e0915a', joker: '#8fe06a' }
const LETTERS = 'ABCD'
const COLOURS = ['#ff4f8b', '#4fe0ff', '#ffd23f', '#8fe06a']

const leaders = computed(() => {
  const best = Math.max(0, ...props.players.map(player => props.scores[player] ?? 0))
  return best > 0 ? props.players.filter(player => (props.scores[player] ?? 0) === best) : []
})
const asking = computed(() => ['question', 'locked', 'timeup'].includes(props.phase))
const seats = computed(() => props.players.map((player, index) => {
  const reveal = props.phase === 'reveal' && props.last
  const choice = reveal ? props.last!.choices[player] ?? null : null
  const gained = reveal ? props.last!.gained[player] ?? 0 : 0
  let bubble = ''
  if (asking.value) bubble = player === 'you' ? (props.picked !== null ? LETTERS[props.picked]! : '') : '...'
  else if (reveal) bubble = choice === null ? '-' : LETTERS[choice]!
  return {
    player, x: 84 + index * 56, name: SHORT[player] ?? player.slice(0, 4).toUpperCase(), colour: PODIUM[player] ?? '#b18cff',
    bubble, thinking: asking.value && player !== 'you', choice, gained,
    right: !!reveal && choice !== null && choice === props.last!.correct && !props.last!.disputed,
    winner: props.phase === 'finished' && leaders.value.includes(player),
  }
}))
const cheering = computed(() => seats.value.some(seat => seat.gained > 0) || props.phase === 'finished')

const hostLine = computed(() => {
  switch (props.phase) {
    case 'idle': return 'Pick a topic!'
    case 'ready': return 'Get ready!'
    case 'question': return props.left > props.seconds - 3 ? `Round ${props.round}!` : ''
    case 'locked': return 'Locked in!'
    case 'timeup': return 'Time is up!'
    case 'reveal': return props.last?.disputed ? 'Void round!' : `It's ${LETTERS[props.last?.correct ?? 0]}!`
    case 'finished': return 'What a show!'
    default: return ''
  }
})
const winnerName = computed(() => leaders.value.length > 1 ? 'A TIE!' : (SHORT[leaders.value[0] ?? ''] ?? '---'))
const correct = computed(() => props.last?.correct ?? 0)
const px = (n: number) => `${n}px`
</script>

<template>
  <ScaledStage :width="STAGE_W" :height="STAGE_H" :backdrop="backdrop" class="quiz-stage">
    <div class="led" :class="{ hurry: phase === 'question' && left <= 5 }">
      <template v-if="phase === 'idle'">
        <span class="small">AI ARCADE</span><b class="mid blink">QUIZ</b><b class="mid">SHOWDOWN</b>
      </template>
      <template v-else-if="phase === 'ready'">
        <span class="small">RND {{ round + 1 }}/{{ total }} {{ topic.toUpperCase() }}</span><b class="mid blink">READY</b>
      </template>
      <template v-else-if="phase === 'question' || phase === 'locked'">
        <span class="small">RND {{ round }}/{{ total }} {{ topic.toUpperCase() }}</span>
        <b class="big">{{ Math.ceil(left) }}</b>
        <span class="bar"><i :style="{ width: `${Math.max(0, left / seconds) * 100}%` }" /></span>
      </template>
      <template v-else-if="phase === 'timeup'">
        <span class="small">RND {{ round }}/{{ total }}</span><b class="mid blink">TIME!</b>
      </template>
      <template v-else-if="phase === 'reveal' && last">
        <span class="small">{{ last.late ? 'TOO LATE' : 'THE ANSWER' }}</span>
        <b v-if="last.disputed" class="mid">VOID</b>
        <b v-else class="big" :style="{ color: COLOURS[correct] }">{{ LETTERS[correct] }}</b>
      </template>
      <template v-else-if="phase === 'finished'">
        <span class="small">CHAMPION</span><b class="mid blink">{{ winnerName }}</b>
      </template>
    </div>

    <template v-for="seat in seats" :key="`spot-${seat.player}`">
      <div v-if="seat.gained > 0 || seat.winner" class="spot" :style="{ left: px(seat.x - 14) }" />
    </template>

    <PixelSprite name="char:host" class="at" :anim="hostLine ? 'talk' : ''" :style="{ left: '32px', top: '97px', zIndex: 4 }" />
    <PixelSprite name="lectern" class="at" :style="{ left: '26px', top: '112px', zIndex: 6 }" />
    <div v-if="hostLine" :key="hostLine" class="speech host" :style="{ left: '14px', top: '80px' }">{{ hostLine }}</div>

    <template v-for="seat in seats" :key="seat.player">
      <PixelSprite
        :name="`char:${seat.player}`" class="at" :anim="seat.gained > 0 || seat.winner ? 'bob' : ''"
        :style="{ left: px(seat.x + 12), top: '98px', zIndex: 4 }"
      />
      <PixelSprite :name="`podium:${seat.player}`" class="at" :style="{ left: px(seat.x), top: '112px', zIndex: 6 }" />
      <div class="screen" :style="{ left: px(seat.x + 6), top: '124px' }">
        <span v-if="phase === 'reveal'" class="gain" :class="{ zero: !seat.gained }">+{{ seat.gained }}</span>
        <span v-else>{{ scores[seat.player] ?? 0 }}</span>
      </div>
      <div class="name" :style="{ left: px(seat.x), color: seat.colour }">{{ seat.name }}</div>
      <div
        v-if="seat.bubble" :key="`${seat.player}-${phase}-${seat.bubble}`" class="speech mini"
        :class="{ think: seat.thinking, good: seat.right, bad: phase === 'reveal' && !seat.right }"
        :style="{ left: px(seat.x + 22), top: '86px' }"
      >
        <template v-if="seat.thinking"><i /><i /><i /></template>
        <template v-else>{{ seat.bubble }}</template>
      </div>
      <PixelSprite v-if="seat.winner" name="icon:crown" class="at crown" :style="{ left: px(seat.x + 14), top: '84px' }" />
    </template>

    <div class="crowd" :class="{ cheer: cheering }" :style="{ backgroundImage: crowd ? `url(${crowd})` : undefined }" />

    <template v-if="phase === 'finished'">
      <span v-for="n in 18" :key="`c${n}`" class="confetti" :style="{ left: px(14 + n * 16), animationDelay: `${(n % 6) * 0.18}s`, background: COLOURS[n % 4] }" />
    </template>
  </ScaledStage>
</template>

<style scoped>
.at { position: absolute; }
.led { position: absolute; left: 104px; top: 16px; width: 112px; height: 54px; z-index: 3; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px; color: #ffd23f; background-color: #0b0818; background-image: radial-gradient(circle, rgba(255, 255, 255, .07) .5px, transparent .6px); background-size: 2px 2px; box-shadow: 0 -2px 0 #e0b030, 0 2px 0 #e0b030, -2px 0 0 #e0b030, 2px 0 0 #e0b030, 0 0 0 3px #140c1c; text-shadow: 0 0 3px currentColor; }
.led .small { font: 5px/1 var(--display); color: #4fe0ff; letter-spacing: .5px; max-width: 106px; overflow: hidden; white-space: nowrap; }
.led .mid { font: 10px/1 var(--display); }
.led .big { font: 20px/1 var(--display); }
.led .bar { width: 96px; height: 3px; background: #30283f; }
.led .bar i { display: block; height: 100%; background: #8fe06a; transition: width .2s linear; }
.led.hurry .big { color: #ff4f8b; animation: blink .5s steps(1) infinite; }
.led.hurry .bar i { background: #ff4f8b; }
.spot { position: absolute; top: 8px; width: 68px; height: 140px; z-index: 2; pointer-events: none; background: linear-gradient(180deg, rgba(255, 243, 180, .3), rgba(255, 243, 180, .06)); clip-path: polygon(42% 0, 58% 0, 100% 100%, 0 100%); }
.screen { position: absolute; width: 28px; height: 12px; z-index: 7; display: grid; place-items: center; font: 6px/1 var(--display); color: #ffd23f; text-shadow: 0 0 2px currentColor; }
.name { position: absolute; top: 150px; width: 40px; z-index: 7; text-align: center; font: 5px/1 var(--display); text-shadow: 1px 1px 0 #140c1c; }
.speech { position: absolute; z-index: 20; padding: 2px 4px; font: 6px/1.2 var(--display); color: #140c1c; background: #f7f4ff; white-space: nowrap; box-shadow: 0 -1px 0 #140c1c, 0 1px 0 #140c1c, -1px 0 0 #140c1c, 1px 0 0 #140c1c; animation: pop .25s steps(3); }
.speech::after { content: ''; position: absolute; left: 4px; bottom: -3px; width: 3px; height: 3px; background: inherit; }
.speech.mini { padding: 2px 3px; min-width: 9px; text-align: center; }
.speech.good { background: #8fe06a; }
.speech.bad { background: #ff8a9a; }
.speech.think { display: flex; gap: 1px; padding: 3px 3px; }
.speech.think i { width: 2px; height: 2px; background: #140c1c; animation: dots 1s steps(1) infinite; }
.speech.think i:nth-child(2) { animation-delay: .33s; }
.speech.think i:nth-child(3) { animation-delay: .66s; }
@keyframes dots { 0%, 100% { opacity: .25; } 33% { opacity: 1; } }
@keyframes pop { from { scale: .4; } }
.screen .gain { color: #8fe06a; animation: pop .4s steps(4); }
.screen .gain.zero { color: #6b6b78; }
@keyframes rise { from { translate: 0 8px; opacity: 0; } 20% { opacity: 1; } to { translate: 0 -6px; opacity: 1; } }
.crown { z-index: 21; animation: rise 1s steps(5) forwards; }
.crowd { position: absolute; left: 0; bottom: 0; width: 320px; height: 18px; z-index: 24; background-size: 100% 100%; }
.crowd.cheer { animation: cheer .5s steps(1) infinite; }
@keyframes cheer { 50% { translate: 0 -2px; } }
.confetti { position: absolute; top: -4px; width: 3px; height: 3px; z-index: 25; animation: fall 1.8s steps(12) infinite; }
@keyframes fall { to { translate: 0 184px; rotate: 360deg; } }
@media (prefers-reduced-motion: reduce) {
  .crowd.cheer, .confetti, .led.hurry .big { animation: none; }
}
</style>
