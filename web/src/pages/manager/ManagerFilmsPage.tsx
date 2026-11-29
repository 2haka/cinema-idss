import { useEffect, useState } from 'react'
import { managerApi } from '../../api'

interface FilmStats {
  film_id: string
  film_title: string
  poster_url?: string
  total_shows: number
  total_booked: number
  total_capacity: number
  total_revenue: number
  avg_occupancy: number
  avg_price: number
  pending_count: number
}

function priceBandExplanation(f: FilmStats): string {
  const occ = f.avg_occupancy
  const p = f.avg_price
  const parts: string[] = []
  if (p >= 100) parts.push('VIP/IMAX hall premium')
  else if (p >= 60) parts.push('Premium hall surcharge')
  else if (p >= 45) parts.push('Standard pricing')
  else parts.push('Economy slot discount applied')
  if (occ > 0.6) parts.push('high demand drives price up')
  else if (occ < 0.3) parts.push('low occupancy — IDSS discounted to fill seats')
  else parts.push('moderate demand, near list price')
  return parts.join('; ') + '.'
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

  return (
    <div>
      <div className="flex flex-wrap gap-4 items-center justify-between mb-6">
        <h1 className="font-display text-3xl font-bold text-charcoal">Films Analytics</h1>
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
                        <p className="font-medium text-charcoal line-clamp-1">{f.film_title}</p>
                        <p className="text-xs text-charcoal/50 italic mt-0.5 max-w-xs">{priceBandExplanation(f)}</p>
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
