import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { customerApi } from '../../api'

function getSessionId(): string {
  let sid = localStorage.getItem('cinema_session_id')
  if (!sid) { sid = crypto.randomUUID(); localStorage.setItem('cinema_session_id', sid) }
  return sid
}

interface CheckoutData {
  showtime_id: string
  seat_ids: string[]
  seats: Array<{ seat_id: string; zone: string; price: number }>
  total: number
  session_id: string
}

export default function CheckoutPage() {
  const navigate = useNavigate()
  const [data, setData] = useState<CheckoutData | null>(null)
  const [step, setStep] = useState<'review' | 'confirm' | 'booking'>('review')
  const [error, setError] = useState<string | null>(null)
  const [agreed, setAgreed] = useState(false)

  useEffect(() => {
    const raw = sessionStorage.getItem('cinema_checkout')
    if (!raw) { navigate('/customer'); return }
    try {
      setData(JSON.parse(raw))
    } catch {
      navigate('/customer')
    }
  }, [])

  const handleConfirm = async () => {
    if (!data) return
    setStep('booking')
    setError(null)
    try {
      const result = await customerApi.book({
        showtime_id: data.showtime_id,
        seat_ids: data.seat_ids,
        session_id: getSessionId(),
      })
      sessionStorage.removeItem('cinema_checkout')
      const r = result as { booking_ref?: string }
      navigate(`/customer/ticket/${r.booking_ref ?? 'DEMO'}`, { state: result })
    } catch (e) {
      setError(String(e))
      setStep('review')
    }
  }

  if (!data) return null

  return (
    <div className="max-w-lg mx-auto px-6 py-10">
      <button onClick={() => navigate(-1)} className="text-charcoal/50 hover:text-charcoal text-sm mb-6 flex items-center gap-1">
        ← Back to seats
      </button>

      <h1 className="font-display text-3xl font-bold text-charcoal mb-6">Checkout</h1>

      {/* Order summary */}
      <div className="bg-white rounded-2xl shadow-sm p-5 mb-5">
        <h2 className="font-semibold text-charcoal mb-3">Order Summary</h2>
        <div className="space-y-2 text-sm mb-4">
          {data.seats.map(s => (
            <div key={s.seat_id} className="flex justify-between">
              <span className="text-charcoal">
                Seat <span className="font-medium">{s.seat_id}</span>
                <span className="text-charcoal/50 ml-1">({s.zone})</span>
              </span>
              <span className="font-medium">SAR {s.price}</span>
            </div>
          ))}
        </div>
        <div className="border-t border-charcoal/10 pt-3 flex justify-between font-bold text-base">
          <span>Total</span>
          <span className="text-velvet">SAR {data.total}</span>
        </div>
      </div>

      {/* Demo notice */}
      <div className="bg-gold/15 border border-gold/30 rounded-xl p-4 mb-5">
        <div className="flex gap-2">
          <span className="text-gold text-xl">ℹ</span>
          <div>
            <p className="font-semibold text-charcoal text-sm mb-1">Demo Mode</p>
            <p className="text-xs text-charcoal/70">
              This is a prototype. No real payment is processed. Clicking "Confirm Booking"
              records a demo booking in the IDSS database.
            </p>
          </div>
        </div>
      </div>

      {/* Agreement */}
      <label className="flex items-start gap-3 cursor-pointer mb-5">
        <input
          type="checkbox"
          checked={agreed}
          onChange={e => setAgreed(e.target.checked)}
          className="mt-0.5 accent-velvet"
        />
        <span className="text-sm text-charcoal/70">
          I understand this is a simulated booking for demonstration purposes.
        </span>
      </label>

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 rounded-xl p-3 mb-4 text-sm">
          {error}
        </div>
      )}

      {step === 'booking' ? (
        <div className="text-center py-6 text-charcoal/50">Processing booking…</div>
      ) : (
        <button
          disabled={!agreed}
          onClick={handleConfirm}
          className="w-full py-3.5 bg-velvet text-cream rounded-xl font-bold text-base hover:bg-velvet/90 transition-colors disabled:opacity-30 disabled:cursor-not-allowed"
        >
          Confirm Booking — SAR {data.total}
        </button>
      )}
    </div>
  )
}
