# Simulation Design

## Purpose

The simulator generates two years of synthetic showtime-level data (2025-01-01
to 2026-12-31) for a fictional 10-hall multiplex in Dammam, Eastern Province.
It serves as the ground truth that all models are trained and evaluated on, and
as the seed for live demo bookings.

## Scale comparison with national data

**National benchmark (proposal slide 3).** Saudi Film Commission, 2025: SAR 920.8M
box office, 18.8M tickets, 603 screens, average ticket SAR 49. That is about
**85 tickets per screen per day**, roughly 11% of seats if a screen runs five
150-seat shows a day.

**This simulation.** 118,290 tickets in 2025 across 10 screens: about **32
tickets per screen per day**, 0.4x the national average, and 7% average
occupancy (`reports/results/policy_summary.csv`, P0). The proposal's own
estimate for 2026 was 1 in 10 seats in a low week and 1 in 4 in the peak week.

The simulated multiplex therefore runs quieter than the national average. We
document the gap rather than tune it away: the evaluation reports relative
changes between pricing policies on identical demand, and low occupancy is the
situation the proposal set out to address. A busier cinema would make capacity
bind more often, which is when the demand forecast moves prices most.

`calibration.csv` reports `tpsd`, tickets per **show** (not per screen per day).

## Monthly seasonal index

The `monthly_season_index` in `config/simulation.yaml` is derived from real 2025
Saudi national monthly revenue data (Film Commission via Arab News). Each month's
index is `real_revenue_month / monthly_average`.

**Single mechanism for Ramadan.** The index already encodes the Ramadan dip for
2025 (March index = 0.20, real 15.0 M SAR). The `event_factors.ramadan` in the
same config is therefore set to 1.0 (neutral). Applying a separate Ramadan
factor of 0.20 on top would give March at 4% of January instead of the real
18%, which we confirmed empirically before fixing. See commit `c0-ramadan-fix`.

**2026 Ramadan approximation.** Ramadan 2026 falls 18 February – 19 March.
The monthly index for February (0.50) was fitted to a non-Ramadan 2025 February,
so the February 2026 Ramadan period is simulated with somewhat higher demand
than a real Ramadan February. This is an acknowledged approximation; it affects
the Feb–Mar 2026 period of the training data but not the Dec 2026 demo window.

## Hidden demand model

For every showtime the simulator draws tickets sold as

    lambda  = base x film appeal x decay^(week of run - 1) x day x slot x season
              x event x hall x rating effect x exp(noise)
    demand  = lambda x exp(-elasticity x (price / reference price - 1))
    tickets = min(Poisson(demand), capacity)

- **Exponential (semi-log) price response.** The elasticity at the reference
  price is `elasticity`, and customers grow more price-sensitive as the price
  rises, so revenue peaks at reference price / elasticity. An earlier
  constant-elasticity curve had no peak: every optimal price sat at the floor or
  the cap, and the demand forecast never influenced a price.
- **Hidden elasticities** [assumption]: weekday daytime 1.8, weekday night 1.3,
  weekend night 0.9, opening week 0.7.
- **Rating effect** = clip(1 + 0.10 x (TMDB rating - 6.5), 0.80, 1.25) when the
  film has at least 100 votes, else 1 [assumption; see CLAUDE.md].
- **History is priced by current practice:** list prices, 5-40% of each show's
  tickets at half price through bank-card offers, and chain-wide promo weeks at
  30% off. This promotion noise is the price variation the elasticity model
  learns from; with a 10-25% range it was too small to recover the elasticities.

July 2025 is the busiest month (20.3k tickets) and March the quietest (1.4k), in
line with the real 2025 monthly box office shape in `calibration.csv`.

Estimation and evaluation results are in `docs/models.md` and `docs/evaluation.md`.
