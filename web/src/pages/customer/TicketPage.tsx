import { useEffect, useState } from 'react'
import { useParams, useLocation, useNavigate } from 'react-router-dom'
import type { BookingConfirmed } from '../../api'

function QRPlaceholder({ value }: { value: string }) {
  // Simple visual QR code placeholder (not a real QR)
  const hash = value.split('').reduce((h, c) => ((h << 5) - h + c.charCodeAt(0)) | 0, 0)
  const size = 9
  const grid: boolean[][] = Array.from({ length: size }, (_, r) =>
    Array.from({ length: size }, (_, c) => {
      const v = Math.abs(hash * (r + 1) * (c + 1) + r * 31 + c * 17) % 3 !== 0
      // Always fill corners for QR look
      if ((r < 3 && c < 3) || (r < 3 && c >= size - 3) || (r >= size - 3 && c < 3)) return true
      return v
    })
  )
  return (
    <div className="inline-block p-3 bg-white border border-charcoal/10 rounded-xl">
      <div className="grid gap-0.5" style={{ gridTemplateColumns: `repeat(${size}, 1fr)` }}>
        {grid.flat().map((on, i) => (
          <div key={i} className={`w-4 h-4 rounded-sm ${on ? 'bg-charcoal' : 'bg-white'}`} />
        ))}
      </div>
      <p className="text-center text-[9px] text-charcoal/40 mt-1 font-mono">{value}</p>
    </div>
  )
}

export default function TicketPage() {
  const { ref } = useParams<{ ref: string }>()
  const location = useLocation()
  const navigate = useNavigate()
  const [booking, setBooking] = useState<BookingConfirmed | null>(null)

  useEffect(() => {
    const state = location.state as BookingConfirmed | null
    if (state?.booking_ref) {
      setBooking(state)
    } else {
      // Could fetch from API if we had GET /bookings/:ref; for now redirect home
      navigate('/customer')
    }
  }, [])

  if (!booking) return null

  return (
    <div className="max-w-md mx-auto px-6 py-10">
      {/* Success banner */}
      <div className="text-center mb-6">
        <div className="text-5xl mb-3">🎉</div>
        <h1 className="font-display text-3xl font-bold text-charcoal mb-1">Booking Confirmed!</h1>
        <p className="text-charcoal/60 text-sm">Your tickets are ready.</p>
      </div>

      {/* Ticket stub */}
      <div className="relative bg-white rounded-3xl shadow-xl overflow-hidden border border-charcoal/10">
        {/* Top section */}
        <div className="bg-velvet px-6 pt-6 pb-8 text-cream">
          <div className="flex justify-between items-start mb-4">
            <div>
              <p className="text-xs text-cream/60 uppercase tracking-wider font-semibold">CineStar</p>
              <h2 className="font-display text-xl font-bold mt-1 leading-tight">{booking.film_title}</h2>
            </div>
            <div className="text-right text-xs text-cream/70">
              <p>{booking.date}</p>
              <p>{booking.slot}</p>
              <p className="capitalize">{booking.hall_type}</p>
            </div>
          </div>
          <div className="text-xs text-cream/60">
            Booking Ref: <span className="font-mono font-bold text-gold">{booking.booking_ref}</span>
          </div>
        </div>

        {/* Perforation */}
        <div className="flex items-center -my-3 relative z-10">
          <div className="w-6 h-6 bg-cream rounded-full -ml-3 border border-charcoal/10" />
          <div className="flex-1 border-b-2 border-dashed border-charcoal/15 mx-2" />
          <div className="w-6 h-6 bg-cream rounded-full -mr-3 border border-charcoal/10" />
        </div>

        {/* Bottom section */}
        <div className="px-6 py-5">
          <div className="flex justify-between items-start mb-4">
            <div>
              <p className="text-xs text-charcoal/50 uppercase tracking-wider font-semibold mb-2">Seats</p>
              <div className="space-y-1">
                {booking.seats.map(s => (
                  <div key={s.seat_id} className="flex gap-3 text-sm">
                    <span className="font-bold text-charcoal w-10">{s.seat_id}</span>
                    <span className="text-charcoal/50">{s.zone}</span>
                    <span className="ml-auto font-semibold text-charcoal">SAR {s.price}</span>
                  </div>
                ))}
              </div>
              <div className="mt-3 pt-3 border-t border-charcoal/10 flex justify-between font-bold">
                <span className="text-charcoal">Total</span>
                <span className="text-velvet">SAR {booking.total}</span>
              </div>
            </div>
            {/* QR code */}
            <div className="ml-4 flex-none">
              <QRPlaceholder value={booking.booking_ref} />
            </div>
          </div>

          {/* Demo notice */}
          <p className="text-[10px] text-charcoal/30 text-center border-t border-charcoal/5 pt-3">
            Simulated ticket · Demo only · No real transaction
          </p>
        </div>
      </div>

      {/* Actions */}
      <div className="flex gap-3 mt-6">
        <button
          onClick={() => navigate('/customer/bookings')}
          className="flex-1 py-3 bg-white border border-charcoal/20 text-charcoal rounded-xl font-semibold text-sm hover:bg-charcoal/5 transition-colors"
        >
          My Bookings
        </button>
        <button
          onClick={() => navigate('/customer')}
          className="flex-1 py-3 bg-velvet text-cream rounded-xl font-semibold text-sm hover:bg-velvet/90 transition-colors"
        >
          Back to Home
        </button>
      </div>
    </div>
  )
}
