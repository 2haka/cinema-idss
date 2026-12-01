import { useEffect, useState } from 'react'
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, Cell, ErrorBar, ReferenceLine, LabelList,
} from 'recharts'
import {
  api, type ElasticityRow, type ForecastMetricRow, type PolicyRow, type RobustnessRow,
  type SensitivityRow, type TuningRow,
} from '../api'
import ModelLearningPanel from '../components/evidence/ModelLearningPanel'

const POLICY_NAMES: Record<string, string> = {
  P0: 'Current practice', P1: 'Single fixed price', P2: 'Weekday/weekend tiers',
  P3: 'IDSS', P4: 'Oracle',
}
const POLICY_SHORT: Record<string, string> = {
  P0: 'Current', P1: 'Fixed', P2: 'Tiers', P3: 'IDSS', P4: 'Oracle',
}
const POLICY_COLORS: Record<string, string> = {
  P0: '#6B7280', P1: '#3B82F6', P2: '#8B5CF6', P3: '#8B1A2C', P4: '#C9A227',
}
const MODEL_NAMES: Record<string, string> = {
  lgbm: 'LightGBM (tuned)', linear: 'Poisson GLM baseline', naive: 'Hall/day/slot average',
}
const sar = (v: number) => `SAR ${(v / 1e6).toFixed(2)}M`
const pct = (v: number, digits = 1) => `${(v * 100).toFixed(digits)}%`
const signed = (v: number) => `${v > 0 ? '+' : ''}${(v * 100).toFixed(1)}%`

function Section({ title, subtitle, children }: { title: string; subtitle?: string; children: React.ReactNode }) {
  return (
    <div className="ticket-card">
      <h2 className="text-lg font-display font-bold text-velvet">{title}</h2>
      {subtitle && <p className="text-sm text-charcoal/70 mt-1 mb-3">{subtitle}</p>}
      {children}
    </div>
  )
}

function Table({ head, rows }: { head: string[]; rows: Array<Array<React.ReactNode>> }) {
  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="bg-velvet text-cream">{head.map(h => <th key={h} className="px-2 py-1.5 text-left">{h}</th>)}</tr>
      </thead>
      <tbody>
        {rows.map((r, i) => (
          <tr key={i} className={i % 2 ? 'bg-cream/40' : 'bg-white'}>
            {r.map((c, j) => <td key={j} className="px-2 py-1.5">{c}</td>)}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export default function Evaluation() {
  const [policies, setPolicies] = useState<PolicyRow[]>([])
  const [robust, setRobust] = useState<RobustnessRow[]>([])
  const [sens, setSens] = useState<SensitivityRow[]>([])
  const [forecast, setForecast] = useState<ForecastMetricRow[]>([])
  const [tuning, setTuning] = useState<TuningRow[]>([])
  const [elasticity, setElasticity] = useState<ElasticityRow[]>([])
  const [err, setErr] = useState('')

  useEffect(() => {
    const e = api.evaluation
    Promise.all([e.policySummary(), e.robustness(), e.sensitivity(), e.forecastMetrics(), e.tuning(), e.elasticity()])
      .then(([p, r, s, f, t, el]) => {
        setPolicies(p); setRobust(r); setSens(s); setForecast(f); setTuning(t); setElasticity(el)
      })
      .catch(x => setErr(x.message))
  }, [])

  if (err) return <p className="text-red-600">{err}</p>

  const p3 = policies.find(p => p.policy === 'P3')
  const p3Robust = robust.find(r => r.policy === 'P3')
  const [defaults, tuned] = [tuning.find(t => t.setting === 'config defaults'), tuning.find(t => t.setting === 'optuna best')]
  const sensChart = sens.map(s => ({ name: s.scenario, lift: s.p3_lift_vs_p0 * 100 }))
  const elasticityChart = elasticity.map(r => ({
    segment: r.segment.replace('_', ' '), elasticity: r.elasticity,
    errorBar: [r.elasticity - r.ci_lo, r.ci_hi - r.elasticity],
  }))

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-display font-bold text-velvet">Evidence</h1>
        <p className="text-sm text-charcoal/60 mt-1">
          Five pricing policies replayed on the same 4,550 held-out showtimes (1 Apr – 30 Jun 2026),
          facing the same simulated demand. Results hold inside the simulation; demand and elasticities are simulated.
        </p>
      </div>

      {p3 && p3Robust && (
        <div className="bg-velvet text-cream rounded-2xl p-5 grid grid-cols-4 gap-6">
          {[
            [signed(p3.profit_lift_vs_p0), 'more profit than current practice'],
            [signed(p3.revenue_lift_vs_p0), 'more ticket revenue'],
            [`${p3Robust.seeds_beating_p0}/${p3Robust.n}`, 'random demand draws where IDSS beats current practice'],
            [pct(Math.min(p3Robust.gap_closed, 1), 0), 'of the gap to the oracle closed (20-draw mean)'],
          ].map(([v, label]) => (
            <div key={label}>
              <div className="text-gold font-bold text-4xl font-display">{v}</div>
              <p className="text-sm mt-1 text-cream/80">{label}</p>
            </div>
          ))}
        </div>
      )}

      <div className="grid lg:grid-cols-2 gap-6">
        <Section title="Profit by policy" subtitle="Profit = ticket revenue − SAR 300 assumed cost per screening (same for every policy).">
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={policies.map(p => ({ ...p, name: POLICY_SHORT[p.policy] }))} margin={{ top: 20 }}>
              <XAxis dataKey="name" tick={{ fontSize: 12 }} interval={0} />
              <YAxis tickFormatter={v => `${(v / 1e6).toFixed(2)}M`} tick={{ fontSize: 11 }} domain={[800000, 'auto']} />
              <Tooltip formatter={(v: unknown) => [sar(Number(v)), 'Profit']} />
              <Bar dataKey="total_profit" radius={[6, 6, 0, 0]}>
                {policies.map(p => <Cell key={p.policy} fill={POLICY_COLORS[p.policy]} />)}
                <LabelList dataKey="profit_lift_vs_p0" position="top" formatter={(v: unknown) => signed(Number(v))} fontSize={11} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </Section>

        <Section title="Policy comparison" subtitle="Average price is per showtime; occupancy is tickets ÷ seats.">
          <Table
            head={['Policy', 'Revenue', 'Profit', 'Avg price', 'Occupancy', 'Gap closed']}
            rows={policies.map(p => [
              <span className="font-bold" style={{ color: POLICY_COLORS[p.policy] }}>{p.policy} {POLICY_NAMES[p.policy]}</span>,
              sar(p.total_revenue), sar(p.total_profit), `SAR ${p.avg_price.toFixed(1)}`,
              pct(p.avg_occupancy), pct(p.p0_p4_gap_closed, 0),
            ])}
          />
          <p className="text-xs text-charcoal/60 mt-2">
            The oracle uses the hidden demand and elasticities with the same optimizer and rules. It plans one day at a
            time under the day-to-day change limit, so it is a reference, not a strict ceiling: IDSS can tie it.
          </p>
        </Section>
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        <Section title="Sensitivity: when would IDSS stop paying off?"
          subtitle="IDSS revenue lift over current practice when its elasticity estimates are wrong, the rules change, or the real audience differs.">
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={sensChart} layout="vertical" margin={{ left: 30 }}>
              <XAxis type="number" tickFormatter={v => `${v.toFixed(0)}%`} tick={{ fontSize: 11 }} />
              <YAxis type="category" dataKey="name" tick={{ fontSize: 11 }} width={130} />
              <ReferenceLine x={0} stroke="#2C2C2C" />
              <Tooltip formatter={(v: unknown) => [`${Number(v).toFixed(1)}%`, 'Revenue lift vs P0']} />
              <Bar dataKey="lift" radius={[0, 4, 4, 0]}>
                {sensChart.map(s => <Cell key={s.name} fill={s.lift >= 0 ? '#8B1A2C' : '#9CA3AF'} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
          <p className="text-xs text-charcoal/60 mt-1">
            The gain survives estimates that are 25% off in either direction; halving them makes IDSS earn less than
            current practice, because it would then treat price-sensitive matinees as insensitive.
          </p>
        </Section>

        <Section title="Robustness over 20 demand draws" subtitle="Mean revenue with 95% confidence interval.">
          <Table
            head={['Policy', 'Mean revenue', '95% CI', 'Beats P0']}
            rows={robust.map(r => [
              <span className="font-bold" style={{ color: POLICY_COLORS[r.policy] }}>{r.policy} {POLICY_NAMES[r.policy]}</span>,
              sar(r.mean_revenue), `${sar(r.ci95_lo)} – ${sar(r.ci95_hi)}`, `${r.seeds_beating_p0}/${r.n}`,
            ])}
          />
        </Section>
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        <Section title="Demand forecast accuracy" subtitle="Held-out test period, tickets per showtime.">
          <Table
            head={['Model', 'MAE', 'RMSE', 'WAPE', 'MAPE', 'Bias']}
            rows={forecast.map(f => [
              <span className={f.model === 'lgbm' ? 'font-bold text-velvet' : ''}>{MODEL_NAMES[f.model] ?? f.model}</span>,
              f.mae.toFixed(2), f.rmse.toFixed(2), pct(f.wape), pct(f.mape), signed(f.bias),
            ])}
          />
          {defaults && tuned && (
            <p className="text-sm text-charcoal/80 mt-3">
              <strong>Fine-tuning:</strong> Optuna searched {tuned.n_trials} settings with {tuned.n_folds}-fold
              time-series cross-validation (fit on earlier months, score the next). Cross-validated Poisson deviance
              fell from {defaults.cv_poisson_deviance.toFixed(2)} to {tuned.cv_poisson_deviance.toFixed(2)}{' '}
              ({pct(1 - tuned.cv_poisson_deviance / defaults.cv_poisson_deviance, 0)} lower).
            </p>
          )}
        </Section>

        <Section title="Price elasticity by segment" subtitle="Censored Poisson regression of tickets on price, 95% CI. The hidden value is the simulator's truth, shown only to check recovery.">
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={elasticityChart} layout="vertical">
              <XAxis type="number" tick={{ fontSize: 10 }} domain={[0, 2.5]} />
              <YAxis type="category" dataKey="segment" tick={{ fontSize: 11 }} width={110} />
              <Tooltip formatter={(v: unknown) => [Number(v).toFixed(2), 'Elasticity']} />
              <Bar dataKey="elasticity" fill="#C9A227" radius={[0, 4, 4, 0]}>
                <ErrorBar dataKey="errorBar" width={4} strokeWidth={2} stroke="#8B1A2C" direction="x" />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
          <Table
            head={['Segment', 'Estimate', '95% CI', 'Hidden value', 'Inside CI']}
            rows={elasticity.map(r => [
              r.segment.replace('_', ' '), r.elasticity.toFixed(2), `${r.ci_lo.toFixed(2)} – ${r.ci_hi.toFixed(2)}`,
              `◆ ${r.true_elasticity.toFixed(2)}`, r.within_ci ? 'yes' : 'no',
            ])}
          />
        </Section>
      </div>

      <ModelLearningPanel />
    </div>
  )
}
