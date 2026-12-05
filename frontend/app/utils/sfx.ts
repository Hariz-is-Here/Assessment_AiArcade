let context: AudioContext | null = null
let enabled: boolean | null = null

export function soundOn() {
  if (enabled === null) enabled = typeof localStorage === 'undefined' || localStorage.getItem('arcade-sound') !== 'off'
  return enabled
}

export function setSoundOn(on: boolean) {
  enabled = on
  try {
    localStorage.setItem('arcade-sound', on ? 'on' : 'off')
  } catch {}
}

function audio() {
  if (!soundOn() || typeof window === 'undefined' || !('AudioContext' in window)) return null
  context ??= new AudioContext()
  if (context.state === 'suspended') context.resume().catch(() => {})
  return context
}

function tone(freq: number, start: number, length: number, type: OscillatorType = 'square', volume = 0.05, slideTo?: number) {
  const a = audio()
  if (!a) return
  const at = a.currentTime + start
  const osc = a.createOscillator()
  const gain = a.createGain()
  osc.type = type
  osc.frequency.setValueAtTime(freq, at)
  if (slideTo) osc.frequency.exponentialRampToValueAtTime(slideTo, at + length)
  gain.gain.setValueAtTime(volume, at)
  gain.gain.exponentialRampToValueAtTime(0.0001, at + length)
  osc.connect(gain).connect(a.destination)
  osc.start(at)
  osc.stop(at + length + 0.02)
}

function noise(length: number, volume: number, cutoff: number) {
  const a = audio()
  if (!a) return
  const buffer = a.createBuffer(1, Math.floor(a.sampleRate * length), a.sampleRate)
  const data = buffer.getChannelData(0)
  for (let i = 0; i < data.length; i++) data[i] = (Math.random() * 2 - 1) * (1 - i / data.length) ** 2
  const source = a.createBufferSource()
  const filter = a.createBiquadFilter()
  const gain = a.createGain()
  source.buffer = buffer
  filter.type = 'lowpass'
  filter.frequency.value = cutoff
  gain.gain.value = volume
  source.connect(filter).connect(gain).connect(a.destination)
  source.start()
}

const notes = (list: number[], gap: number, length: number, type: OscillatorType = 'square', volume = 0.05) =>
  list.forEach((freq, i) => tone(freq, i * gap, length, type, volume))

export const sfx = {
  blip: (pitch = 1) => tone(440 * pitch + Math.random() * 60, 0, 0.035, 'square', 0.025),
  step: () => tone(95, 0, 0.04, 'triangle', 0.04),
  bump: () => tone(120, 0, 0.08, 'square', 0.04, 70),
  select: () => notes([660, 990], 0.05, 0.07),
  open: () => notes([392, 523, 659], 0.05, 0.08),
  close: () => notes([523, 392], 0.05, 0.07),
  clue: () => notes([523, 659, 784, 1047], 0.07, 0.12),
  success: () => notes([523, 659, 784, 1047, 784, 1047, 1319], 0.1, 0.16, 'square', 0.055),
  fail: () => notes([392, 330, 262, 196], 0.15, 0.22, 'triangle', 0.08),
  tick: () => tone(1250, 0, 0.03, 'square', 0.025),
  buzz: () => tone(150, 0, 0.3, 'sawtooth', 0.04, 110),
  coin: () => { tone(988, 0, 0.07); tone(1319, 0.07, 0.3) },
  pop: () => tone(300, 0, 0.08, 'square', 0.04, 900),
  ding: () => notes([1319, 1760], 0.08, 0.25, 'triangle', 0.06),
  drum: () => notes([110, 110, 110, 147], 0.09, 0.08, 'triangle', 0.08),
  thunder: () => noise(1.8, 0.35, 380),
  sizzle: () => noise(0.6, 0.05, 2600),
}
