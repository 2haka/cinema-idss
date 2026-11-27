import { useEffect, useState } from 'react'
import { api } from '../api'

interface AboutData {
  title_en: string
  subtitle?: string
  version: string
  team: string
  members: string[]
  assumptions: string[]
  architecture: { components: { name: string; description: string }[] }
  tmdb_attribution: string
  simulated_disclaimer: string
}

export default function About() {
  const [data, setData] = useState<AboutData | null>(null)
  const [err, setErr] = useState('')

  useEffect(() => {
    api.about().then(d => setData(d as unknown as AboutData)).catch(e => setErr(e.message))
  }, [])

  if (err) return <p className="text-red-600">{err}</p>
  if (!data) return <p className="text-charcoal/50">Loading…</p>

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-3xl font-display font-bold text-velvet">{data.title_en}</h1>
        <p className="text-sm text-charcoal/60 mt-1">{data.team}</p>
      </div>

      <div className="ticket-card bg-gold/10 border-l-gold">
        <p className="text-sm font-medium text-charcoal">{data.tmdb_attribution}</p>
        <p className="text-xs mt-1 text-charcoal/60">{data.simulated_disclaimer}</p>
      </div>

      {data.members && (
        <div className="ticket-card">
          <h2 className="text-base font-bold text-velvet mb-3">Team 5 — ICS 487 · KFUPM</h2>
          <div className="grid grid-cols-2 gap-2">
            {data.members.map((name, i) => (
              <div key={i} className="text-sm font-semibold">{name}</div>
            ))}
          </div>
        </div>
      )}

      <div className="grid md:grid-cols-2 gap-6">
        {data.architecture?.components && (
          <div className="ticket-card">
            <h2 className="text-base font-bold text-velvet mb-3">Architecture Components</h2>
            <ul className="text-sm space-y-2">
              {data.architecture.components.map((c, i) => (
                <li key={i} className="flex items-start gap-2">
                  <span className="w-2 h-2 mt-1.5 rounded-full bg-gold flex-shrink-0" />
                  <div>
                    <span className="font-semibold">{c.name}:</span>{' '}
                    <span className="text-charcoal/70">{c.description}</span>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        )}
        {data.assumptions && (
          <div className="ticket-card">
            <h2 className="text-base font-bold text-velvet mb-3">Key Assumptions</h2>
            <ul className="text-sm space-y-1">
              {data.assumptions.map((a, i) => (
                <li key={i} className="flex items-start gap-2 text-charcoal/80">
                  <span className="text-gold font-bold flex-shrink-0">{i + 1}.</span>
                  {a}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      <div className="ticket-card text-center">
        <p className="text-xs text-charcoal/50">
          Version {data.version} · Demo Sunday 6 December 2026 · KFUPM Term 261
        </p>
      </div>
    </div>
  )
}
