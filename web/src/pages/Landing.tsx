import { useNavigate } from 'react-router-dom'

export default function Landing() {
  const navigate = useNavigate()

  return (
    <div className="min-h-screen bg-charcoal flex flex-col items-center justify-center relative overflow-hidden">
      {/* Background film-reel pattern */}
      <div
        className="absolute inset-0 opacity-5"
        style={{
          backgroundImage: 'repeating-linear-gradient(0deg, #C9A227 0, #C9A227 1px, transparent 1px, transparent 60px), repeating-linear-gradient(90deg, #C9A227 0, #C9A227 1px, transparent 1px, transparent 60px)',
        }}
      />

      <div className="relative z-10 flex flex-col items-center gap-10 px-6 text-center max-w-2xl w-full">
        {/* Logo */}
        <div>
          <h1 className="text-cream font-display text-5xl font-bold tracking-tight mb-2">
            CineStar
          </h1>
          <div className="film-strip w-48 mx-auto mb-3" />
          <p className="text-gold font-semibold text-sm uppercase tracking-widest">
            Intelligent Pricing Demo · KFUPM ICS 487
          </p>
        </div>

        <p className="text-cream/70 text-lg">
          Choose how you'd like to continue
        </p>

        {/* Role cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-6 w-full">
          <button
            onClick={() => navigate('/customer')}
            className="group bg-white/5 hover:bg-velvet border border-white/10 hover:border-velvet rounded-2xl p-8 flex flex-col items-center gap-4 transition-all duration-200 hover:scale-105 hover:shadow-2xl"
          >
            <div className="w-16 h-16 rounded-full bg-gold/20 group-hover:bg-gold/40 flex items-center justify-center transition-colors text-4xl">
              🎟️
            </div>
            <div>
              <h2 className="text-cream font-display text-xl font-bold mb-1">Customer</h2>
              <p className="text-cream/60 text-sm">Browse films, pick seats, book tickets</p>
            </div>
            <span className="mt-2 px-5 py-2 bg-gold text-charcoal rounded-full text-sm font-semibold group-hover:bg-gold/90 transition-colors">
              Book Now →
            </span>
          </button>

          <button
            onClick={() => navigate('/manager')}
            className="group bg-white/5 hover:bg-velvet border border-white/10 hover:border-velvet rounded-2xl p-8 flex flex-col items-center gap-4 transition-all duration-200 hover:scale-105 hover:shadow-2xl"
          >
            <div className="w-16 h-16 rounded-full bg-velvet/30 group-hover:bg-velvet/60 flex items-center justify-center transition-colors text-4xl">
              📊
            </div>
            <div>
              <h2 className="text-cream font-display text-xl font-bold mb-1">Manager</h2>
              <p className="text-cream/60 text-sm">Pricing board, analytics, IDSS console</p>
            </div>
            <span className="mt-2 px-5 py-2 bg-velvet text-cream rounded-full text-sm font-semibold border border-velvet/50 group-hover:bg-velvet/80 transition-colors">
              Open Console →
            </span>
          </button>
        </div>

        {/* Disclaimer */}
        <p className="text-cream/40 text-xs">
          Simulated sales. Film data from TMDB. No real transactions.
        </p>
      </div>
    </div>
  )
}
