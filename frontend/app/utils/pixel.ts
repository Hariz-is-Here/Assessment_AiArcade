export type Palette = Record<string, string>
export const OUTLINE = '#140c1c'

export class Art {
  grid: string[][]
  constructor(public w: number, public h: number, fill = '.') {
    this.grid = Array.from({ length: h }, () => Array.from({ length: w }, () => fill))
  }

  px(x: number, y: number, c: string) {
    if (x >= 0 && y >= 0 && x < this.w && y < this.h) this.grid[y]![x] = c
    return this
  }

  rect(x: number, y: number, w: number, h: number, c: string) {
    for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) this.px(i, j, c)
    return this
  }

  frame(x: number, y: number, w: number, h: number, c: string) {
    this.rect(x, y, w, 1, c).rect(x, y + h - 1, w, 1, c).rect(x, y, 1, h, c).rect(x + w - 1, y, 1, h, c)
    return this
  }

  each(fn: (x: number, y: number) => string | null) {
    for (let y = 0; y < this.h; y++) for (let x = 0; x < this.w; x++) {
      const c = fn(x, y)
      if (c) this.px(x, y, c)
    }
    return this
  }

  stamp(rows: string[], x: number, y: number) {
    rows.forEach((row, j) => [...row].forEach((c, i) => { if (c !== '.' && c !== '-') this.px(x + i, y + j, c) }))
    return this
  }

  rows() {
    return this.grid.map(row => row.join(''))
  }
}

export function seeded(seed: number) {
  let value = seed
  return () => {
    value = (value * 1103515245 + 12345) & 0x7fffffff
    return value / 0x7fffffff
  }
}

export function shade(hex: string, amount: number) {
  const n = Number.parseInt(hex.slice(1), 16)
  const mix = (v: number) => Math.max(0, Math.min(255, Math.round(amount < 0 ? v * (1 + amount) : v + (255 - v) * amount)))
  const r = mix((n >> 16) & 255)
  const g = mix((n >> 8) & 255)
  const b = mix(n & 255)
  return `#${((1 << 24) | (r << 16) | (g << 8) | b).toString(16).slice(1)}`
}

export function paintFrames(frames: string[][], palette: Palette, outline: string | null = OUTLINE) {
  const h = frames[0]!.length
  const w = frames[0]![0]!.length
  const canvas = document.createElement('canvas')
  canvas.width = w * frames.length
  canvas.height = h
  const ctx = canvas.getContext('2d')!
  frames.forEach((rows, f) => {
    const filled = (x: number, y: number) => y >= 0 && y < h && x >= 0 && x < w && palette[rows[y]![x]!] !== undefined
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const colour = palette[rows[y]![x]!]
        if (colour) ctx.fillStyle = colour
        else if (outline && (filled(x - 1, y) || filled(x + 1, y) || filled(x, y - 1) || filled(x, y + 1))) ctx.fillStyle = outline
        else continue
        ctx.fillRect(f * w + x, y, 1, 1)
      }
    }
  })
  return canvas
}

const urls = new Map<string, string>()
export function cachedUrl(key: string, make: () => HTMLCanvasElement) {
  let url = urls.get(key)
  if (!url) {
    url = make().toDataURL('image/png')
    urls.set(key, url)
  }
  return url
}
