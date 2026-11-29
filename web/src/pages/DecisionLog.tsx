import { useEffect, useState } from 'react'
import { api } from '../api'

interface DecisionRow {
  id: number
  created_at: string
  showtime_id: string
  film_title: string
  action: string
  recommended_price: number
  final_price: number
  override_reason: string | null
}

export default function DecisionLog() {
  const [rows, setRows] = useState<DecisionRow[]>([])
  const [err, setErr] = useState('')

  useEffect(() => {
    api.decisions.list().then(setRows).catch(e => setErr(e.message))
  }, [])

  if (err) return <p className="text-red-600">{err}</p>

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-3xl font-display font-bold text-velvet">Decision Log</h1>
        <p className="text-sm text-charcoal/60 mt-1">
          All manager approvals and overrides. Immutable audit trail.
        </p>
      </div>

      {rows.length === 0
        ? (
          <div className="ticket-card text-center py-10">
            <p className="text-charcoal/50 text-sm">No decisions recorded yet.</p>
            <p className="text-xs mt-1 text-charcoal/40">
              Approve or override a showtime recommendation to see it here.
            </p>
          </div>
        )
        : (
          <div className="overflow-x-auto rounded-xl border border-charcoal/10 shadow-sm">
            <table className="w-full text-sm">
              <thead className="bg-velvet text-cream">
                <tr>
                  {['#', 'Time', 'Film', 'Action', 'Rec. Price', 'Final Price', 'Override Reason'].map(h => (
                    <th key={h} className="px-3 py-2 text-left text-xs font-semibold uppercase tracking-wide">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={r.id} className={i % 2 === 0 ? 'bg-white' : 'bg-cream/40'}>
                    <td className="px-3 py-2 text-charcoal/50 text-xs">{r.id}</td>
                    <td className="px-3 py-2 text-xs text-charcoal/60 whitespace-nowrap">
                      {new Date(r.created_at).toLocaleDateString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })}
                    </td>
                    <td className="px-3 py-2 font-medium text-charcoal">{r.film_title}</td>
                    <td className="px-3 py-2">
                      <span className={`px-2 py-0.5 rounded text-xs font-semibold capitalize ${
                        r.action === 'approve' ? 'bg-green-100 text-green-800' : 'bg-orange-100 text-orange-800'
                      }`}>
                        {r.action}
                      </span>
                    </td>
                    <td className="px-3 py-2 text-sm">SAR {r.recommended_price}</td>
                    <td className={`px-3 py-2 font-bold text-sm ${r.final_price !== r.recommended_price ? 'text-orange-700' : 'text-green-700'}`}>
                      SAR {r.final_price}
                    </td>
                    <td className="px-3 py-2 text-charcoal/60 italic text-xs">{r.override_reason ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      }
    </div>
  )
}
