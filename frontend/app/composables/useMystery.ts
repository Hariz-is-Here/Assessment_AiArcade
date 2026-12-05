export interface CaseInfo {
  title: string, intro: string, victim: string, max_questions: number, max_question_length: number
  suspects: { id: string, name: string, role: string, alibi: string }[]
  rooms: { id: string, name: string, description: string }[]
  weapons: { id: string, name: string }[]
}
export interface MysteryGame {
  id: string, status: 'playing' | 'confirm' | 'won' | 'lost'
  history: { who: string, text: string }[]
  clues: { room: string, text: string }[]
  searched: string[], questions_used: number, questions_left: number
  pending?: { question: string, suspect: string, weapon: string }
}

const BASE = '/api/games/mystery'

export function useMystery() {
  const info = useState<CaseInfo | null>('mystery-case', () => null)
  const game = useState<MysteryGame | null>('mystery-game', () => null)
  const live = ref<{ who: string, text: string } | null>(null)
  const busy = ref(false)
  const error = ref('')

  async function guard<T>(work: () => Promise<T>) {
    error.value = ''
    busy.value = true
    try {
      return await work()
    } catch (failure: any) {
      error.value = failure.message
    } finally {
      busy.value = false
    }
  }

  const load = () => guard(async () => {
    info.value ??= await api<CaseInfo>(`${BASE}/case`)
    game.value = (await api<{ game: MysteryGame | null }>(`${BASE}/games/latest`)).game
  })
  const start = () => guard(async () => { game.value = await api<MysteryGame>(`${BASE}/games`, { method: 'POST' }) })

  const ask = (suspect: string, question: string) => guard(async () => {
    if (!game.value) return
    const name = info.value?.suspects.find(s => s.id === suspect)?.name ?? 'Suspect'
    live.value = { who: name, text: '' }
    await streamApi(`${BASE}/games/${game.value.id}/ask`, { suspect, question }, (event) => {
      if (event.type === 'token' && live.value) live.value.text += event.text
      if (event.type === 'error') error.value = event.message
      if (event.type === 'done') game.value = event.game
    })
    live.value = null
  }).finally(() => { live.value = null })

  const post = (path: string, body: object) => guard(async () => {
    if (!game.value) return
    game.value = await api<MysteryGame>(`${BASE}/games/${game.value.id}/${path}`, { method: 'POST', body })
  })

  return {
    info, game, live, busy, error, load, start, ask,
    search: (room: string) => post('search', { room }),
    files: (question: string) => post('files', { question }),
    accuse: (suspect: string, weapon: string) => post('accuse', { suspect, weapon }),
    confirm: (yes: boolean) => post('confirm', { confirm: yes }),
  }
}
