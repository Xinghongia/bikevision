import { CircleCheck, CircleAlert, TriangleAlert, X } from 'lucide-react'
import type { ReactNode } from 'react'
import { useEffect, useState } from 'react'

export type ToastKind = 'success' | 'error' | 'info'

interface ToastItem {
  id: number
  kind: ToastKind
  title: string
  desc?: string
}

let counter = 0
const listeners = new Set<(item: ToastItem) => void>()

export function toast(kind: ToastKind, title: string, desc?: string) {
  const item = { id: ++counter, kind, title, desc }
  listeners.forEach((fn) => fn(item))
}

toast.success = (title: string, desc?: string) => toast('success', title, desc)
toast.error = (title: string, desc?: string) => toast('error', title, desc)
toast.info = (title: string, desc?: string) => toast('info', title, desc)

const ICONS: Record<ToastKind, ReactNode> = {
  success: <CircleCheck size={16} />,
  error: <CircleAlert size={16} />,
  info: <TriangleAlert size={16} />,
}

const COLORS: Record<ToastKind, string> = {
  success: 'var(--accent)',
  error: 'var(--signal-rose)',
  info: 'var(--signal-cyan)',
}

export function ToastViewport() {
  const [items, setItems] = useState<ToastItem[]>([])

  useEffect(() => {
    const handler = (item: ToastItem) => {
      setItems((prev) => [...prev.slice(-3), item])
      window.setTimeout(() => {
        setItems((prev) => prev.filter((entry) => entry.id !== item.id))
      }, 3600)
    }
    listeners.add(handler)
    return () => {
      listeners.delete(handler)
    }
  }, [])

  return (
    <div className="toast-stack">
      {items.map((item) => (
        <div key={item.id} className="toast-item" style={{ '--toast-color': COLORS[item.kind] } as React.CSSProperties}>
          <span className="toast-icon">{ICONS[item.kind]}</span>
          <div style={{ flex: 1, minWidth: 0 }}>
            <div className="toast-title">{item.title}</div>
            {item.desc && <div className="toast-desc">{item.desc}</div>}
          </div>
          <button
            type="button"
            className="toast-close"
            onClick={() => setItems((prev) => prev.filter((entry) => entry.id !== item.id))}
            aria-label="关闭"
          >
            <X size={13} />
          </button>
        </div>
      ))}
    </div>
  )
}
