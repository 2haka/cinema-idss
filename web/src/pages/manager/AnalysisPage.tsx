import { useEffect, useState, type ReactNode } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { managerApi, type FilmCard } from '../../api'
import { Poster } from '../../components/FilmImage'
import {
  ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, ReferenceLine, ReferenceArea, CartesianGrid,
} from 'recharts'

interface Step { label: string; delta: number; price: number; reason: string }
interface CurvePoint { price: number; exp_tickets: number; exp_revenue: number; allowed: boolean }

interface AnalysisData {
  showtime_id: string
  film_title?: string
  film?: FilmCard
  date?: string
  slot?: string
  hall_type?: string
  week_of_run?: number
  capacity?: number
  booked_seats?: number
  recommended_price?: number
  approved_price?: number
  list_price?: number
  status?: string
  demand_forecast?: { mean: number; p10: number; p90: number }
  elasticity?: { segment: string; value: number; ci_lo: number; ci_hi: number }
  demand_drivers?: Array<{ factor: string; effect: string; value: unknown; impact_pct?: number }>
  price_breakdown?: Step[]
  revenue_curve?: CurvePoint[]
  rules_applied?: Array<{ rule: string; triggered: boolean; note?: string }>
  past_similar?: Array<{ date: string; slot: string; tickets_sold: number; capacity: number; avg_price_paid: number }>
  narrative?: string
}

const SEGMENTS: Record<string, string> = {
  weekday_day: 'Weekday daytime',
  weekday_night: 'Weekday night',
  weekend_night: 'Weekend night',
  opening_week: 'Opening week',
}

const STATUS_STYLE: Record<string, string> = {
  approved: 'bg-green-100 text-green-700',
  pending: 'bg-orange-100 text-orange-700',
  overridden: 'bg-blue-100 text-blue-700',
}

function Card({ title, subtitle, children }: { title: string; subtitle?: string; children: ReactNode }) {
  return (
    <section className="bg-white rounded-2xl shadow-sm p-5">
      <h2 className="font-semibold text-charcoal">{title}</h2>
      {subtitle && <p className="text-xs text-charcoal/50 mt-0.5">{subtitle}</p>}
      <div className="mt-3">{children}</div>
    </section>
  )
}

function allowedRange(curve: CurvePoint[]): [number, number] | null {
  const allowed = curve.filter(p => p.allowed).map(p => p.price)
  return allowed.length ? [Math.min(...allowed), Math.max(...allowed)] : null
}

export default function AnalysisPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [data, setData] = useState<AnalysisData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [overridePrice, setOverridePrice] = useState('')
  const [overrideReason, setOverrideReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')

  useEffect(() => {
    if (!id) return
    managerApi.analysis(id)
      .then(d => { setData(d as unknown as AnalysisData) })
      .catch(e => setError(String(e)))
      .finally(() => setLoading(false))
  }, [id])

  const handleApprove = async () => {
    if (!id || !data) return
    setBusy(true)
    try {
      await managerApi.approve(id)
      setData({ ...data, status: 'approved', approved_price: data.recommended_price })
      setMessage(`Approved at SAR ${data.recommended_price}. Logged in the decision log.`)
    } catch (e) {
      setMessage(`Approve failed: ${String(e)}`)
    } finally {
      setBusy(false)
    }
  }

  const handleOverride = async () => {
    if (!id || !data || !overridePrice || !overrideReason) return
    setBusy(true)
    try {
      await managerApi.override(id, Number(overridePrice), overrideReason)
      setData({ ...data, status: 'overridden', approved_price: Number(overridePrice) })
      setMessage(`Override to SAR ${overridePrice} recorded with your reason.`)
      setOverridePrice('')
      setOverrideReason('')
    } catch (e) {
      setMessage(`Override failed: ${String(e)}`)
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <div className="text-charcoal/40 py-16 text-center">Loading analysis…</div>
  if (error || !data) return (
    <div className="text-red-500 py-16 text-center text-sm">{error ?? 'Showtime not found'}</div>
  )

  const status = data.status ?? 'approved'
  const curve = data.revenue_curve ?? []
  const range = allowedRange(curve)
  const forecast = data.demand_forecast
  const elasticity = data.elasticity
  const capacity = data.capacity ?? 0
  const booked = data.booked_seats ?? 0
  const binding = (data.rules_applied ?? []).filter(r => r.triggered)

  return (
    <div className="space-y-5">
      <button onClick={() => navigate(-1)} className="text-charcoal/50 hover:text-charcoal text-sm flex items-center gap-1">
        ← Back
      </button>

      <div className="flex flex-wrap gap-4 items-start justify-between">
        <div className="flex gap-4 items-start">
          <Poster src={data.film?.poster_url} title={data.film_title ?? ''} className="w-20 h-[120px] object-cover rounded-lg shadow flex-none text-xs" />
          <div>
            <h1 className="font-display text-3xl font-bold text-charcoal">{data.film_title ?? data.showtime_id}</h1>
            <p className="text-charcoal/60 mt-1">
              {data.date} · {data.slot} · <span className="capitalize">{data.hall_type}</span> hall
              {data.week_of_run ? ` · week ${data.week_of_run} of run` : ''}
            </p>
            {data.film && (
              <p className="text-sm text-charcoal/70 mt-2 flex flex-wrap gap-x-3 gap-y-1">
                {data.film.vote_average > 0 && (
                  <span className="font-semibold text-charcoal">
                    ★ {data.film.vote_average.toFixed(1)}
                    <span className="font-normal text-charcoal/50"> TMDB, {data.film.vote_count.toLocaleString()} votes</span>
                  </span>
                )}
                {data.film.genres.length > 0 && <span>{data.film.genres.join(' · ')}</span>}
                {data.film.runtime ? <span>{data.film.runtime} min</span> : null}
                {data.film.release_date && <span>Released {data.film.release_date}</span>}
              </p>
            )}
          </div>
        </div>
        <span className={`px-3 py-1.5 rounded-xl text-xs font-bold uppercase ${STATUS_STYLE[status] ?? STATUS_STYLE.approved}`}>
          {status}
        </span>
      </div>

      {/* The answer first */}
      <section className="bg-velvet text-cream rounded-2xl p-6 grid md:grid-cols-[auto_1fr] gap-6 items-center">
        <div className="text-center md:border-r md:border-cream/20 md:pr-6">
          <p className="text-xs uppercase tracking-widest text-cream/70">Recommended</p>
          <p className="font-display text-5xl font-bold">SAR {data.recommended_price}</p>
          <p className="text-sm text-cream/70 mt-1">list price SAR {data.list_price}</p>
        </div>
        <div>
          <p className="text-xs uppercase tracking-widest text-gold mb-1">Why this price</p>
          <p className="leading-relaxed">{data.narrative}</p>
        </div>
      </section>

      {/* The three inputs */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <Card title="Demand forecast" subtitle="LightGBM, tickets at the reference price">
          {forecast ? (
            <>
              <p className="text-3xl font-bold text-charcoal">{forecast.mean.toFixed(0)} <span className="text-base font-normal text-charcoal/50">tickets</span></p>
              <p className="text-sm text-charcoal/60">likely between {forecast.p10.toFixed(0)} and {forecast.p90.toFixed(0)}</p>
            </>
          ) : <p className="text-sm text-charcoal/40">No forecast</p>}
        </Card>
        <Card
          title="Price sensitivity"
          subtitle={elasticity ? `${SEGMENTS[elasticity.segment] ?? elasticity.segment} segment, censored Poisson model` : undefined}
        >
          {elasticity ? (
            <>
              <p className="text-3xl font-bold text-charcoal">{elasticity.value.toFixed(2)}</p>
              <p className="text-sm text-charcoal/60">
                95% CI {elasticity.ci_lo.toFixed(2)}–{elasticity.ci_hi.toFixed(2)} ·{' '}
                {elasticity.value > 1 ? 'above 1: a discount earns more' : 'below 1: a premium earns more'}
              </p>
            </>
          ) : <p className="text-sm text-charcoal/40">No estimate</p>}
        </Card>
        <Card title="Seats" subtitle="Booked so far on the live site">
          <p className="text-3xl font-bold text-charcoal">{booked} <span className="text-base font-normal text-charcoal/50">of {capacity}</span></p>
          <div className="h-2 bg-charcoal/10 rounded-full overflow-hidden mt-2">
            <div className="h-full bg-velvet rounded-full" style={{ width: `${capacity ? (booked / capacity) * 100 : 0}%` }} />
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {data.price_breakdown && data.price_breakdown.length > 0 && (
          <Card title="How the price was set" subtitle="Each step can be checked on its own; the changes add up to the recommendation">
            {data.price_breakdown.map((s, i) => (
              <div key={i} className="grid grid-cols-[1fr_auto_auto] gap-4 items-center py-2 border-b border-charcoal/5 last:border-0 text-sm">
                <div>
                  <p className="font-medium text-charcoal">{s.label}</p>
                  <p className="text-xs text-charcoal/50">{s.reason}</p>
                </div>
                <span className={`font-semibold tabular-nums ${s.delta > 0 ? 'text-charcoal' : s.delta < 0 ? 'text-green-700' : 'text-charcoal/30'}`}>
                  {i === 0 ? '' : s.delta === 0 ? '±0' : `${s.delta > 0 ? '+' : '−'}${Math.abs(s.delta)}`}
                </span>
                <span className="font-bold tabular-nums w-16 text-right">SAR {s.price}</span>
              </div>
            ))}
          </Card>
        )}

        {curve.length > 1 && (
          <Card title="Expected revenue at each price" subtitle="Gold band: prices the business rules allow today. Dashed line: the recommendation.">
            <ResponsiveContainer width="100%" height={230}>
              <LineChart data={curve} margin={{ left: 8, right: 16, top: 8 }}>
                <CartesianGrid stroke="#2C2C2C" strokeOpacity={0.06} vertical={false} />
                {range && <ReferenceArea x1={range[0]} x2={range[1]} fill="#C9A227" fillOpacity={0.18} />}
                <XAxis dataKey="price" type="number" domain={['dataMin', 'dataMax']} tick={{ fontSize: 11 }}
                       label={{ value: 'Price (SAR)', position: 'insideBottom', offset: -2, fontSize: 11 }} height={36} />
                <YAxis tickFormatter={v => `${Number(v).toFixed(0)}`} tick={{ fontSize: 11 }} width={48}
                       label={{ value: 'SAR', angle: -90, position: 'insideLeft', fontSize: 11 }} />
                <Tooltip formatter={(v: unknown) => [`SAR ${Number(v).toFixed(0)}`, 'Expected revenue']} labelFormatter={(l: unknown) => `Price SAR ${l}`} />
                <ReferenceLine x={data.recommended_price} stroke="#8B1A2C" strokeDasharray="4 4" />
                <Line type="monotone" dataKey="exp_revenue" stroke="#8B1A2C" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </Card>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {data.demand_drivers && data.demand_drivers.length > 0 && (
          <Card title="What drives the forecast (SHAP)" subtitle="How each factor moves this showtime's demand, against an average showtime">
            <div className="space-y-2.5">
              {data.demand_drivers.map((d, i) => {
                const width = Math.min(Math.abs(d.impact_pct ?? 0), 100)
                const up = d.effect === 'positive'
                return (
                  <div key={i} className="text-sm">
                    <div className="flex justify-between gap-4">
                      <span className="text-charcoal/70 capitalize">{d.factor}</span>
                      <span className={`font-medium text-right ${up ? 'text-green-700' : 'text-velvet'}`}>{String(d.value)}</span>
                    </div>
                    <div className="h-2 bg-cream rounded mt-1">
                      <div className={`h-2 rounded ${up ? 'bg-green-600' : 'bg-velvet'}`} style={{ width: `${width}%` }} />
                    </div>
                  </div>
                )
              })}
            </div>
          </Card>
        )}

        {data.rules_applied && data.rules_applied.length > 0 && (
          <Card
            title="Business rules"
            subtitle={binding.length ? `${binding.length} rule${binding.length > 1 ? 's' : ''} changed the price` : 'All rules satisfied; none had to change the price'}
          >
            <div className="space-y-1.5">
              {data.rules_applied.map((r, i) => (
                <div key={i} className={`flex items-center gap-2 text-sm px-2 py-1.5 rounded-lg ${r.triggered ? 'bg-gold/15 font-medium text-charcoal' : 'text-charcoal/60'}`}>
                  <span className={`text-xs font-bold w-12 ${r.triggered ? 'text-velvet' : 'text-green-700'}`}>{r.triggered ? 'BINDS' : 'OK'}</span>
                  <span>{r.rule}</span>
                </div>
              ))}
            </div>
          </Card>
        )}
      </div>

      <Card title="Manager decision" subtitle="Every approval and override is written to the decision log">
        {message && <p className="text-sm font-medium text-green-700 mb-3">{message}</p>}
        <div className="flex flex-wrap gap-3 items-center">
          <button
            onClick={handleApprove}
            disabled={busy || status === 'approved'}
            className="px-5 py-2 bg-green-600 text-white rounded-xl text-sm font-semibold hover:bg-green-700 transition-colors disabled:opacity-40"
          >
            {status === 'approved' ? `Approved at SAR ${data.approved_price}` : `Approve SAR ${data.recommended_price}`}
          </button>
          <span className="text-charcoal/40 text-sm">or override:</span>
          <input
            type="number"
            placeholder="Price (SAR)"
            value={overridePrice}
            onChange={e => setOverridePrice(e.target.value)}
            className="border border-charcoal/20 rounded-xl px-3 py-2 text-sm w-32 focus:outline-none focus:border-velvet"
          />
          <input
            type="text"
            placeholder="Reason (required)"
            value={overrideReason}
            onChange={e => setOverrideReason(e.target.value)}
            className="border border-charcoal/20 rounded-xl px-3 py-2 text-sm flex-1 min-w-48 focus:outline-none focus:border-velvet"
          />
          <button
            onClick={handleOverride}
            disabled={busy || !overridePrice || !overrideReason}
            className="px-5 py-2 bg-charcoal text-cream rounded-xl text-sm font-semibold hover:bg-charcoal/80 transition-colors disabled:opacity-30"
          >
            Override
          </button>
        </div>
      </Card>

      {data.past_similar && data.past_similar.length > 0 && (
        <Card title="Past similar showtimes" subtitle="Same hall type, similar time, same weekday or weekend">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-charcoal/10 text-xs text-charcoal/50 uppercase">
                <th className="text-left pb-2">Date</th>
                <th className="text-left pb-2">Slot</th>
                <th className="text-right pb-2">Sold</th>
                <th className="text-right pb-2">Occupancy</th>
                <th className="text-right pb-2">Avg price paid</th>
              </tr>
            </thead>
            <tbody>
              {data.past_similar.slice(0, 5).map((p, i) => (
                <tr key={i} className="border-b border-charcoal/5">
                  <td className="py-1.5 font-mono">{p.date}</td>
                  <td className="py-1.5">{p.slot}</td>
                  <td className="py-1.5 text-right">{p.tickets_sold}</td>
                  <td className="py-1.5 text-right">{((p.tickets_sold / Math.max(p.capacity, 1)) * 100).toFixed(0)}%</td>
                  <td className="py-1.5 text-right">SAR {p.avg_price_paid?.toFixed(0) ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  )
}
