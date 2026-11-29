import { useEffect, useState } from 'react'
import { api } from '../api'

interface PolicyRow {
  policy: string
  total_revenue: number
  avg_price: number
  avg_occupancy: number
  revenue_per_screen: number
  p0_p4_gap_closed: number
}

interface ElasticityRow {
  segment: string
  elasticity: number
  ci_lo: number
  ci_hi: number
}
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip,
  Cell, ErrorBar
} from 'recharts'

const POLICY_COLORS: Record<string, string> = {
  P0: '#6B7280', P1: '#3B82F6', P2: '#8B5CF6',
  P3: '#8B1A2C', P4: '#C9A227',
}

export default function Evaluation() {
  const [policies, setPolicies] = useState<PolicyRow[]>([])
  const [elasticity, setElasticity] = useState<ElasticityRow[]>([])
  const [err, setErr] = useState('')

  useEffect(() => {
    Promise.all([
      api.evaluation.policySummary(),
      api.evaluation.elasticity(),
    ])
      .then(([p, e]) => { setPolicies(p); setElasticity(e) })
      .catch(e => setErr(e.message))
  }, [])

  if (err) return <p className="text-red-600">{err}</p>

  const p3Row = policies.find(p => p.policy === 'P3')
  const gapPct = p3Row ? (p3Row.p0_p4_gap_closed * 100).toFixed(1) : '—'

  const elasticityChart = elasticity.map(r => ({
    segment: r.segment.replace('_', ' '),
    elasticity: r.elasticity,
    errorBar: [r.elasticity - r.ci_lo, r.ci_hi - r.elasticity],
  }))

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-display font-bold text-velvet">Model Evaluation</h1>
        <p className="text-sm text-charcoal/60 mt-1">
          Policy comparison over Jan–Jun 2026 test period (seed=42)
        </p>
      </div>

      {p3Row && (
        <div className="bg-velvet text-cream rounded-2xl p-5 flex items-center gap-6">
          <div>
            <span className="text-gold font-bold text-5xl font-display">{gapPct}%</span>
            <p className="text-sm mt-1 text-cream/80">of P0→P4 revenue gap closed by IDSS (P3)</p>
          </div>
          <div className="border-l border-cream/20 pl-6">
            <div className="text-sm text-cream/70">P3 avg price</div>
            <div className="font-bold text-xl">SAR {p3Row.avg_price.toFixed(0)}</div>
          </div>
          <div className="border-l border-cream/20 pl-6">
            <div className="text-sm text-cream/70">P3 avg occupancy</div>
            <div className="font-bold text-xl">{(p3Row.avg_occupancy * 100).toFixed(1)}%</div>
          </div>
          <div className="border-l border-cream/20 pl-6">
            <div className="text-sm text-cream/70">P3 total revenue</div>
            <div className="font-bold text-xl">SAR {(p3Row.total_revenue / 1e6).toFixed(2)}M</div>
          </div>
        </div>
      )}

      {policies.length > 0 && (
        <div className="ticket-card">
          <h2 className="text-lg font-display font-bold text-velvet mb-4">Revenue per Screen by Policy</h2>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={policies}>
              <XAxis dataKey="policy" tick={{ fontSize: 12 }} />
              <YAxis tickFormatter={v => `${(v/1000).toFixed(0)}K`} tick={{ fontSize: 11 }} />
              <Tooltip formatter={(v: unknown) => [`SAR ${Number(v).toFixed(0)}`, 'Rev/screen']} />
              <Bar dataKey="revenue_per_screen" radius={[6, 6, 0, 0]}>
                {policies.map(p => (
                  <Cell key={p.policy} fill={POLICY_COLORS[p.policy] ?? '#888'} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
          <p className="text-xs text-charcoal/50 mt-1">
            P0 = current practice · P1 = single fixed · P2 = tiered · P3 = IDSS · P4 = Oracle (upper bound)
          </p>
        </div>
      )}

      <div className="grid md:grid-cols-2 gap-6">
        {/* Policy table */}
        {policies.length > 0 && (
          <div className="ticket-card overflow-auto">
            <h2 className="text-base font-bold text-velvet mb-3">Policy Comparison Table</h2>
            <table className="w-full text-xs">
              <thead>
                <tr className="bg-velvet text-cream">
                  {['Policy', 'Revenue', 'Avg Price', 'Occ.', 'Gap Closed'].map(h => (
                    <th key={h} className="px-2 py-1.5 text-left">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {policies.map((p, i) => (
                  <tr key={p.policy} className={i % 2 === 0 ? 'bg-white' : 'bg-cream/40'}>
                    <td className="px-2 py-1.5 font-bold" style={{ color: POLICY_COLORS[p.policy] }}>{p.policy}</td>
                    <td className="px-2 py-1.5">SAR {(p.total_revenue / 1e6).toFixed(2)}M</td>
                    <td className="px-2 py-1.5">SAR {p.avg_price.toFixed(0)}</td>
                    <td className="px-2 py-1.5">{(p.avg_occupancy * 100).toFixed(1)}%</td>
                    <td className={`px-2 py-1.5 font-semibold ${p.p0_p4_gap_closed >= 0 ? 'text-green-700' : 'text-red-600'}`}>
                      {(p.p0_p4_gap_closed * 100).toFixed(1)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Elasticity chart */}
        {elasticityChart.length > 0 && (
          <div className="ticket-card">
            <h2 className="text-base font-bold text-velvet mb-3">Estimated Price Elasticity by Segment</h2>
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={elasticityChart} layout="vertical">
                <XAxis type="number" tick={{ fontSize: 10 }} domain={[0, 2]} />
                <YAxis type="category" dataKey="segment" tick={{ fontSize: 10 }} width={100} />
                <Tooltip formatter={(v: unknown) => [Number(v).toFixed(2), 'Elasticity']} />
                <Bar dataKey="elasticity" fill="#C9A227" radius={[0, 4, 4, 0]}>
                  <ErrorBar dataKey="errorBar" width={4} strokeWidth={2} stroke="#8B1A2C" direction="x" />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
            <p className="text-xs text-charcoal/50 mt-1">95% CI shown. Blended GLM + literature prior.</p>
          </div>
        )}
      </div>
    </div>
  )
}
