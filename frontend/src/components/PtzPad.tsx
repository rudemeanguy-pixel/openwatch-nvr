import { ChevronDown, ChevronLeft, ChevronRight, ChevronUp, Home } from 'lucide-react'
import { api } from '../api'

export function PtzPad({ cameraId }: { cameraId: number }) {
  const send = (action: string) => {
    void api.ptz(cameraId, action)
  }
  const btn = 'grid h-10 w-10 place-items-center rounded-md border border-[#2c3642] bg-[#12161c]/90 text-white hover:bg-[#1b232c]'
  return (
    <div className="grid grid-cols-3 gap-1">
      <span />
      <button className={btn} onClick={() => send('up')} aria-label="Tilt up"><ChevronUp size={16} /></button>
      <span />
      <button className={btn} onClick={() => send('left')} aria-label="Pan left"><ChevronLeft size={16} /></button>
      <button className={btn} onClick={() => send('home')} aria-label="Home"><Home size={14} /></button>
      <button className={btn} onClick={() => send('right')} aria-label="Pan right"><ChevronRight size={16} /></button>
      <span />
      <button className={btn} onClick={() => send('down')} aria-label="Tilt down"><ChevronDown size={16} /></button>
      <span />
    </div>
  )
}
