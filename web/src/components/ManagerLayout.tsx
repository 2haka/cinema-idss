import { Outlet, useNavigate } from 'react-router-dom'
import { Sidebar } from './Sidebar'
import { ExternalLink } from 'lucide-react'

export default function ManagerLayout() {
  const navigate = useNavigate()

  return (
    <div className="min-h-screen flex">
      {/* Sidebar */}
      <Sidebar />

      {/* Main content */}
      <div className="flex-1 flex flex-col">
        {/* Header */}
        <header className="bg-white border-b border-charcoal/10 sticky top-0 z-40">
          <div className="px-6 py-4 flex items-center justify-between">
            <div className="hidden md:block">
              <h1 className="text-lg font-bold text-charcoal">CineStar IDSS</h1>
            </div>
            <div className="ml-auto flex items-center gap-3">
              <span className="text-xs font-semibold uppercase tracking-widest text-charcoal/60">
                Dynamic Pricing
              </span>
              <button
                onClick={() => navigate('/customer')}
                className="text-sm font-medium text-charcoal hover:text-velvet flex items-center gap-1"
              >
                Customer Site <ExternalLink className="w-4 h-4" />
              </button>
            </div>
          </div>
          <div className="film-strip" />
        </header>

        {/* Disclaimer badge */}
        <div className="bg-gold/20 border-b border-gold/30 text-center py-1">
          <span className="text-xs text-charcoal font-medium">
            Simulated sales. Film data from TMDB.
          </span>
        </div>

        {/* Page content */}
        <main className="flex-1 overflow-auto px-6 py-6 max-w-7xl mx-auto w-full">
          <Outlet />
        </main>

        <footer className="bg-charcoal text-cream/60 text-center text-xs py-3">
          ICS 487 (IDSS) · KFUPM Term 261 · Team 5 · Demo Sunday 6 Dec 2026
        </footer>
      </div>
    </div>
  )
}
