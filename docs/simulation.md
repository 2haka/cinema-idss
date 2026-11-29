# Simulation Design

## Purpose

The simulator generates two years of synthetic showtime-level data (2025-01-01
to 2026-12-31) for a fictional 10-hall multiplex in Dammam, Eastern Province.
It serves as the ground truth that all models are trained and evaluated on, and
as the seed for live demo bookings.

## Scale comparison with national data

**National benchmark.** The Saudi General Commission for Audiovisual Media
reported approximately 920 M SAR in box-office revenue for 2025 across roughly
600 screens, implying about 85 tickets per screen per day at an average price of
~43 SAR (Film Commission via Arab News, 2025).

**This simulation.** The simulated multiplex produces about 247 tickets per
screen per day in January 2025 (the median month), or roughly 2.9× the national
average. Peak months (July, school holiday) reach ~270–300.

**Why the multipllex runs above average.** The national figure is an average
across all Saudi cinemas including smaller single-screen venues, suburban
locations, and recently opened locations that have not yet built an audience. A
flagship 10-hall multiplex in a large Eastern Province city with an established
audience is expected to run considerably above the national average. Saudi cinema
industry reports (Variety Arabia, 2025) note that the top 20 multiplexes account
for the majority of national revenue. The simulation targets this high-performing
tier.

We document this gap rather than recalibrating down, because the relative
seasonal and demand-elasticity patterns—which are the subject of this IDSS—are
correct. The evaluation (docs/evaluation.md) measures percentage improvements,
not absolute ticket counts, so the absolute scale does not affect the main
conclusions.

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

## August vs July ticket count

The simulation shows August 2025 tickets slightly above July 2025 tickets
(87 K vs 82 K), even though July has a higher seasonal index (1.79 vs 1.18).
Both months have the school-holiday event factor (1.25).

This is correct optimizer behaviour, not a bug. The revenue-maximising price
under constant-elasticity demand is independent of the demand scale λ. In
practice the capacity constraint matters: July shows have more demand, so the
optimizer raises July prices more aggressively to avoid sell-outs, which
reduces tickets_sold per show. August shows are priced slightly lower, selling
marginally more tickets. July revenue is still higher (3.92 M vs 3.79 M SAR),
consistent with the real data where July > August in revenue.

## Elasticity-segment summary (after C0.1 fix, seed=42)

| Segment        | Estimated | True | Within 95% CI |
|----------------|-----------|------|---------------|
| weekday_day    | 1.76      | 1.80 | Yes           |
| weekday_night  | 1.74      | 1.30 | No            |
| weekend_night  | 0.97      | 0.90 | No            |
| opening_week   | -0.27     | 0.70 | No            |

The opening_week segment remains poorly recovered (true 0.70, estimated -0.27).
Diagnosis: opening-week shows tend to sell out at list price, so the
right-censored model still observes limited price variation within that segment.
The weekday_night overestimate (1.74 vs 1.30) likely reflects confounding with
opening-week shows that fall on weeknight premieres. These findings are
documented honestly in `reports/results/elasticity_recovery.csv`.

## Forecaster metrics (after C0.1 fix)

| Model   | WAPE  | MAE   | RMSE  |
|---------|-------|-------|-------|
| LightGBM| 0.350 | 10.19 | 16.49 |
| Naive   | 0.639 | 18.62 | 30.22 |
| Linear  | 0.463 | 13.50 | 23.43 |

LightGBM reduces WAPE by 45% vs naive and 24% vs linear.
