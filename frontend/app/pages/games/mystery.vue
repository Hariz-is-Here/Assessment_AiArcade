<script setup lang="ts">
import { FLOOR_ROOM, type MansionTarget } from '~/utils/mansion'
import { sfx } from '~/utils/sfx'
import { WEAPON_ICONS } from '~/utils/sprites'

definePageMeta({ play: true })
useHead({ title: 'Midnight Mansion · AI Arcade' })
const { info, game, live, busy, error, load, start, ask, search, files, accuse, confirm } = useMystery()
const board = ref<{ refresh: () => void } | null>(null)
const map = ref<{ prompt: string, walkTo: (target: MansionTarget) => void } | null>(null)
type Dialog = { kind: 'suspect', id: string } | { kind: 'search', room: string, from: number } | { kind: 'files' }
const dialog = ref<Dialog | null>(null)
const question = ref('')
const fileQuestion = ref('')
const accusing = ref(false)
const accused = ref('')
const weapon = ref('')
const floor = ref('c')
const talkLog = ref<HTMLElement | null>(null)
const askBox = ref<HTMLInputElement | null>(null)

onMounted(load)
const max = computed(() => info.value?.max_question_length ?? 200)
const over = computed(() => !!game.value && ['won', 'lost'].includes(game.value.status))
const outOfQuestions = computed(() => (game.value?.questions_left ?? 1) <= 0)
const frozen = computed(() => !game.value || over.value || !!dialog.value || accusing.value || game.value.status === 'confirm')
const suspects = computed(() => info.value?.suspects ?? [])
const suspectNames = computed(() => new Set(suspects.value.map(s => s.name)))
const talked = computed(() => [...new Set((game.value?.history ?? []).map(line => line.who).filter(who => suspectNames.value.has(who)))])
const roomName = computed(() => {
  const id = FLOOR_ROOM[floor.value]
  return id ? info.value?.rooms.find(room => room.id === id)?.name ?? 'Room' : 'Grand hall'
})
const verdict = computed(() => [...(game.value?.history ?? [])].reverse().find(line => line.who === 'verdict')?.text ?? '')
const current = computed(() => (dialog.value?.kind === 'suspect' ? suspects.value.find(s => s.id === (dialog.value as { id: string }).id) : undefined))

const conversation = computed(() => {
  const who = current.value?.name
  if (!who || !game.value) return []
  const lines: { me: boolean, text: string }[] = []
  for (const line of game.value.history) {
    if (line.who === 'detective' && line.text.startsWith(`To ${who}: `)) lines.push({ me: true, text: line.text.slice(who.length + 5) })
    else if (line.who === who) lines.push({ me: false, text: line.text })
  }
  return lines.slice(-8)
})
const searchLines = computed(() => {
  const open = dialog.value
  if (open?.kind !== 'search' || !game.value) return []
  const room = info.value?.rooms.find(r => r.id === open.room)
  if (open.from < 0) return game.value.clues.filter(clue => clue.room === room?.name).map(clue => ({ who: 'clue', text: clue.text }))
  return game.value.history.slice(open.from).filter(line => line.who !== 'detective')
})
const fileLines = computed(() => {
  const history = game.value?.history ?? []
  const out: { me: boolean, text: string }[] = []
  history.forEach((line) => {
    if (line.who === 'detective' && line.text.startsWith('You search the case files: ')) out.push({ me: true, text: line.text.slice(27) })
    else if (line.who === 'files') out.push({ me: false, text: line.text })
  })
  return out.slice(-6)
})

watch(() => [conversation.value.length, fileLines.value.length, live.value?.text, searchLines.value.length], async () => {
  await nextTick()
  talkLog.value?.scrollTo({ top: talkLog.value.scrollHeight })
})
let lastBlip = 0
watch(() => live.value?.text.length ?? 0, (now, before) => {
  if (now > (before ?? 0) && Date.now() - lastBlip > 45) {
    lastBlip = Date.now()
    sfx.blip(current.value ? 0.9 + suspects.value.indexOf(current.value) * 0.12 : 1)
  }
})
watch(() => game.value?.status, (status, before) => {
  if (!before) return
  if (status === 'won') sfx.success()
  if (status === 'lost') sfx.fail()
  if (status === 'won' || status === 'lost') board.value?.refresh()
})

async function act(target: MansionTarget) {
  if (!game.value || busy.value) return
  error.value = ''
  if (target.kind === 'suspect') {
    dialog.value = { kind: 'suspect', id: target.id }
    sfx.open()
    await nextTick()
    askBox.value?.focus()
  } else if (target.kind === 'files') {
    dialog.value = { kind: 'files' }
    sfx.open()
    await nextTick()
    askBox.value?.focus()
  } else if (game.value.searched.includes(target.room)) {
    dialog.value = { kind: 'search', room: target.room, from: -1 }
    sfx.open()
  } else {
    const clues = game.value.clues.length
    dialog.value = { kind: 'search', room: target.room, from: game.value.history.length }
    sfx.open()
    await search(target.room)
    if ((game.value?.clues.length ?? 0) > clues) sfx.clue()
  }
}

async function sendQuestion() {
  const text = question.value.trim()
  if (!text || dialog.value?.kind !== 'suspect') return
  sfx.select()
  await ask(dialog.value.id, text)
  if (!error.value) question.value = ''
  askBox.value?.focus()
}
async function sendFiles() {
  const text = fileQuestion.value.trim()
  if (!text) return
  sfx.select()
  await files(text)
  if (!error.value) fileQuestion.value = ''
  askBox.value?.focus()
}
function closeDialog() {
  if (busy.value && dialog.value?.kind !== 'search') return
  dialog.value = null
  sfx.close()
}
function openAccuse() {
  accusing.value = true
  dialog.value = null
  sfx.open()
}
async function makeAccusation() {
  await accuse(accused.value, weapon.value)
  if (!error.value) {
    accusing.value = false
    sfx.drum()
  }
}
async function newCase() {
  if (game.value?.status === 'playing' && !window.confirm('Start a new case? This one stays unsolved.')) return
  dialog.value = null
  accusing.value = false
  await start()
  sfx.open()
}
function onKey(event: KeyboardEvent) {
  if (event.key !== 'Escape') return
  if (dialog.value) closeDialog()
  else if (accusing.value) accusing.value = false
}
onMounted(() => window.addEventListener('keydown', onKey))
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))

const kind = (who: string) => ['detective', 'clue', 'verdict', 'files', 'narrator'].includes(who) ? who : 'suspect'
const label = (who: string) => ({ detective: 'You', clue: 'Evidence found', verdict: 'Verdict', files: 'Case files', narrator: 'Narrator' } as Record<string, string>)[who] ?? who
const pendingSuspect = computed(() => suspects.value.find(s => s.name === game.value?.pending?.suspect))
const pendingWeapon = computed(() => info.value?.weapons.find(w => w.name === game.value?.pending?.weapon))
const chosenSuspect = computed(() => suspects.value.find(s => s.id === accused.value))
const chosenWeapon = computed(() => info.value?.weapons.find(w => w.id === weapon.value))
const sideTab = ref('evidence')
const sideTabs = computed(() => [
  { id: 'evidence', label: 'Evidence', badge: game.value?.clues.length || undefined },
  { id: 'log', label: 'Case log' },
  { id: 'top', label: 'Leaderboard' },
])
</script>

<template>
  <div class="play" style="--accent: var(--mystery)">
    <div class="play-bar">
      <NuxtLink to="/" class="back">&lt; Back to games</NuxtLink>
      <h1 style="color: var(--mystery)"><PixelSprite name="icon:candle" :scale="2" anim="float" />{{ info?.title ?? 'Midnight Mansion' }}</h1>
      <div v-if="game" class="row">
        <span class="tag" title="Questions left">Q {{ game.questions_left }}/{{ info?.max_questions ?? 12 }}</span>
        <span class="tag" title="Clues found">Clues {{ game.clues.length }}</span>
        <button class="btn small" style="--accent: var(--pink)" :disabled="busy || game.status !== 'playing'" @click="openAccuse"><PixelSprite name="icon:gavel" :scale="2" />Accuse</button>
        <button class="btn ghost small" :disabled="busy" @click="newCase">New case</button>
      </div>
    </div>
    <div v-if="error && !dialog && !accusing" class="banner error" role="alert">{{ error }}</div>

    <div class="play-main">
      <div class="play-stage">
        <div class="fit" style="--ratio: 1.8">
          <div class="fit-box">
            <div class="stage">
              <MansionMap
                :key="game?.id ?? 'none'" ref="map" :suspects="suspects" :talked="talked" :searched="game?.searched ?? []"
                :speaking="live && dialog?.kind === 'suspect' ? dialog.id : null" :frozen="frozen"
                @act="act" @room="floor = $event"
              />

              <div v-if="game && game.status === 'playing' && !dialog" class="hud" aria-live="polite">
                <span class="room">{{ roomName }}</span>
                <span v-if="map?.prompt" class="prompt"><kbd>E</kbd> {{ map.prompt }}</span>
                <span v-else class="hint-text">Arrows / WASD to walk · click someone to go to them</span>
              </div>

              <div v-if="!game" class="cover">
                <div class="cover-box panel">
                  <p class="kicker">A case for the AI Arcade</p>
                  <h2 class="title">{{ info?.title ?? 'Midnight Mansion' }}</h2>
                  <p>{{ info?.intro ?? 'Loading the case...' }}</p>
                  <p v-if="info" class="muted">Victim: {{ info.victim }}. You have {{ info.max_questions }} questions.</p>
                  <button class="btn big" :disabled="busy || !info" @click="start().then(() => sfx.open())">Open the case</button>
                </div>
              </div>

              <div v-if="dialog && game" class="rpg panel" role="dialog" :aria-label="dialog.kind === 'suspect' ? `Talking to ${current?.name}` : dialog.kind === 'files' ? 'Case files' : 'Search'">
                <div class="portrait">
                  <PixelSprite v-if="dialog.kind === 'suspect'" :name="`char:${dialog.id}`" :scale="4" :anim="live ? 'talk' : ''" />
                  <PixelSprite v-else-if="dialog.kind === 'files'" name="char:sergeant" :scale="4" :anim="busy ? 'talk' : ''" />
                  <PixelSprite v-else name="icon:search" :scale="6" anim="float" />
                </div>
                <div class="talk">
                  <template v-if="dialog.kind === 'suspect' && current">
                    <div class="speaker">{{ current.name }} <span>{{ current.role }}</span></div>
                    <div ref="talkLog" class="talk-log" aria-live="polite">
                      <p class="said them">"{{ current.alibi }}."</p>
                      <p v-for="(line, index) in conversation" :key="index" class="said" :class="line.me ? 'me' : 'them'">{{ line.me ? '> ' : '' }}{{ line.text }}</p>
                      <p v-if="live" class="said them"><span class="cursor">{{ live.text }}</span></p>
                      <p v-else-if="busy" class="said them blink">...</p>
                    </div>
                    <form class="ask" @submit.prevent="sendQuestion">
                      <input ref="askBox" v-model="question" :maxlength="max" :disabled="busy || outOfQuestions" :placeholder="outOfQuestions ? 'No questions left. Time to accuse.' : 'Where were you at eleven o\'clock?'" aria-label="Your question">
                      <button class="btn small" :disabled="busy || outOfQuestions || !question.trim()">Ask</button>
                    </form>
                    <p class="hint">{{ question.length }}/{{ max }} · each question uses 1 of your {{ game.questions_left }} left · Esc to leave</p>
                  </template>

                  <template v-else-if="dialog.kind === 'files'">
                    <div class="speaker">The sergeant <span>Case files</span></div>
                    <div ref="talkLog" class="talk-log" aria-live="polite">
                      <p class="said them">"Autopsy, statements, letters. Ask me what you need and I'll find the page."</p>
                      <p v-for="(line, index) in fileLines" :key="index" class="said" :class="line.me ? 'me' : 'them'">{{ line.me ? '> ' : '' }}{{ line.text }}</p>
                      <p v-if="busy" class="said them blink">Leafing through the files...</p>
                    </div>
                    <form class="ask" @submit.prevent="sendFiles">
                      <input ref="askBox" v-model="fileQuestion" :maxlength="max" :disabled="busy || outOfQuestions" placeholder="What did the autopsy find?" aria-label="Search the case files">
                      <button class="btn small" :disabled="busy || outOfQuestions || !fileQuestion.trim()">Search</button>
                    </form>
                    <p class="hint">A file search also uses one question · Esc to leave</p>
                  </template>

                  <template v-else-if="dialog.kind === 'search'">
                    <div class="speaker">{{ info?.rooms.find(r => r.id === dialog?.room)?.name }} <span>{{ dialog.from < 0 ? 'Already searched' : 'Searching' }}</span></div>
                    <div ref="talkLog" class="talk-log" aria-live="polite">
                      <p v-if="busy" class="said them blink">You search every corner...</p>
                      <p v-for="(line, index) in searchLines" :key="index" class="said" :class="line.who === 'clue' ? 'clue' : 'them'">
                        <strong v-if="line.who === 'clue'">EVIDENCE: </strong>{{ line.text }}
                      </p>
                    </div>
                    <div class="row"><button class="btn small" :disabled="busy" @click="closeDialog">Done</button></div>
                  </template>
                  <div v-if="error" class="banner error" role="alert">{{ error }}</div>
                </div>
                <button class="close btn ghost small" aria-label="Close" :disabled="busy && dialog.kind !== 'search'" @click="closeDialog">X</button>
              </div>

              <div v-if="over && game" class="cover">
                <div class="cover-box panel" :class="game.status">
                  <h2 class="title big-title">{{ game.status === 'won' ? 'CASE SOLVED' : 'CASE CLOSED' }}</h2>
                  <p>{{ verdict }}</p>
                  <p class="muted">Questions used: {{ game.questions_used }}</p>
                  <div class="row" style="justify-content: center">
                    <button class="btn big" @click="newCase">Take a new case</button>
                    <NuxtLink class="btn ghost" to="/games/mystery/leaderboard">Leaderboard</NuxtLink>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div v-if="game && game.status === 'playing'" class="travel">
          <span class="travel-label">Go to</span>
          <button v-for="s in suspects" :key="s.id" class="chip" :disabled="busy" @click="map?.walkTo({ kind: 'suspect', id: s.id })">
            <PixelSprite :name="`char:${s.id}`" :scale="1" /> {{ s.name }}
          </button>
          <button v-for="room in info?.rooms" :key="room.id" class="chip" :disabled="busy" @click="map?.walkTo({ kind: 'search', room: room.id })">
            <PixelSprite name="icon:search" :scale="1" /> {{ game.searched.includes(room.id) ? '[x] ' : '' }}{{ room.name }}
          </button>
          <button class="chip" :disabled="busy" @click="map?.walkTo({ kind: 'files' })"><PixelSprite name="icon:files" :scale="1" /> Case files</button>
        </div>
      </div>

      <aside class="play-side">
        <PlayTabs v-model="sideTab" :tabs="sideTabs" label="Case notes" :class="{ corkboard: sideTab === 'evidence' }">
          <template #evidence>
            <p v-if="!game?.clues.length" class="muted">Search the rooms to pin evidence here. Searching is free; questions are not.</p>
            <div class="notes">
              <div v-for="(clue, index) in game?.clues ?? []" :key="index" class="note" :style="{ rotate: `${(index % 3 - 1) * 1.5}deg` }">
                <div class="who-said">#{{ index + 1 }} {{ clue.room }}</div>{{ clue.text }}
              </div>
            </div>
          </template>
          <template #log>
            <div class="feed" aria-live="polite">
              <p v-if="!game" class="muted">Open the case to start the log.</p>
              <div v-for="(line, index) in game?.history ?? []" :key="index" class="line" :class="kind(line.who)">
                <div class="who-said">{{ label(line.who) }}</div>{{ line.text }}
              </div>
            </div>
          </template>
          <template #top>
            <Leaderboard ref="board" game="mystery" compact />
            <NuxtLink to="/games/mystery/leaderboard" class="hint">Full board &gt;</NuxtLink>
          </template>
        </PlayTabs>
      </aside>
    </div>

    <div v-if="accusing" class="modal-bg" role="dialog" aria-modal="true" aria-labelledby="accuse-title" @click.self="accusing = false">
      <div class="panel modal wide">
        <h2 id="accuse-title">Make your accusation</h2>
        <section class="pick-step who-step" role="group" aria-labelledby="pick-who">
          <div class="step-head">
            <span class="step-no">1</span>
            <h3 id="pick-who">Who is the killer?</h3>
            <span class="step-choice" :class="{ done: !!chosenSuspect }">{{ chosenSuspect?.name ?? 'Pick one suspect' }}</span>
          </div>
          <div class="pick-grid">
            <button v-for="s in suspects" :key="s.id" class="pick" :class="{ on: accused === s.id }" :aria-pressed="accused === s.id" @click="accused = s.id; sfx.select()">
              <PixelSprite :name="`char:${s.id}`" :scale="3" /><span>{{ s.name }}</span>
            </button>
          </div>
        </section>
        <section class="pick-step how-step" role="group" aria-labelledby="pick-how">
          <div class="step-head">
            <span class="step-no">2</span>
            <h3 id="pick-how">How did they do it?</h3>
            <span class="step-choice" :class="{ done: !!chosenWeapon }">{{ chosenWeapon?.name ?? 'Pick one method' }}</span>
          </div>
          <div class="pick-grid">
            <button v-for="w in info?.weapons" :key="w.id" class="pick" :class="{ on: weapon === w.id }" :aria-pressed="weapon === w.id" @click="weapon = w.id; sfx.select()">
              <PixelSprite :name="WEAPON_ICONS[w.id] ?? 'icon:star'" :scale="4" /><span>{{ w.name }}</span>
            </button>
          </div>
        </section>
        <p class="accuse-line" aria-live="polite">
          <template v-if="chosenSuspect && chosenWeapon">You accuse <strong>{{ chosenSuspect.name }}</strong>, with <strong>{{ chosenWeapon.name.toLowerCase() }}</strong>.</template>
          <template v-else>Pick {{ !chosenSuspect && !chosenWeapon ? 'a suspect and a method' : chosenSuspect ? 'a method' : 'a suspect' }} to accuse.</template>
        </p>
        <div v-if="error" class="banner error" role="alert">{{ error }}</div>
        <div class="row" style="justify-content: flex-end">
          <button class="btn ghost" @click="accusing = false">Keep looking</button>
          <button class="btn" style="--accent: var(--pink)" :disabled="busy || !accused || !weapon" @click="makeAccusation">Accuse</button>
        </div>
      </div>
    </div>

    <div v-if="game?.status === 'confirm' && game.pending" class="modal-bg sure" role="dialog" aria-modal="true" aria-labelledby="sure">
      <div class="panel modal center">
        <h2 id="sure" class="title big-title blink">Are you sure?</h2>
        <div class="row" style="justify-content: center; gap: 26px; margin: 10px 0 16px">
          <PixelSprite v-if="pendingSuspect" :name="`char:${pendingSuspect.id}`" :scale="5" />
          <PixelSprite v-if="pendingWeapon" :name="WEAPON_ICONS[pendingWeapon.id] ?? 'icon:star'" :scale="5" />
        </div>
        <p>You accuse <strong>{{ game.pending.suspect }}</strong>, with <strong>{{ game.pending.weapon.toLowerCase() }}</strong>. An accusation cannot be taken back.</p>
        <div class="row" style="justify-content: center">
          <button class="btn" style="--accent: var(--pink)" :disabled="busy" @click="confirm(true)">Yes, accuse</button>
          <button class="btn ghost" :disabled="busy" @click="confirm(false)">Not yet</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.stage { position: relative; margin: 4px; box-shadow: 0 -4px 0 0 var(--ink), 0 4px 0 0 var(--ink), -4px 0 0 0 var(--ink), 4px 0 0 0 var(--ink), 0 0 0 8px var(--line); }
.hud { position: absolute; left: 10px; right: 10px; top: 10px; display: flex; gap: 12px; align-items: center; pointer-events: none; z-index: 5; }
.hud > span { background: rgba(14, 10, 31, .82); padding: 2px 10px; box-shadow: 0 -2px 0 0 var(--line), 0 2px 0 0 var(--line), -2px 0 0 0 var(--line), 2px 0 0 0 var(--line); }
.room { font: .55rem/1.9 var(--display); color: var(--gold); }
.prompt { color: var(--text); }
.hint-text { color: var(--muted); }
kbd { font: .5rem var(--display); background: var(--gold); color: var(--ink); padding: 2px 5px; margin-right: 4px; }

.cover { position: absolute; inset: 0; display: grid; place-items: center; background: rgba(8, 5, 20, .62); z-index: 8; padding: 16px; overflow-y: auto; }
.cover-box { max-width: 600px; text-align: center; --frame: var(--mystery); }
.cover-box.won { --frame: var(--gold); }
.cover-box.lost { --frame: var(--danger); }
.kicker { font: .5rem var(--display); color: var(--muted); text-transform: uppercase; }
.title { color: var(--mystery); font-size: 1rem; }
.big-title { font-size: clamp(1rem, 3vw, 1.6rem); color: var(--gold); }
.lost .big-title { color: var(--danger); }

.rpg {
  position: absolute; left: 12px; right: 12px; bottom: 12px; z-index: 9; margin: 4px;
  display: grid; grid-template-columns: auto 1fr; gap: 16px; align-items: start; padding: 16px 52px 14px 16px;
  --frame: var(--gold); background: rgba(20, 13, 44, .96);
}
.portrait { width: 88px; height: 100px; display: grid; place-items: center; background: #0b0818; box-shadow: 0 -3px 0 0 var(--line), 0 3px 0 0 var(--line), -3px 0 0 0 var(--line), 3px 0 0 0 var(--line); }
.speaker { font: .62rem var(--display); color: var(--gold); margin-bottom: 8px; }
.speaker span { color: var(--muted); font: 1.05rem var(--body); margin-left: 8px; }
.talk-log { max-height: clamp(48px, calc(100cqh - 270px), 168px); overflow-y: auto; padding-right: 6px; }
.said { margin: 0 0 6px; }
.said.me { color: var(--cyan); }
.said.them { color: var(--text); }
.said.clue { color: var(--gold); }
.ask { display: flex; gap: 10px; margin-top: 8px; align-items: center; }
.ask input { flex: 1; }
.rpg .hint { margin: 6px 0 0; font-size: .95rem; }
.close { position: absolute; top: 8px; right: 8px; }
@media (max-width: 860px) {
  .cover { position: static; background: none; padding: 16px 0 4px; }
  .rpg { position: relative; left: auto; right: auto; bottom: auto; margin: 16px 4px 4px; grid-template-columns: 1fr; padding-right: 16px; }
  .portrait { width: 72px; height: 84px; }
}

.travel { display: flex; flex-wrap: wrap; gap: 4px; align-items: center; }
.travel-label { font: .5rem var(--display); color: var(--muted); margin-right: 6px; text-transform: uppercase; }
.travel .chip { display: inline-flex; align-items: center; gap: 6px; font-size: 1.05rem; padding: 2px 8px; }

.corkboard { background: #3a2616; --frame: #5a3418; }
.corkboard .muted { color: #d9c3a0; }
.notes { display: grid; gap: 12px; }
.note { background: #f5e6c8; color: #2a1d14; padding: 8px 12px; box-shadow: 3px 3px 0 0 rgba(0, 0, 0, .35); position: relative; }
.note::before { content: ''; position: absolute; top: -4px; left: calc(50% - 4px); width: 8px; height: 8px; background: var(--danger); box-shadow: 2px 2px 0 0 rgba(0, 0, 0, .4); }
.note .who-said { font: .48rem var(--display); color: #8a2b3a; margin-bottom: 4px; text-transform: uppercase; }

.modal.wide { max-width: 760px; max-height: calc(100vh - 40px); overflow-y: auto; }
.pick-step { --step: var(--pink); background: var(--ink); padding: 12px 12px 14px; margin: 12px 0 0; box-shadow: inset 0 0 0 3px var(--line), inset 6px 0 0 0 var(--step); }
.pick-step.how-step { --step: var(--gold); }
.step-head { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin: 0 0 12px 6px; }
.step-head h3 { margin: 0; color: var(--step); font-size: .66rem; }
.step-no { display: grid; place-items: center; width: 24px; height: 24px; background: var(--step); color: var(--ink); font: .6rem var(--display); }
.step-choice { margin-left: auto; font-size: 1.1rem; color: var(--muted); }
.step-choice.done { color: var(--step); }
.step-choice.done::before { content: '> '; }
.pick-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(118px, 1fr)); gap: 12px; margin-left: 6px; }
.how-step .pick.on { background: #3a3010; box-shadow: 0 -3px 0 0 var(--gold), 0 3px 0 0 var(--gold), -3px 0 0 0 var(--gold), 3px 0 0 0 var(--gold); color: var(--gold); }
.accuse-line { margin: 14px 0 12px; font-size: 1.2rem; color: var(--muted); }
.accuse-line strong { color: var(--text); }
.pick { display: flex; flex-direction: column; align-items: center; gap: 8px; padding: 12px 8px; background: var(--panel-2); color: var(--text); border: 0; cursor: pointer; font: 1.05rem var(--body); box-shadow: 0 -3px 0 0 var(--line), 0 3px 0 0 var(--line), -3px 0 0 0 var(--line), 3px 0 0 0 var(--line); }
.pick:hover { color: var(--gold); }
.pick.on { background: #3b1830; box-shadow: 0 -3px 0 0 var(--pink), 0 3px 0 0 var(--pink), -3px 0 0 0 var(--pink), 3px 0 0 0 var(--pink); color: var(--pink); }
.sure { background: rgba(30, 4, 14, .8); }

@media (max-width: 700px) {
  .rpg { grid-template-columns: 1fr; padding-right: 16px; }
  .portrait { display: none; }
  .hud .hint-text { display: none; }
}
</style>
