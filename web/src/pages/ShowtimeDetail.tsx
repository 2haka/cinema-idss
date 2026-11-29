import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { api, type ShowtimeDetail } from '../api'
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip,
  ReferenceLine, BarChart, Bar, Cell
} from 'recharts'

export default function ShowtimeDetailPage() {
  const { id } = useParams<{ id: string }>()
  const [data, setData] = useState<ShowtimeDetail | null>(null)
  const [err, setErr] = useState('')
  const [approveMsg, setApproveMsg] = useState('')
  const [overridePrice, setOverridePrice] = useState('')
  const [overrideReason, setOverrideReason] = useState('')

  useEffect(() => {
    if (!id) return
    api.pricing.detail(id).then(d => setData(d as ShowtimeDetail)).catch(e => setErr(e.message))
  }, [id])

  async function handleApprove() {
    if (!data) return
    const rec = data.recommendation
    await api.decisions.submit({
      showtime_id: rec.showtime_id,
      action: 'approve',
      final_price: rec.recommended_price,
    })
    setApproveMsg('✓ Approved at SAR ' + rec.recommended_price)
  }

  async function handleOverride() {
    if (!data || !overridePrice) return
    const rec = data.recommendation
    await api.decisions.submit({
      showtime_id: rec.showtime_id,
      action: 'override',
      final_price: parseFloat(overridePrice),
      override_reason: overrideReason,
    })
    setApproveMsg('✓ Override recorded at SAR ' + overridePrice)
  }

  if (err) return <p className="text-red-600">{err}</p>
  if (!data) return <p className="text-charcoal/50">Loading…</p>

  const rec = data.recommendation
  const curve = data.revenue_curve.map(r => ({ ...r, revenue: r.exp_revenue }))

  return (
    <div className="space-y-6 max-w-5xl">
      <div className="flex items-center gap-3">
        <Link to="/manager/pricing" className="text-velvet text-sm underline">← Back</Link>
        <h1 className="text-3xl font-display font-bold text-velvet">
          {rec.hall_type.toUpperCase()} · {rec.slot}
        </h1>
        <span className="text-charcoal/60 text-sm">{rec.date as string}</span>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          ['Film', rec.film_title],
          ['Recommended', `SAR ${rec.recommended_price}`],
          ['Expected Occupancy', `${(rec.expected_occupancy * 100).toFixed(1)}%`],
          ['Expected Revenue', `SAR ${rec.expected_revenue.toFixed(0)}`],
        ].map(([l, v]) => (
          <div key={l} className="ticket-card">
            <span className="stat-badge">{l}</span>
            <span className="text-xl font-bold text-charcoal mt-1 block">{v}</span>
          </div>
        ))}
      </div>

      {/* Narrative */}
      <div className="ticket-card border-l-velvet bg-velvet/5">
        <h2 className="text-lg font-display font-bold text-velvet mb-2">Why this price?</h2>
        <p className="text-sm leading-relaxed text-charcoal">{data.narrative}</p>
      </div>

      <div className="grid md:grid-cols-2 gap-6">
        {/* Revenue curve */}
        <div className="ticket-card">
          <h2 className="text-base font-bold text-velvet mb-3">Revenue vs. Price Curve</h2>
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={curve}>
              <XAxis dataKey="price" tickFormatter={v => `${v}`} tick={{ fontSize: 11 }} />
              <YAxis tickFormatter={v => `${(v/1000).toFixed(0)}K`} tick={{ fontSize: 11 }} />
              <Tooltip formatter={(v: unknown) => [`SAR ${Number(v).toFixed(0)}`, 'Revenue']} labelFormatter={(l: unknown) => `SAR ${l}`} />
              <ReferenceLine x={rec.recommended_price} stroke="#8B1A2C" strokeDasharray="4 4" label={{ value: 'Rec.', fill: '#8B1A2C', fontSize: 11 }} />
              <Line type="monotone" dataKey="revenue" stroke="#C9A227" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>

        {/* SHAP drivers */}
        <div className="ticket-card">
          <h2 className="text-base font-bold text-velvet mb-3">Top Demand Drivers (SHAP)</h2>
          {data.shap_drivers.length === 0
            ? <p className="text-sm text-charcoal/50">No SHAP drivers available.</p>
            : (
              <ResponsiveContainer width="100%" height={200}>
                <BarChart data={data.shap_drivers} layout="vertical">
                  <XAxis type="number" tick={{ fontSize: 10 }} />
                  <YAxis type="category" dataKey="label" tick={{ fontSize: 10 }} width={110} />
                  <Tooltip formatter={(v: unknown) => [Number(v).toFixed(2), 'SHAP']} />
                  <Bar dataKey="shap_value">
                    {data.shap_drivers.map((d, i) => (
                      <Cell key={i} fill={d.shap_value >= 0 ? '#8B1A2C' : '#6B7280'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            )
          }
        </div>
      </div>

      {/* Rules applied */}
      {rec.rule_binding.length > 0 && (
        <div className="ticket-card">
          <h2 className="text-base font-bold text-velvet mb-2">Business Rules Applied</h2>
          <ul className="text-sm space-y-1">
            {rec.rule_binding.map((r, i) => (
              <li key={i} className="flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-gold flex-shrink-0" />
                {r}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Decision panel */}
      <div className="ticket-card border-l-gold">
        <h2 className="text-base font-bold text-velvet mb-3">Manager Decision</h2>
        {approveMsg
          ? <p className="text-green-700 font-semibold">{approveMsg}</p>
          : (
            <div className="space-y-3">
              <button onClick={handleApprove} className="btn-primary">
                Approve SAR {rec.recommended_price}
              </button>
              <div className="flex gap-2 items-end">
                <div>
                  <label className="text-xs font-semibold block mb-1">Override Price (SAR)</label>
                  <input
                    type="number"
                    value={overridePrice}
                    onChange={e => setOverridePrice(e.target.value)}
                    className="border border-charcoal/20 rounded px-2 py-1 w-24 text-sm"
                    placeholder="e.g. 45"
                  />
                </div>
                <div className="flex-1">
                  <label className="text-xs font-semibold block mb-1">Reason (required for override)</label>
                  <input
                    type="text"
                    value={overrideReason}
                    onChange={e => setOverrideReason(e.target.value)}
                    className="border border-charcoal/20 rounded px-2 py-1 w-full text-sm"
                    placeholder="e.g. Local event discount"
                  />
                </div>
                <button onClick={handleOverride} className="btn-secondary">Override</button>
              </div>
            </div>
          )
        }
      </div>
    </div>
  )
}
