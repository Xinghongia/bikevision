import type { ReactNode } from 'react'

interface PageHeadProps {
  eyebrow: string
  title: ReactNode
  desc?: string
  actions?: ReactNode
}

export default function PageHead({ eyebrow, title, desc, actions }: PageHeadProps) {
  return (
    <div className="page-head">
      <div>
        <div className="page-eyebrow">{eyebrow}</div>
        <h1 className="page-title">{title}</h1>
        {desc && <p className="page-desc">{desc}</p>}
      </div>
      {actions && <div className="page-actions">{actions}</div>}
    </div>
  )
}
