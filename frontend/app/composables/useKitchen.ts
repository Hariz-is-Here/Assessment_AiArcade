export interface KitchenOptions { allergies: { id: string, label: string }[], max_ingredients: number, pass_score: number, max_redos: number, max_servings: number }
export interface Order {
  id: string, status: 'queued' | 'running' | 'served' | 'refused' | 'failed', finished: boolean
  progress: string[], reason: string, attempts: number, redos: number, dropped?: string[]
  rejected?: string[], set_aside?: string[], usable?: string[]
  rounds: { attempt: number, title: string, allergy_check: string, score: number | null, comment: string | null }[]
  dish: null | { recipe: { title: string, ingredients: string[], steps: string[] }, nutrition: { calories_per_serving: number, tip: string }, verdict: { score: number, comment: string, improvement: string } }
}

const BASE = '/api/games/kitchen'

export function useKitchen() {
  const options = useState<KitchenOptions | null>('kitchen-options', () => null)
  const order = useState<Order | null>('kitchen-order', () => null)
  const error = ref('')
  const busy = ref(false)
  let timer: ReturnType<typeof setTimeout> | null = null

  function stop() {
    if (timer) clearTimeout(timer)
    timer = null
  }

  async function poll(onDone?: () => void) {
    stop()
    if (!order.value || order.value.finished) return onDone?.()
    try {
      const dropped = order.value.dropped
      order.value = { ...(await api<Order>(`${BASE}/orders/${order.value.id}`)), dropped }
    } catch (failure: any) {
      error.value = failure.message
    }
    if (order.value?.finished) onDone?.()
    else timer = setTimeout(() => poll(onDone), 900)
  }

  async function load(onDone?: () => void) {
    error.value = ''
    try {
      options.value ??= await api<KitchenOptions>(`${BASE}/options`)
      const current = (await api<{ order: Order | null }>(`${BASE}/orders/current`)).order
      if (current) {
        order.value = current
        poll(onDone)
      }
    } catch (failure: any) {
      error.value = failure.message
    }
  }

  async function cook(ingredients: string[], allergies: string[], servings: number, onDone?: () => void) {
    error.value = ''
    busy.value = true
    try {
      order.value = await api<Order>(`${BASE}/orders`, { method: 'POST', body: { ingredients, allergies, servings } })
      poll(onDone)
    } catch (failure: any) {
      error.value = failure.message
    } finally {
      busy.value = false
    }
  }

  return { options, order, error, busy, load, cook, stop }
}
