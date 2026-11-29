import type { ReactNode } from 'react'

interface CardProps {
  children: ReactNode
  className?: string
  highlight?: 'gold' | 'none'
}

export function Card({ children, className = '', highlight = 'gold' }: CardProps) {
  const highlightClass = highlight === 'gold' ? 'ticket-card' : 'card'
  return (
    <div className={`${highlightClass} ${className}`}>
      {children}
    </div>
  )
}

export function StatCard({
  label,
  value,
  delta,
  unit = '',
  className = ''
}: {
  label: string
  value: string | number
  delta?: { value: number; type: 'up' | 'down' }
  unit?: string
  className?: string
}) {
  return (
    <Card className={`stat-tile ${className}`}>
      <div className="stat-label">{label}</div>
      <div className="stat-value">
        {value}{unit && <span className="text-sm text-charcoal/60">{unit}</span>}
      </div>
      {delta && (
        <div className={`stat-delta ${delta.value >= 0 ? 'positive' : 'negative'}`}>
          {delta.type === 'up' ? '↑' : '↓'} {Math.abs(delta.value).toFixed(1)}%
        </div>
      )}
    </Card>
  )
}
