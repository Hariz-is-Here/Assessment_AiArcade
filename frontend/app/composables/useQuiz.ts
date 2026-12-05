export interface QuizRound {
  number: number, question: string, options: string[], correct: number, explanation: string, late: boolean
  disputed: boolean, host: string, choices: Record<string, number | null>, gained: Record<string, number>, reasons: Record<string, string>
}
export interface QuizGame {
  id: string, topic: string, status: 'ready' | 'question' | 'between' | 'finished', round: number, rounds_total: number
  scores: Record<string, number>, players: string[], history: QuizRound[], answer_seconds: number
  question?: { number: number, question: string, options: string[], seconds_left: number, answered: boolean }
}
export interface QuizInfo { topics: string[], rounds: number, answer_seconds: number, points: number, fast_bonus: number, fast_seconds: number }

const BASE = '/api/games/quiz'

export function useQuiz() {
  const info = useState<QuizInfo | null>('quiz-info', () => null)
  const game = useState<QuizGame | null>('quiz-game', () => null)
  const busy = ref(false)
  const error = ref('')

  async function guard(work: () => Promise<void>) {
    error.value = ''
    busy.value = true
    try {
      await work()
    } catch (failure: any) {
      error.value = failure.message
    } finally {
      busy.value = false
    }
  }

  return {
    info, game, busy, error,
    load: () => guard(async () => {
      info.value ??= await api<QuizInfo>(`${BASE}/topics`)
      game.value = (await api<{ game: QuizGame | null }>(`${BASE}/games/latest`)).game
    }),
    start: (topic: string) => guard(async () => { game.value = await api<QuizGame>(`${BASE}/games`, { method: 'POST', body: { topic } }) }),
    next: () => guard(async () => { if (game.value) game.value = await api<QuizGame>(`${BASE}/games/${game.value.id}/round`, { method: 'POST' }) }),
    answer: (choice: number) => guard(async () => { if (game.value) game.value = await api<QuizGame>(`${BASE}/games/${game.value.id}/answer`, { method: 'POST', body: { choice } }) }),
  }
}
