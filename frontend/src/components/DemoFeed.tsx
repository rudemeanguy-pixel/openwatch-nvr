import { useEffect, useRef } from 'react'
import { getDemoCamera } from '../demo/store'
import { DEMO_HEIGHT, DEMO_WIDTH, renderScene } from '../demo/render'

export function DemoFeed({ cameraId, scenario = null, playing = true }: { cameraId: number; scenario?: string | null; playing?: boolean }) {
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    let raf = 0
    const draw = () => {
      const camera = getDemoCamera(cameraId)
      if (camera) {
        renderScene(ctx, {
          scene: camera.scene,
          cameraName: camera.name,
          model: camera.model,
          pan: camera.pan,
          tilt: camera.tilt,
          scenario,
          width: DEMO_WIDTH,
          height: DEMO_HEIGHT,
        })
      }
      if (playing) raf = window.requestAnimationFrame(draw)
    }
    draw()
    return () => window.cancelAnimationFrame(raf)
  }, [cameraId, scenario, playing])

  return <canvas ref={canvasRef} width={DEMO_WIDTH} height={DEMO_HEIGHT} className="relative aspect-video w-full bg-black object-cover" />
}
