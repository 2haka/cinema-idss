import { useEffect, useState } from 'react'
import { api } from '../api'

type Rules = Record<string, unknown>

function RuleRow({
  ruleKey, label, value, unit, min, max, onSave
}: {
  ruleKey: string; label: string; value: number
  unit?: string; min?: number; max?: number
  onSave: (key: string, v: number) => Promise<void>
}) {
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(String(value))
  const [saving, setSaving] = useState(false)
  const [msg, setMsg] = useState('')

  async function save() {
    setSaving(true); setMsg('')
    try {
      await onSave(ruleKey, parseFloat(draft))
      setMsg('Saved')
      setEditing(false)
    } catch (e: unknown) {
      setMsg(e instanceof Error ? e.message : 'Error')
    } finally {
      setSaving(false)
    }
  }

  return (
    <tr className="border-b border-charcoal/10">
      <td className="px-3 py-2 font-mono text-xs text-charcoal/60">{ruleKey}</td>
      <td className="px-3 py-2 text-sm font-medium">{label}</td>
      <td className="px-3 py-2 text-sm">
        {editing
          ? (
            <input
              type="number"
              value={draft}
              onChange={e => setDraft(e.target.value)}
              min={min} max={max} step={0.01}
              className="border border-velvet rounded px-2 py-1 w-24 text-sm"
            />
          )
          : <span className="font-bold text-velvet">{value}{unit}</span>
        }
      </td>
      <td className="px-3 py-2 text-xs text-charcoal/50">{unit} {min !== undefined ? `[${min}–${max}]` : ''}</td>
      <td className="px-3 py-2">
        {editing
          ? (
            <div className="flex gap-1">
              <button onClick={save} disabled={saving} className="btn-primary text-xs py-1 px-2">Save</button>
              <button onClick={() => { setEditing(false); setDraft(String(value)) }} className="btn-secondary text-xs py-1 px-2">Cancel</button>
            </div>
          )
          : <button onClick={() => setEditing(true)} className="text-velvet text-xs underline">Edit</button>
        }
        {msg && <span className={`ml-2 text-xs ${msg === 'Saved' ? 'text-green-700' : 'text-red-600'}`}>{msg}</span>}
      </td>
    </tr>
  )
}

export default function KnowledgeBase() {
  const [rules, setRules] = useState<Rules | null>(null)
  const [err, setErr] = useState('')

  useEffect(() => {
    api.knowledge.rules().then(r => setRules(r as Rules)).catch(e => setErr(e.message))
  }, [])

  async function handleSave(key: string, v: number) {
    await api.knowledge.update({ rule_key: key, new_value: v, reason: 'Manager UI update' })
    const updated = await api.knowledge.rules()
    setRules(updated as Rules)
  }

  if (err) return <p className="text-red-600">{err}</p>
  if (!rules) return <p className="text-charcoal/50">Loading…</p>

  const bounds = rules.price_bounds as Record<string, { floor: number; cap: number }>

  function formatHallType(ht: string): string {
    const map: Record<string, string> = { standard: 'Standard', premium: 'Premium', imax: 'IMAX', vip: 'VIP' }
    return map[ht] ?? ht
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-display font-bold text-velvet">Rules</h1>
        <p className="text-sm text-charcoal/60 mt-1">
          Business rules validated on load with Pydantic. All changes are logged.
        </p>
      </div>

      <div className="ticket-card overflow-auto">
        <h2 className="text-base font-bold text-velvet mb-3">Business Rules</h2>
        <table className="w-full text-sm">
          <thead className="bg-velvet text-cream text-xs">
            <tr>
              {['Rule Key', 'Description', 'Value', 'Range', ''].map(h => (
                <th key={h} className="px-3 py-2 text-left">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            <RuleRow
              ruleKey="max_deviation_down"
              label="Price can drop up to — below list"
              value={(rules.max_deviation_down as number) * 100}
              unit="%"
              min={0}
              max={100}
              onSave={async (k, v) => handleSave(k, v / 100)}
            />
            <RuleRow
              ruleKey="max_deviation_up"
              label="Price can rise up to — above list"
              value={(rules.max_deviation_up as number) * 100}
              unit="%"
              min={0}
              max={100}
              onSave={async (k, v) => handleSave(k, v / 100)}
            />
            <RuleRow
              ruleKey="max_day_to_day_change"
              label="Max daily price change"
              value={rules.max_day_to_day_change as number}
              unit=" SAR"
              min={0}
              max={50}
              onSave={handleSave}
            />
            <RuleRow
              ruleKey="opening_night_cap_multiplier"
              label="Opening-night cap: — above list"
              value={Math.round(((rules.opening_night_cap_multiplier as number) - 1) * 100 * 100) / 100}
              unit="%"
              min={0}
              max={100}
              onSave={async (k, v) => handleSave(k, 1 + v / 100)}
            />
          </tbody>
        </table>
      </div>

      {bounds && (
        <div className="ticket-card overflow-auto">
          <h2 className="text-base font-bold text-velvet mb-3">Hall Price Bounds (SAR)</h2>
          <table className="w-full text-sm">
            <thead className="bg-velvet text-cream text-xs">
              <tr>
                {['Hall Type', 'Floor', 'Cap'].map(h => (
                  <th key={h} className="px-3 py-2 text-left">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Object.entries(bounds).map(([ht, b], i) => (
                <tr key={ht} className={i % 2 === 0 ? 'bg-white' : 'bg-cream/40'}>
                  <td className="px-3 py-2 font-semibold">{formatHallType(ht)}</td>
                  <td className="px-3 py-2">SAR {b.floor}</td>
                  <td className="px-3 py-2">SAR {b.cap}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
