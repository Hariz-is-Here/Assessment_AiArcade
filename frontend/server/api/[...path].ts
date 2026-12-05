import { isIP } from 'node:net'

const ID = '[A-Za-z0-9_-]{8,64}'
const ALLOWED: [string, RegExp][] = [
  ['GET', /^\/api\/(health|config|me)$/],
  ['POST', /^\/api\/auth\/(register|login|logout|logout-all|refresh|forgot|reset)$/],
  ['POST', /^\/api\/account\/(password|username|delete)$/],
  ['GET', /^\/api\/leaderboard\/(mystery|kitchen|quiz)$/],
  ['GET', new RegExp(`^/api/games/mystery/(case|games/latest|games/${ID})$`)],
  ['POST', new RegExp(`^/api/games/mystery/(games|games/${ID}/(ask|search|files|accuse|confirm))$`)],
  ['GET', new RegExp(`^/api/games/kitchen/(options|orders/current|orders/${ID})$`)],
  ['POST', /^\/api\/games\/kitchen\/orders$/],
  ['GET', new RegExp(`^/api/games/quiz/(topics|games/latest|games/${ID})$`)],
  ['POST', new RegExp(`^/api/games/quiz/(games|games/${ID}/(round|answer))$`)],
]
const LOOPBACK = new Set(['127.0.0.1', '::1', '::ffff:127.0.0.1'])

function clientAddress(event: any) {
  const socket = event.node.req.socket?.remoteAddress ?? ''
  if (LOOPBACK.has(socket)) {
    const forwarded = String(getRequestHeader(event, 'x-forwarded-for') ?? '').split(',').map(part => part.trim()).filter(Boolean)
    const last = forwarded.at(-1)
    if (last && isIP(last)) return last
  }
  return socket
}

export default defineEventHandler(async (event) => {
  const url = getRequestURL(event)
  const method = event.method
  const sendError = (status: number, code: string, message: string) => {
    setResponseStatus(event, status)
    setResponseHeader(event, 'cache-control', 'no-store')
    return { error: { code, message } }
  }
  if (url.search) return sendError(400, 'bad_request', 'Addresses with ? are not used here. Send data in the body.')
  if (!ALLOWED.some(([allowedMethod, pattern]) => allowedMethod === method && pattern.test(url.pathname))) {
    return sendError(404, 'not_found', 'There is nothing here.')
  }
  const config = useRuntimeConfig(event)
  return proxyRequest(event, `${config.gatewayUrl}${url.pathname}`, {
    headers: { 'x-forwarded-for': clientAddress(event), 'x-proxy-secret': config.proxySecret || '', 'x-internal-secret': '', 'x-player-id': '' },
  }).catch(() => sendError(503, 'gateway_offline', 'The arcade server is not running. Start it and try again.'))
})
