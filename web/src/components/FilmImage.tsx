import { useState, type CSSProperties } from 'react'

/**
 * Posters and backdrops come from the local TMDB cache, which is not committed.
 * When an image is missing or fails to load (fresh clone, no API key, offline demo),
 * show a typographic poster in the brand colours instead of a broken image.
 */
export function Poster({ src, title, className = '', loading }: {
  src?: string | null
  title: string
  className?: string
  loading?: 'lazy' | 'eager'
}) {
  const [failed, setFailed] = useState(false)
  if (src && !failed) {
    return <img src={src} alt={title} className={className} loading={loading} onError={() => setFailed(true)} />
  }
  return (
    <div
      role="img"
      aria-label={title}
      className={`${className} aspect-[2/3] flex flex-col justify-between bg-gradient-to-b from-velvet to-charcoal p-3`}
    >
      <div className="h-1.5 border-y border-dashed border-gold/60" />
      <span className="font-display font-bold text-cream text-center leading-tight line-clamp-4">{title}</span>
      <div className="h-1.5 border-y border-dashed border-gold/60" />
    </div>
  )
}

/** A backdrop that disappears instead of showing a broken-image icon. */
export function Backdrop({ src, alt, className = '', style }: {
  src?: string | null
  alt: string
  className?: string
  style?: CSSProperties
}) {
  const [failed, setFailed] = useState(false)
  if (!src || failed) return null
  return <img src={src} alt={alt} className={className} style={style} onError={() => setFailed(true)} />
}
