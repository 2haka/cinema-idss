import type { ReactNode } from 'react'
import { InboxIcon } from 'lucide-react'

interface EmptyStateProps {
  icon?: ReactNode
  title: string
  description?: string
  action?: { label: string; onClick: () => void }
}

export function EmptyState({ icon, title, description, action }: EmptyStateProps) {
  return (
    <div className="card text-center py-12">
      <div className="flex justify-center mb-4 text-charcoal/30">
        {icon || <InboxIcon className="w-12 h-12" />}
      </div>
      <h3 className="text-lg font-semibold text-charcoal mb-2">{title}</h3>
      {description && <p className="text-sm text-charcoal/60 mb-4">{description}</p>}
      {action && (
        <button onClick={action.onClick} className="btn-primary btn-sm">
          {action.label}
        </button>
      )}
    </div>
  )
}
