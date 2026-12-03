import { useEffect, useState } from 'react'
import { RefreshCw } from 'lucide-react'
import { api, type ModelStatus, type RetrainResult } from '../../api'

const pct = (v?: number) => (v === undefined ? '—' : `${(v * 100).toFixed(1)}%`)
const signed = (v?: number) => (v === undefined ? '—' : `${v > 0 ? '+' : ''}${(v * 100).toFixed(1)}%`)

function Comparison({ r }: { r: RetrainResult }) {
  const rows: Array<[string, string, string, boolean]> = [
    ['Forecast error (WAPE)', pct(r.before_wape), pct(r.after_wape),
      (r.after_wape ?? 1) < (r.before_wape ?? 0)],
    ['Average error (MAE, tickets)', r.before_mae?.toFixed(2) ?? '—', r.after_mae?.toFixed(2) ?? '—',
      (r.after_mae ?? 1) < (r.before_mae ?? 0)],
    ['Bias (forecast vs actual)', signed(r.before_bias), signed(r.after_bias),
      Math.abs(r.after_bias ?? 1) < Math.abs(r.before_bias ?? 0)],
    ['Elasticity 95% CI width', r.elasticity_ci_width_before?.toFixed(3) ?? '—',
      r.elasticity_ci_width_after?.toFixed(3) ?? '—',
      (r.elasticity_ci_width_after ?? 1) < (r.elasticity_ci_width_before ?? 0)],
  ]
  return (
    <div className="mt-4">
      <p className="text-sm text-charcoal/80 mb-2">
        Added <strong>{r.new_shows_added.toLocaleString()}</strong> completed showtimes
        ({r.previous_data_through} → {r.new_data_through}). Both models scored on the
        held-out weeks {r.holdout} ({r.holdout_shows} shows)
        {r.holdout_unseen_by_old_model === false && ' — the old model had seen part of these weeks'}.
      </p>
      <table className="w-full text-sm">
        <thead>
          <tr className="bg-velvet text-cream">
            {['Measure', 'Before retrain', 'After retrain'].map(h => (
              <th key={h} className="px-3 py-1.5 text-left">{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map(([label, before, after, better], i) => (
            <tr key={label} className={i % 2 ? 'bg-cream/40' : 'bg-white'}>
              <td className="px-3 py-1.5">{label}</td>
              <td className="px-3 py-1.5">{before}</td>
              <td className={`px-3 py-1.5 font-semibold ${better ? 'text-green-700' : 'text-charcoal'}`}>{after}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function ModelLearningPanel() {
  const [status, setStatus] = useState<ModelStatus | null>(null)
  const [result, setResult] = useState<RetrainResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')

  const refresh = () => api.models.status().then(setStatus).catch(e => setErr(e.message))
  useEffect(() => { refresh() }, [])

  async function retrain() {
    setBusy(true); setErr('')
    try {
      setResult(await api.models.retrain())
      await refresh()
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const latest = result ?? status?.retrain_history.at(-1) ?? null

  return (
    <div className="ticket-card">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-lg font-display font-bold text-velvet">Model learning (feedback loop)</h2>
          <p className="text-sm text-charcoal/70 mt-1 max-w-2xl">
            Every completed showtime returns its charged price and tickets sold as new data.
            Retraining adds them to the demand forecaster and the elasticity model.
          </p>
        </div>
        <button className="btn-primary flex items-center gap-2 shrink-0" onClick={retrain} disabled={busy}>
          <RefreshCw size={16} className={busy ? 'animate-spin' : ''} />
          {busy ? 'Retraining…' : 'Retrain with new bookings'}
        </button>
      </div>

      {status && (
        <div className="grid grid-cols-3 gap-3 mt-4 text-sm">
          <div className="card !p-3">
            <div className="text-charcoal/60 text-xs">Forecaster has seen sales up to</div>
            <div className="font-bold">{status.forecaster_trained_through}</div>
          </div>
          <div className="card !p-3">
            <div className="text-charcoal/60 text-xs">Showtimes learned from</div>
            <div className="font-bold">{status.forecaster_training_shows.toLocaleString()}</div>
          </div>
          <div className="card !p-3">
            <div className="text-charcoal/60 text-xs">Today (demo clock)</div>
            <div className="font-bold">{status.today}</div>
          </div>
        </div>
      )}

      {result && !result.retrained && <p className="text-sm text-charcoal/70 mt-3">{result.message}</p>}
      {latest && latest.retrained && <Comparison r={latest} />}
      {err && <p className="text-red-600 text-sm mt-2">{err}</p>}
    </div>
  )
}
