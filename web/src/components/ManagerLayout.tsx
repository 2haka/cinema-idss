import { NavLink, Outlet, useNavigate } from 'react-router-dom'

const links = [
  { to: '/manager',            label: 'Overview',       end: true },
  { to: '/manager/board',      label: 'Pricing Board',  end: false },
  { to: '/manager/films',      label: 'Films',          end: false },
  { to: '/manager/evaluation', label: 'Evaluation',     end: false },
  { to: '/manager/knowledge',  label: 'Rules',          end: false },
  { to: '/manager/decisions',  label: 'Decisions',      end: false },
  { to: '/manager/about',      label: 'About',          end: false },
]

export default function ManagerLayout() {
  const navigate = useNavigate()

  return (
    <div className="min-h-screen flex flex-col">
      {/* Header */}
      <header className="bg-velvet text-cream shadow-lg sticky top-0 z-50">
        <div className="max-w-screen-xl mx-auto px-6 py-3 flex items-center gap-6">
          <div className="flex items-center gap-3">
            <span className="font-display text-xl font-bold tracking-tight">CineStar IDSS</span>
            <span className="text-xs text-gold font-semibold uppercase tracking-widest hidden sm:inline">
              Manager Console
            </span>
          </div>
          <nav className="ml-auto flex gap-1 flex-wrap">
            {links.map(l => (
              <NavLink
                key={l.to}
                to={l.to}
                end={l.end}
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
          <button
            onClick={() => navigate('/customer')}
            className="ml-2 px-3 py-1.5 rounded-md text-xs font-medium text-cream/60 hover:text-cream border border-white/20 hover:border-white/40 transition-colors"
          >
            Customer Site ↗
          </button>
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
