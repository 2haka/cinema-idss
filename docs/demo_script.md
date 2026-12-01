# Live demo script (about 10 minutes)

**The story in one sentence:** a cinema manager gets a recommended price for every
showtime, can see exactly why, approves or overrides it, and the system proves it
earns more than today's pricing and improves as new bookings arrive.

Show the pages in this order. Each step names the grading item it covers.

## Before you present (10 minutes ahead)

```bash
make reset     # restore the starting models and bookings (8 seconds)
make demo      # start the API (port 8000) and the website (port 5173)
```

Open these two browser tabs, at 100% zoom on the projector:

1. `http://localhost:5173/customer`
2. `http://localhost:5173/manager`

If you rehearse, run `make reset` again afterwards. Approvals, overrides, bookings
and retrains all persist, and the retrain button refuses a second run with no new data.

## Run sheet

| # | Time | Screen | Do | Say |
|---|---|---|---|---|
| 1 | 0:45 | Customer site | Scroll the "Now showing" films. | "This is the cinema's booking site. Films and calendar are real (TMDB, the Hijri calendar); sales are simulated, as the badge says. Every price here comes from our IDSS." |
| 2 | 1:15 | Customer site | Pick any film showing **today**, choose a showtime, pick two seats, **Confirm Booking**. | "A customer books at the price the manager approved. No payment is taken in the prototype." |
| 3 | 1:00 | **Dashboard** | Point at the two alerts, the 7-day revenue bars, the **+5.2% vs fixed price** card. | "The manager's morning view: 33 prices waiting for approval, shows forecast to be nearly empty, and expected revenue against the old fixed prices." |
| 4 | 1:30 | **Pricing Board** | Today (Sunday) is mostly green, below list. Click **12-10** (Thursday): Madden, standard hall, **13:00 SAR 21** and **19:00 SAR 40**. Click **12-12** (Saturday): prices above list, IMAX SAR 75. | "One film, one hall, one day: SAR 21 for the matinee, SAR 40 in the evening. Weekday matinee audiences are price-sensitive, so a discount sells more seats; weekend evenings barely react, so a premium earns more." *(Decision problem; decision support)* |
| 5 | 2:30 | **Showtime page** | Back to **12-06**, scroll to the standard hall showing **Violent Night 2**, click **13:00** (or open `/manager/showtime/2026-12-06_std6_1300`). Read the red box, then point at each card. Click **Approve SAR 37**. | Walk down the page: "SAR 37 instead of 34. Three inputs: the **LightGBM forecast** (8 tickets), the **price sensitivity** for opening weeks (0.70, with its confidence interval), and seats. The price is built in steps you can check: revenue would peak at SAR 56, but our **opening-week cap** holds it at 37. The curve shows that: the peak lies outside the gold band the rules allow. **SHAP** shows why demand is what it is: first week of run raises it almost 8x, and as a new film it has no sales history. One rule binds; it is highlighted." *(Intelligence; explainability)* |
| 6 | 1:00 | Showtime page, then **Decision Log** | Open `/manager/showtime/2026-12-06_std2_1300` (Ramayana, today 13:00). Point at "the day-to-day change limit holds it at SAR 24". Override to **30**, reason "School group booking expected". Open **Decision Log**. | "The manager stays in charge. Here the IDSS wants SAR 21, the SAR 10 daily limit stops it at 24; I override to 30 and must give a reason. Both decisions are in the log." *(Human in the loop; knowledge base)* |
| 7 | 2:00 | **Evidence & Learning** (top half) | Headline cards, profit chart, policy table. Scroll to sensitivity. | "We replayed five policies on 4,550 showtimes the models never saw, all facing the same simulated demand. The IDSS earns **+9.3% profit and +3.7% revenue** over current practice, in **20 of 20** random draws, beating fixed prices and weekday/weekend tiers. It even matches an oracle that knows the hidden demand. Sensitivity: the gain survives estimates 25% off; if elasticities were halved it would *lose*, which is why we estimate them carefully." *(Evaluation)* |
| 8 | 1:00 | **Evidence & Learning** (learning panel) | Click **Retrain with new bookings** (4 seconds). | "3,300 shows have finished since the models were trained. Retraining on them cuts forecast error from 34.7% to 31.3% on two weeks the old model never saw, and narrows the elasticity intervals. That is the feedback loop from the proposal." *(Learning)* |
| 9 | 0:30 | **Business Rules** | Show the floors, caps and limits. | "The knowledge base is editable and validated; every price passes through it." |
| 10 | 0:30 | (anywhere) | | Close with the limitation: "Sales are simulated, because no Saudi cinema publishes per-showtime sales. The method is what we demonstrate; real data would replace the simulator." |

## Questions you will likely get

**Why not just use one price?** Fixed and weekday/weekend tiers recover only 17%
and 36% of what is possible; the IDSS recovers all of it (Evidence page, "Gap closed").

**How do you know the elasticity is causal, not just "busy shows are expensive"?**
Within each film, hall, day and slot, prices vary only through bank-card promotions
and chain promo weeks, which are unrelated to demand. Film fixed effects absorb
film popularity. Sold-out shows are treated as censored, not dropped.

**How do you know the estimates are right?** The simulator has hidden true values.
All four estimates fall inside their 95% intervals (Evidence page, elasticity chart).
The models never read the hidden values; only the evaluation does.

**Why LightGBM?** Counts with multiplicative effects: a Poisson objective fits that.
It beats a Poisson regression (WAPE 37% vs 47%) and a seasonal average (65%).
Hyperparameters were tuned with Optuna using time-series cross-validation, so the
model is never scored on weeks before it was trained.

**Why is occupancy slightly lower under the IDSS?** It discounts weekday matinees
(more seats filled there) and charges more where audiences don't react, so overall
occupancy dips from 7.2% to 6.8% while profit rises 9.3%. The proposal's goal is met
for profit; for occupancy only in weekday daytime. We say so in `docs/evaluation.md`.

**Why does the forecast barely move the price?** With this demand shape, the best
price depends on price sensitivity unless seats run out, which is rare at 5-10%
occupancy. The forecast matters for sell-out risk and for the revenue estimates.

**What stops a bad price?** The business rules: hall floor and cap, at most 25% above
and 40% below list, an opening-week cap, at most SAR 10 change per day. The manager
approves every price and can override with a reason.

**Is TMDB popularity used?** No. It proxies the simulator's hidden film appeal, so
using it would leak the answer. A test enforces this.

## If something goes wrong

| Problem | Fix |
|---|---|
| "Could not load" or 502 | The API is down: restart `make demo`. |
| Posters show as title cards | Expected without a TMDB key; nothing is broken. |
| Retrain says "no new shows" | It already ran: `make reset`. |
| Approve button greyed out | Already approved in a rehearsal: `make reset`. |
