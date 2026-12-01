import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { managerApi } from '../../api'
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, ReferenceLine
} from 'recharts'

interface AnalysisData {
  showtime_id: string
  film_title?: string
  date?: string
  slot?: string
  hall_type?: string
  capacity?: number
  booked_seats?: number
  recommended_price?: number
  approved_price?: number
  list_price?: number
  status?: string
  price_index?: number
  demand_forecast?: Record<string, unknown>
  demand_drivers?: Array<{ factor: string; effect: string; value: unknown; impact_pct?: number }>
  price_breakdown?: Array<{ label: string; delta: number; reason: string }>
  revenue_curve?: Array<{ price: number; exp_tickets: number; exp_revenue: number }>
  rules_applied?: Array<{ rule: string; triggered: boolean; note?: string }>
  past_similar?: Array<{ date: string; slot: string; tickets_sold: number; capacity: number; avg_price_paid: number }>
  narrative?: string
}

export default function AnalysisPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [data, setData] = useState<AnalysisData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [overridePrice, setOverridePrice] = useState('')
  const [overrideReason, setOverrideReason] = useState('')
  const [overriding, setOverriding] = useState(false)
  const [approving, setApproving] = useState(false)

  useEffect(() => {
    if (!id) return
    managerApi.analysis(id)
      .then(d => { setData(d as unknown as AnalysisData) })
      .catch(e => setError(String(e)))
      .finally(() => setLoading(false))
  }, [id])

  const handleApprove = async () => {
    if (!id) return
    setApproving(true)
    try {
      await managerApi.approve(id)
      setData(d => d ? { ...d, status: 'approved', approved_price: d.recommended_price } : d)
    } finally {
      setApproving(false)
    }
  }

  const handleOverride = async () => {
    if (!id || !overridePrice || !overrideReason) return
    setOverriding(true)
    try {
      await managerApi.override(id, Number(overridePrice), overrideReason)
      setData(d => d ? { ...d, status: 'override', approved_price: Number(overridePrice) } : d)
      setOverridePrice('')
      setOverrideReason('')
    } finally {
      setOverriding(false)
    }
  }

  if (loading) return <div className="text-charcoal/40 py-16 text-center">Loading analysis…</div>
  if (error || !data) return (
    <div className="text-red-500 py-16 text-center text-sm">
      {error ?? 'Showtime not found'}
    </div>
  )

  const occ = (data.booked_seats ?? 0) / (data.capacity ?? 1)

  return (
    <div>
      {/* Back */}
      <button onClick={() => navigate(-1)} className="text-charcoal/50 hover:text-charcoal text-sm mb-4 flex items-center gap-1">
        ← Back
      </button>

      <div className="flex flex-wrap gap-4 items-start justify-between mb-6">
        <div>
          <h1 className="font-display text-2xl font-bold text-charcoal">{data.film_title ?? data.showtime_id}</h1>
          <p className="text-charcoal/50 text-sm mt-0.5">
            {data.date} · {data.slot} · <span className="capitalize">{data.hall_type}</span>
          </p>
        </div>
        {/* Status + actions */}
        <div className="flex gap-2">
          {data.status === 'pending' && (
            <button
              onClick={handleApprove}
              disabled={approving}
              className="px-4 py-2 bg-green-600 text-white rounded-xl text-sm font-semibold hover:bg-green-700 transition-colors"
            >
              {approving ? '…' : '✓ Approve'}
            </button>
          )}
          <span className={`px-3 py-1.5 rounded-xl text-xs font-bold uppercase ${
            data.status === 'approved' ? 'bg-green-100 text-green-700'
            : data.status === 'pending' ? 'bg-orange-100 text-orange-700'
            : 'bg-blue-100 text-blue-700'
          }`}>
            {data.status ?? 'approved'}
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5 mb-6">
        {/* Price summary */}
        <div className="bg-white rounded-2xl shadow-sm p-5">
          <h2 className="font-semibold text-charcoal mb-3 text-sm">Price</h2>
          <div className="space-y-2 text-sm">
            <div className="flex justify-between"><span className="text-charcoal/60">List price</span><span>SAR {data.list_price}</span></div>
            <div className="flex justify-between"><span className="text-charcoal/60">IDSS recommended</span><span className="font-semibold text-velvet">SAR {data.recommended_price}</span></div>
            <div className="flex justify-between font-bold border-t pt-2 mt-2"><span>Approved price</span><span className="text-charcoal">SAR {data.approved_price}</span></div>
            {data.price_index != null && (
              <p className="text-xs text-charcoal/40">Price index: {data.price_index?.toFixed(2)}×</p>
            )}
          </div>
        </div>

        {/* Occupancy */}
        <div className="bg-white rounded-2xl shadow-sm p-5">
          <h2 className="font-semibold text-charcoal mb-3 text-sm">Occupancy</h2>
          <div className="text-3xl font-bold text-charcoal mb-1">{(occ * 100).toFixed(0)}%</div>
          <div className="h-2 bg-charcoal/10 rounded-full overflow-hidden mb-2">
            <div className="h-full bg-velvet rounded-full" style={{ width: `${occ * 100}%` }} />
          </div>
          <p className="text-xs text-charcoal/50">
            {data.booked_seats} booked · {(data.capacity ?? 0) - (data.booked_seats ?? 0)} remaining · {data.capacity} total
          </p>
        </div>

        {/* Demand forecast */}
        <div className="bg-white rounded-2xl shadow-sm p-5">
          <h2 className="font-semibold text-charcoal mb-3 text-sm">Demand Forecast</h2>
          {data.demand_forecast ? (
            <div className="space-y-1 text-sm">
              {Object.entries(data.demand_forecast).map(([k, v]) => (
                <div key={k} className="flex justify-between">
                  <span className="text-charcoal/60 capitalize">{k.replace(/_/g, ' ')}</span>
                  <span className="font-medium">{typeof v === 'number' ? v.toFixed(2) : String(v)}</span>
                </div>
              ))}
            </div>
          ) : <p className="text-charcoal/40 text-sm">No forecast data</p>}
        </div>
      </div>

      {/* Price breakdown */}
      {data.price_breakdown && data.price_breakdown.length > 0 && (
        <div className="bg-white rounded-2xl shadow-sm p-5 mb-5">
          <h2 className="font-semibold text-charcoal mb-3">Price Breakdown (Sequential Attribution)</h2>
          <div className="space-y-1">
            {data.price_breakdown.map((line, i) => (
              <div key={i} className="flex justify-between items-center py-1.5 border-b border-charcoal/5 last:border-0 text-sm">
                <div>
                  <p className="font-medium text-charcoal">{line.label}</p>
                  <p className="text-xs text-charcoal/50">{line.reason}</p>
                </div>
                <span className={`font-semibold ml-4 ${line.delta >= 0 ? 'text-charcoal' : 'text-green-600'}`}>
                  {line.delta === 0 ? '—' : `${line.delta > 0 ? '+' : ''}${line.delta.toFixed(0)}`}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Demand drivers (SHAP) */}
      {data.demand_drivers && data.demand_drivers.length > 0 && (
        <div className="bg-white rounded-2xl shadow-sm p-5 mb-5">
          <h2 className="font-semibold text-charcoal mb-1">Why This Price? — What Drives Demand</h2>
          <p className="text-xs text-charcoal/60 mb-3">
            SHAP contributions to this showtime's forecast, relative to an average showtime.
          </p>
          <div className="space-y-2">
            {data.demand_drivers.map((d, i) => {
              const width = Math.min(Math.abs(d.impact_pct ?? 0), 100)
              return (
                <div key={i} className="grid grid-cols-[10rem_1fr_14rem] items-center gap-3 text-sm">
                  <span className="text-charcoal/70 capitalize">{d.factor}</span>
                  <div className="h-3 bg-cream rounded">
                    <div className={`h-3 rounded ${d.effect === 'positive' ? 'bg-green-600' : 'bg-velvet'}`}
                         style={{ width: `${width}%` }} />
                  </div>
                  <span className={d.effect === 'positive' ? 'text-green-700' : 'text-velvet'}>{String(d.value)}</span>
                </div>
              )
            })}
          </div>
        </div>
      )}

      {/* Business rules */}
      {data.rules_applied && data.rules_applied.length > 0 && (
        <div className="bg-white rounded-2xl shadow-sm p-5 mb-5">
          <h2 className="font-semibold text-charcoal mb-3">Business Rules Applied</h2>
          <div className="space-y-1">
            {data.rules_applied.map((r, i) => (
              <div key={i} className="flex items-center gap-2 text-sm py-1">
                <span className={r.triggered ? 'text-orange-500' : 'text-green-500'}>{r.triggered ? '⚠' : '✓'}</span>
                <span className={r.triggered ? 'font-medium text-charcoal' : 'text-charcoal/60'}>{r.rule}</span>
                {r.note && <span className="text-xs text-charcoal/40 italic ml-auto">{r.note}</span>}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Revenue curve */}
      {data.revenue_curve && data.revenue_curve.length > 1 && (
        <div className="bg-white rounded-2xl shadow-sm p-5 mb-5">
          <h2 className="font-semibold text-charcoal mb-3">Revenue vs. Price Curve</h2>
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={data.revenue_curve}>
              <XAxis dataKey="price" tickFormatter={v => `SAR ${v}`} tick={{ fontSize: 10 }} />
              <YAxis tickFormatter={v => `SAR ${Number(v).toFixed(0)}`} tick={{ fontSize: 10 }} width={60} domain={['auto', 'auto']} />
              <Tooltip formatter={(v: unknown) => [`SAR ${Number(v).toFixed(0)}`, 'Revenue']} labelFormatter={(l: unknown) => `SAR ${l}`} />
              <ReferenceLine x={data.recommended_price} stroke="#8B1A2C" strokeDasharray="4 4" label={{ value: 'Rec.', fill: '#8B1A2C', fontSize: 10 }} />
              <Line type="monotone" dataKey="exp_revenue" stroke="#C9A227" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
          <p className="text-xs text-charcoal/40 mt-1">Dashed line = IDSS recommended price</p>
        </div>
      )}

      {/* Narrative */}
      {data.narrative && (
        <div className="bg-velvet/5 border-l-4 border-velvet rounded-2xl p-5 mb-5">
          <h2 className="font-semibold text-charcoal mb-2 text-sm">Why This Price? (Narrative)</h2>
          <p className="text-sm text-charcoal/80 leading-relaxed">{data.narrative}</p>
        </div>
      )}

      {/* Past similar showtimes */}
      {data.past_similar && data.past_similar.length > 0 && (
        <div className="bg-white rounded-2xl shadow-sm p-5 mb-5">
          <h2 className="font-semibold text-charcoal mb-3">Past Similar Showtimes</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-charcoal/10 text-xs text-charcoal/50 uppercase">
                  <th className="text-left pb-2 pr-4">Date</th>
                  <th className="text-left pb-2 pr-4">Slot</th>
                  <th className="text-right pb-2 pr-4">Sold</th>
                  <th className="text-right pb-2 pr-4">Occ.</th>
                  <th className="text-right pb-2">Avg Price</th>
                </tr>
              </thead>
              <tbody>
                {data.past_similar.slice(0, 5).map((p, i) => (
                  <tr key={i} className="border-b border-charcoal/5">
                    <td className="py-1.5 pr-4 font-mono">{p.date}</td>
                    <td className="py-1.5 pr-4">{p.slot}</td>
                    <td className="py-1.5 pr-4 text-right">{p.tickets_sold}</td>
                    <td className="py-1.5 pr-4 text-right">{((p.tickets_sold / Math.max(p.capacity, 1)) * 100).toFixed(0)}%</td>
                    <td className="py-1.5 text-right font-semibold">SAR {p.avg_price_paid?.toFixed(0) ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Override */}
      <div className="bg-white rounded-2xl shadow-sm p-5">
        <h2 className="font-semibold text-charcoal mb-3">Manual Override</h2>
        <div className="flex gap-3 flex-wrap">
          <input
            type="number"
            placeholder="Override price (SAR)"
            value={overridePrice}
            onChange={e => setOverridePrice(e.target.value)}
            className="border border-charcoal/20 rounded-xl px-3 py-2 text-sm w-48 focus:outline-none focus:border-velvet"
          />
          <input
            type="text"
            placeholder="Reason for override"
            value={overrideReason}
            onChange={e => setOverrideReason(e.target.value)}
            className="border border-charcoal/20 rounded-xl px-3 py-2 text-sm flex-1 min-w-48 focus:outline-none focus:border-velvet"
          />
          <button
            onClick={handleOverride}
            disabled={overriding || !overridePrice || !overrideReason}
            className="px-4 py-2 bg-blue-600 text-white rounded-xl text-sm font-semibold hover:bg-blue-700 transition-colors disabled:opacity-30"
          >
            {overriding ? '…' : 'Apply Override'}
          </button>
        </div>
      </div>
    </div>
  )
}
