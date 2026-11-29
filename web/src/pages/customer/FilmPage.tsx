import { useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { customerApi, type Film, type Showtime } from '../../api'
import { useEffect } from 'react'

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
  // Use UTC arithmetic so the list is timezone-independent.
  const [y, m, d] = DEMO_TODAY.split('-').map(Number)
  return Array.from({ length: WINDOW_DAYS }, (_, i) => {
    const dt = new Date(Date.UTC(y, m - 1, d + i))
    return dt.toISOString().split('T')[0]
  })
}

// Keys match the demand_tag strings returned by the API.
const DEMAND_COLORS: Record<string, string> = {
  'Quiet':        'text-sky-700 bg-sky-50 border-sky-200',
  'Popular':      'text-green-700 bg-green-50 border-green-200',
  'Filling fast': 'text-amber-700 bg-amber-50 border-amber-200',
  'Last seats':   'text-red-700 bg-red-50 border-red-200',
  'Sold out':     'text-gray-500 bg-gray-100 border-gray-200',
}

const HALL_ICON: Record<string, string> = {
  imax:    '🎭',
  premium: '⭐',
  vip:     '👑',
  standard:'🎬',
}

const FORMAT_LABEL: Record<string, string> = {
  imax:    'IMAX',
  vip:     'VIP',
  premium: 'Premium',
  standard:'Standard',
}

const FORMAT_ORDER = ['imax', 'vip', 'premium', 'standard']

export default function FilmPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [film, setFilm] = useState<Film | null>(null)
  const [showtimes, setShowtimes] = useState<Showtime[]>([])
  const [selectedDate, setSelectedDate] = useState(DEMO_TODAY)
  const [selectedFormat, setSelectedFormat] = useState<string>('')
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

  // Derive available formats sorted by FORMAT_ORDER; reset selected when formats change.
  const formats = [...new Set(showtimes.map(s => s.hall_type))]
    .sort((a, b) => FORMAT_ORDER.indexOf(a) - FORMAT_ORDER.indexOf(b))
  const activeFormat = selectedFormat && formats.includes(selectedFormat)
    ? selectedFormat
    : formats[0] ?? ''

  const byHall: Record<string, Showtime[]> = {}
  showtimes
    .filter(s => !activeFormat || s.hall_type === activeFormat)
    .forEach(s => {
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

            {/* Showtimes by format then hall */}
            {loading ? (
              <div className="text-charcoal/40 text-sm py-6">Loading showtimes…</div>
            ) : showtimes.length === 0 ? (
              <div className="text-charcoal/50 text-sm py-6 text-center">
                No showtimes for this date.
              </div>
            ) : (
              <>
                {/* Format tabs */}
                {formats.length > 0 && (
                  <div className="flex gap-2 flex-wrap mb-4">
                    {formats.map(fmt => {
                      const fmtPrices = showtimes.filter(s => s.hall_type === fmt).map(s => s.price)
                      const minP = Math.min(...fmtPrices)
                      const maxP = Math.max(...fmtPrices)
                      return (
                        <button
                          key={fmt}
                          onClick={() => setSelectedFormat(fmt)}
                          className={`flex items-center gap-1.5 px-4 py-1.5 rounded-full text-sm font-medium border transition-colors ${
                            fmt === activeFormat
                              ? 'bg-velvet text-cream border-velvet'
                              : 'bg-white text-charcoal border-charcoal/20 hover:border-velvet'
                          }`}
                        >
                          <span>{HALL_ICON[fmt]}</span>
                          <span>{FORMAT_LABEL[fmt] ?? fmt}</span>
                          <span className={`text-xs ${fmt === activeFormat ? 'text-cream/70' : 'text-charcoal/50'}`}>
                            SAR {minP === maxP ? minP : `${minP}–${maxP}`}
                          </span>
                        </button>
                      )
                    })}
                  </div>
                )}

                <div className="space-y-5">
                  {Object.entries(byHall).map(([key, times]) => {
                    const [hallType, hallId] = key.split('|')
                    const icon = HALL_ICON[hallType] ?? '🎬'
                    return (
                      <div key={key} className="bg-white rounded-2xl p-5 shadow-sm">
                        <div className="flex items-center gap-2 mb-4">
                          <span className="text-xl">{icon}</span>
                          <div>
                            <h4 className="font-semibold text-charcoal">
                              {FORMAT_LABEL[hallType] ?? hallType} Hall
                            </h4>
                            <p className="text-xs text-charcoal/50">{hallId.replace(/_/g, ' ')}</p>
                          </div>
                        </div>
                        <div className="flex flex-wrap gap-3">
                          {times.map(st => (
                            <button
                              key={st.showtime_id}
                              onClick={() => navigate(`/customer/showtime/${st.showtime_id}/seats`)}
                              className={`flex flex-col items-center px-4 py-3 rounded-xl border text-sm transition-all hover:shadow-md hover:-translate-y-0.5 ${
                                DEMAND_COLORS[st.demand_tag] ?? 'text-green-700 bg-green-50 border-green-200'
                              }`}
                            >
                              <span className="font-bold text-base">{st.slot}</span>
                              <span className="font-semibold text-sm">SAR {st.price}</span>
                              <span className="text-xs opacity-70">{st.demand_tag}</span>
                              <span className="text-xs opacity-60">{st.remaining_seats} seats</span>
                            </button>
                          ))}
                        </div>
                      </div>
                    )
                  })}
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
