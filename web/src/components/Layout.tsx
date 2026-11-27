import { NavLink, Outlet } from 'react-router-dom'

const links = [
  { to: '/',           label: 'Overview' },
  { to: '/pricing',    label: 'Pricing Planner' },
  { to: '/evaluation', label: 'Evaluation' },
  { to: '/knowledge',  label: 'Knowledge Base' },
  { to: '/decisions',  label: 'Decision Log' },
  { to: '/about',      label: 'About' },
]

export default function Layout() {
  return (
    <div className="min-h-screen flex flex-col">
      {/* Header */}
      <header className="bg-velvet text-cream shadow-lg">
        <div className="max-w-screen-xl mx-auto px-6 py-3 flex items-center gap-6">
          <div>
            <span className="font-display text-xl font-bold tracking-tight">🎬 CinePrice IDSS</span>
            <span className="ml-3 text-xs text-gold font-semibold uppercase tracking-widest">
              Dynamic Ticket Pricing
            </span>
          </div>
          <nav className="ml-auto flex gap-1">
            {links.map(l => (
              <NavLink
                key={l.to}
                to={l.to}
                end={l.to === '/'}
                className={({ isActive }) =>
                  `px-3 py-1.5 rounded-md text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-gold text-charcoal'
                      : 'text-cream/80 hover:text-cream hover:bg-white/10'
                  }`
                }
              >
                {l.label}
              </NavLink>
            ))}
          </nav>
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
      <main className="flex-1 max-w-screen-xl mx-auto w-full px-6 py-6">
        <Outlet />
      </main>

      <footer className="bg-charcoal text-cream/60 text-center text-xs py-3">
        ICS 487 (IDSS) · KFUPM Term 261 · Team 5 · Demo Sunday 6 Dec 2026
      </footer>
    </div>
  )
}
