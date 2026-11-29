import { useEffect, useState, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { customerApi, type Film } from '../../api'

function DemandBadge({ tag }: { tag: string }) {
  const styles: Record<string, string> = {
    hot: 'bg-red-500 text-white',
    busy: 'bg-orange-400 text-white',
    normal: 'bg-green-500 text-white',
    quiet: 'bg-blue-400 text-white',
    empty: 'bg-gray-400 text-white',
  }
  return (
    <span className={`text-xs font-bold uppercase px-2 py-0.5 rounded-full ${styles[tag] ?? styles.normal}`}>
      {tag}
    </span>
  )
}

function FilmCard({ film, onClick }: { film: Film; onClick: () => void }) {
  const img = film.poster_url
  return (
    <button
      onClick={onClick}
      className="group text-left bg-white rounded-xl overflow-hidden shadow hover:shadow-xl transition-all duration-200 hover:-translate-y-1"
    >
      <div className="relative aspect-[2/3] bg-charcoal/10 overflow-hidden">
        {img ? (
          <img
            src={img}
            alt={film.title}
            className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
            loading="lazy"
          />
        ) : (
          <div className="w-full h-full flex items-center justify-center text-5xl">🎬</div>
        )}
        {film.from_price != null && (
          <div className="absolute bottom-2 right-2 bg-black/70 text-gold text-xs font-bold px-2 py-1 rounded-full">
            From SAR {film.from_price}
          </div>
        )}
      </div>
      <div className="p-3">
        <h3 className="font-semibold text-sm text-charcoal line-clamp-2 leading-tight">{film.title}</h3>
        {film.vote_average > 0 && (
          <p className="text-xs text-charcoal/60 mt-1">
            ★ {film.vote_average.toFixed(1)}
            {film.runtime ? ` · ${film.runtime}m` : ''}
          </p>
        )}
      </div>
    </button>
  )
}

function HeroCarousel({ films }: { films: Film[] }) {
  const [current, setCurrent] = useState(0)
  const navigate = useNavigate()
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  const featured = films.filter(f => f.backdrop_url).slice(0, 5)

  const advance = (dir: number) => {
    setCurrent(c => (c + dir + featured.length) % featured.length)
  }

  useEffect(() => {
    timerRef.current = setTimeout(() => advance(1), 5000)
    return () => { if (timerRef.current) clearTimeout(timerRef.current) }
  }, [current, featured.length])

  if (!featured.length) return null

  const film = featured[current]

  return (
    <div className="relative h-[420px] bg-charcoal overflow-hidden group">
      {/* Backdrop */}
      <img
        key={film.id}
        src={film.backdrop_url ?? ''}
        alt={film.title}
        className="absolute inset-0 w-full h-full object-cover transition-opacity duration-700"
        style={{ opacity: 0.6 }}
      />
      {/* Gradient */}
      <div className="absolute inset-0 bg-gradient-to-t from-charcoal via-charcoal/30 to-transparent" />
      <div className="absolute inset-0 bg-gradient-to-r from-charcoal/80 via-transparent to-transparent" />

      {/* Content */}
      <div className="absolute bottom-10 left-10 right-10 flex items-end justify-between">
        <div className="max-w-lg">
          <h2 className="font-display text-cream text-4xl font-bold leading-tight mb-3 drop-shadow-lg">
            {film.title}
          </h2>
          <p className="text-cream/80 text-sm line-clamp-2 mb-4">{film.overview}</p>
          <div className="flex gap-3">
            <button
              onClick={() => navigate(`/customer/film/${film.id}`)}
              className="px-6 py-2.5 bg-gold text-charcoal rounded-full font-bold text-sm hover:bg-gold/90 transition-colors shadow-lg"
            >
              Book Tickets
            </button>
            <button
              onClick={() => navigate(`/customer/film/${film.id}`)}
              className="px-6 py-2.5 bg-white/10 text-cream rounded-full font-semibold text-sm hover:bg-white/20 transition-colors backdrop-blur-sm border border-white/20"
            >
              More Info
            </button>
          </div>
        </div>
        {film.poster_url && (
          <img
            src={film.poster_url}
            alt={film.title}
            className="hidden lg:block h-48 rounded-xl shadow-2xl border border-white/10"
          />
        )}
      </div>

      {/* Carousel controls */}
      <button
        onClick={() => advance(-1)}
        className="absolute left-4 top-1/2 -translate-y-1/2 w-10 h-10 bg-black/30 hover:bg-black/50 text-cream rounded-full flex items-center justify-center text-xl transition-colors opacity-0 group-hover:opacity-100"
      >
        ‹
      </button>
      <button
        onClick={() => advance(1)}
        className="absolute right-4 top-1/2 -translate-y-1/2 w-10 h-10 bg-black/30 hover:bg-black/50 text-cream rounded-full flex items-center justify-center text-xl transition-colors opacity-0 group-hover:opacity-100"
      >
        ›
      </button>

      {/* Dots */}
      <div className="absolute bottom-3 left-1/2 -translate-x-1/2 flex gap-1.5">
        {featured.map((_, i) => (
          <button
            key={i}
            onClick={() => setCurrent(i)}
            className={`w-2 h-2 rounded-full transition-colors ${i === current ? 'bg-gold' : 'bg-white/40'}`}
          />
        ))}
      </div>
    </div>
  )
}

type FilterGenre = 'All' | string

export default function Home() {
  const [films, setFilms] = useState<Film[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [genre, setGenre] = useState<FilterGenre>('All')
  const navigate = useNavigate()

  useEffect(() => {
    customerApi.films()
      .then(setFilms)
      .catch(e => setError(String(e)))
      .finally(() => setLoading(false))
  }, [])

  const nowShowing = films.filter(f => f.from_price != null)
  const comingSoon = films.filter(f => f.from_price == null && f.release_date >= '2026-12-06')

  const allGenres = ['All', ...Array.from(new Set(nowShowing.flatMap(f => f.genres))).sort()]
  const filtered = genre === 'All' ? nowShowing : nowShowing.filter(f => f.genres.includes(genre))

  if (loading) return (
    <div className="min-h-[60vh] flex items-center justify-center">
      <div className="text-charcoal/40 text-lg">Loading films…</div>
    </div>
  )

  if (error) return (
    <div className="min-h-[60vh] flex items-center justify-center">
      <div className="text-red-600 text-sm max-w-sm text-center">
        <p className="font-semibold mb-1">Could not load films</p>
        <p className="text-xs opacity-70">{error}</p>
        <p className="text-xs opacity-50 mt-2">Make sure the API server is running (make demo)</p>
      </div>
    </div>
  )

  return (
    <div>
      {/* Hero carousel */}
      <HeroCarousel films={nowShowing} />

      <div className="max-w-screen-xl mx-auto px-6 py-8">

        {/* Now Showing */}
        <div className="mb-10">
          <div className="flex items-center justify-between mb-5">
            <h2 className="font-display text-2xl font-bold text-charcoal">Now Showing</h2>
            {/* Genre filter */}
            <div className="flex gap-2 flex-wrap justify-end">
              {allGenres.slice(0, 7).map(g => (
                <button
                  key={g}
                  onClick={() => setGenre(g)}
                  className={`px-3 py-1 rounded-full text-xs font-medium transition-colors border ${
                    genre === g
                      ? 'bg-velvet text-cream border-velvet'
                      : 'bg-white text-charcoal border-charcoal/20 hover:border-velvet hover:text-velvet'
                  }`}
                >
                  {g}
                </button>
              ))}
            </div>
          </div>

          {filtered.length === 0 ? (
            <p className="text-charcoal/50 text-sm">No films match this genre in the booking window.</p>
          ) : (
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-4">
              {filtered.map(f => (
                <FilmCard key={f.id} film={f} onClick={() => navigate(`/customer/film/${f.id}`)} />
              ))}
            </div>
          )}
        </div>

        {/* Film-strip divider */}
        <div className="film-strip mb-8" />

        {/* Coming Soon / In Cinemas this year */}
        {comingSoon.length > 0 && (
          <div>
            <div className="flex items-baseline gap-3 mb-5">
              <h2 className="font-display text-2xl font-bold text-charcoal">In Cinemas This Year</h2>
              <span className="text-sm text-charcoal/40">{comingSoon.length} films</span>
            </div>
            <div className="flex gap-4 overflow-x-auto pb-2 -mx-2 px-2">
              {comingSoon.slice(0, 30).map(f => (
                <div key={f.id} className="flex-none w-36">
                  <div className="relative aspect-[2/3] bg-charcoal/10 rounded-xl overflow-hidden mb-2">
                    {f.poster_url ? (
                      <img src={f.poster_url} alt={f.title} className="w-full h-full object-cover" loading="lazy" />
                    ) : (
                      <div className="w-full h-full flex items-center justify-center text-3xl">🎬</div>
                    )}
                    <div className="absolute inset-0 bg-black/30 flex items-center justify-center opacity-0 hover:opacity-100 transition-opacity">
                      <span className="text-cream text-xs font-semibold">Coming Soon</span>
                    </div>
                  </div>
                  <p className="text-xs font-medium text-charcoal line-clamp-2 leading-tight">{f.title}</p>
                  <p className="text-xs text-charcoal/50 mt-0.5">{f.release_date}</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
