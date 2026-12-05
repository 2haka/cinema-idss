/**
 * Typed API client for the Cinema IDSS backend.
 * Uses /api proxy (Vite dev) or same-origin (production build).
 */

const BASE = '/api'

async function get<T>(path: string): Promise<T> {
  const r = await fetch(`${BASE}${path}`)
  if (!r.ok) throw new Error(`API ${path}: ${r.status} ${r.statusText}`)
  return r.json()
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`${BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!r.ok) {
    const text = await r.text().catch(() => '')
    throw new Error(`API ${path}: ${r.status} ${text.slice(0, 200)}`)
  }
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

// ── Types ──────────────────────────────────────────────────────────────────────

export interface Film {
  id: number
  title: string
  poster_url: string | null
  backdrop_url: string | null
  genres: string[]
  release_date: string
  vote_average: number
  vote_count: number
  runtime: number | null
  overview: string
  original_language: string
  from_price?: number | null
  cast?: Array<{ name: string; character: string }>
}

export interface Showtime {
  showtime_id: string
  date: string
  slot: string
  hall_id: string
  hall_type: string
  capacity: number
  price: number
  list_price: number
  demand_tag: string
  remaining_seats: number
  booked_seats: number
}

export interface Seat {
  seat_id: string
  row: string
  number: number
  x: number
  y: number
  z: number
  zone: string
  is_accessible: boolean
  zone_multiplier: number
  ha_deg: number
  va_deg: number
  d: number
  is_booked: boolean
  price: number
}

export interface SeatBreakdownLine {
  label: string
  delta: number
  reason: string
}

export interface HallConfig {
  rows: number
  seats_per_row: number
  aisle_after_seat: number[]
  seat_width_m: number
  seat_depth_m: number
  row_pitch_m: number
  rake_m_per_row: number
  screen_width_m: number
  screen_height_m: number
  screen_distance_m: number
  screen_bottom_height_m: number
  capacity: number
  aisle_width_m: number
}

export interface SeatsResponse {
  showtime_id: string
  hall_type: string
  hall_config: HallConfig
  showtime_price: number
  film_title?: string
  backdrop_url?: string | null
  seats: Seat[]
}

export interface ShowtimeDetail {
  recommendation: {
    showtime_id: string
    film_title: string
    hall_id: string
    hall_type: string
    date: string
    slot: string
    base_price: number
    recommended_price: number
    expected_tickets: number
    expected_occupancy: number
    expected_revenue: number
    status: string
    rule_binding: string[]
  }
  narrative: string
  shap_drivers: Array<{ label: string; shap_value: number }>
  revenue_curve: Array<{ price: number; exp_tickets: number; exp_revenue: number }>
  rule_trace: Record<string, unknown>
}

export interface QuoteResponse {
  showtime_id: string
  seats: Array<{ seat_id: string; zone: string; price: number }>
  total: number
  lock_expires_at: string
}

export interface BookingConfirmed {
  booking_ref: string
  showtime_id: string
  seats: Array<{ seat_id: string; zone: string; price: number; booking_ref: string }>
  total: number
  film_title: string
  date: string
  slot: string
  hall_type: string
}

export interface ManagerOverview {
  mode: string
  days: Array<{
    date: string
    expected_revenue_idss: number
    expected_revenue_fixed: number
    shows: number
    avg_occupancy: number
    pending_count: number
  }>
  alerts: Array<{ type: string; message: string }>
  totals: { total_shows: number; total_booked: number; total_capacity: number; avg_occupancy: number }
}

export interface BoardCell {
  showtime_id: string
  hall_id: string
  hall_type: string
  slot: string
  slot_hour: number
  film_id: string
  film_title: string
  list_price: number
  recommended_price: number
  approved_price: number
  price_index: number
  booked: number
  remaining: number
  capacity: number
  status: string
  mode: string
  poster_url: string | null
  vote_average: number
  vote_count: number
  genres: string[]
}

export interface FilmCard {
  poster_url: string | null
  vote_average: number
  vote_count: number
  genres: string[]
  runtime: number | null
  release_date: string
}

export interface BoardResponse {
  date: string
  today: string
  dates: string[]
  mode: string
  cells: BoardCell[]
}

// Legacy manager console types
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
  status: string
  date_offset: number
  event: string
}

export interface PolicyRow {
  policy: string
  total_revenue: number
  total_profit: number
  avg_price: number
  avg_ticket_price: number
  avg_occupancy: number
  sold_out_rate: number
  total_tickets: number
  n_shows: number
  revenue_per_screen: number
  revenue_lift_vs_p0: number
  profit_lift_vs_p0: number
  p0_p4_gap_closed: number
}

export interface RobustnessRow {
  policy: string
  mean_revenue: number
  mean_profit: number
  ci95_lo: number
  ci95_hi: number
  n: number
  gap_closed: number
  seeds_beating_p0: number
}

export interface SensitivityRow {
  family: 'estimated_elasticity' | 'rules' | 'true_elasticity'
  scenario: string
  multiplier: number
  p0_revenue: number
  p3_revenue: number
  p4_revenue: number
  p3_lift_vs_p0: number
  gap_closed: number
}

export interface ForecastMetricRow {
  model: string
  mae: number
  rmse: number
  wape: number
  mape: number
  bias: number
}

export interface TuningRow {
  setting: string
  cv_poisson_deviance: number
  n_folds: number
  n_trials: number
}

export interface RetrainResult {
  retrained: boolean
  message?: string
  new_shows_added: number
  previous_data_through?: string
  new_data_through?: string
  holdout?: string
  holdout_shows?: number
  holdout_unseen_by_old_model?: boolean
  before_wape?: number
  after_wape?: number
  before_mae?: number
  after_mae?: number
  before_bias?: number
  after_bias?: number
  elasticity_ci_width_before?: number
  elasticity_ci_width_after?: number
  retrained_at?: string
}

export interface ModelStatus {
  forecaster_trained_through: string
  forecaster_training_shows: number
  elasticity_trained_through: string
  elasticity_mean_ci_width: number
  today: string
  retrain_history: RetrainResult[]
}

export interface ElasticityRow {
  segment: string
  elasticity: number
  ci_lo: number
  ci_hi: number
  true_elasticity: number
  within_ci: boolean
}

export interface DecisionRow {
  id: number
  created_at: string
  showtime_id: string
  film_title: string
  action: string
  recommended_price: number
  final_price: number
  override_reason: string | null
  expected_tickets: number
  expected_occupancy: number
}

export interface KPIs {
  week_label: string
  total_revenue: number
  revenue_change_pct: number
  avg_occupancy: number
  sold_out_count: number
  low_demand_alerts: number
  price_heatmap: Array<{ day_of_week: number; slot: string; avg_price: number; avg_occupancy: number }>
}

// ── Customer API ───────────────────────────────────────────────────────────────

export const customerApi = {
  films: () => get<Film[]>('/customer/films'),
  film: (id: number) => get<Film>(`/customer/films/${id}`),
  showtimes: (filmId: number, date?: string) =>
    get<Showtime[]>(`/customer/showtimes?film_id=${filmId}${date ? `&date=${date}` : ''}`),
  seats: (showtimeId: string) => get<SeatsResponse>(`/customer/showtimes/${showtimeId}/seats`),
  seatBreakdown: (showtimeId: string, seatId: string) =>
    get<{ seat_id: string; final_price: number; zone: string; d_m: number; ha_deg: number; va_deg: number; breakdown: SeatBreakdownLine[]; breakdown_sum: number }>(
      `/customer/showtimes/${showtimeId}/seats/${seatId}/breakdown`
    ),
  quote: (data: { showtime_id: string; seat_ids: string[]; session_id: string }) =>
    post<QuoteResponse>('/customer/quote', data),
  book: (data: { showtime_id: string; seat_ids: string[]; session_id: string }) =>
    post<BookingConfirmed>('/customer/bookings', data),
  myBookings: (sessionId: string) => get<unknown[]>(`/customer/bookings?session_id=${sessionId}`),
}

// ── Manager API ───────────────────────────────────────────────────────────────

export const managerApi = {
  overview: () => get<ManagerOverview>('/manager/overview'),
  board: (date?: string) => get<BoardResponse>(`/manager/board${date ? `?date=${date}` : ''}`),
  analysis: (showtimeId: string) => get<Record<string, unknown>>(`/manager/showtimes/${showtimeId}/analysis`),
  films: () => get<unknown[]>('/manager/films'),
  setPricingMode: (mode: string, reason?: string) => put<{ mode: string; previous_mode: string }>('/manager/pricing-mode', { mode, reason }),
  approve: (showtimeId: string) => post<unknown>(`/manager/showtimes/${showtimeId}/approve`, {}),
  override: (showtimeId: string, price: number, reason: string) =>
    post<unknown>(`/manager/showtimes/${showtimeId}/override`, { price, reason }),
  resetDemo: () => post<unknown>('/manager/demo/reset', {}),

  // Legacy endpoints
  kpis: () => get<KPIs>('/overview'),
  showtimes: (params?: string) => get<ShowtimeRow[]>(`/pricing/showtimes${params ? `?${params}` : ''}`),
  policyComparison: () => get<unknown>('/evaluation/policy-comparison'),
  evaluationSummary: () => get<unknown>('/evaluation/summary'),
  rules: () => get<unknown>('/knowledge/rules'),
  updateRule: (key: string, value: unknown, reason: string) =>
    put<unknown>('/knowledge/rules', { rule_key: key, new_value: value, reason }),
  decisions: () => get<DecisionRow[]>('/decisions'),
}

// Keep old `api` export for backward compatibility with existing pages
export const api = {
  overview: () => managerApi.kpis(),
  showtimes: (p?: string) => managerApi.showtimes(p),
  policyComparison: () => managerApi.policyComparison(),
  evaluationSummary: () => managerApi.evaluationSummary(),
  rules: () => managerApi.rules(),
  updateRule: (k: string, v: unknown, r: string) => managerApi.updateRule(k, v, r),
  evaluation: {
    policySummary: () => get<PolicyRow[]>('/evaluation/policy-summary'),
    elasticity: () => get<ElasticityRow[]>('/evaluation/elasticity'),
    robustness: () => get<RobustnessRow[]>('/evaluation/robustness'),
    sensitivity: () => get<SensitivityRow[]>('/evaluation/sensitivity'),
    forecastMetrics: () => get<ForecastMetricRow[]>('/evaluation/forecast-metrics'),
    tuning: () => get<TuningRow[]>('/evaluation/tuning'),
  },
  models: {
    status: () => get<ModelStatus>('/models/status'),
    retrain: () => post<RetrainResult>('/models/retrain', {}),
  },
  pricing: {
    byDate: (d: string) => get<ShowtimeRow[]>(`/pricing/date?target_date=${d}`),
    detail: (id: string) => get<unknown>(`/pricing/showtime/${id}`),
  },
  decisions: {
    list: () => get<DecisionRow[]>('/decisions'),
    submit: (data: unknown) => post<unknown>('/decisions', data),
  },
  knowledge: {
    rules: () => get<unknown>('/knowledge/rules'),
    update: (req: { rule_key: string; new_value: unknown; reason?: string }) =>
      put<unknown>('/knowledge/rules', { ...req, reason: req.reason ?? 'Manager UI update' }),
  },
  about: () => get<unknown>('/about'),
}

