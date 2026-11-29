import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { managerApi, type BoardCell } from '../../api'
import { Card } from '../../components/Card'
import { EmptyState } from '../../components/EmptyState'

const DEMO_TODAY = '2026-12-06'

function dateList(n = 7): string[] {
  const today = new Date(DEMO_TODAY + 'T00:00:00')
  return Array.from({ length: n }, (_, i) => {
    const d = new Date(today); d.setDate(d.getDate() + i)
    return d.toISOString().split('T')[0]
  })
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
    override: 'bg-blue-100 text-blue-700',
  }
  return (
    <span className={`text-[10px] font-bold uppercase px-1.5 py-0.5 rounded ${styles[status] ?? styles.approved}`}>
      {status}
    </span>
  )
}

export default function BoardPage() {
  const navigate = useNavigate()
  const dates = dateList(7)
  const [selectedDate, setSelectedDate] = useState(dates[0])
  const [data, setData] = useState<{ mode: string; cells: BoardCell[] } | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [approving, setApproving] = useState<string | null>(null)

  useEffect(() => {
    setLoading(true)
    managerApi.board(selectedDate)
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
        {dates.map(d => (
          <button
            key={d}
            onClick={() => setSelectedDate(d)}
            className={`flex-none px-4 py-2 rounded-xl text-sm font-medium transition-colors border ${
              d === selectedDate
                ? 'bg-velvet text-cream border-velvet'
                : 'bg-white text-charcoal border-charcoal/15 hover:border-velvet'
            }`}
          >
            {d.slice(5)}
            {d === DEMO_TODAY && <span className="ml-1 text-gold text-xs font-bold">Today</span>}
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
        <Card className="p-0 overflow-auto">
          <table className="w-full text-sm border-collapse min-w-[600px]">
            <thead>
              <tr className="border-b border-charcoal/10">
                <th className="text-left px-4 py-3 text-xs font-semibold text-charcoal/50 uppercase tracking-wider w-32">Hall</th>
                {slots.map(s => (
                  <th key={s} className="px-3 py-3 text-xs font-semibold text-charcoal/50 uppercase tracking-wider">{s}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Object.entries(byHall).map(([hallId, cells]) => (
                <tr key={hallId} className="border-b border-charcoal/5 hover:bg-cream/50 transition-colors">
                  <td className="px-4 py-3">
                    <p className="font-semibold text-charcoal text-xs capitalize">{cells[0].hall_type}</p>
                    <p className="text-charcoal/40 text-[10px]">{hallId.replace(/_/g, ' ')}</p>
                  </td>
                  {slots.map(slot => {
                    const cell = cells.find(c => c.slot === slot)
                    if (!cell) return <td key={slot} className="px-3 py-3 text-center text-charcoal/15">—</td>
                    const occ = cell.capacity > 0 ? (cell.booked / cell.capacity) : 0
                    return (
                      <td key={slot} className="px-2 py-2">
                        <div
                          className={`rounded-xl px-2 py-2 cursor-pointer hover:shadow-md transition-shadow ${priceColor(cell.price_index)}`}
                          onClick={() => navigate(`/manager/showtime/${cell.showtime_id}`)}
                        >
                          <div className="flex justify-between items-start mb-1">
                            <span className="font-bold text-sm">SAR {cell.approved_price}</span>
                            {cell.status !== 'approved' && <StatusPill status={cell.status} />}
                          </div>
                          <p className="text-[10px] opacity-70 line-clamp-1">{cell.film_title}</p>
                          <div className="flex items-center justify-between mt-1.5">
                            <div className="flex-1 h-1 bg-black/10 rounded-full overflow-hidden mr-1">
                              <div className="h-full bg-current opacity-50 rounded-full" style={{ width: `${occ * 100}%` }} />
                            </div>
                            <span className="text-[9px] opacity-60">{(occ * 100).toFixed(0)}%</span>
                          </div>
                          {cell.status === 'pending' && (
                            <button
                              onClick={e => { e.stopPropagation(); handleApprove(cell) }}
                              disabled={approving === cell.showtime_id}
                              className="mt-1.5 w-full text-[10px] font-bold bg-green-600 text-white rounded-lg py-0.5 hover:bg-green-700 transition-colors disabled:opacity-50"
                            >
                              {approving === cell.showtime_id ? '…' : '✓ Approve'}
                            </button>
                          )}
                        </div>
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>

          {/* Legend */}
          <div className="px-4 py-3 border-t border-charcoal/5 flex flex-wrap gap-4 text-xs text-charcoal/50">
            <span className="flex items-center gap-1"><span className="w-3 h-3 rounded bg-red-400/80 inline-block"/>Price ≥ 1.2×</span>
            <span className="flex items-center gap-1"><span className="w-3 h-3 rounded bg-orange-300/80 inline-block"/>Price 1.0–1.2×</span>
            <span className="flex items-center gap-1"><span className="w-3 h-3 rounded bg-gold/60 inline-block"/>Price 0.9–1.0×</span>
            <span className="flex items-center gap-1"><span className="w-3 h-3 rounded bg-green-300/70 inline-block"/>Price &lt; 0.9×</span>
            <span className="ml-auto italic">Click any cell for full analysis</span>
          </div>
        </Card>
      )}
    </div>
  )
}
