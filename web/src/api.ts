const BASE = import.meta.env.VITE_API_BASE ?? 'http://localhost:8000/api'

async function get<T>(path: string): Promise<T> {
  const r = await fetch(`${BASE}${path}`)
  if (!r.ok) throw new Error(`API ${path}: ${r.status}`)
  return r.json()
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`${BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!r.ok) throw new Error(`API ${path}: ${r.status}`)
  return r.json()
}

async function put<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`${BASE}${path}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!r.ok) throw new Error(`API ${path}: ${r.status}`)
  return r.json()
}

export interface ShowtimeRow {
  showtime_id: string
  hall_id: string
  hall_type: string
  slot: string
  date: string
  film_title: string
  recommended_price: number
  base_price: number
  expected_tickets: number
  expected_occupancy: number
  expected_revenue: number
  revenue_change: number
  rule_binding: string[]
  week_of_run: number
  poster_path: string | null
}

export interface ShowtimeDetail extends ShowtimeRow {
  price_vs_revenue: { price: number; revenue: number }[]
  shap_drivers: { feature: string; label: string; shap_value: number; direction: string; plain_english: string }[]
  narrative: string
  rule_trace_summary: string[]
}

interface RawDetail {
  recommendation: ShowtimeRow
  narrative: string
  shap_drivers: ShowtimeDetail['shap_drivers']
  revenue_curve: { price: number; exp_revenue: number }[]
  rule_trace: { rules_applied: string[] }
}

export interface KPIs {
  week_label: string
  total_revenue: number
  revenue_change_pct: number
  avg_occupancy: number
  sold_out_count: number
  low_demand_alerts: number
  price_heatmap: { day_of_week: number; slot: string; avg_price: number; avg_occupancy: number }[]
}

export interface PolicyRow {
  policy: string
  total_revenue: number
  avg_price: number
  avg_occupancy: number
  revenue_per_screen: number
  p0_p4_gap_closed: number
}

export interface ElasticityRow {
  segment: string
  elasticity: number
  ci_lo: number
  ci_hi: number
}

export interface DecisionRow {
  id: number
  timestamp: string
  showtime_id: string
  action: string
  recommended_price: number
  final_price: number
  override_reason: string | null
}

export const api = {
  health: () => get<{ status: string; version: string }>('/health'),
  about:  () => get<Record<string, unknown>>('/about'),

  pricing: {
    byDate:   (date: string) => get<ShowtimeRow[]>(`/pricing/date?date=${date}`),
    detail:   async (id: string): Promise<ShowtimeDetail> => {
      const r = await get<RawDetail>(`/pricing/showtime/${id}`)
      return {
        ...r.recommendation,
        narrative: r.narrative,
        shap_drivers: r.shap_drivers,
        price_vs_revenue: r.revenue_curve.map(c => ({ price: c.price, revenue: c.exp_revenue })),
        rule_trace_summary: r.rule_trace.rules_applied,
      }
    },
    whatif:   (body: { showtime_id: string; candidate_price: number }) =>
                post<{ price: number; expected_tickets: number; expected_revenue: number; rule_applied: boolean }>('/pricing/whatif', body),
  },

  decisions: {
    list:   () => get<DecisionRow[]>('/decisions'),
    submit: (body: { showtime_id: string; action: string; final_price: number; override_reason?: string }) =>
              post<{ ok: boolean }>('/decisions', body),
  },

  overview: (weekStart?: string) =>
    get<KPIs>(`/overview${weekStart ? `?week_start=${weekStart}` : ''}`),

  evaluation: {
    policySummary:    () => get<PolicyRow[]>('/evaluation/policy-summary'),
    policyComparison: () => get<unknown[]>('/evaluation/policy-comparison'),
    elasticity:       () => get<ElasticityRow[]>('/evaluation/elasticity'),
    calibration:      () => get<unknown[]>('/evaluation/calibration'),
  },

  knowledge: {
    rules:   () => get<Record<string, unknown>>('/knowledge/rules'),
    update:  (body: { rule_key: string; new_value: number }) => put<{ ok: boolean }>('/knowledge/rules', body),
    history: () => get<unknown[]>('/knowledge/history'),
  },
}
