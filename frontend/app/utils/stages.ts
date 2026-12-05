import { Art, cachedUrl, paintFrames } from './pixel'
import { PALETTE } from './sprites'

export type KitchenPhase = 'idle' | 'fridge' | 'inspect' | 'sort' | 'cook' | 'review' | 'taste' | 'redo' | 'served' | 'refused' | 'failed'
export type QuizPhase = 'idle' | 'ready' | 'question' | 'locked' | 'timeup' | 'reveal' | 'finished'

export const STAGE_W = 320
export const STAGE_H = 180
export const KITCHEN_H = 140

function kitchen() {
  const a = new Art(STAGE_W, KITCHEN_H)
  a.each((x, y) => {
    if (y < 4) return '9'
    if (y >= 120) return ((x / 10 | 0) + (y / 10 | 0)) % 2 ? 'q' : '6'
    if (y >= 116) return '3'
    if (y >= 64 && y < 72) return x % 8 === 7 || y % 8 === 7 ? 'e' : 'p'
    return x % 8 === 7 || y % 8 === 7 ? 's' : '7'
  })
  a.rect(116, 14, 60, 4, '9').rect(120, 18, 52, 16, '8').rect(122, 34, 48, 3, '9').rect(140, 0, 12, 14, '8')
  a.rect(4, 44, 46, 3, '4').rect(8, 47, 2, 4, '3').rect(44, 47, 2, 4, '3')
  a.rect(184, 6, 132, 30, 'n').frame(184, 6, 132, 30, 'v')
  return a.rows()
}

function studio() {
  const a = new Art(STAGE_W, STAGE_H)
  a.each((x, y) => {
    if (y >= 150) return (y - 150) % 6 === 0 ? 'm' : 'v'
    if (x < 22 || x > 297) return (x % 6 < 3) ? 'q' : 'r'
    if (y < 6) return 'r'
    return (x % 10 === 5 && y % 10 === 5) ? 'm' : 'n'
  })
  a.rect(22, 146, 276, 4, 'l').rect(22, 6, 276, 2, 'j')
  for (let x = 30; x < 296; x += 22) a.rect(x, 8, 4, 3, 'x')
  return a.rows()
}

function audience() {
  const a = new Art(STAGE_W, 18)
  for (let i = 0; i < 24; i++) {
    const cx = 7 + i * 14 - (i % 2) * 3
    const cy = 6 + (i % 3 === 1 ? 1 : 0)
    const tone = i % 4 === 0 ? 'v' : '0'
    a.each((x, y) => ((x - cx) ** 2 + (y - cy) ** 2 <= 16 ? tone : null))
    a.rect(cx - 6, cy + 4, 13, 18 - cy - 4, tone)
  }
  return a.rows()
}

export function audienceUrl() {
  return cachedUrl('backdrop:audience', () => paintFrames([audience()], PALETTE, null))
}

export function backdropUrl(kind: 'kitchen' | 'studio') {
  return cachedUrl(`backdrop:${kind}`, () => paintFrames([kind === 'kitchen' ? kitchen() : studio()], PALETTE, null))
}
