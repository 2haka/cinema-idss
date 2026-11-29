import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { Menu, X, LayoutDashboard, TrendingUp, BarChart3, Shield, LogOut } from 'lucide-react'

const managerSections = [
  {
    label: 'OVERVIEW',
    items: [
      { label: 'Dashboard', href: '/manager', icon: LayoutDashboard },
    ],
  },
  {
    label: 'PRICING',
    items: [
      { label: 'Pricing Board', href: '/manager/board', icon: TrendingUp },
      { label: 'Pricing Planner', href: '/manager/pricing', icon: TrendingUp },
    ],
  },
  {
    label: 'ANALYSIS',
    items: [
      { label: 'Films', href: '/manager/films', icon: BarChart3 },
      { label: 'Evaluation', href: '/manager/evaluation', icon: BarChart3 },
    ],
  },
  {
    label: 'GOVERNANCE',
    items: [
      { label: 'Business Rules', href: '/manager/knowledge', icon: Shield },
      { label: 'Decision Log', href: '/manager/decisions', icon: Shield },
      { label: 'About', href: '/manager/about', icon: Shield },
    ],
  },
]

export function Sidebar() {
  const [open, setOpen] = useState(false)
  const location = useLocation()
  const isManager = location.pathname.startsWith('/manager')

  if (!isManager) return null

  return (
    <>
      {/* Mobile toggle */}
      <button
        onClick={() => setOpen(!open)}
        className="fixed top-4 left-4 z-50 md:hidden p-2 hover:bg-charcoal/10 rounded-lg"
      >
        {open ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
      </button>

      {/* Overlay */}
      {open && (
        <div
          className="fixed inset-0 z-40 bg-black/20 md:hidden"
          onClick={() => setOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed left-0 top-0 h-screen w-64 bg-charcoal text-cream overflow-y-auto z-40 transition-transform duration-200 md:relative md:translate-x-0 ${
          open ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="p-6 border-b border-cream/10">
          <h2 className="text-lg font-bold">CineStar IDSS</h2>
          <p className="text-xs text-cream/60">Manager Console</p>
        </div>

        <nav className="p-4 space-y-3">
          {managerSections.map((section) => (
            <div key={section.label} className="bg-cream/5 rounded-lg border border-cream/10 p-3">
              <div className="nav-section text-xs font-semibold uppercase tracking-widest text-cream/70 px-0 py-2 mb-2">{section.label}</div>
              <ul className="space-y-1">
                {section.items.map((item) => (
                  <li key={item.href}>
                    <Link
                      to={item.href}
                      onClick={() => setOpen(false)}
                      className={`nav-link text-cream hover:bg-cream/10 ${
                        location.pathname === item.href ? 'active' : ''
                      }`}
                    >
                      <item.icon className="w-4 h-4 inline mr-2" />
                      {item.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>

        <div className="absolute bottom-0 left-0 right-0 p-4 border-t border-cream/10">
          <Link to="/customer" className="flex items-center gap-2 text-cream hover:bg-cream/10 p-2 rounded-lg">
            <LogOut className="w-4 h-4" />
            Customer Site
          </Link>
        </div>
      </aside>

      {/* Main content offset on desktop */}
      <div className="hidden md:block md:w-64 md:flex-shrink-0" />
    </>
  )
}
