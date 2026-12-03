# Evaluation

All results are inside the simulation: films and calendar are real, bookings and
price responses are simulated (see `docs/simulation.md`). Reproduce with
`make train evaluate`; every number below is in `reports/results/`.

## Design

- **Test period:** 1 April - 30 June 2026, 4,550 showtimes the models never saw.
- **Policies** (proposal slide 12, plus a current-practice baseline and an oracle):

| Code | Policy | How the price is set |
|---|---|---|
| P0 | Current practice | Today's list prices; 5-40% of tickets sold at half price through bank-card offers, plus chain-wide promo weeks |
| P1 | Single fixed price | One price per hall type, all day (night list price) |
| P2 | Weekday/weekend tiers | Day/night list prices, +15% on weekend nights |
| P3 | **IDSS** | Forecast demand, estimated elasticity, optimizer, business rules |
| P4 | Oracle | Same optimizer and rules, fed the simulator's hidden demand and elasticity |

- **Common random numbers:** for each showtime, every policy faces the same hidden
  demand and the same random draws, seeded with a stable hash of the showtime ID.
  Differences in revenue come from prices alone, and every run is identical.
- **Profit** = ticket revenue - SAR 300 assumed cost per screening. The cost is
  the same under every policy, so it changes the level of profit, never the ranking.
- **Rules** apply to P3 and P4 alike, including the SAR 10 day-to-day change limit.

## Headline results (seed 42)

| Policy | Revenue (SAR) | Profit (SAR) | Avg price | Occupancy | Revenue vs P0 | Profit vs P0 | Gap closed |
|---|---|---|---|---|---|---|---|
| P0 Current practice | 2,287,502 | 922,502 | 43.7 | 7.2% | - | - | 0% |
| P1 Single fixed price | 2,301,714 | 936,714 | 53.4 | 6.0% | +0.6% | +1.5% | 17% |
| P2 Weekday/weekend tiers | 2,317,588 | 952,588 | 54.9 | 5.8% | +1.3% | +3.3% | 36% |
| **P3 IDSS** | **2,373,156** | **1,008,156** | 46.1 | 6.8% | **+3.7%** | **+9.3%** | **101%** |
| P4 Oracle | 2,372,246 | 1,007,246 | 46.5 | 6.8% | +3.7% | +9.2% | 100% |

"Gap closed" is the share of the P0-to-P4 revenue gap a policy recovers.

**Robustness (20 independent demand draws):** P3 averages SAR 2.385M
(95% CI 2.380-2.389M) against P0's 2.299M (2.296-2.302M). P3 beats current
practice in **20 of 20** draws. Both simple alternatives (P1, P2) also beat P0,
but recover only 11% and 34% of the gap.

**Why P3 can tie the oracle.** With exponential demand, the best price depends
mostly on the elasticity, and the demand level matters only when seats run out,
which is rare at these occupancies. All four estimated elasticities are within
0.11 of the truth, so P3 picks nearly the oracle's prices. The oracle also plans
one day at a time under the day-to-day change limit, so it is a reference rather
than a strict ceiling; a 0.04% difference either way is noise.

## Where the gain comes from

| Segment | Elasticity (est.) | P0 avg price | P3 avg price | P0 occupancy | P3 occupancy |
|---|---|---|---|---|---|
| Weekday daytime | 1.91 | 43.0 | **36.1** | 4.3% | **5.4%** |
| Weekday night | 1.28 | 45.4 | 44.1 | 5.6% | 5.8% |
| Weekend night | 0.92 | 44.4 | **53.6** | 8.2% | 7.0% |
| Opening week | 0.67 | 40.5 | **50.8** | 12.1% | 10.5% |

The IDSS discounts price-sensitive weekday matinees, which fills more seats, and
charges more where demand barely reacts to price. Overall it raises the average
price slightly (46.1 vs 43.7) and lowers occupancy slightly (6.8% vs 7.2%), which
is also what the oracle does. It does not raise occupancy overall: the
proposal's goal of "profit and occupancy gains" is met for profit, and for
occupancy only in weekday daytime.

**By hall:** IMAX earns the most and gains SAR 23.7k; standard halls make a loss
under every policy at the assumed SAR 300 cost per screening and ~5% occupancy.
The IDSS narrows that loss (SAR -152k -> -114k) but cannot remove it; the cost
figure is an assumption to revisit with real data.

## Sensitivity: when would the IDSS stop paying off?

| Scenario | IDSS revenue vs P0 | Gap closed |
|---|---|---|
| Elasticity estimates x0.5 | **-2.0%** | -54% |
| Elasticity estimates x0.75 | +2.5% | 68% |
| Elasticity estimates x1.0 (base) | +3.7% | 101% |
| Elasticity estimates x1.25 | +3.0% | 80% |
| Elasticity estimates x1.5 | +0.8% | 21% |
| Tight rules (-20% / +15%, SAR 5 per day) | +2.6% | 103% |
| Loose rules (-55% / +40%, SAR 20 per day) | +4.4% | 103% |
| Real audience 25% less price-sensitive | +5.8% | 72% |
| Real audience 25% more price-sensitive | +2.5% | 58% |

- The gain survives estimates that are 25% off in either direction.
- Halving the estimates makes the IDSS **lose** against current practice: it then
  treats price-sensitive weekday matinees as insensitive and overprices them.
  The value of the system rests on estimating elasticity well enough to know
  which segments are above and below 1.
- Looser rules leave more room to optimise; tighter rules cost 1.1 points of lift.
- If the real audience differs from the simulator, the IDSS keeps its estimates
  and still beats current practice, but recovers less of what was possible.

## Forecast accuracy and tuning

See `docs/models.md`. Tuned LightGBM: MAE 4.15, WAPE 37.1%, bias -8.3% on the test
period, against WAPE 47.1% (Poisson GLM) and 64.7% (hall/day/slot average).
Optuna with time-series cross-validation lowered CV deviance by 30%.

## Elasticity recovery

All four segments recover inside their 95% CIs (largest error 0.11, weekday
daytime). An earlier version, with a narrower promotion range and a ridge penalty
on the controls, missed two segments; the causes and fixes are in the git history
(commit `1002ee1`).

## Feedback loop

Retraining the live models on the 3,300 shows completed between 1 October and
5 December 2026 lowers forecast error on the two held-out weeks before the demo
(WAPE 34.7% -> 31.3%, bias -22.3% -> -16.9%) and narrows the elasticity
intervals (0.247 -> 0.222). See `docs/models.md` section 5.

## Limitations

1. **Simulated outcomes.** No public per-showtime sales data exists in Saudi
   Arabia; the simulator is calibrated to national monthly box office, but the
   price response is an assumption. Results show the method works when its
   assumptions hold; they are not evidence about real Saudi audiences.
2. **Same functional form.** The estimator assumes the exponential demand shape
   the simulator uses. A misspecified shape would bias the elasticities.
3. **Opening weeks** are under-forecast (no turnout history yet).
4. **Show cost** is an assumed constant; it affects profit levels, not rankings.
5. **Myopic optimisation.** Each day is priced given yesterday's price; no
   multi-day planning under the change limit.
