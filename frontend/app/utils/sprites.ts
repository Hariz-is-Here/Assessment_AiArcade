import { Art, cachedUrl, paintFrames, seeded, shade, type Palette } from './pixel'

export const PALETTE: Palette = {
  '0': '#140c1c', '1': '#2a1d14', '2': '#5a3418', '3': '#7a4b2a', '4': '#a0642e', '5': '#c58f5b', '6': '#f5e6c8',
  '7': '#f7f4ff', '8': '#8a8fa6', '9': '#4a4e69', 'a': '#c8743a', 'b': '#3b6fd4', 'c': '#4fe0ff', 'd': '#223061',
  'e': '#1f7a4a', 'f': '#3fae5a', 'g': '#8fe06a', 'h': '#d04648', 'i': '#ff4f8b', 'j': '#ffd23f', 'k': '#b18cff',
  'l': '#6b3fa0', 'm': '#3d2a5c', 'n': '#1b1535', 'o': '#ff8a3d', 'p': '#2d8f85', 'q': '#8a2b3a', 'r': '#5c1f2a',
  's': '#b8b2c8', 't': '#e6dcc0', 'u': '#6b6b78', 'v': '#30283f', 'w': '#9fd8ff', 'x': '#e0b030',
}

const BODY = [
  '................',
  '................',
  '................',
  '................',
  '.....hhhhhh.....',
  '....hhhhhhhh....',
  '...hhhhhhhhhh...',
  '...hssssssssh...',
  '...ssessssess...',
  '...ssssssssss...',
  '....sssmmsss....',
  '......ssss......',
  '...ttttaatttt...',
  '..tttttaattttt..',
  '..tttttaattttt..',
  '..sttttaatttts..',
  '...uuuuuuuuuu...',
  '....ppp..ppp....',
  '....ppp..ppp....',
  '....kkk..kkk....',
]
const WALK: Record<number, string> = { 18: '...ppp....ppp...', 19: '...kkk....kkk...' }

type Overlay = Record<number, string>
const HAIR: Record<string, Overlay> = {
  short: {},
  slick: { 5: '------HH--------' },
  long: { 6: '--hhhhhhhhhhhh--', 7: '--hh--------hh--', 8: '--h----------h--', 9: '--h----------h--', 10: '--hh--------hh--', 11: '---hh------hh---', 12: '--h----------h--' },
  bob: { 5: '-----HH---------', 6: '--hhhhhhhhhhhh--', 7: '--hhhhhhsssshh--', 8: '--h----------h--', 9: '--hh--------hh--', 10: '--hh--------hh--' },
  bun: { 2: '------hhhh------', 3: '-----hhhhhh-----' },
  tudung: { 6: '--hhhhhhhhhhhh--', 7: '--hhsssssssshh--', 8: '--hh--------hh--', 9: '--hh--------hh--', 10: '--hh--------hh--', 11: '---hhh----hhh---', 12: '--hhhhhHhhhhhh--', 13: '--hhh------hhh--' },
  bald: { 4: '.....ssssss.....', 5: '....ssssssss....', 6: '...hssssssssh...' },
  ponytail: { 5: '----hhhhhhhhhh--', 6: '---hhhhhhhhhhhh-', 7: '---h--------hhh-', 8: '-------------hh-', 9: '--------------h-' },
  spiky: { 2: '-----h--H--h----', 3: '----hhHHhhHHh---', 4: '---hhhhhhhhhhh--' },
}
const HATS: Record<string, Overlay> = {
  fedora: { 3: '-----cccccc-----', 4: '----cccccccc----', 5: '----bbbbbbbb----', 6: '--cccccccccccc--' },
  songkok: { 3: '----bbbbbbbb----', 4: '----cccccccc----', 5: '----cccccccc----' },
  toque: { 0: '-----wwwwww-----', 1: '----wwwwwwww----', 2: '----wwwwwwww----', 3: '----wWwwwWww----', 4: '----wwwwwwww----', 5: '----WWWWWWWW----' },
  cap: { 4: '-----cccccc-----', 5: '----cccbcccc----', 6: '---cccccccccccc-' },
  beret: { 3: '-------c--------', 4: '----cccccccc----', 5: '---cccccccccc---', 6: '---cccccccccc---' },
}
const EXTRAS: Record<string, Overlay> = {
  glasses: { 8: '----geggggeg----' },
  monocle: { 8: '---------geg----', 9: '-----------y----', 10: '-----------y----' },
  mustache: { 9: '------hhhh------' },
  stethoscope: { 12: '----y------y----', 13: '----y------y----', 14: '-----y----y-----', 15: '------yyyy------' },
  clipboard: { 13: '-------------qq-', 14: '-------------QQ-', 15: '-------------qq-' },
  paint: { 13: '----x------z----', 15: '-------x--------' },
  skirt: { 16: '---uuuuuuuuuu---', 17: '---pppppppppp---', 18: '---pppppppppp---', 19: '----kk....kk----' },
  badge: { 13: '----a-----------' },
}

export interface Look {
  skin: string, hair: string, top: string, accent: string, pants: string, shoes: string
  hi?: string, hem?: string, hairStyle?: string, hat?: string, hatColor?: string, band?: string
  extras?: string[], colours?: Palette
}

function overlay(rows: string[], layer: Overlay) {
  return rows.map((row, y) => {
    const top = layer[y]
    if (!top) return row
    return [...row].map((c, x) => (top[x] && top[x] !== '-' ? top[x] : c)).join('')
  })
}

function personFrames(look: Look) {
  const walk = BODY.map((row, y) => WALK[y] ?? row)
  const talk = BODY.map((row, y) => (y === 10 ? row.replace('mm', 'rr') : row))
  const layers = [HAIR[look.hairStyle ?? 'short'] ?? {}, ...(look.extras ?? []).map(name => EXTRAS[name] ?? {}), look.hat ? HATS[look.hat] ?? {} : {}]
  return [BODY, walk, talk].map(frame => layers.reduce(overlay, frame))
}

function personPalette(look: Look): Palette {
  return {
    h: look.hair, H: look.hi ?? shade(look.hair, 0.35), s: look.skin, e: '#140c1c', m: shade(look.skin, -0.18), r: '#6a1e2e',
    t: look.top, a: look.accent, u: look.hem ?? shade(look.top, -0.25), p: look.pants, k: look.shoes,
    c: look.hatColor ?? '#5a3d2b', b: look.band ?? '#22182a', w: '#ffffff', W: '#c9c4dc',
    g: '#140c1c', y: '#8a8fa6', q: '#a0642e', Q: '#f7f4ff', x: '#ff4f8b', z: '#ffd23f',
    ...look.colours,
  }
}

export const LOOKS: Record<string, Look> = {
  detective: { skin: '#e0b083', hair: '#3a2618', top: '#b8864f', accent: '#7a5232', pants: '#3b3555', shoes: '#22182a', hat: 'fedora', hatColor: '#5a3d2b', band: '#22182a' },
  s1: { skin: '#d9a37a', hair: '#8e6bd6', hi: '#ffd23f', top: '#6b3fa0', accent: '#ffd23f', hem: '#55308a', pants: '#6b3fa0', shoes: '#2a1a3a', hairStyle: 'tudung', extras: ['skirt'] },
  s2: { skin: '#f0c8a0', hair: '#1d1a1f', hi: '#5a5468', top: '#3a3f58', accent: '#d04648', hem: '#2c3045', pants: '#2c3045', shoes: '#14101a', hairStyle: 'slick' },
  s3: { skin: '#a8714a', hair: '#1a1212', top: '#f2f2f7', accent: '#2d8f85', hem: '#d8d8e6', pants: '#2d8f85', shoes: '#2a2a3a', hairStyle: 'bun', extras: ['stethoscope'] },
  s4: { skin: '#c68a5c', hair: '#8a8a96', top: '#1d1b26', accent: '#f7f4ff', hem: '#14121c', pants: '#1d1b26', shoes: '#0e0c14', hat: 'songkok', hatColor: '#16141c', band: '#3a3846', extras: ['mustache'] },
  s5: { skin: '#e8b48e', hair: '#2a1830', hi: '#ff4f8b', top: '#2d8f85', accent: '#ffd23f', pants: '#3b6fd4', shoes: '#f7f4ff', hairStyle: 'bob', extras: ['paint'] },
  sergeant: { skin: '#b07a52', hair: '#141018', top: '#223061', accent: '#ffd23f', hem: '#1a2550', pants: '#1a2550', shoes: '#0e0c14', hat: 'cap', hatColor: '#223061', band: '#ffd23f', extras: ['badge'] },
  inspector: { skin: '#a8714a', hair: '#141018', top: '#ff8a3d', accent: '#ffd23f', hem: '#c9652a', pants: '#3b4466', shoes: '#22182a', hat: 'cap', hatColor: '#3b4466', band: '#ffd23f', extras: ['clipboard'] },
  chef: { skin: '#f0c8a0', hair: '#2a1a12', top: '#f7f4ff', accent: '#d04648', hem: '#e0dcec', pants: '#2a2a3a', shoes: '#14101a', hat: 'toque' },
  nutritionist: { skin: '#d9a37a', hair: '#5a2e1a', top: '#8fe06a', accent: '#3fae5a', hem: '#6fc04a', pants: '#3fae5a', shoes: '#f7f4ff', hairStyle: 'ponytail', extras: ['clipboard'] },
  critic: { skin: '#f2d0b0', hair: '#c9c4dc', top: '#1d1b26', accent: '#1d1b26', hem: '#14121c', pants: '#3a3550', shoes: '#0e0c14', hat: 'beret', hatColor: '#d04648', extras: ['monocle'], colours: { g: '#ffd23f', y: '#ffd23f' } },
  host: { skin: '#c68a5c', hair: '#141018', hi: '#5a5468', top: '#ff4f8b', accent: '#ffd23f', hem: '#c93a6f', pants: '#1d1b26', shoes: '#0e0c14', hairStyle: 'slick' },
  you: { skin: '#e0b083', hair: '#2a1a12', top: '#8e6bd6', accent: '#ffd23f', pants: '#223061', shoes: '#f7f4ff' },
  rookie: { skin: '#f0c8a0', hair: '#5a2e1a', top: '#4fe0ff', accent: '#f7f4ff', hem: '#2fb8d6', pants: '#3b3555', shoes: '#ff4f8b', hairStyle: 'ponytail' },
  professor: { skin: '#f2d0b0', hair: '#c9c4dc', top: '#7a4b2a', accent: '#f5e6c8', hem: '#5a3418', pants: '#4a4e69', shoes: '#22182a', hairStyle: 'bald', extras: ['glasses', 'mustache'], colours: { g: '#ffd23f' } },
  joker: { skin: '#c68a5c', hair: '#8fe06a', hi: '#ff4f8b', top: '#ffd23f', accent: '#ff4f8b', hem: '#e0b030', pants: '#8e6bd6', shoes: '#d04648', hairStyle: 'spiky' },
}

function bookshelf() {
  const a = new Art(32, 32).rect(0, 0, 32, 32, '2').rect(2, 2, 28, 28, '1')
  const random = seeded(7)
  const colours = ['h', 'b', 'f', 'j', 'k', 'o', 'p', '6', 'q', 'e']
  for (const [top, shelf] of [[2, 9], [11, 19], [21, 29]] as const) {
    a.rect(2, shelf, 28, 2, '3')
    for (let x = 2; x < 30;) {
      const width = random() > 0.6 ? 2 : 1
      const height = 4 + Math.floor(random() * 3)
      if (random() > 0.12) a.rect(x, top + (shelf - top) - height, width, height, colours[Math.floor(random() * colours.length)]!)
      x += width
    }
  }
  return a.rows()
}

function windowPane() {
  const a = new Art(16, 16).rect(2, 1, 12, 12, '7').rect(3, 2, 10, 10, 'n').rect(7, 2, 2, 10, '7').rect(3, 6, 10, 1, '7')
  for (const [x, y] of [[4, 3], [5, 4], [10, 3], [11, 4], [4, 8], [11, 9], [9, 10]]) a.px(x!, y!, 'b')
  return a.rect(1, 12, 14, 2, '4').rows()
}

function desk() {
  const a = new Art(32, 16).rect(0, 6, 32, 3, '4').rect(0, 9, 32, 1, '3').rect(1, 10, 30, 6, '2')
  a.frame(3, 11, 10, 4, '3').frame(19, 11, 10, 4, '3').rect(7, 12, 2, 1, 'j').rect(23, 12, 2, 1, 'j')
  a.rect(2, 0, 5, 1, 'f').rect(1, 1, 7, 2, 'f').px(4, 3, 'j').rect(4, 3, 1, 3, '8').rect(3, 5, 3, 1, '8')
  a.rect(11, 3, 8, 3, '6').rect(15, 3, 1, 3, '3').px(13, 4, 'h').px(17, 4, 'h')
  return a.rect(22, 4, 4, 2, '7').px(26, 4, '7').rect(20, 6, 3, 1, '5').px(19, 7, '5').rows()
}

function clock() {
  const a = new Art(16, 32).rect(3, 2, 10, 30, '2').rect(2, 0, 12, 3, '3').rect(5, 4, 6, 6, '6')
  a.px(5, 4, '2').px(10, 4, '2').px(5, 9, '2').px(10, 9, '2').rect(8, 5, 1, 3, '0').px(9, 7, '0')
  return a.rect(6, 12, 4, 13, '1').rect(7, 13, 2, 8, '8').rect(6, 20, 4, 3, 'j').rect(2, 28, 12, 4, '3').rows()
}

function stairs() {
  const a = new Art(32, 32)
  for (let i = 0; i < 8; i++) a.rect(0, i * 4, 32, 4, i % 2 ? '4' : '3').rect(0, i * 4 + 3, 32, 1, '2')
  a.rect(10, 0, 12, 32, 'h')
  for (let i = 0; i < 8; i++) a.rect(10, i * 4 + 3, 12, 1, 'q')
  return a.rect(0, 0, 3, 32, '2').rect(29, 0, 3, 32, '2').rect(0, 0, 32, 1, '1').rows()
}

function piano() {
  const a = new Art(32, 16).rect(0, 0, 32, 10, '0').rect(1, 1, 30, 1, 'v').rect(12, 2, 8, 5, '6')
  a.px(14, 3, '0').px(16, 4, '0').px(18, 3, '0').rect(1, 10, 30, 3, '7')
  for (let x = 2; x < 30; x += 4) if (x % 12 !== 10) a.rect(x + 1, 10, 2, 2, '0')
  return a.rect(2, 13, 2, 3, '0').rect(28, 13, 2, 3, '0').px(27, 3, 'j').rect(27, 4, 1, 3, '7').rows()
}

function filesDesk() {
  const a = new Art(32, 16).rect(0, 6, 32, 3, '3').rect(1, 9, 30, 7, '2').frame(10, 10, 12, 4, '3')
  a.rect(3, 2, 7, 4, '7').rect(3, 3, 7, 1, 's').rect(4, 1, 6, 1, '7')
  a.rect(13, 3, 7, 3, 'j').rect(13, 2, 3, 1, 'j').rect(14, 4, 5, 1, 'x')
  return a.rect(22, 0, 8, 6, 'u').rect(24, 2, 4, 2, '6').rows()
}

function stove() {
  const a = new Art(16, 16).rect(1, 5, 14, 11, '9').rect(0, 4, 16, 2, '0').rect(3, 9, 10, 6, '0').rect(5, 10, 6, 3, 'v')
  a.rect(4, 7, 8, 1, '8').rect(4, 0, 7, 4, 'a').rect(6, 0, 3, 1, 'o').px(11, 2, 'a').px(12, 1, 'a')
  return a.rows()
}

function counter() {
  const a = new Art(32, 16).rect(0, 4, 32, 3, 's').rect(0, 7, 32, 9, '4').frame(1, 8, 14, 7, '3').frame(17, 8, 14, 7, '3')
  return a.rect(7, 10, 2, 1, 'j').rect(23, 10, 2, 1, 'j').rect(4, 2, 8, 2, '5').rect(20, 0, 3, 4, 'w').rect(25, 1, 3, 3, 'o').rows()
}

function sink() {
  const a = new Art(16, 16).rect(0, 4, 16, 3, 's').rect(0, 7, 16, 9, '4').frame(1, 8, 14, 7, '3').rect(3, 4, 10, 2, '8')
  return a.rect(5, 4, 4, 1, 'c').rect(7, 1, 2, 3, '8').rect(7, 1, 4, 1, '8').rows()
}

function icebox() {
  const a = new Art(16, 32).rect(1, 0, 14, 32, '7').rect(13, 0, 2, 32, 's').rect(1, 15, 14, 1, 's')
  return a.rect(10, 5, 2, 6, '8').rect(10, 19, 2, 8, '8').rows()
}

function copperPots() {
  const a = new Art(32, 16).rect(1, 2, 30, 1, '8')
  for (const x of [3, 12, 22]) a.px(x + 3, 3, '8').px(x + 3, 4, '8').rect(x, 5, 7, 6, 'a').rect(x - 1, 5, 9, 1, 'o').px(x + 1, 7, 'o')
  return a.rows()
}

function plant(seed: number) {
  const a = new Art(16, 16).rect(4, 11, 8, 5, 'o').rect(3, 10, 10, 2, 'a')
  const random = seeded(seed)
  for (let i = 0; i < 26; i++) {
    const x = 3 + Math.floor(random() * 10)
    const y = 1 + Math.floor(random() * 9)
    a.px(x, y, random() > 0.5 ? 'f' : 'g')
  }
  return a.rect(7, 4, 2, 6, 'f').rows()
}

function foxglove() {
  const a = new Art(16, 16).rect(4, 11, 8, 5, 'o').rect(3, 10, 10, 2, 'a').rect(7, 1, 1, 9, 'f')
  for (const y of [1, 3, 5, 7]) a.rect(5, y, 2, 2, 'k').rect(8, y + 1, 2, 2, 'l')
  return a.rect(4, 8, 3, 2, 'g').rect(9, 8, 3, 2, 'f').rows()
}

function pottingBench() {
  const a = new Art(32, 16).rect(0, 6, 32, 2, '4').rect(2, 8, 2, 8, '3').rect(28, 8, 2, 8, '3').rect(2, 12, 28, 1, '3')
  a.rect(3, 3, 4, 3, 'o').px(4, 2, 'f').px(5, 1, 'g').rect(26, 3, 4, 3, 'o').px(27, 2, 'k').px(28, 1, 'f')
  for (const [x, y] of [[14, 2], [15, 3], [16, 4], [17, 5], [18, 2], [17, 3], [15, 4], [14, 5]]) a.px(x!, y!, '8')
  return a.px(21, 5, 'k').px(22, 4, 'f').px(23, 5, 'l').px(20, 4, 'g').rows()
}

function easel() {
  const a = new Art(16, 24).rect(3, 10, 1, 14, '4').rect(12, 10, 1, 14, '4').rect(7, 6, 2, 18, '3').rect(2, 1, 12, 10, '7')
  a.rect(3, 2, 10, 8, 'd').rect(3, 7, 10, 3, 'm')
  for (const [x, y] of [[9, 2], [8, 3], [9, 4], [8, 5], [7, 6]]) a.px(x!, y!, 'j')
  return a.rect(1, 11, 14, 1, '3').rows()
}

function billiardTable() {
  const a = new Art(48, 32).rect(0, 0, 48, 32, '2').rect(2, 2, 44, 28, '3').rect(4, 4, 40, 24, 'e')
  for (const [x, y] of [[2, 2], [43, 2], [2, 27], [43, 27]]) a.rect(x!, y!, 3, 3, '0')
  a.rect(22, 2, 4, 2, '0').rect(22, 28, 4, 2, '0')
  for (const [x, y, c] of [[30, 12, 'h'], [33, 14, 'j'], [30, 16, 'b'], [33, 10, 'k'], [12, 15, '7']] as const) a.rect(x, y, 2, 2, c)
  return a.rect(8, 21, 24, 1, '5').px(32, 21, '7').rows()
}

function sideTable() {
  return new Art(16, 16).rect(2, 6, 12, 3, '2').rect(7, 9, 2, 7, '1').rect(6, 1, 4, 5, '6').rect(6, 3, 4, 3, 'o').rows()
}

function cueRack() {
  const a = new Art(16, 16).rect(1, 2, 14, 3, '2').rect(1, 12, 14, 2, '2')
  for (const x of [3, 6, 9, 12]) a.rect(x, 1, 1, 13, '5').px(x, 1, '7')
  return a.rows()
}

function rug() {
  const a = new Art(48, 32).rect(0, 0, 48, 32, 'l').frame(2, 2, 44, 28, 'j').rect(4, 4, 40, 24, 'q')
  a.each((x, y) => (Math.abs(x - 24) / 2 + Math.abs(y - 16) < 9 && Math.abs(x - 24) / 2 + Math.abs(y - 16) > 6 ? 'j' : null))
  return a.rect(23, 15, 2, 2, 'k').rows()
}

function frontDoor() {
  return new Art(16, 16).rect(2, 0, 12, 16, '2').frame(4, 2, 8, 5, '3').frame(4, 9, 8, 5, '3').px(11, 8, 'j').rows()
}

function marker() {
  return new Art(8, 10).rect(2, 0, 4, 2, 'j').rect(1, 2, 6, 6, 'j').rect(0, 8, 8, 2, 'x').rect(3, 3, 2, 3, '0').rows()
}

function bigFridge(open: boolean) {
  const a = new Art(40, 64)
  if (open) {
    a.rect(0, 0, 40, 64, 's').rect(3, 3, 34, 58, '7').rect(3, 3, 34, 3, 'j').rect(3, 22, 34, 2, '8').rect(3, 42, 34, 2, '8')
    return a.rect(3, 60, 34, 1, '8').rows()
  }
  a.rect(0, 0, 40, 64, '7').rect(35, 0, 5, 64, 's').rect(0, 22, 40, 1, '8').rect(31, 6, 3, 12, '8').rect(31, 28, 3, 22, '8')
  return a.rect(8, 8, 4, 4, 'h').rect(15, 30, 5, 4, 'j').rect(9, 40, 4, 5, 'b').rect(3, 62, 5, 2, '0').rect(32, 62, 5, 2, '0').rows()
}

function inspectTable() {
  const a = new Art(36, 16).rect(0, 2, 36, 3, '5').rect(0, 5, 36, 11, '4')
  for (const x of [6, 14, 22, 30]) a.rect(x, 5, 1, 11, '3')
  return a.rect(26, 0, 6, 3, '8').rows()
}

function kitchenStove() {
  const a = new Art(44, 26).rect(0, 4, 44, 22, '9').rect(0, 2, 44, 3, '0').rect(6, 10, 32, 12, '0').rect(8, 12, 28, 8, 'v')
  for (const x of [6, 14, 22, 30, 36]) a.rect(x, 6, 3, 2, '8')
  return a.rows()
}

function pot() {
  return new Art(20, 14).rect(2, 3, 16, 11, '8').rect(0, 2, 20, 2, 's').rect(0, 5, 2, 2, '0').rect(18, 5, 2, 2, '0').rect(3, 4, 14, 1, '9').rows()
}

function plate() {
  return new Art(18, 6).rect(2, 2, 14, 3, '7').rect(4, 1, 10, 1, '7').rect(4, 5, 10, 1, 's').rows()
}

function dish() {
  return new Art(12, 7).rect(2, 2, 8, 5, 'o').rect(3, 1, 6, 1, 'o').px(4, 2, 'x').px(7, 3, 'x').px(5, 0, 'f').px(6, 0, 'g').px(8, 1, 'h').rows()
}

function bin() {
  return new Art(16, 20).rect(2, 5, 12, 15, '8').rect(1, 3, 14, 3, '9').rect(6, 1, 4, 2, '9').rect(4, 8, 1, 10, '9').rect(8, 8, 1, 10, '9').rect(11, 8, 1, 10, '9').rows()
}

function nutritionDesk() {
  const a = new Art(28, 18).rect(0, 4, 28, 3, '4').rect(2, 7, 2, 11, '3').rect(24, 7, 2, 11, '3')
  return a.rect(3, 0, 5, 4, 'h').px(5, 0, 'f').rect(14, 1, 10, 3, 'b').rect(14, 2, 10, 1, '7').rows()
}

function judgeTable() {
  const a = new Art(64, 22).rect(0, 2, 64, 3, 's').rect(0, 5, 64, 17, '7')
  return a.each((x, y) => (y >= 5 && ((x >> 2) + (y >> 2)) % 2 === 0 ? 'h' : null)).rows()
}

function podium(colour: string) {
  const a = new Art(40, 34).rect(0, 8, 40, 26, 'X').rect(0, 6, 40, 3, 'Y').rect(6, 12, 28, 12, '0').rect(0, 28, 40, 2, 'Y')
  for (const x of [3, 36]) a.px(x, 16, 'j').px(x, 20, 'j')
  a.rect(15, 2, 10, 4, 'h').rect(17, 1, 6, 1, 'h').rect(18, 4, 4, 2, '8')
  return { rows: a.rows(), palette: { ...PALETTE, X: colour, Y: shade(colour, -0.35) } }
}

function lectern() {
  const a = new Art(28, 34).rect(2, 8, 24, 26, 'l').rect(0, 5, 28, 4, 'k').rect(4, 30, 20, 4, 'm')
  for (const [x, y] of [[15, 12], [14, 13], [13, 14], [12, 15], [13, 16], [14, 16], [15, 16], [14, 17], [13, 18], [12, 19], [11, 20]]) a.px(x!, y!, 'j')
  return a.rows()
}

const ICONS: Record<string, string[]> = {
  pad: ['............', '............', '..iiiiiiii..', '.iiiikkiiii.', 'iiiciiiiijii', 'iiccciiigiwi', 'iiiciiiiioii', 'iiiiiiiiiiii', 'iiii....iiii', 'iii......iii', '............', '............'],
  flask: ['....8888....', '.....77.....', '.....77.....', '.....77.....', '....7..7....', '...7....7...', '..7gggggg7..', '.7gggwgggg7.', '.7ggggggwg7.', '.7gwgggggg7.', '..77777777..', '............'],
  hibiscus: ['....hhhh....', '...hhhhhh...', '.hh.hhhh.hh.', 'hhhhhjjhhhhh', 'hhhhjjjjhhhh', '.hhhhjjhhhh.', '..hhhhhhhh..', '.hhhh..hhhh.', 'hhhh....hhhh', '.hh......hh.', '............', '............'],
  globe: ['....bbbb....', '..bbbffbbb..', '.bbbffffbbb.', '.bffffbbbbb.', 'bbbfffbbbffb', 'bbbbfbbbffff', 'bbbbbbbbbfff', 'bffbbbbbbbfb', '.bfffbbbbbb.', '.bbfffbbbbb.', '..bbbffbbb..', '....bbbb....'],
  chip: ['............', '..8.8..8.8..', '.9999999999.', '89mmmmmmmm98', '.9mccccccm9.', '89mcjjjjcm98', '.9mcjjjjcm9.', '89mccccccm98', '.9mmmmmmmm9.', '.9999999999.', '..8.8..8.8..', '............'],
  crown: ['............', '............', 'j....j....j.', 'jj..jjj..jj.', 'jjj.jjj.jjj.', 'jjjjjjjjjjj.', 'jjhjjcjjhjj.', 'jjjjjjjjjjj.', 'xxxxxxxxxxx.', '............', '............', '............'],
  egg: ['............', '.....77.....', '....7777....', '...777777...', '...777777...', '..77777777..', '..77777777..', '..7777777s..', '..777777ss..', '...7777ss...', '....ssss....', '............'],
  rice: ['............', '............', '...777777...', '..77777777..', '.7777777777.', '.bbbbbbbbbb.', '.bbbbbbbbbb.', '.bb7bbbb7bb.', '..bbbbbbbb..', '...bbbbbb...', '....8888....', '............'],
  meat: ['............', '.....hhh....', '....hhhhh...', '...hhoohhh..', '...hhhhhhhh.', '...hhhhhhhh.', '....hhhhhh..', '.....7hhhh..', '....77.hh...', '...777......', '..777.......', '............'],
  fish: ['............', '............', '.......cc...', 'c....ccccc..', 'cc..cccccc0.', '.ccccccccccc', '.ccccccccccc', 'cc..ccccccc.', 'c....cccccc.', '.......cc...', '............', '............'],
  leaf: ['............', '.......ff...', '.....ffggf..', '....fggggf..', '...fggfggf..', '..fggfggf...', '..fgfggf....', '..ffggf.....', '..f.ff......', '.f..........', 'f...........', '............'],
  carrot: ['.......f.f..', '........ff..', '.......fff..', '......oo....', '.....ooo....', '....ooooo...', '....oooo....', '...oooo.....', '...ooo......', '..oo........', '..o.........', '............'],
  tomato: ['............', '.....ff.....', '....ffff....', '..hhhffhhh..', '.hhhhhhhhhh.', '.hhhhhhh7hh.', '.hhhhhhhh7h.', '.hhhhhhhhhh.', '.hhhhhhhhhh.', '..hhhhhhhh..', '...hhhhhh...', '............'],
  onion: ['.....g......', '.....g......', '....kkk.....', '...kkkkk....', '..kkkk7kk...', '.kkkkkk7kk..', '.kkkkkk7kk..', '.kkkkkkkkk..', '..kkkkkkk...', '...kkkkk....', '....666.....', '............'],
  fruit: ['......3.....', '.....3ff....', '.....3fff...', '..hhh3hhh...', '.hhhhhhhhh..', '.hhhhhhh7h..', '.hhhhhhhh7..', '.hhhhhhhhh..', '.hhhhhhhhh..', '..hhhhhhh...', '...hh.hh....', '............'],
  cheese: ['............', '............', '.........jj.', '.......jjjj.', '.....jjjjxj.', '...jjjjjjjj.', '.jjjjjjjjjj.', '.jxjjjjxjjj.', '.jjjjjjjjjj.', '.jjjjxjjjjj.', '.xxxxxxxxxx.', '............'],
  bread: ['............', '............', '...555555...', '..55555555..', '.5545545545.', '.5555555555.', '.4444444444.', '.4444444444.', '.4444444444.', '..44444444..', '............', '............'],
  chili: ['........f...', '.......ff...', '......hf....', '.....hhh....', '....hhhh....', '...hhhh.....', '..hhhh......', '..hhh.......', '.hhh........', '.hh.........', '.h..........', '............'],
  mushroom: ['............', '....hhhh....', '..hhh7hhhh..', '.hh7hhhhh7h.', '.hhhhhh7hhh.', 'hhhhhhhhhhhh', '....6666....', '....6666....', '....6666....', '....6666....', '...666666...', '............'],
  nut: ['............', '...555......', '..55555.....', '..54555.....', '..55555.....', '...5555.....', '....5555....', '....555555..', '.....555545.', '.....555555.', '......5555..', '............'],
  shrimp: ['............', '....iiii....', '...ii..ii...', '..ii....ii..', '..i......i..', '..ii.....i..', '...iiii.ii..', '......iii...', '.....iii....', '....ii......', '...i.i......', '............'],
  tofu: ['............', '............', '....6666666.', '...666666t6.', '..666666tt6.', '..ttttttt66.', '..ttttttt6..', '..ttttttt6..', '..ttttttt...', '............', '............', '............'],
  dairy: ['............', '....777.....', '...7b7......', '..77777.....', '..77777.....', '..7bbb7.....', '..7b7b7.....', '..7bbb7.....', '..77777.....', '..77777.....', '..77777.....', '............'],
  sack: ['............', '.....33.....', '....3553....', '.....55.....', '...555555...', '..55555555..', '.5555555555.', '.5555445555.', '.5555445555.', '.5555555555.', '..55555555..', '............'],
  opener: ['............', '..........8.', '.........88.', '........s8..', '.......s8...', '......s8....', '.....s8.....', '...jjj......', '...jxj......', '..jj........', '..j.........', '............'],
  tea: ['....k.l.....', '...kk.ll....', '....k.l.....', '.....f......', '............', '.7777777....', '.7ooooo777..', '.7777777..7.', '.7777777.7..', '..77777.....', '.sssssssss..', '............'],
  chess: ['............', '...7.7.7....', '...77777....', '....777.....', '....777.....', '....77s.....', '....77s.....', '...777ss....', '...777ss....', '..7777sss...', '..sssssss...', '............'],
  cord: ['............', '....jjjj....', '...j....j...', '..j......j..', '..j......j..', '...j....j...', '....jjjj....', '.....jj.....', '....hhhh....', '....hhhh....', '....h.h.h...', '............'],
  search: ['............', '...7777.....', '..7wwww7....', '.7wwwwww7...', '.7ww7www7...', '.7wwwwww7...', '..7wwww7....', '...77778....', '.......88...', '........88..', '.........88.', '............'],
  files: ['............', '..jjjj......', '.jjjjjjjjjj.', '.jxxxxxxxxj.', '.jx666666xj.', '.jx6....6xj.', '.jx666666xj.', '.jx6...6.xj.', '.jx666666xj.', '.jxxxxxxxxj.', '.jjjjjjjjjj.', '............'],
  talk: ['............', '.7777777777.', '.7777777777.', '.77.7.7..77.', '.7777777777.', '.77..7.7.77.', '.7777777777.', '.7777777777.', '...777......', '...77.......', '...7........', '............'],
  gavel: ['............', '..333.......', '..3333......', '..33333.....', '...33333....', '....33322...', '......222...', '.......22...', '........22..', '.....777777.', '....77777777', '............'],
  trophy: ['............', '.jjjjjjjjjj.', 'jjjjjjjjjjjj', 'j.jjjjjjjj.j', 'j.jjjjjjjj.j', '.jjjjjjjjjj.', '...jjjjjj...', '.....jj.....', '.....jj.....', '....xxxx....', '...xxxxxx...', '............'],
  candle: ['.....j......', '....jjo.....', '....joo.....', '.....o......', '....777.....', '....777.....', '....777.....', '....777.....', '....777.....', '...xxxxx....', '..xxxxxxx...', '............'],
  pan: ['............', '............', '..88888.....', '.8999998....', '.89ooo98....', '.89o7o9888888', '.899o998....', '.8999998....', '..88888.....', '............', '............', '............'],
  bolt: ['......jjj...', '.....jjj....', '....jjj.....', '...jjj......', '..jjjjjjj...', '.....jjj....', '....jjj.....', '...jjj......', '..jj........', '.jj.........', '.j..........', '............'],
  speaker: ['............', '.....7......', '....77...c..', '..7777..c...', '..7777.c..c.', '..7777.c..c.', '..7777.c..c.', '..7777..c...', '....77...c..', '.....7......', '............', '............'],
  mute: ['............', '.....7......', '....77......', '..7777.h..h.', '..7777..hh..', '..7777..hh..', '..7777.h..h.', '..7777......', '....77......', '.....7......', '............', '............'],
  star: ['.....j......', '.....j......', '....jjj.....', 'jjjjjjjjjj..', '.jjjjjjjj...', '..jjjjjj....', '..jjjjjj....', '.jjj..jjj...', '.jj....jj...', '............', '............', '............'],
  bubbleQ: ['.7777777.', '777000777', '770777077', '777770777', '777707777', '777777777', '777707777', '.7777777.', '..77.....'],
  bubbleBang: ['.7777777.', '777707777', '777707777', '777707777', '777707777', '777777777', '777707777', '.7777777.', '..77.....'],
}

interface Made { frames: string[][], palette: Palette, outline?: string | null }
const PROPS: Record<string, () => Made> = {
  bookshelf: () => ({ frames: [bookshelf()], palette: PALETTE }),
  window: () => ({ frames: [windowPane()], palette: PALETTE, outline: null }),
  desk: () => ({ frames: [desk()], palette: PALETTE }),
  clock: () => ({ frames: [clock()], palette: PALETTE }),
  stairs: () => ({ frames: [stairs()], palette: PALETTE, outline: null }),
  piano: () => ({ frames: [piano()], palette: PALETTE }),
  filesDesk: () => ({ frames: [filesDesk()], palette: PALETTE }),
  stove: () => ({ frames: [stove()], palette: PALETTE }),
  counter: () => ({ frames: [counter()], palette: PALETTE }),
  sink: () => ({ frames: [sink()], palette: PALETTE }),
  icebox: () => ({ frames: [icebox()], palette: PALETTE }),
  copperPots: () => ({ frames: [copperPots()], palette: PALETTE, outline: null }),
  plantA: () => ({ frames: [plant(3)], palette: PALETTE }),
  plantB: () => ({ frames: [plant(11)], palette: PALETTE }),
  foxglove: () => ({ frames: [foxglove()], palette: PALETTE }),
  pottingBench: () => ({ frames: [pottingBench()], palette: PALETTE }),
  easel: () => ({ frames: [easel()], palette: PALETTE }),
  billiard: () => ({ frames: [billiardTable()], palette: PALETTE }),
  sideTable: () => ({ frames: [sideTable()], palette: PALETTE }),
  cueRack: () => ({ frames: [cueRack()], palette: PALETTE, outline: null }),
  rug: () => ({ frames: [rug()], palette: PALETTE, outline: null }),
  frontDoor: () => ({ frames: [frontDoor()], palette: PALETTE, outline: null }),
  marker: () => ({ frames: [marker()], palette: PALETTE }),
  fridge: () => ({ frames: [bigFridge(false)], palette: PALETTE }),
  fridgeOpen: () => ({ frames: [bigFridge(true)], palette: PALETTE }),
  inspectTable: () => ({ frames: [inspectTable()], palette: PALETTE }),
  kitchenStove: () => ({ frames: [kitchenStove()], palette: PALETTE }),
  pot: () => ({ frames: [pot()], palette: PALETTE }),
  plate: () => ({ frames: [plate()], palette: PALETTE }),
  dish: () => ({ frames: [dish()], palette: PALETTE }),
  bin: () => ({ frames: [bin()], palette: PALETTE }),
  nutritionDesk: () => ({ frames: [nutritionDesk()], palette: PALETTE }),
  judgeTable: () => ({ frames: [judgeTable()], palette: PALETTE }),
  lectern: () => ({ frames: [lectern()], palette: PALETTE }),
}

const PODIUM_COLOURS: Record<string, string> = { you: '#8e6bd6', rookie: '#2fb8d6', professor: '#c8743a', joker: '#3fae5a' }

function make(name: string): Made | null {
  const [kind, key] = name.includes(':') ? name.split(':') as [string, string] : ['prop', name]
  if (kind === 'char') {
    const look = LOOKS[key] ?? LOOKS.you!
    return { frames: personFrames(look), palette: personPalette(look) }
  }
  if (kind === 'icon') return ICONS[key] ? { frames: [ICONS[key]!], palette: PALETTE } : null
  if (kind === 'podium') {
    const made = podium(PODIUM_COLOURS[key] ?? '#8e6bd6')
    return { frames: [made.rows], palette: made.palette }
  }
  return PROPS[key]?.() ?? null
}

export interface SpriteInfo { url: string, w: number, h: number, count: number }
const infos = new Map<string, SpriteInfo | null>()

export function spriteInfo(name: string): SpriteInfo | null {
  if (infos.has(name)) return infos.get(name)!
  const made = make(name)
  let info: SpriteInfo | null = null
  if (made) {
    const first = made.frames[0]!
    info = {
      url: cachedUrl(name, () => paintFrames(made.frames, made.palette, made.outline === undefined ? undefined : made.outline)),
      w: first[0]!.length, h: first.length, count: made.frames.length,
    }
  }
  infos.set(name, info)
  return info
}

export function spriteCanvas(name: string) {
  const made = make(name)
  return made ? paintFrames([made.frames[0]!], made.palette, made.outline === undefined ? undefined : made.outline) : null
}

const FOOD_ICONS: [RegExp, string][] = [
  [/egg|telur|omelette|mayo/, 'egg'], [/rice|nasi|oat|quinoa/, 'rice'],
  [/prawn|shrimp|udang|crab|lobster|squid|sotong|mussel|oyster|clam|scallop|cockle|kerang/, 'shrimp'],
  [/fish|salmon|tuna|cod|anchov|ikan|sardine|mackerel|tilapia/, 'fish'],
  [/chicken|beef|meat|lamb|mutton|duck|pork|bacon|sausage|ayam|daging|turkey/, 'meat'],
  [/milk|cheese|butter|yog|cream|ghee|paneer/, 'dairy'], [/tofu|tempeh|tauhu|bean/, 'tofu'],
  [/bread|noodle|mee|pasta|spaghetti|flour|roti|biscuit|cracker/, 'bread'],
  [/chil|cili|pepper/, 'chili'], [/tomato/, 'tomato'], [/carrot|potato|sweet potato|ubi/, 'carrot'],
  [/onion|garlic|shallot|bawang|ginger/, 'onion'], [/mushroom|cendawan/, 'mushroom'],
  [/nut|almond|cashew|peanut|kacang/, 'nut'],
  [/apple|banana|mango|pineapple|lime|lemon|orange|berry|grape|papaya|durian|fruit/, 'fruit'],
  [/spinach|kangkung|cabbage|lettuce|kale|broccoli|sayur|bok choy|leaf|herb|basil|coriander|celery|cucumber|bean sprout/, 'leaf'],
]
export function foodIcon(item: string) {
  const text = item.toLowerCase()
  return `icon:${FOOD_ICONS.find(([pattern]) => pattern.test(text))?.[1] ?? 'sack'}`
}

export const WEAPON_ICONS: Record<string, string> = { w1: 'icon:opener', w2: 'icon:tea', w3: 'icon:chess', w4: 'icon:cord' }

const TOPIC_ICONS: Record<string, string> = { science: 'icon:flask', malaysia: 'icon:hibiscus', geography: 'icon:globe', technology: 'icon:chip', food: 'icon:rice' }
export function topicIcon(topic: string) {
  return TOPIC_ICONS[topic.trim().toLowerCase()] ?? 'icon:star'
}
