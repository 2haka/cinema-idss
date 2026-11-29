import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { customerApi, type Film, type Showtime } from '../../api'

const DEMO_TODAY = '2026-12-06'
const WINDOW_DAYS = 14

function dateLabel(d: string) {
  const dt = new Date(d + 'T12:00:00')
  const today = new Date(DEMO_TODAY + 'T12:00:00')
  const diff = Math.round((dt.getTime() - today.getTime()) / 86400000)
  if (diff === 0) return 'Today'
  if (diff === 1) return 'Tomorrow'
  return dt.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })
}

function dateList(): string[] {
  const today = new Date(DEMO_TODAY + 'T00:00:00')
  return Array.from({ length: WINDOW_DAYS }, (_, i) => {
    const d = new Date(today)
    d.setDate(d.getDate() + i)
    return d.toISOString().split('T')[0]
  })
}

const DEMAND_COLORS: Record<string, string> = {
  hot:    'text-red-600 bg-red-50 border-red-200',
  busy:   'text-orange-600 bg-orange-50 border-orange-200',
  normal: 'text-green-600 bg-green-50 border-green-200',
  quiet:  'text-blue-600 bg-blue-50 border-blue-200',
  empty:  'text-gray-500 bg-gray-50 border-gray-200',
}

const HALL_ICON: Record<string, string> = {
  imax:    '🎭',
  premium: '⭐',
  vip:     '👑',
  standard:'🎬',
}

export default function FilmPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [film, setFilm] = useState<Film | null>(null)
  const [showtimes, setShowtimes] = useState<Showtime[]>([])
  const [selectedDate, setSelectedDate] = useState(DEMO_TODAY)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!id) return
    setLoading(true)
    Promise.all([
      customerApi.film(Number(id)),
      customerApi.showtimes(Number(id), selectedDate),
    ])
      .then(([f, s]) => { setFilm(f); setShowtimes(s) })
      .catch(e => setError(String(e)))
      .finally(() => setLoading(false))
  }, [id, selectedDate])

  const dates = dateList()
  const byHall: Record<string, Showtime[]> = {}
  showtimes.forEach(s => {
    const key = `${s.hall_type}|${s.hall_id}`
    ;(byHall[key] ??= []).push(s)
  })

  if (loading && !film) return (
    <div className="min-h-[60vh] flex items-center justify-center">
      <div className="text-charcoal/40">Loading…</div>
    </div>
  )

  if (error || !film) return (
    <div className="min-h-[60vh] flex items-center justify-center text-red-600 text-sm">
      {error ?? 'Film not found'}
    </div>
  )

  return (
    <div className="bg-cream">
      {/* Backdrop hero */}
      <div className="relative h-[320px] bg-charcoal overflow-hidden">
        {film.backdrop_url && (
          <img
            src={film.backdrop_url}
            alt={film.title}
            className="absolute inset-0 w-full h-full object-cover opacity-50"
          />
        )}
        <div className="absolute inset-0 bg-gradient-to-t from-charcoal via-charcoal/60 to-transparent" />
        <button
          onClick={() => navigate('/customer')}
          className="absolute top-5 left-5 text-cream/70 hover:text-cream text-sm flex items-center gap-1"
        >
          ← Back
        </button>
        {/* Film card overlay */}
        <div className="absolute bottom-6 left-6 right-6 flex gap-5 items-end">
          {film.poster_url && (
            <img
              src={film.poster_url}
              alt={film.title}
              className="hidden sm:block w-24 rounded-xl shadow-2xl border border-white/10 flex-none"
            />
          )}
          <div>
            <h1 className="font-display text-cream text-3xl font-bold mb-1">{film.title}</h1>
            <div className="flex flex-wrap gap-2 items-center text-sm text-cream/70">
              {film.vote_average > 0 && <span>★ {film.vote_average.toFixed(1)}</span>}
              {film.runtime && <span>· {film.runtime} min</span>}
              {film.genres.slice(0, 3).map(g => (
                <span key={g} className="px-2 py-0.5 bg-white/10 rounded-full text-xs">{g}</span>
              ))}
            </div>
          </div>
        </div>
      </div>

      <div className="max-w-screen-xl mx-auto px-6 py-6">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* Left: synopsis + cast */}
          <div className="lg:col-span-1">
            <h3 className="font-semibold text-charcoal mb-2">Synopsis</h3>
            <p className="text-sm text-charcoal/70 leading-relaxed mb-5">{film.overview}</p>

            {film.cast && film.cast.length > 0 && (
              <>
                <h3 className="font-semibold text-charcoal mb-2">Cast</h3>
                <div className="space-y-1">
                  {film.cast.slice(0, 5).map(c => (
                    <div key={c.name} className="flex justify-between text-sm">
                      <span className="font-medium text-charcoal">{c.name}</span>
                      <span className="text-charcoal/50 italic">{c.character}</span>
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>

          {/* Right: date strip + showtimes */}
          <div className="lg:col-span-2">
            {/* Date strip */}
            <div className="flex gap-2 overflow-x-auto pb-2 -mx-2 px-2 mb-5">
              {dates.map(d => (
                <button
                  key={d}
                  onClick={() => setSelectedDate(d)}
                  className={`flex-none flex flex-col items-center px-3 py-2 rounded-xl text-xs font-medium transition-colors min-w-[60px] border ${
                    d === selectedDate
                      ? 'bg-velvet text-cream border-velvet'
                      : 'bg-white text-charcoal border-charcoal/15 hover:border-velvet'
                  }`}
                >
                  <span className="font-semibold">{dateLabel(d)}</span>
                  <span className="text-[10px] opacity-70">{d.slice(5)}</span>
                </button>
              ))}
            </div>

            {/* Showtimes by hall */}
            {loading ? (
              <div className="text-charcoal/40 text-sm py-6">Loading showtimes…</div>
            ) : Object.keys(byHall).length === 0 ? (
              <div className="text-charcoal/50 text-sm py-6 text-center">
                No showtimes for this date.
              </div>
            ) : (
              <div className="space-y-5">
                {Object.entries(byHall).map(([key, times]) => {
                  const [hallType, hallId] = key.split('|')
                  const icon = HALL_ICON[hallType] ?? '🎬'
                  return (
                    <div key={key} className="bg-white rounded-2xl p-5 shadow-sm">
                      <div className="flex items-center gap-2 mb-4">
                        <span className="text-xl">{icon}</span>
                        <div>
                          <h4 className="font-semibold text-charcoal capitalize">{hallType} Hall</h4>
                          <p className="text-xs text-charcoal/50">{hallId.replace(/_/g, ' ')}</p>
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-3">
                        {times.map(st => (
                          <button
                            key={st.showtime_id}
                            onClick={() => navigate(`/customer/showtime/${st.showtime_id}/seats`)}
                            className={`flex flex-col items-center px-4 py-3 rounded-xl border text-sm transition-all hover:shadow-md hover:-translate-y-0.5 ${
                              DEMAND_COLORS[st.demand_tag] ?? DEMAND_COLORS.normal
                            }`}
                          >
                            <span className="font-bold text-base">{st.slot}</span>
                            <span className="font-semibold text-sm">SAR {st.price}</span>
                            <span className="text-xs opacity-70 capitalize">{st.demand_tag}</span>
                            <span className="text-xs opacity-60">{st.remaining_seats} seats</span>
                          </button>
                        ))}
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
