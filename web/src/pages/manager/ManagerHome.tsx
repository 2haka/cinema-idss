import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { managerApi, type ManagerOverview } from '../../api'

function ModeToggle({ mode, onChange }: { mode: string; onChange: (m: string) => void }) {
  const [loading, setLoading] = useState(false)

  const toggle = async () => {
    const next = mode === 'idss' ? 'fixed' : 'idss'
    setLoading(true)
    try {
      await managerApi.setPricingMode(next, `Demo toggle to ${next}`)
      onChange(next)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex items-center gap-3">
      <span className="text-sm text-charcoal/70">Pricing Mode:</span>
      <button
        onClick={toggle}
        disabled={loading}
        className={`flex items-center gap-2 px-4 py-1.5 rounded-full text-sm font-bold transition-all ${
          mode === 'idss'
            ? 'bg-velvet text-cream'
            : 'bg-charcoal/20 text-charcoal'
        }`}
      >
        {mode === 'idss' ? '⚡ IDSS Dynamic' : '📌 Fixed Price'}
        {loading && ' …'}
      </button>
      <span className="text-xs text-charcoal/40">
        {mode === 'idss' ? 'AI-driven pricing active' : 'Standard list price shown'}
      </span>
    </div>
  )
}

function KPICard({ label, value, sub, accent }: { label: string; value: string; sub?: string; accent?: string }) {
  return (
    <div className={`bg-white rounded-2xl p-5 shadow-sm border-l-4 ${accent ?? 'border-gold'}`}>
      <p className="text-xs text-charcoal/50 font-semibold uppercase tracking-wider mb-1">{label}</p>
      <p className="text-2xl font-bold text-charcoal">{value}</p>
      {sub && <p className="text-xs text-charcoal/50 mt-0.5">{sub}</p>}
    </div>
  )
}

export default function ManagerHomePage() {
  const navigate = useNavigate()
  const [data, setData] = useState<ManagerOverview | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const loadData = () => {
    managerApi.overview()
      .then(setData)
      .catch(e => setError(String(e)))
      .finally(() => setLoading(false))
  }

  useEffect(() => { loadData() }, [])

  const handleModeChange = (mode: string) => {
    setData(d => d ? { ...d, mode } : d)
  }

  if (loading) return (
    <div className="min-h-[60vh] flex items-center justify-center text-charcoal/40">Loading…</div>
  )

  if (error || !data) return (
    <div className="min-h-[60vh] flex items-center justify-center">
      <div className="text-red-600 text-sm text-center max-w-xs">
        <p className="font-semibold mb-1">Could not load manager data</p>
        <p className="text-xs opacity-70">{error}</p>
        <p className="text-xs opacity-50 mt-2">Make sure the API is running and demo is seeded (make demo)</p>
        <button onClick={loadData} className="mt-3 px-4 py-1.5 bg-velvet text-cream rounded-lg text-xs hover:bg-velvet/90">Retry</button>
      </div>
    </div>
  )

  const totals = data.totals
  const totalIdssRev = data.days.reduce((s, d) => s + d.expected_revenue_idss, 0)
  const totalFixedRev = data.days.reduce((s, d) => s + d.expected_revenue_fixed, 0)
  const revLift = totalFixedRev > 0 ? ((totalIdssRev - totalFixedRev) / totalFixedRev * 100) : 0

  return (
    <div>
      {/* Header */}
      <div className="flex flex-wrap gap-4 items-start justify-between mb-6">
        <div>
          <h1 className="font-display text-3xl font-bold text-charcoal">Manager Overview</h1>
          <p className="text-charcoal/50 text-sm mt-0.5">Demo today: 2026-12-06 · 14-day booking window</p>
        </div>
        <div className="flex gap-2 flex-wrap">
          <ModeToggle mode={data.mode} onChange={handleModeChange} />
          <button
            onClick={() => navigate('/manager/board')}
            className="px-4 py-2 bg-velvet text-cream rounded-xl text-sm font-semibold hover:bg-velvet/90 transition-colors"
          >
            Pricing Board →
          </button>
        </div>
      </div>

      {/* Alerts */}
      {data.alerts.length > 0 && (
        <div className="mb-5 space-y-2">
          {data.alerts.map((a, i) => (
            <div key={i} className={`flex gap-2 items-start px-4 py-3 rounded-xl text-sm ${
              a.type === 'warning' ? 'bg-orange-50 border border-orange-200 text-orange-700'
              : a.type === 'info' ? 'bg-blue-50 border border-blue-200 text-blue-700'
              : 'bg-gold/15 border border-gold/30 text-charcoal'
            }`}>
              <span>{a.type === 'warning' ? '⚠' : 'ℹ'}</span>
              <span>{a.message}</span>
            </div>
          ))}
        </div>
      )}

      {/* KPI row */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
        <KPICard
          label="Total Shows"
          value={String(totals.total_shows)}
          sub="in booking window"
          accent="border-gold"
        />
        <KPICard
          label="Avg Occupancy"
          value={`${(totals.avg_occupancy * 100).toFixed(0)}%`}
          sub={`${totals.total_booked} / ${totals.total_capacity} seats`}
          accent="border-velvet"
        />
        <KPICard
          label="IDSS Revenue"
          value={`SAR ${(totalIdssRev / 1000).toFixed(0)}k`}
          sub="14-day expected"
          accent="border-green-400"
        />
        <KPICard
          label="Revenue Lift"
          value={`${revLift >= 0 ? '+' : ''}${revLift.toFixed(1)}%`}
          sub="IDSS vs fixed price"
          accent={revLift >= 0 ? 'border-green-400' : 'border-red-400'}
        />
      </div>

      {/* 7-day chart */}
      <div className="bg-white rounded-2xl shadow-sm p-5 mb-6">
        <h2 className="font-semibold text-charcoal mb-4">7-Day Revenue Forecast</h2>
        <div className="space-y-2">
          {data.days.slice(0, 7).map(day => {
            const maxRev = Math.max(...data.days.map(d => d.expected_revenue_idss))
            const pct = maxRev > 0 ? (day.expected_revenue_idss / maxRev) * 100 : 0
            const pctFixed = maxRev > 0 ? (day.expected_revenue_fixed / maxRev) * 100 : 0
            return (
              <div key={day.date} className="flex items-center gap-3">
                <span className="text-xs text-charcoal/50 w-20 flex-none">{day.date.slice(5)}</span>
                <div className="flex-1 relative h-6 bg-charcoal/5 rounded-full overflow-hidden">
                  <div
                    className="absolute left-0 top-0 h-full bg-charcoal/15 rounded-full"
                    style={{ width: `${pctFixed}%` }}
                  />
                  <div
                    className="absolute left-0 top-0 h-full bg-velvet/70 rounded-full"
                    style={{ width: `${pct}%` }}
                  />
                </div>
                <span className="text-xs font-semibold text-charcoal w-20 text-right">
                  SAR {(day.expected_revenue_idss / 1000).toFixed(1)}k
                </span>
                {day.pending_count > 0 && (
                  <span className="text-xs text-orange-500 font-semibold w-16 text-right">
                    {day.pending_count} pending
                  </span>
                )}
              </div>
            )
          })}
        </div>
        <div className="flex gap-4 mt-3 text-xs text-charcoal/50">
          <span className="flex items-center gap-1"><span className="w-3 h-3 rounded-full bg-velvet/70 inline-block" />IDSS dynamic</span>
          <span className="flex items-center gap-1"><span className="w-3 h-3 rounded-full bg-charcoal/15 inline-block" />Fixed list price</span>
        </div>
      </div>

      {/* Quick links */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          { label: 'Pricing Board', path: '/manager/board', icon: '🗓' },
          { label: 'Films Analytics', path: '/manager/films', icon: '🎬' },
          { label: 'Evaluation', path: '/manager/evaluation', icon: '📈' },
          { label: 'Business Rules', path: '/manager/knowledge', icon: '📋' },
        ].map(item => (
          <button
            key={item.path}
            onClick={() => navigate(item.path)}
            className="bg-white hover:bg-cream border border-charcoal/10 rounded-xl p-4 flex flex-col items-center gap-2 transition-colors hover:border-velvet/30"
          >
            <span className="text-2xl">{item.icon}</span>
            <span className="text-sm font-medium text-charcoal">{item.label}</span>
          </button>
        ))}
      </div>
    </div>
  )
}
