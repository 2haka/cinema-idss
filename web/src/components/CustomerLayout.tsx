import { NavLink, Outlet, useNavigate } from 'react-router-dom'

export default function CustomerLayout() {
  const navigate = useNavigate()

  return (
    <div className="min-h-screen flex flex-col bg-cream">
      {/* Top bar */}
      <header className="bg-charcoal text-cream shadow-lg sticky top-0 z-50">
        <div className="max-w-screen-xl mx-auto px-6 py-3 flex items-center gap-6">
          <button onClick={() => navigate('/customer')} className="flex items-center gap-2 hover:opacity-80 transition-opacity">
            <span className="font-display text-xl font-bold tracking-tight text-cream">CineStar</span>
            <span className="text-gold text-xs font-semibold uppercase tracking-widest hidden sm:inline">Cinema</span>
          </button>

          <nav className="ml-auto flex items-center gap-2">
            <NavLink
              to="/customer/bookings"
              className={({ isActive }) =>
                `px-3 py-1.5 rounded-md text-sm font-medium transition-colors ${
                  isActive ? 'bg-gold text-charcoal' : 'text-cream/70 hover:text-cream hover:bg-white/10'
                }`
              }
            >
              My Bookings
            </NavLink>
            <button
              onClick={() => navigate('/manager')}
              className="ml-2 px-3 py-1.5 rounded-md text-xs font-medium text-cream/40 hover:text-cream/70 border border-white/10 hover:border-white/20 transition-colors"
              title="Switch to Manager Console"
            >
              Manager ↗
            </button>
          </nav>
        </div>
        <div className="film-strip" />
      </header>

      {/* Prototype ribbon */}
      <div className="bg-gold/20 border-b border-gold/30 text-center py-1">
        <span className="text-xs text-charcoal font-medium">
          Simulated sales. Film data from TMDB. No real payments.
        </span>
      </div>

      {/* Page content */}
      <main className="flex-1">
        <Outlet />
      </main>

      <footer className="bg-charcoal text-cream/50 text-center text-xs py-3 mt-auto">
        ICS 487 (IDSS) · KFUPM Term 261 · Team 5 · Demo Sunday 6 Dec 2026
      </footer>
    </div>
  )
}
