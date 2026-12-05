import { Art, paintFrames } from './pixel'
import { PALETTE, spriteCanvas, spriteInfo } from './sprites'

export const TILE = 16
export const MAP = [
  '###########################',
  '#LLLLLLLL#HHHHHHH#KKKKKKKK#',
  '#wwwwwwww#ccccccc#ssssssss#',
  '#wwwwwwww#ccccccc#ssssssss#',
  '#wwwwwwwwDcccccccDssssssss#',
  '#wwwwwwww#ccccccc#ssssssss#',
  '#wwwwwwww#ccccccc#ssssssss#',
  '##########ccccccc##########',
  '#GGGGGGGG#ccccccc#BBBBBBBB#',
  '#gggggggg#ccccccc#bbbbbbbb#',
  '#gggggggg#ccccccc#bbbbbbbb#',
  '#ggggggggDcccccccDbbbbbbbb#',
  '#gggggggg#ccccccc#bbbbbbbb#',
  '#gggggggg#ccccccc#bbbbbbbb#',
  '###########################',
]
export const COLS = MAP[0]!.length
export const ROWS = MAP.length
const FLOORS = new Set(['w', 'c', 's', 'g', 'b', 'D'])
export const FLOOR_ROOM: Record<string, string> = { w: 'r1', s: 'r2', g: 'r3', b: 'r4' }

export type MansionTarget = { kind: 'suspect', id: string } | { kind: 'search', room: string } | { kind: 'files' }
export interface Thing {
  sprite: string
  x: number
  y: number
  dy?: number
  blocks?: [number, number][]
  target?: MansionTarget
  label?: string
}

export const THINGS: Thing[] = [
  { sprite: 'bookshelf', x: 1, y: 1, blocks: [[1, 2], [2, 2]] },
  { sprite: 'window', x: 4, y: 1 },
  { sprite: 'window', x: 5, y: 1 },
  { sprite: 'bookshelf', x: 7, y: 1, blocks: [[7, 2], [8, 2]] },
  { sprite: 'desk', x: 4, y: 3, blocks: [[4, 3], [5, 3]], target: { kind: 'search', room: 'r1' }, label: 'the desk' },
  { sprite: 'sideTable', x: 1, y: 6, blocks: [[1, 6]] },
  { sprite: 'copperPots', x: 19, y: 1 },
  { sprite: 'window', x: 23, y: 1 },
  { sprite: 'counter', x: 18, y: 2, blocks: [[18, 2], [19, 2]] },
  { sprite: 'stove', x: 20, y: 2, blocks: [[20, 2]], target: { kind: 'search', room: 'r2' }, label: 'the stove' },
  { sprite: 'sink', x: 21, y: 2, blocks: [[21, 2]] },
  { sprite: 'counter', x: 22, y: 2, blocks: [[22, 2], [23, 2]] },
  { sprite: 'icebox', x: 25, y: 1, blocks: [[25, 2]] },
  { sprite: 'sideTable', x: 21, y: 5, blocks: [[21, 5]] },
  { sprite: 'plantA', x: 1, y: 9, blocks: [[1, 9]] },
  { sprite: 'plantB', x: 2, y: 9, blocks: [[2, 9]] },
  { sprite: 'pottingBench', x: 4, y: 9, blocks: [[4, 9], [5, 9]], target: { kind: 'search', room: 'r3' }, label: 'the potting bench' },
  { sprite: 'foxglove', x: 7, y: 9, blocks: [[7, 9]] },
  { sprite: 'plantA', x: 8, y: 9, blocks: [[8, 9]] },
  { sprite: 'plantB', x: 1, y: 13, blocks: [[1, 13]] },
  { sprite: 'easel', x: 7, y: 11, dy: -8, blocks: [[7, 12]] },
  { sprite: 'cueRack', x: 19, y: 8 },
  { sprite: 'window', x: 23, y: 8 },
  { sprite: 'window', x: 24, y: 8 },
  { sprite: 'billiard', x: 20, y: 10, blocks: [[20, 10], [21, 10], [22, 10], [20, 11], [21, 11], [22, 11]], target: { kind: 'search', room: 'r4' }, label: 'the billiard table' },
  { sprite: 'sideTable', x: 25, y: 9, blocks: [[25, 9]] },
  { sprite: 'clock', x: 10, y: 1, blocks: [[10, 2]] },
  { sprite: 'window', x: 12, y: 1 },
  { sprite: 'window', x: 13, y: 1 },
  { sprite: 'stairs', x: 15, y: 1, blocks: [[15, 2], [16, 2]] },
  { sprite: 'rug', x: 11, y: 8 },
  { sprite: 'filesDesk', x: 11, y: 5, blocks: [[11, 5], [12, 5]], target: { kind: 'files' }, label: 'the case files' },
  { sprite: 'piano', x: 14, y: 10, blocks: [[14, 10], [15, 10]] },
  { sprite: 'plantA', x: 10, y: 13, blocks: [[10, 13]] },
  { sprite: 'plantB', x: 16, y: 13, blocks: [[16, 13]] },
  { sprite: 'frontDoor', x: 13, y: 14 },
]

export const SUSPECT_SPOTS: Record<string, [number, number]> = { s1: [13, 10], s2: [24, 12], s3: [14, 3], s4: [23, 4], s5: [6, 12] }
const SPARE_SPOTS: [number, number][] = [[10, 9], [16, 6], [10, 11], [16, 8]]
export const SERGEANT: [number, number] = [12, 4]
export const START: [number, number] = [13, 12]

export function suspectSpot(id: string, index: number): [number, number] {
  return SUSPECT_SPOTS[id] ?? SPARE_SPOTS[index % SPARE_SPOTS.length]!
}

export function floorAt(x: number, y: number) {
  return MAP[y]?.[x] ?? '#'
}

const BLOCKED = new Set(THINGS.flatMap(thing => (thing.blocks ?? []).map(([x, y]) => `${x},${y}`)))
export function walkable(x: number, y: number, occupied: Set<string>) {
  return FLOORS.has(floorAt(x, y)) && !BLOCKED.has(`${x},${y}`) && !occupied.has(`${x},${y}`)
}

export function cellsOf(target: MansionTarget, suspects: Record<string, [number, number]>): [number, number][] {
  if (target.kind === 'suspect') return suspects[target.id] ? [suspects[target.id]!] : []
  if (target.kind === 'files') return [...(THINGS.find(t => t.target?.kind === 'files')?.blocks ?? []), SERGEANT]
  return THINGS.find(t => t.target?.kind === 'search' && t.target.room === target.room)?.blocks ?? []
}

export const NEIGHBOURS: [number, number][] = [[0, -1], [1, 0], [0, 1], [-1, 0]]

export function findPath(start: [number, number], goals: Set<string>, occupied: Set<string>) {
  const key = (x: number, y: number) => `${x},${y}`
  if (goals.has(key(...start))) return []
  const came = new Map<string, string | null>([[key(...start), null]])
  const queue: [number, number][] = [start]
  while (queue.length) {
    const [x, y] = queue.shift()!
    for (const [dx, dy] of NEIGHBOURS) {
      const nx = x + dx
      const ny = y + dy
      const next = key(nx, ny)
      if (came.has(next) || !walkable(nx, ny, occupied)) continue
      came.set(next, key(x, y))
      if (goals.has(next)) {
        const path: [number, number][] = []
        for (let at: string | null = next; at && at !== key(...start); at = came.get(at) ?? null) {
          const [px, py] = at.split(',').map(Number) as [number, number]
          path.unshift([px, py])
        }
        return path
      }
      queue.push([nx, ny])
    }
  }
  return null
}

function tileRows(kind: string, variant: number) {
  const a = new Art(TILE, TILE)
  switch (kind) {
    case 'w': return a.each((x, y) => (y % 4 === 3 || (x + (y >> 2) * 5 + variant * 3) % 16 === 0 ? '2' : (x * 7 + y * 3) % 13 === 0 ? '4' : '3')).rows()
    case 'c': return a.each((x, y) => ((Math.abs((x % 8) - 3.5) + Math.abs((y % 8) - 3.5)) === 3 ? 'r' : 'q')).rows()
    case 's': return a.each((x, y) => (((x >> 3) + (y >> 3)) % 2 ? '7' : '9')).rows()
    case 'g': return a.each((x, y) => (((x >> 2) + (y >> 2)) % 2 ? 'p' : 'e')).rows()
    case 'b': return a.each((x, y) => (y % 4 === 3 || (x + (y >> 2) * 7) % 16 === 0 ? '1' : '2')).rows()
    case 'D': return a.each((x, y) => (y === 0 || y === 15 ? 'v' : (Math.abs((x % 8) - 3.5) + Math.abs((y % 8) - 3.5)) === 3 ? 'r' : 'q')).rows()
    case 'L': return a.each((x, y) => (y === 0 ? '2' : y >= 11 ? (y === 11 ? '4' : '2') : (x + y) % 6 === 0 || (x - y + 16) % 6 === 0 ? 'r' : 'q')).rows()
    case 'H': return a.each((x, y) => (y === 0 ? '4' : y >= 11 ? (y === 11 ? '4' : '3') : x % 4 < 2 ? '6' : 't')).rows()
    case 'K': return a.each((x, y) => (y >= 13 ? '9' : x % 4 === 3 || y % 4 === 3 ? 's' : '7')).rows()
    case 'G': return a.each((x, y) => (y >= 14 ? '6' : x % 8 === 0 || y === 0 || y === 7 ? '7' : (x * 5 + y * 3 + variant) % 17 === 0 ? 'w' : 'd')).rows()
    case 'B': return a.each((x, y) => (y === 0 ? '2' : y >= 11 ? (y === 11 ? '3' : '2') : x % 6 === 0 ? 'p' : 'e')).rows()
    default: return a.each((x, y) => (y === 0 ? 'm' : 'v')).rows()
  }
}

let mapUrl = ''
export function mansionImage() {
  if (mapUrl) return mapUrl
  const canvas = document.createElement('canvas')
  canvas.width = COLS * TILE
  canvas.height = ROWS * TILE
  const ctx = canvas.getContext('2d')!
  const tiles = new Map<string, HTMLCanvasElement>()
  MAP.forEach((row, y) => [...row].forEach((kind, x) => {
    const variant = (x * 3 + y) % 2
    const name = `${kind}${variant}`
    if (!tiles.has(name)) tiles.set(name, paintFrames([tileRows(kind, variant)], PALETTE, null))
    ctx.drawImage(tiles.get(name)!, x * TILE, y * TILE)
  }))
  ctx.fillStyle = 'rgba(20, 12, 28, .35)'
  MAP.forEach((row, y) => [...row].forEach((kind, x) => {
    if (FLOORS.has(kind) && kind !== 'D' && !FLOORS.has(floorAt(x, y - 1))) ctx.fillRect(x * TILE, y * TILE, TILE, 3)
  }))
  for (const thing of [...THINGS].sort((a, b) => a.y - b.y)) {
    const art = spriteCanvas(thing.sprite)
    if (art) ctx.drawImage(art, thing.x * TILE, thing.y * TILE + (thing.dy ?? 0))
  }
  mapUrl = canvas.toDataURL('image/png')
  return mapUrl
}

export function spriteBox(thing: Thing) {
  const art = spriteInfo(thing.sprite)
  return { left: thing.x * TILE, top: thing.y * TILE + (thing.dy ?? 0), width: art?.w ?? TILE, height: art?.h ?? TILE }
}
