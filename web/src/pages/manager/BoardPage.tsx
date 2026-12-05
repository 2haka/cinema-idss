import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { managerApi, type BoardCell, type BoardResponse } from '../../api'
import { Card } from '../../components/Card'
import { EmptyState } from '../../components/EmptyState'
import { Poster } from '../../components/FilmImage'

function weekday(iso: string): string {
  // UTC arithmetic: local-midnight dates shift a day back east of UTC (e.g. Riyadh).
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString('en-GB', { weekday: 'short', timeZone: 'UTC' })
}

function priceColor(idx: number): string {
  if (idx >= 1.2) return 'bg-red-400/80 text-white'
  if (idx >= 1.0) return 'bg-orange-300/80 text-charcoal'
  if (idx >= 0.9) return 'bg-gold/60 text-charcoal'
  return 'bg-green-300/70 text-charcoal'
}

function StatusPill({ status }: { status: string }) {
  const styles: Record<string, string> = {
    approved: 'bg-green-100 text-green-700',
    pending:  'bg-orange-100 text-orange-700',
    overridden: 'bg-blue-100 text-blue-700',
  }
  return (
    <span className={`text-[10px] font-bold uppercase px-1.5 py-0.5 rounded ${styles[status] ?? styles.approved}`}>
      {status}
    </span>
  )
}

export default function BoardPage() {
  const navigate = useNavigate()
  // The server sends the booking window, so the manager can reach every date a customer can book.
  const [selectedDate, setSelectedDate] = useState<string | null>(null)
  const [data, setData] = useState<BoardResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [approving, setApproving] = useState<string | null>(null)

  useEffect(() => {
    setLoading(true)
    managerApi.board(selectedDate ?? undefined)
      .then(setData)
      .catch(e => setError(String(e)))
      .finally(() => setLoading(false))
  }, [selectedDate])

  const handleApprove = async (cell: BoardCell) => {
    setApproving(cell.showtime_id)
    try {
      await managerApi.approve(cell.showtime_id)
      setData(d => d ? {
        ...d,
        cells: d.cells.map(c =>
          c.showtime_id === cell.showtime_id ? { ...c, status: 'approved', approved_price: c.recommended_price } : c
        )
      } : d)
    } finally {
      setApproving(null)
    }
  }

  // Group cells by hall
  const byHall: Record<string, BoardCell[]> = {}
  data?.cells.forEach(c => {
    ;(byHall[c.hall_id] ??= []).push(c)
  })
  const slots = Array.from(new Set(data?.cells.map(c => c.slot) ?? [])).sort()

  return (
    <div>
      <div className="flex flex-wrap gap-4 items-center justify-between mb-5">
        <h1 className="font-display text-3xl font-bold text-charcoal">Pricing Board</h1>
        {data && (
          <span className={`px-3 py-1 rounded-full text-sm font-semibold ${
            data.mode === 'idss' ? 'bg-velvet text-cream' : 'bg-charcoal/20 text-charcoal'
          }`}>
            {data.mode === 'idss' ? '⚡ IDSS Mode' : '📌 Fixed Mode'}
          </span>
        )}
      </div>

      {/* Date tabs */}
      <div className="flex gap-2 overflow-x-auto pb-2 -mx-2 px-2 mb-6">
        {(data?.dates ?? []).map(d => (
          <button
            key={d}
            onClick={() => setSelectedDate(d)}
            className={`flex-none px-4 py-2 rounded-xl text-sm font-medium transition-colors border ${
              d === (selectedDate ?? data?.date)
                ? 'bg-velvet text-cream border-velvet'
                : 'bg-white text-charcoal border-charcoal/15 hover:border-velvet'
            }`}
          >
            <span className="opacity-70 mr-1">{weekday(d)}</span>
            {d.slice(5)}
            {d === data?.today && <span className="ml-1 text-gold text-xs font-bold">Today</span>}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="text-charcoal/40 py-10 text-center">Loading…</div>
      ) : error ? (
        <EmptyState
          icon={<span className="text-4xl">⚠️</span>}
          title="Could not load pricing board"
          description={error}
        />
      ) : (
        <div className="space-y-4">
          {/* Legend */}
          <div className="card flex flex-wrap gap-4 text-xs text-charcoal/50">
            <span className="flex items-center gap-1"><span className="w-3 h-3 rounded bg-red-400/80 inline-block"/>Price ≥ 1.2×</span>
            <span className="flex items-center gap-1"><span className="w-3 h-3 rounded bg-orange-300/80 inline-block"/>Price 1.0–1.2×</span>
            <span className="flex items-center gap-1"><span className="w-3 h-3 rounded bg-gold/60 inline-block"/>Price 0.9–1.0×</span>
            <span className="flex items-center gap-1"><span className="w-3 h-3 rounded bg-green-300/70 inline-block"/>Price &lt; 0.9×</span>
            <span className="ml-auto italic">Click any cell for full analysis</span>
          </div>

          {/* Hall cards */}
          {Object.entries(byHall).map(([hallId, cells]) => (
            <Card key={hallId}>
              <div className="mb-4">
                <h3 className="font-semibold text-charcoal mb-1">{cells[0].hall_type.toUpperCase()}</h3>
                <p className="text-xs text-charcoal/50">{hallId.replace(/_/g, ' ')}</p>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-sm border-collapse min-w-[600px]">
                  <thead>
                    <tr className="border-b border-charcoal/10">
                      {slots.map(s => (
                        <th key={s} className="px-3 py-2 text-xs font-semibold text-charcoal/50 uppercase tracking-wider text-center">{s}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      {slots.map(slot => {
                        const cell = cells.find(c => c.slot === slot)
                        if (!cell) return <td key={slot} className="px-2 py-2 text-center text-charcoal/15">—</td>
                        const occ = cell.capacity > 0 ? (cell.booked / cell.capacity) : 0
                        return (
                          <td key={slot} className="px-2 py-2">
                            <div
                              className={`rounded-lg px-2 py-2 cursor-pointer hover:shadow-md transition-shadow text-center ${priceColor(cell.price_index)}`}
                              onClick={() => navigate(`/manager/showtime/${cell.showtime_id}`)}
                            >
                              <div className="mb-1">
                                <span className="font-bold text-sm block">SAR {cell.approved_price}</span>
                                {cell.status !== 'approved' && <div className="mt-0.5"><StatusPill status={cell.status} /></div>}
                              </div>
                              <div className="flex items-center gap-2 text-left mb-1">
                                <Poster src={cell.poster_url} title={cell.film_title} className="w-8 h-12 object-cover rounded flex-none text-[6px]" loading="lazy" />
                                <div className="min-w-0">
                                  <p className="text-[11px] font-medium line-clamp-2 leading-tight">{cell.film_title}</p>
                                  {cell.vote_average > 0 && (
                                    <p className="text-[10px] opacity-70">★ {cell.vote_average.toFixed(1)}</p>
                                  )}
                                </div>
                              </div>
                              <div className="flex items-center justify-center gap-1 mb-1">
                                <div className="flex-1 h-1 bg-black/10 rounded-full overflow-hidden">
                                  <div className="h-full bg-current opacity-50 rounded-full" style={{ width: `${occ * 100}%` }} />
                                </div>
                                <span className="text-[9px] opacity-60 w-8 text-right">{(occ * 100).toFixed(0)}%</span>
                              </div>
                              {cell.status === 'pending' && (
                                <button
                                  onClick={e => { e.stopPropagation(); handleApprove(cell) }}
                                  disabled={approving === cell.showtime_id}
                                  className="w-full text-[10px] font-bold bg-green-600 text-white rounded py-0.5 hover:bg-green-700 transition-colors disabled:opacity-50"
                                >
                                  {approving === cell.showtime_id ? '…' : '✓'}
                                </button>
                              )}
                            </div>
                          </td>
                        )
                      })}
                    </tr>
                  </tbody>
                </table>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
