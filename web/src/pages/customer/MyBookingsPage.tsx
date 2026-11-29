import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { customerApi } from '../../api'

function getSessionId(): string {
  let sid = localStorage.getItem('cinema_session_id')
  if (!sid) { sid = crypto.randomUUID(); localStorage.setItem('cinema_session_id', sid) }
  return sid
}

interface BookingRecord {
  booking_ref: string
  showtime_id: string
  seat_id: string
  seat_zone: string
  price_paid: number
  booked_at: string
  film_title?: string
  date?: string
  slot?: string
  hall_type?: string
}

export default function MyBookingsPage() {
  const navigate = useNavigate()
  const [bookings, setBookings] = useState<BookingRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const sid = getSessionId()
    customerApi.myBookings(sid)
      .then(data => setBookings(data as BookingRecord[]))
      .catch(e => setError(String(e)))
      .finally(() => setLoading(false))
  }, [])

  // Group bookings by booking_ref
  const groups: Record<string, BookingRecord[]> = {}
  bookings.forEach(b => {
    ;(groups[b.booking_ref] ??= []).push(b)
  })

  return (
    <div className="max-w-2xl mx-auto px-6 py-8">
      <button onClick={() => navigate('/customer')} className="text-charcoal/50 hover:text-charcoal text-sm mb-6 flex items-center gap-1">
        ← Back to Home
      </button>
      <h1 className="font-display text-3xl font-bold text-charcoal mb-6">My Bookings</h1>

      {loading ? (
        <div className="text-charcoal/40 py-10 text-center">Loading…</div>
      ) : error ? (
        <div className="text-red-500 text-sm py-10 text-center">{error}</div>
      ) : Object.keys(groups).length === 0 ? (
        <div className="text-center py-16 text-charcoal/40">
          <p className="text-4xl mb-3">🎟️</p>
          <p className="font-semibold mb-1">No bookings yet</p>
          <p className="text-sm">Book a film to see your tickets here.</p>
          <button
            onClick={() => navigate('/customer')}
            className="mt-5 px-6 py-2.5 bg-velvet text-cream rounded-full font-semibold text-sm hover:bg-velvet/90 transition-colors"
          >
            Browse Films
          </button>
        </div>
      ) : (
        <div className="space-y-4">
          {Object.entries(groups).map(([ref, seats]) => {
            const first = seats[0]
            const total = seats.reduce((sum, s) => sum + s.price_paid, 0)
            return (
              <div key={ref} className="bg-white rounded-2xl shadow-sm border border-charcoal/8 overflow-hidden">
                <div className="bg-velvet px-5 py-3 flex justify-between items-center">
                  <div>
                    <p className="text-xs text-cream/60 uppercase tracking-wider">Booking</p>
                    <p className="text-cream font-mono font-bold">{ref}</p>
                  </div>
                  <div className="text-right text-xs text-cream/70">
                    {first.date && <p>{first.date}</p>}
                    {first.slot && <p>{first.slot}</p>}
                  </div>
                </div>
                <div className="px-5 py-4">
                  {first.film_title && (
                    <p className="font-semibold text-charcoal mb-2">{first.film_title}</p>
                  )}
                  <div className="space-y-1 text-sm mb-3">
                    {seats.map(s => (
                      <div key={s.seat_id} className="flex justify-between text-charcoal/70">
                        <span>Seat <span className="font-medium text-charcoal">{s.seat_id}</span> ({s.seat_zone})</span>
                        <span className="font-medium text-charcoal">SAR {s.price_paid}</span>
                      </div>
                    ))}
                  </div>
                  <div className="border-t border-charcoal/8 pt-2 flex justify-between font-bold text-sm">
                    <span className="text-charcoal">{seats.length} seat{seats.length !== 1 ? 's' : ''}</span>
                    <span className="text-velvet">SAR {total}</span>
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
