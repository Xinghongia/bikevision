import type { ReactNode } from 'react'

interface PanelProps {
  title?: ReactNode
  icon?: ReactNode
  extra?: ReactNode
  sub?: string
  children: ReactNode
  tight?: boolean
  className?: string
}

export default function Panel({
  title,
  icon,
  extra,
  sub,
  children,
  tight = false,
  className = '',
}: PanelProps) {
  return (
    <section className={`panel ${className}`}>
      {(title || extra) && (
        <div className="panel-head">
          <div className="panel-title">
            {icon}
            {title}
            {sub && <span className="panel-sub">{sub}</span>}
          </div>
          {extra}
        </div>
      )}
      <div className={`panel-body${tight ? ' tight' : ''}`}>{children}</div>
    </section>
  )
}
