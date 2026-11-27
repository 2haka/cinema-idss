import { useEffect, useState } from 'react'
import { api, type KPIs } from '../api'
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip
} from 'recharts'

const DAY_NAMES = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

function StatCard({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="ticket-card flex flex-col gap-1">
      <span className="stat-badge">{label}</span>
      <span className="text-3xl font-display font-bold text-velvet">{value}</span>
      {sub && <span className="text-xs text-charcoal/60">{sub}</span>}
    </div>
  )
}

export default function Overview() {
  const [kpis, setKpis] = useState<KPIs | null>(null)
  const [err, setErr] = useState<string>('')

  useEffect(() => {
    api.overview().then(setKpis).catch(e => setErr(e.message))
  }, [])

  if (err) return <p className="text-red-600">{err}</p>
  if (!kpis) return <p className="text-charcoal/50">Loading…</p>

  const heatSlots = [...new Set(kpis.price_heatmap.map(r => r.slot))].sort()
  const heatDayNums = [...new Set(kpis.price_heatmap.map(r => r.day_of_week))].sort((a, b) => a - b)

  const barData = heatSlots.map(slot => {
    const row: Record<string, unknown> = { slot }
    heatDayNums.forEach(d => {
      const cell = kpis.price_heatmap.find(r => r.slot === slot && r.day_of_week === d)
      row[DAY_NAMES[d]] = cell?.avg_price ?? 0
    })
    return row
  })

  const dayColors = ['#8B1A2C', '#C9A227', '#2C2C2C', '#6B7280', '#9CA3AF', '#D1D5DB', '#F3F4F6']

  const avgPrice = kpis.price_heatmap.length > 0
    ? kpis.price_heatmap.reduce((s, r) => s + r.avg_price, 0) / kpis.price_heatmap.length
    : 0

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-display font-bold text-velvet">Weekly Overview</h1>
        <p className="text-sm text-charcoal/60 mt-1">{kpis.week_label}</p>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard
          label="Expected Revenue"
          value={`SAR ${(kpis.total_revenue / 1000).toFixed(0)}K`}
          sub="at recommended prices"
        />
        <StatCard
          label="Avg Ticket Price"
          value={`SAR ${avgPrice.toFixed(0)}`}
          sub="across all hall types"
        />
        <StatCard
          label="Avg Occupancy"
          value={`${(kpis.avg_occupancy * 100).toFixed(1)}%`}
          sub="expected fill rate"
        />
        <StatCard
          label="Low Demand Alerts"
          value={String(kpis.low_demand_alerts)}
          sub={`${kpis.sold_out_count} sold-out showtimes`}
        />
      </div>

      <div className="ticket-card">
        <h2 className="text-lg font-display font-bold mb-4 text-velvet">
          Average Recommended Price — Day × Slot Heatmap
        </h2>
        <ResponsiveContainer width="100%" height={260}>
          <BarChart data={barData} barGap={2}>
            <XAxis dataKey="slot" tick={{ fontSize: 11 }} />
            <YAxis tick={{ fontSize: 11 }} tickFormatter={v => `SAR ${v}`} />
            <Tooltip formatter={(v: unknown) => [`SAR ${Number(v).toFixed(0)}`, '']} />
            {heatDayNums.map((d, i) => (
              <Bar key={d} dataKey={DAY_NAMES[d]} name={DAY_NAMES[d]} stackId="a" fill={dayColors[i % dayColors.length]} />
            ))}
          </BarChart>
        </ResponsiveContainer>
        <p className="text-xs text-charcoal/50 mt-2">
          Stacked bars show each day's contribution. Hover for exact prices.
        </p>
      </div>
    </div>
  )
}
