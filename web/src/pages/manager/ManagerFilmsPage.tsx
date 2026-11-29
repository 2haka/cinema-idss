import { useEffect, useState } from 'react'
import { managerApi } from '../../api'

interface FilmStats {
  film_id: string
  film_title: string
  poster_url?: string
  is_synthetic: boolean
  total_shows: number
  total_booked: number
  total_capacity: number
  total_revenue: number
  avg_occupancy: number
  avg_price: number
  avg_list_price: number
  price_driver: string
  pricing_mode: string
  pending_count: number
}

export default function ManagerFilmsPage() {
  const [films, setFilms] = useState<FilmStats[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [sort, setSort] = useState<'revenue' | 'occupancy' | 'shows'>('revenue')

  useEffect(() => {
    managerApi.films()
      .then(d => setFilms(d as FilmStats[]))
      .catch(e => setError(String(e)))
      .finally(() => setLoading(false))
  }, [])

  const sorted = [...films].sort((a, b) => {
    if (sort === 'revenue') return b.total_revenue - a.total_revenue
    if (sort === 'occupancy') return b.avg_occupancy - a.avg_occupancy
    return b.total_shows - a.total_shows
  })

  // Pricing mode comes from the first record (all share the same live mode)
  const mode = films.length > 0 ? films[0].pricing_mode : 'idss'

  return (
    <div>
      <div className="flex flex-wrap gap-4 items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <h1 className="font-display text-3xl font-bold text-charcoal">Films Analytics</h1>
          <span className={`text-xs font-semibold px-2.5 py-1 rounded-full border ${
            mode === 'idss'
              ? 'bg-velvet/10 text-velvet border-velvet/30'
              : 'bg-charcoal/10 text-charcoal/60 border-charcoal/20'
          }`}>
            {mode === 'idss' ? 'Dynamic pricing' : 'Fixed pricing'}
          </span>
        </div>
        <div className="flex gap-2">
          {(['revenue', 'occupancy', 'shows'] as const).map(s => (
            <button
              key={s}
              onClick={() => setSort(s)}
              className={`px-3 py-1.5 rounded-xl text-xs font-medium border transition-colors capitalize ${
                sort === s ? 'bg-velvet text-cream border-velvet' : 'bg-white text-charcoal border-charcoal/15 hover:border-velvet'
              }`}
            >
              {s}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <div className="text-charcoal/40 py-10 text-center">Loading…</div>
      ) : error ? (
        <div className="text-red-500 py-10 text-center text-sm">{error}</div>
      ) : (
        <div className="bg-white rounded-2xl shadow-sm overflow-hidden">
          <table className="w-full text-sm">
            <thead className="border-b border-charcoal/10">
              <tr>
                <th className="text-left px-5 py-3 text-xs font-semibold text-charcoal/50 uppercase">Film</th>
                <th className="px-4 py-3 text-xs font-semibold text-charcoal/50 uppercase text-right">Shows</th>
                <th className="px-4 py-3 text-xs font-semibold text-charcoal/50 uppercase text-right">Occupancy</th>
                <th className="px-4 py-3 text-xs font-semibold text-charcoal/50 uppercase text-right">Avg Price</th>
                <th className="px-4 py-3 text-xs font-semibold text-charcoal/50 uppercase text-right">Revenue</th>
                <th className="px-4 py-3 text-xs font-semibold text-charcoal/50 uppercase text-right">Pending</th>
              </tr>
            </thead>
            <tbody>
              {sorted.map((f, i) => (
                <tr key={f.film_id} className={`border-b border-charcoal/5 hover:bg-cream/30 transition-colors ${i % 2 === 0 ? '' : 'bg-charcoal/2'}`}>
                  <td className="px-5 py-3">
                    <div className="flex items-center gap-3">
                      {f.poster_url && (
                        <img src={f.poster_url} alt={f.film_title} className="w-8 h-12 object-cover rounded-md flex-none" loading="lazy" />
                      )}
                      <div>
                        <div className="flex items-center gap-2">
                          <p className="font-medium text-charcoal line-clamp-1">{f.film_title}</p>
                          {f.is_synthetic ? (
                            <span className="flex-none text-[10px] font-bold px-1.5 py-0.5 rounded bg-orange-100 text-orange-700 border border-orange-200">
                              Invented for simulation
                            </span>
                          ) : (
                            <span className="flex-none text-[10px] font-semibold px-1.5 py-0.5 rounded bg-sky-50 text-sky-700 border border-sky-200">
                              TMDB
                            </span>
                          )}
                        </div>
                        {/* Only show discount label in IDSS mode when price is below list AND occupancy is low (<25%) */}
                        {mode === 'idss' && f.avg_occupancy < 0.25 && f.avg_price < f.avg_list_price ? (
                          <p className="text-xs text-charcoal/50 italic mt-0.5 max-w-xs">
                            Low occupancy discount
                            <span className="not-italic text-charcoal/40 ml-1">
                              · SAR {f.avg_price.toFixed(0)} vs list SAR {f.avg_list_price.toFixed(0)}
                            </span>
                          </p>
                        ) : (f.avg_list_price > 0 && f.avg_price !== f.avg_list_price) ? (
                          <p className="text-xs text-charcoal/50 mt-0.5 max-w-xs">
                            SAR {f.avg_price.toFixed(0)} vs list SAR {f.avg_list_price.toFixed(0)}
                          </p>
                        ) : null}
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-right text-charcoal">{f.total_shows}</td>
                  <td className="px-4 py-3 text-right">
                    <div className="flex items-center justify-end gap-2">
                      <div className="w-16 h-1.5 bg-charcoal/10 rounded-full overflow-hidden">
                        <div className="h-full bg-velvet/70 rounded-full" style={{ width: `${f.avg_occupancy * 100}%` }} />
                      </div>
                      <span className="text-charcoal font-medium">{(f.avg_occupancy * 100).toFixed(0)}%</span>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-right text-charcoal">SAR {f.avg_price?.toFixed(0)}</td>
                  <td className="px-4 py-3 text-right font-semibold text-charcoal">
                    {f.total_revenue > 1000
                      ? `SAR ${(f.total_revenue / 1000).toFixed(1)}k`
                      : `SAR ${f.total_revenue.toFixed(0)}`}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {f.pending_count > 0 ? (
                      <span className="bg-orange-100 text-orange-700 text-xs font-bold px-2 py-0.5 rounded-full">{f.pending_count}</span>
                    ) : (
                      <span className="text-charcoal/20">—</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
