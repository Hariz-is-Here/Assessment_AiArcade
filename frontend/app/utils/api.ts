export type ApiError = Error & { status?: number, code?: string, field?: string, retryAfter?: number }

let refreshing: Promise<boolean> | null = null

async function refreshSession(): Promise<boolean> {
  refreshing ??= $fetch('/api/auth/refresh', { method: 'POST', credentials: 'include' })
    .then(() => true)
    .catch(() => false)
    .finally(() => setTimeout(() => { refreshing = null }, 0))
  return refreshing
}

function toError(status: number | undefined, data: any, retryAfter?: string | null): ApiError {
  const sent = data?.error
  let message: string = typeof sent?.message === 'string' ? sent.message : ''
  if (!message) {
    if (!status) message = 'Cannot reach the arcade. Check that it is running.'
    else if (status === 502 || status === 503) message = 'This game is not running right now. Try another game.'
    else if (status === 504) message = 'The game is slow to answer. Try again in a moment.'
    else message = 'Something went wrong. Try again.'
  }
  const failure = new Error(message) as ApiError
  failure.status = status
  failure.code = sent?.code
  failure.field = sent?.field
  if (retryAfter) failure.retryAfter = Number(retryAfter)
  return failure
}

export async function api<T = any>(path: string, options: Record<string, any> = {}, retry = true): Promise<T> {
  try {
    return await $fetch<T>(path, { credentials: 'include', ...options })
  } catch (error: any) {
    const status = error?.response?.status ?? error?.statusCode
    if (status === 401 && retry && !path.startsWith('/api/auth/')) {
      if (await refreshSession()) return api<T>(path, options, false)
      useState('me').value = null
    }
    throw toError(status, error?.data, error?.response?.headers?.get?.('retry-after'))
  }
}

export async function streamApi(path: string, body: unknown, onEvent: (event: any) => void, retry = true): Promise<void> {
  let response: Response
  try {
    response = await fetch(path, {
      method: 'POST', credentials: 'include', body: JSON.stringify(body),
      headers: { 'content-type': 'application/json', accept: 'application/x-ndjson' },
    })
  } catch {
    throw toError(undefined, null)
  }
  if (response.status === 401 && retry && await refreshSession()) return streamApi(path, body, onEvent, false)
  if (!response.ok || !response.body) {
    const data = await response.json().catch(() => null)
    throw toError(response.status, data, response.headers.get('retry-after'))
  }
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop() ?? ''
    for (const line of lines) if (line.trim()) onEvent(JSON.parse(line))
  }
  if (buffer.trim()) onEvent(JSON.parse(buffer))
}
