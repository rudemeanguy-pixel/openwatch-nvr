export type DemoScene = 'farm_gate' | 'barn_ptz' | 'driveway'

export type SceneHint = { tag: string; objects: string[] }

const WIDTH = 960
const HEIGHT = 540
const PTZ_WORLD_W = 1680
const PTZ_WORLD_H = 980

function isNight(now = new Date()): boolean {
  const hour = now.getHours()
  return hour < 6 || hour >= 19
}

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t
}

function sky(ctx: CanvasRenderingContext2D, w: number, h: number, night: boolean): void {
  const top = night ? [8, 12, 22] : [92, 138, 186]
  const bot = night ? [18, 24, 36] : [186, 206, 214]
  for (let y = 0; y < h; y += 2) {
    const t = y / Math.max(h - 1, 1)
    const color = top.map((value, i) => Math.round(lerp(value, bot[i], t)))
    ctx.fillStyle = `rgb(${color[0]},${color[1]},${color[2]})`
    ctx.fillRect(0, y, w, 2)
  }
}

function ground(ctx: CanvasRenderingContext2D, w: number, h: number, y0: number, night: boolean, kind: string): void {
  const base = kind === 'gravel' ? (night ? [62, 58, 52] : [118, 108, 92]) : kind === 'dirt' ? (night ? [48, 38, 28] : [112, 86, 58]) : night ? [28, 42, 28] : [62, 92, 52]
  ctx.fillStyle = `rgb(${base[0]},${base[1]},${base[2]})`
  ctx.fillRect(0, y0, w, h - y0)
  let seed = 17 + y0
  const rand = () => {
    seed = (seed * 16807) % 2147483647
    return seed / 2147483647
  }
  for (let i = 0; i < 180; i += 1) {
    const x = Math.floor(rand() * w)
    const y = y0 + Math.floor(rand() * Math.max(1, h - y0))
    const shade = Math.floor(rand() * 36) - 18
    ctx.fillStyle = `rgb(${Math.max(0, Math.min(255, base[0] + shade))},${Math.max(0, Math.min(255, base[1] + shade))},${Math.max(0, Math.min(255, base[2] + shade))})`
    ctx.fillRect(x, y, 1, 1)
  }
}

function fence(ctx: CanvasRenderingContext2D, w: number, y: number, night: boolean): void {
  ctx.fillStyle = night ? 'rgb(42,32,24)' : 'rgb(92,68,42)'
  for (let x = 20; x < w; x += 70) ctx.fillRect(x, y - 46, 8, 64)
  ctx.fillStyle = night ? 'rgb(56,42,30)' : 'rgb(118,88,54)'
  ctx.fillRect(0, y - 28, w, 6)
  ctx.fillRect(0, y - 8, w, 6)
}

function barn(ctx: CanvasRenderingContext2D, x: number, y: number, night: boolean): void {
  ctx.fillStyle = night ? 'rgb(36,28,26)' : 'rgb(72,52,44)'
  ctx.beginPath()
  ctx.moveTo(x, y)
  ctx.lineTo(x + 220, y)
  ctx.lineTo(x + 250, y + 70)
  ctx.lineTo(x - 30, y + 70)
  ctx.closePath()
  ctx.fill()
  ctx.fillStyle = night ? 'rgb(78,28,24)' : 'rgb(142,48,38)'
  ctx.fillRect(x, y + 70, 220, 180)
  ctx.fillStyle = night ? 'rgb(28,22,20)' : 'rgb(58,42,36)'
  ctx.fillRect(x + 88, y + 140, 44, 110)
  ctx.fillStyle = night ? 'rgb(18,22,28)' : 'rgb(48,62,78)'
  ctx.fillRect(x + 28, y + 110, 34, 38)
  ctx.fillRect(x + 158, y + 110, 34, 38)
}

function gate(ctx: CanvasRenderingContext2D, x: number, y: number, night: boolean): void {
  ctx.fillStyle = night ? 'rgb(70,74,78)' : 'rgb(128,132,136)'
  ctx.fillRect(x, y - 70, 10, 90)
  ctx.fillRect(x + 150, y - 70, 10, 90)
  ctx.strokeStyle = ctx.fillStyle
  ctx.lineWidth = 2
  for (let i = 0; i < 6; i += 1) {
    const yy = y - 62 + i * 12
    ctx.beginPath()
    ctx.moveTo(x + 10, yy)
    ctx.lineTo(x + 150, yy)
    ctx.stroke()
  }
  ctx.beginPath()
  ctx.moveTo(x + 10, y - 62)
  ctx.lineTo(x + 150, y + 8)
  ctx.stroke()
}

function person(ctx: CanvasRenderingContext2D, x: number, y: number, night: boolean, scale = 1): void {
  const body = night ? 'rgb(28,32,40)' : 'rgb(36,48,72)'
  const skin = night ? 'rgb(92,74,62)' : 'rgb(196,154,122)'
  const h = 78 * scale
  const w = 22 * scale
  ctx.fillStyle = skin
  ctx.beginPath()
  ctx.ellipse(x, y - h + 8 * scale, 8 * scale, 8 * scale, 0, 0, Math.PI * 2)
  ctx.fill()
  ctx.fillStyle = body
  ctx.fillRect(x - w / 2, y - h + 16 * scale, w, h - 38 * scale)
  ctx.fillRect(x - w / 2, y - 22 * scale, w / 2 - 4, 22 * scale)
  ctx.fillRect(x + 4, y - 22 * scale, w / 2 - 4, 22 * scale)
}

function vehicle(ctx: CanvasRenderingContext2D, x: number, y: number, night: boolean, scale = 1): void {
  const w = 150 * scale
  const h = 52 * scale
  ctx.fillStyle = night ? 'rgb(28,42,68)' : 'rgb(42,78,128)'
  ctx.beginPath()
  ctx.roundRect(x, y - h, w, h, 8)
  ctx.fill()
  ctx.beginPath()
  ctx.moveTo(x + 28 * scale, y - h)
  ctx.lineTo(x + 52 * scale, y - h - 22 * scale)
  ctx.lineTo(x + 108 * scale, y - h - 22 * scale)
  ctx.lineTo(x + 128 * scale, y - h)
  ctx.closePath()
  ctx.fill()
  ctx.fillStyle = night ? 'rgb(18,24,32)' : 'rgb(120,150,176)'
  ctx.fillRect(x + 56 * scale, y - h - 18 * scale, 48 * scale, 16 * scale)
  ctx.fillStyle = 'rgb(16,16,16)'
  ctx.beginPath()
  ctx.ellipse(x + 30 * scale, y - 4 * scale, 12 * scale, 12 * scale, 0, 0, Math.PI * 2)
  ctx.ellipse(x + w - 34 * scale, y - 4 * scale, 12 * scale, 12 * scale, 0, 0, Math.PI * 2)
  ctx.fill()
  if (night) {
    ctx.fillStyle = 'rgb(220,210,140)'
    ctx.beginPath()
    ctx.ellipse(x + w, y - 22 * scale, 8, 6, 0, 0, Math.PI * 2)
    ctx.fill()
  }
}

function animal(ctx: CanvasRenderingContext2D, x: number, y: number, night: boolean, kind: 'dog' | 'cow' = 'dog'): void {
  if (kind === 'cow') {
    ctx.fillStyle = night ? 'rgb(48,42,38)' : 'rgb(92,78,64)'
    ctx.beginPath()
    ctx.ellipse(x + 35, y - 18, 35, 18, 0, 0, Math.PI * 2)
    ctx.ellipse(x + 70, y - 35, 12, 13, 0, 0, Math.PI * 2)
    ctx.fill()
    ctx.fillRect(x + 10, y - 8, 6, 18)
    ctx.fillRect(x + 50, y - 8, 6, 18)
    return
  }
  ctx.fillStyle = night ? 'rgb(54,42,30)' : 'rgb(128,92,58)'
  ctx.beginPath()
  ctx.ellipse(x + 23, y - 11, 23, 11, 0, 0, Math.PI * 2)
  ctx.ellipse(x + 45, y - 21, 9, 9, 0, 0, Math.PI * 2)
  ctx.fill()
  ctx.beginPath()
  ctx.moveTo(x + 40, y - 28)
  ctx.lineTo(x + 38, y - 40)
  ctx.lineTo(x + 46, y - 28)
  ctx.fill()
  ctx.fillRect(x + 8, y - 4, 4, 12)
  ctx.fillRect(x + 30, y - 4, 4, 12)
}

function packageBox(ctx: CanvasRenderingContext2D, x: number, y: number, night: boolean): void {
  ctx.fillStyle = night ? 'rgb(92,68,38)' : 'rgb(176,132,72)'
  ctx.fillRect(x, y - 28, 36, 28)
  ctx.fillStyle = night ? 'rgb(70,52,28)' : 'rgb(140,104,52)'
  ctx.fillRect(x + 16, y - 28, 4, 28)
  ctx.fillRect(x, y - 16, 36, 4)
}

function activity(t: number, period: number, duration: number): number | null {
  const phase = t % period
  if (phase <= duration) return phase / duration
  return null
}

function applyCctv(ctx: CanvasRenderingContext2D, w: number, h: number, night: boolean): void {
  if (night) {
    ctx.fillStyle = 'rgba(8, 28, 16, 0.28)'
    ctx.fillRect(0, 0, w, h)
  }
  ctx.fillStyle = 'rgba(255,255,255,0.03)'
  for (let i = 0; i < 80; i += 1) {
    ctx.fillRect((i * 97) % w, (i * 53) % h, 1, 1)
  }
}

function osd(ctx: CanvasRenderingContext2D, w: number, h: number, cameraName: string, model: string, night: boolean, extra: string): void {
  const stamp = new Date().toISOString().slice(0, 19).replace('T', '  ')
  ctx.fillStyle = 'rgba(0,0,0,0.55)'
  ctx.fillRect(0, 0, w, 34)
  ctx.fillRect(0, h - 30, w, 30)
  ctx.fillStyle = 'rgb(236,240,244)'
  ctx.font = 'bold 16px sans-serif'
  ctx.fillText(cameraName.toUpperCase(), 12, 22)
  ctx.font = '13px sans-serif'
  ctx.fillStyle = 'rgb(210,216,222)'
  ctx.fillText(stamp, w - 210, 22)
  ctx.fillStyle = 'rgb(196,204,212)'
  ctx.fillText(`${model}   ${night ? 'IR NIGHT' : 'DAY'}   ${extra}`.trim(), 12, h - 10)
  ctx.fillStyle = 'rgb(196,48,48)'
  ctx.beginPath()
  ctx.arc(w - 22, h - 16, 6, 0, Math.PI * 2)
  ctx.fill()
  ctx.fillStyle = 'rgb(220,80,80)'
  ctx.fillText('LIVE', w - 78, h - 12)
}

export function renderScene(
  ctx: CanvasRenderingContext2D,
  options: {
    scene: DemoScene
    cameraName: string
    model: string
    t?: number
    pan?: number
    tilt?: number
    scenario?: string | null
    width?: number
    height?: number
  },
): SceneHint {
  const width = options.width ?? WIDTH
  const height = options.height ?? HEIGHT
  const nowT = options.t ?? Date.now() / 1000
  const night = isNight()
  const pan = options.pan ?? 0
  const tilt = options.tilt ?? 0
  const scenario = options.scenario ?? null
  let hint: SceneHint = { tag: 'motion', objects: [] }
  let extra = ''

  ctx.save()
  ctx.clearRect(0, 0, width, height)

  if (options.scene === 'barn_ptz') {
    const world = document.createElement('canvas')
    world.width = PTZ_WORLD_W
    world.height = PTZ_WORLD_H
    const wctx = world.getContext('2d')
    if (!wctx) {
      ctx.restore()
      return hint
    }
    sky(wctx, PTZ_WORLD_W, PTZ_WORLD_H, night)
    ground(wctx, PTZ_WORLD_W, PTZ_WORLD_H, 430, night, 'grass')
    barn(wctx, 620, 250, night)
    fence(wctx, PTZ_WORLD_W, 470, night)
    animal(wctx, 180 + Math.floor(40 * Math.sin(nowT / 7)), 560, night, 'cow')
    animal(wctx, 980, 575, night, 'cow')
    const dogProg = scenario == null || scenario === 'animal' ? activity(nowT, 18, 10) : null
    if (scenario === 'animal' || dogProg != null) {
      const p = dogProg ?? (nowT % 8) / 8
      animal(wctx, 240 + Math.floor(p * 700), 620, night, 'dog')
      hint = { tag: 'animal', objects: ['animal'] }
    }
    if (scenario === 'person') {
      person(wctx, 700 + Math.floor((nowT % 6) * 20), 640, night, 1.15)
      hint = { tag: 'person', objects: ['person'] }
    }
    const panPx = Math.floor((pan / 180) * 360)
    const tiltPx = Math.floor((tilt / 90) * 180)
    const left = Math.max(0, Math.min(PTZ_WORLD_W - width, Math.floor((PTZ_WORLD_W - width) / 2) + panPx))
    const top = Math.max(0, Math.min(PTZ_WORLD_H - height, Math.floor((PTZ_WORLD_H - height) / 2) - tiltPx))
    ctx.drawImage(world, left, top, width, height, 0, 0, width, height)
    extra = `PAN ${pan >= 0 ? '+' : ''}${pan.toFixed(0)}  TILT ${tilt >= 0 ? '+' : ''}${tilt.toFixed(0)}`
  } else {
    sky(ctx, width, height, night)
    if (options.scene === 'driveway') {
      ground(ctx, width, height, 250, night, 'gravel')
      ctx.fillStyle = night ? 'rgb(70,66,60)' : 'rgb(132,122,104)'
      ctx.beginPath()
      ctx.moveTo(280, 250)
      ctx.lineTo(680, 250)
      ctx.lineTo(860, height)
      ctx.lineTo(80, height)
      ctx.closePath()
      ctx.fill()
      ctx.fillStyle = night ? 'rgb(48,36,28)' : 'rgb(96,70,46)'
      ctx.fillRect(70, 210, 22, 100)
      ctx.fillStyle = night ? 'rgb(36,48,62)' : 'rgb(72,92,112)'
      ctx.fillRect(48, 188, 66, 26)
      extra = 'DRIVE'
    } else {
      ground(ctx, width, height, 270, night, 'dirt')
      ctx.fillStyle = night ? 'rgb(58,46,34)' : 'rgb(124,96,64)'
      ctx.beginPath()
      ctx.moveTo(300, 270)
      ctx.lineTo(660, 270)
      ctx.lineTo(820, height)
      ctx.lineTo(140, height)
      ctx.closePath()
      ctx.fill()
      fence(ctx, width, 300, night)
      gate(ctx, 400, 300, night)
      extra = 'GATE'
    }

    if (scenario === 'person' || (scenario == null && activity(nowT, 22, 9) != null)) {
      const p = scenario == null ? activity(nowT, 22, 9) : (nowT % 6) / 6
      if (p != null) {
        person(ctx, 160 + Math.floor(p * 620), 430, night)
        hint = { tag: 'person', objects: ['person'] }
      }
    }
    if (scenario === 'vehicle' || (scenario == null && options.scene === 'driveway' && activity(nowT + 7, 28, 8) != null)) {
      const p = scenario == null ? activity(nowT + 7, 28, 8) : (nowT % 6) / 6
      if (p != null) {
        vehicle(ctx, -80 + Math.floor(p * 900), 455, night)
        hint = { tag: 'vehicle', objects: ['vehicle'] }
      }
    }
    if (scenario === 'animal' || (scenario == null && options.scene === 'farm_gate' && activity(nowT + 3, 26, 8) != null)) {
      const p = scenario == null ? activity(nowT + 3, 26, 8) : (nowT % 6) / 6
      if (p != null) {
        animal(ctx, 80 + Math.floor(p * 700), 455, night, 'dog')
        hint = { tag: 'animal', objects: ['animal'] }
      }
    }
    if (scenario === 'package' || (scenario == null && options.scene === 'farm_gate' && activity(nowT + 11, 40, 12) != null)) {
      packageBox(ctx, 455, 392, night)
      if (hint.tag === 'motion') hint = { tag: 'package', objects: ['package'] }
    }
    if (scenario === 'motion') hint = { tag: 'motion', objects: [] }
  }

  applyCctv(ctx, width, height, night)
  osd(ctx, width, height, options.cameraName, options.model, night, extra)
  ctx.restore()
  return hint
}

export function renderJpegDataUrl(options: Parameters<typeof renderScene>[1]): string {
  const canvas = document.createElement('canvas')
  canvas.width = options.width ?? WIDTH
  canvas.height = options.height ?? HEIGHT
  const ctx = canvas.getContext('2d')
  if (!ctx) return ''
  renderScene(ctx, options)
  return canvas.toDataURL('image/jpeg', 0.82)
}

export { WIDTH as DEMO_WIDTH, HEIGHT as DEMO_HEIGHT }
