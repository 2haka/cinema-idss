import { useEffect, useState, useCallback, lazy, Suspense } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { customerApi, type Seat, type SeatsResponse, type SeatBreakdownLine } from '../../api'
import { ErrorBoundary } from '../../components/ErrorBoundary'

const SeatView3D = lazy(() => import('../../components/SeatView3D'))

// Session ID persisted per browser for demo bookings
function getSessionId(): string {
  let sid = localStorage.getItem('cinema_session_id')
  if (!sid) {
    sid = crypto.randomUUID()
    localStorage.setItem('cinema_session_id', sid)
  }
  return sid
}

const ZONE_COLORS: Record<string, { bg: string; text: string; label: string }> = {
  Prime:    { bg: 'bg-gold/80 hover:bg-gold border border-gold/60', text: 'text-charcoal', label: 'Prime (+10%)' },
  Standard: { bg: 'bg-velvet/60 hover:bg-velvet/80 border border-velvet/40', text: 'text-cream', label: 'Standard' },
  Side:     { bg: 'bg-blue-400/60 hover:bg-blue-400/80 border border-blue-400/40', text: 'text-white', label: 'Side (-5%)' },
  Front:    { bg: 'bg-gray-400/50 hover:bg-gray-400/70 border border-gray-400/40', text: 'text-white', label: 'Front (-15%)' },
}

function PriceBreakdownPanel({ showtimeId, seatId, onClose }: {
  showtimeId: string
  seatId: string
  onClose: () => void
}) {
  const [data, setData] = useState<{ final_price: number; zone: string; breakdown: SeatBreakdownLine[] } | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    customerApi.seatBreakdown(showtimeId, seatId)
      .then(setData)
      .catch(() => setData(null))
      .finally(() => setLoading(false))
  }, [showtimeId, seatId])

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/40 backdrop-blur-sm" onClick={onClose}>
      <div
        className="bg-white rounded-t-2xl sm:rounded-2xl w-full sm:max-w-sm shadow-2xl p-5 m-0 sm:m-4"
        onClick={e => e.stopPropagation()}
      >
        <div className="flex justify-between items-center mb-4">
          <h3 className="font-semibold text-charcoal">Price Breakdown · {seatId}</h3>
          <button onClick={onClose} className="text-charcoal/40 hover:text-charcoal text-xl leading-none">×</button>
        </div>
        {loading ? (
          <div className="text-charcoal/40 text-sm py-4 text-center">Loading…</div>
        ) : !data ? (
          <div className="text-red-500 text-sm py-4 text-center">Could not load breakdown.</div>
        ) : (
          <>
            <div className="space-y-1 mb-4">
              {data.breakdown.map((line, i) => (
                <div key={i} className="flex justify-between items-center py-1.5 border-b border-charcoal/5 last:border-0">
                  <div>
                    <p className="text-sm text-charcoal font-medium">{line.label}</p>
                    <p className="text-xs text-charcoal/50">{line.reason}</p>
                  </div>
                  <span className={`text-sm font-semibold ml-4 ${line.delta >= 0 ? 'text-charcoal' : 'text-green-600'}`}>
                    {line.delta === 0 ? '—' : `${line.delta > 0 ? '+' : ''}${line.delta.toFixed(0)}`}
                  </span>
                </div>
              ))}
            </div>
            <div className="flex justify-between items-center pt-2 border-t border-charcoal/15">
              <span className="font-bold text-charcoal">Total</span>
              <span className="font-bold text-velvet text-lg">SAR {data.final_price}</span>
            </div>
          </>
        )}
      </div>
    </div>
  )
}

export default function SeatsPage() {
  const { id: showtimeId } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [data, setData] = useState<SeatsResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [breakdownSeat, setBreakdownSeat] = useState<string | null>(null)
  const [view3DSeat, setView3DSeat] = useState<string | null>(null)

  useEffect(() => {
    if (!showtimeId) return
    customerApi.seats(showtimeId)
      .then(setData)
      .catch(e => setError(String(e)))
      .finally(() => setLoading(false))
  }, [showtimeId])

  const toggleSeat = useCallback((seat: Seat) => {
    if (seat.is_booked) return
    setSelected(prev => {
      const next = new Set(prev)
      if (next.has(seat.seat_id)) next.delete(seat.seat_id)
      else next.add(seat.seat_id)
      return next
    })
    setView3DSeat(seat.seat_id)
  }, [])

  if (loading) return (
    <div className="min-h-[60vh] flex items-center justify-center">
      <div className="text-charcoal/40">Loading seat map…</div>
    </div>
  )

  if (error || !data) return (
    <div className="min-h-[60vh] flex items-center justify-center text-red-600 text-sm">
      {error ?? 'Failed to load seats'}
    </div>
  )

  // Group seats by row
  const byRow: Record<string, Seat[]> = {}
  data.seats.forEach(s => {
    ;(byRow[s.row] ??= []).push(s)
  })
  const rows = Object.keys(byRow).sort()

  const selectedSeats = data.seats.filter(s => selected.has(s.seat_id))
  const total = selectedSeats.reduce((acc, s) => acc + s.price, 0)

  const handleProceed = async () => {
    if (selected.size === 0 || !showtimeId) return
    // Store selection in sessionStorage and go to checkout
    const payload = {
      showtime_id: showtimeId,
      seat_ids: Array.from(selected),
      seats: selectedSeats.map(s => ({ seat_id: s.seat_id, zone: s.zone, price: s.price })),
      total,
      session_id: getSessionId(),
    }
    sessionStorage.setItem('cinema_checkout', JSON.stringify(payload))
    navigate('/customer/checkout')
  }

  return (
    <div className="max-w-screen-xl mx-auto px-4 py-6">
      {/* Back */}
      <button onClick={() => navigate(-1)} className="text-charcoal/50 hover:text-charcoal text-sm mb-4 flex items-center gap-1">
        ← Back to showtimes
      </button>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
        {/* Seat map */}
        <div className="lg:col-span-3">
          {/* Screen */}
          <div className="mb-6 text-center">
            <div className="mx-auto max-w-[400px] h-3 bg-gold/50 rounded-full mb-1 shadow-[0_0_20px_8px_rgba(201,162,39,0.3)]" />
            <p className="text-xs text-charcoal/40 uppercase tracking-widest font-semibold">Screen</p>
          </div>

          {/* Zone legend */}
          <div className="flex flex-wrap justify-center gap-3 mb-5">
            {Object.entries(ZONE_COLORS).map(([zone, style]) => (
              <div key={zone} className="flex items-center gap-1.5">
                <div className={`w-4 h-4 rounded-sm ${style.bg.split(' ')[0]}`} />
                <span className="text-xs text-charcoal/60">{style.label}</span>
              </div>
            ))}
            <div className="flex items-center gap-1.5">
              <div className="w-4 h-4 rounded-sm bg-charcoal/15" />
              <span className="text-xs text-charcoal/60">Booked</span>
            </div>
            <div className="flex items-center gap-1.5">
              <div className="w-4 h-4 rounded-sm ring-2 ring-gold bg-gold/80" />
              <span className="text-xs text-charcoal/60">Selected</span>
            </div>
          </div>

          {/* Rows */}
          <div className="space-y-1.5 overflow-x-auto pb-2">
            {rows.map(row => {
              const seats = byRow[row].sort((a, b) => a.number - b.number)
              return (
                <div key={row} className="flex items-center gap-1.5 min-w-max mx-auto">
                  <span className="w-5 text-xs text-charcoal/40 text-right font-mono select-none">{row}</span>
                  {seats.map(seat => {
                    const zone = ZONE_COLORS[seat.zone] ?? ZONE_COLORS.Standard
                    const isSel = selected.has(seat.seat_id)
                    if (seat.is_booked) {
                      return (
                        <div
                          key={seat.seat_id}
                          className="w-6 h-6 rounded-sm bg-charcoal/15 border border-charcoal/10 cursor-not-allowed"
                          title="Booked"
                        />
                      )
                    }
                    return (
                      <button
                        key={seat.seat_id}
                        onClick={() => toggleSeat(seat)}
                        onContextMenu={e => { e.preventDefault(); setBreakdownSeat(seat.seat_id) }}
                        title={`${seat.seat_id} · SAR ${seat.price} · ${seat.zone}\nRight-click for price breakdown`}
                        className={`w-6 h-6 rounded-sm transition-all text-[8px] font-bold flex items-center justify-center select-none ${zone.bg} ${zone.text} ${isSel ? 'ring-2 ring-offset-1 ring-gold scale-110 z-10 relative' : ''}`}
                      >
                        {isSel ? '✓' : seat.number}
                      </button>
                    )
                  })}
                  <span className="w-5 text-xs text-charcoal/40 font-mono select-none">{row}</span>
                </div>
              )
            })}
          </div>
          <p className="text-center text-xs text-charcoal/40 mt-3">
            Click to select · Right-click for price breakdown · Selected seat opens 3D view
          </p>

          {/* 3D seat view panel — lazy-loaded when a seat is focused */}
          {view3DSeat && data && (
            <div className="mt-6">
              <ErrorBoundary fallback={
                <div className="bg-charcoal rounded-2xl h-40 flex items-center justify-center text-cream/50 text-sm">
                  The 3D view is not available in this browser. Seat prices are unaffected.
                </div>
              }>
              <Suspense fallback={
                <div className="bg-charcoal rounded-2xl h-40 flex items-center justify-center text-cream/40 text-sm">
                  Loading 3D view…
                </div>
              }>
                <SeatView3D
                  hallType={data.hall_type}
                  hallConfig={data.hall_config}
                  seats={data.seats}
                  focusedSeatId={view3DSeat}
                  backdropUrl={data.backdrop_url ?? null}
                  onClose={() => setView3DSeat(null)}
                />
              </Suspense>
              </ErrorBoundary>
            </div>
          )}
        </div>

        {/* Sidebar: selection summary */}
        <div className="lg:col-span-1">
          <div className="bg-white rounded-2xl shadow-sm p-5 sticky top-24">
            <h3 className="font-semibold text-charcoal mb-3">Your Selection</h3>
            {selectedSeats.length === 0 ? (
              <p className="text-charcoal/40 text-sm">Click seats to select them.</p>
            ) : (
              <div className="space-y-2 mb-4">
                {selectedSeats.map(s => (
                  <div key={s.seat_id} className="flex justify-between text-sm">
                    <div>
                      <span className="font-medium">{s.seat_id}</span>
                      <span className="text-xs text-charcoal/50 ml-1">({s.zone})</span>
                    </div>
                    <span className="font-semibold">SAR {s.price}</span>
                  </div>
                ))}
                <div className="border-t border-charcoal/10 pt-2 flex justify-between font-bold">
                  <span>Total</span>
                  <span className="text-velvet">SAR {total}</span>
                </div>
              </div>
            )}

            <button
              disabled={selected.size === 0}
              onClick={handleProceed}
              className="w-full py-3 bg-velvet text-cream rounded-xl font-semibold text-sm hover:bg-velvet/90 transition-colors disabled:opacity-30 disabled:cursor-not-allowed mt-2"
            >
              {selected.size === 0 ? 'Select seats to continue' : `Continue with ${selected.size} seat${selected.size > 1 ? 's' : ''}`}
            </button>

            {/* Showtime info */}
            <div className="mt-4 pt-4 border-t border-charcoal/10 text-xs text-charcoal/50 space-y-1">
              <p>Hall: <span className="font-medium capitalize">{data.hall_type}</span></p>
              <p>Base price: <span className="font-medium">SAR {data.showtime_price}</span></p>
              <p className="text-[10px] opacity-60">Prices vary by seat zone</p>
            </div>
          </div>
        </div>
      </div>

      {/* Price breakdown modal */}
      {breakdownSeat && showtimeId && (
        <PriceBreakdownPanel
          showtimeId={showtimeId}
          seatId={breakdownSeat}
          onClose={() => setBreakdownSeat(null)}
        />
      )}
    </div>
  )
}
