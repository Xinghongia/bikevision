import { ArrowDownRight, ArrowUpRight } from 'lucide-react'
import type { ReactNode } from 'react'

interface MetricCardProps {
  label: string
  value: ReactNode
  unit?: string
  icon?: ReactNode
  foot?: ReactNode
  color?: 'accent' | 'cyan' | 'amber' | 'rose' | 'violet'
  trend?: number
  long?: boolean
}

const TINTS: Record<string, { color: string; tint: string }> = {
  accent: { color: 'var(--accent)', tint: 'var(--accent-soft)' },
  cyan: {
    color: 'var(--signal-cyan)',
    tint: 'color-mix(in srgb, var(--signal-cyan) 14%, transparent)',
  },
  amber: {
    color: 'var(--signal-amber)',
    tint: 'color-mix(in srgb, var(--signal-amber) 14%, transparent)',
  },
  rose: {
    color: 'var(--signal-rose)',
    tint: 'color-mix(in srgb, var(--signal-rose) 14%, transparent)',
  },
  violet: {
    color: 'var(--signal-violet)',
    tint: 'color-mix(in srgb, var(--signal-violet) 14%, transparent)',
  },
}

export default function MetricCard({
  label,
  value,
  unit,
  icon,
  foot,
  color = 'accent',
  trend,
  long = false,
}: MetricCardProps) {
  const tint = TINTS[color]
  return (
    <article
      className="metric-card"
      style={
        {
          '--metric-color': tint.color,
          '--metric-tint': tint.tint,
        } as React.CSSProperties
      }
    >
      <div className="metric-top">
        <span className="metric-label">{label}</span>
        {icon && <span className="metric-icon">{icon}</span>}
      </div>
      <div className={`metric-value${long ? ' long' : ''}`}>
        {value}
        {unit && <span className="metric-unit">{unit}</span>}
      </div>
      {(foot || trend !== undefined) && (
        <div className="metric-foot">
          {trend !== undefined &&
            (trend >= 0 ? <ArrowUpRight size={12} /> : <ArrowDownRight size={12} />)}
          {foot}
        </div>
      )}
    </article>
  )
}
