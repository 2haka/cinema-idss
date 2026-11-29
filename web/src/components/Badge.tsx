interface BadgeProps {
  type: 'tmdb' | 'synthetic' | 'discount' | 'success' | 'warning' | 'danger' | 'info'
  label: string
  className?: string
}

export function Badge({ type, label, className = '' }: BadgeProps) {
  const typeClasses = {
    tmdb: 'badge-tmdb',
    synthetic: 'badge-synthetic',
    discount: 'badge-warning',
    success: 'badge-success',
    warning: 'badge-warning',
    danger: 'badge-danger',
    info: 'badge-info',
  }

  return (
    <span className={`badge ${typeClasses[type]} ${className}`}>
      {label}
    </span>
  )
}
