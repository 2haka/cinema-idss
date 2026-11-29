import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type ShowtimeRow } from '../api'

const HALL_COLORS: Record<string, string> = {
  standard: 'bg-blue-100 text-blue-800',
  premium:  'bg-purple-100 text-purple-800',
  imax:     'bg-velvet/10 text-velvet',
  vip:      'bg-gold/20 text-yellow-800',
}

export default function Pricing() {
  const [date, setDate] = useState(new Date(2026, 11, 6).toISOString().split('T')[0])
  const [rows, setRows] = useState<ShowtimeRow[]>([])
  const [loading, setLoading] = useState(false)
  const [err, setErr] = useState('')

  function load(d: string) {
    setLoading(true); setErr('')
    api.pricing.byDate(d)
      .then(setRows)
      .catch(e => setErr(e.message))
      .finally(() => setLoading(false))
  }

  useEffect(() => { load(date) }, [])

  const hallOrder = ['imax', 'vip', 'premium', 'standard']
  const sorted = [...rows].sort((a, b) => {
    const hi = hallOrder.indexOf(a.hall_type) - hallOrder.indexOf(b.hall_type)
    return hi || a.slot.localeCompare(b.slot)
  })

  return (
    <div className="space-y-5">
      <div className="flex items-end gap-4">
        <div>
          <h1 className="text-3xl font-display font-bold text-velvet">Pricing Planner</h1>
          <p className="text-sm text-charcoal/60 mt-1">Recommended prices for each showtime</p>
        </div>
        <div className="ml-auto flex gap-2 items-end">
          <input
            type="date"
            value={date}
            onChange={e => setDate(e.target.value)}
            className="border border-charcoal/20 rounded-lg px-3 py-2 text-sm"
          />
          <button onClick={() => load(date)} className="btn-primary">Load</button>
        </div>
      </div>

      {err && <p className="text-red-600 text-sm">{err}</p>}
      {loading && <p className="text-charcoal/50">Loading showtimes…</p>}

      {!loading && rows.length > 0 && (
        <div className="overflow-x-auto rounded-xl border border-charcoal/10 shadow-sm">
          <table className="w-full text-sm">
            <thead className="bg-velvet text-cream">
              <tr>
                {['Hall', 'Type', 'Slot', 'Film', 'Rec. Price', 'Base', 'Δ Rev SAR', 'Occ.', 'Actions'].map(h => (
                  <th key={h} className="px-3 py-2 text-left font-semibold text-xs uppercase tracking-wide">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sorted.map((r, i) => (
                <tr key={r.showtime_id} className={i % 2 === 0 ? 'bg-white' : 'bg-cream/40'}>
                  <td className="px-3 py-2 font-mono text-xs">{r.hall_id}</td>
                  <td className="px-3 py-2">
                    <span className={`px-2 py-0.5 rounded text-xs font-semibold ${HALL_COLORS[r.hall_type] ?? ''}`}>
                      {r.hall_type.toUpperCase()}
                    </span>
                  </td>
                  <td className="px-3 py-2 font-mono">{r.slot}</td>
                  <td className="px-3 py-2 max-w-[180px] truncate" title={r.film_title}>{r.film_title}</td>
                  <td className="px-3 py-2 font-bold text-velvet">SAR {r.recommended_price}</td>
                  <td className="px-3 py-2 text-charcoal/60">SAR {r.base_price}</td>
                  <td className={`px-3 py-2 font-semibold ${r.revenue_change >= 0 ? 'text-green-700' : 'text-red-600'}`}>
                    {r.revenue_change >= 0 ? '+' : ''}SAR {r.revenue_change.toFixed(0)}
                  </td>
                  <td className="px-3 py-2">{(r.expected_occupancy * 100).toFixed(1)}%</td>
                  <td className="px-3 py-2">
                    <Link
                      to={`/manager/pricing/${r.showtime_id}`}
                      className="text-velvet underline text-xs hover:text-gold"
                    >
                      Detail
                    </Link>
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
