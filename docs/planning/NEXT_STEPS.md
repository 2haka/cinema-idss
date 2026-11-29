# NEXT STEPS (written Sunday 29 Nov, evening). Read after docs/planning/BRIEF.md and docs/planning/BRIEF_V2.md.

Phases A and B are committed. A review of the repo found what is done, what is
missing, and what the course requires. This file sets the work for Phases C, D
and E. Where it disagrees with docs/planning/BRIEF_V2.md, THIS FILE WINS.

======================================================================
0. STATUS FOUND IN THE REPO
======================================================================
Done: elasticity re-fit with censoring, rating_effect, customer booking flow,
manager board, approve/override, pricing-mode switch, 20-seed robustness,
forecast metrics (LightGBM WAPE 26.7% vs naive 53.7% vs linear 45.7%).

NOT done although docs/planning/BRIEF_V2.md required it:
- The 3D view from the seat. three, @react-three/fiber and drei are installed
  but no file imports them. It must be built (section 2 below). Do not report a
  phase as complete if a required item was skipped; list every skipped item in
  the summary.
- The seat zone panel facts (distance, angles, screen fill) tied to the 3D view.
- docs/ contains only reference/. The five docs files do not exist.
- The manager "why" page (AnalysisPage.tsx) has the breakdown, rules and
  override but NOT: SHAP drivers, the P10-P90 forecast band, the revenue-versus-
  price curve, the elasticity with its CI, "past showtimes like this", the
  narrative text.
- Sensitivity covers 3 scenarios only (baseline, 0.8x, 1.2x). docs/planning/BRIEF.md section 8
  asks for elasticity multipliers 0.5-1.5, misspecified elasticity, demand
  scale, tight/base/loose rules and concession sensitivity.
- Uncommitted work-in-progress: customer.py, fetch_films.py, films.json,
  generated data. Commit it with a proper message.

Known engine problems to fix (Phase C0, one hour, before any UI work):
C0.1 Ramadan is counted twice. monthly_season_index already encodes Ramadan
     (March 0.18) and event_factors.ramadan (0.20) is multiplied on top. The
     simulated March is about 4% of January, the real figure is about 18%. Same
     for Feb-Mar 2026. Use one mechanism only and re-check the monthly shape
     against the real 2025 months. Also August 2025 is now above July 2025 while
     the real data has July 137.0 and August 90.9. Explain or fix.
C0.2 Scale. tpsd is tickets per show; per screen per day the simulation gives
     about 160-275 against the national figure of 85. Either recalibrate
     base_lambda or document, in docs/simulation.md, why a flagship multiplex is
     busier than the national average, and state the national comparison in the
     calibration report.
C0.3 Elasticity recovery is still weak: weekday_night recovered (1.28 vs 1.3),
     weekday_day 1.17 vs 1.8 and weekend_night 0.49 vs 0.9 are outside their CIs,
     and opening_week is still NEGATIVE (-0.17 vs 0.7). Diagnose (opening-week
     shows sell out more, the segment mixes weekdays and weekends, narrow price
     variation). Do not tune toward the truth. Allowed: richer, realistic price
     variation in the simulated history (more promo depth and timing variety),
     better segment definition, controls. If recovery stays imperfect, report it
     honestly in elasticity_recovery.csv and docs/evaluation.md.
C0.4 Evaluation honesty. P3 gap closed is 65% (20 seeds, CI very narrow). That CI
     reflects simulation noise only. State in docs/evaluation.md and the Evidence
     page that the advantage depends on the hidden elasticities being above 1 in
     most segments, and show the sensitivity result that tests exactly this.
     Complete the sensitivity scenarios listed above and add the table and a
     tornado chart.
C0.5 Run `make test`, make it green, and print the pass count.

======================================================================
1. WHAT THE COURSE REQUIRES (use this as the acceptance checklist)
======================================================================
Grading (40): decision problem, domain analysis and literature (9); building the
intelligence: data/knowledge acquisition, IDSS architecture and implementation
(18); supporting the decision: decision support, explainability, demo (8);
validation and communication: evaluation results and documentation (5). The
primary criterion is what the team learned, discovered and implemented.
Deliverables: working system and live demo, Word report (title in English and
Arabic, summary, introduction, objectives, proposed approaches,
design/implementation/simulation, analysis and discussion, references), original
editable figures, algorithm and tool descriptions, experiments and results, code
and data, similarity under 10%, PowerPoint of the report.

Every UI page and doc must map to one of these. In docs/ add requirements.md: a
table of grading item -> where the system or document satisfies it -> evidence
(file or page). This is what the team shows the instructor.

======================================================================
2. PHASE C: THE 3D VIEW FROM THE SEAT (required)
======================================================================
Implement section 6 of docs/planning/BRIEF_V2.md in full, in web/src/components/SeatView3D.tsx
and a small hall-geometry module driven by config/halls.yaml (served by the API):
- Click a seat on the seat map: a panel opens with the view from that seat.
- Procedural hall: stepped floor using the real rake, rows of seats, aisles,
  walls, dark ceiling, screen showing the film backdrop (local cache) with a
  glow. IMAX has a bigger screen. VIP has recliners (wider, fewer).
- Camera at the seat, eye height 1.1 m, FOV 55, smooth transition between seats,
  drag to look within +/-35 deg horizontal and +/-15 deg vertical.
- "From seat" / "Hall overview" toggle; the overview orbits and highlights the
  chosen seat and all seats of the same zone.
- Facts beside the view: distance to screen (m), horizontal angle, vertical
  angle, screen fill (% of field of view), seat zone and its price effect. They
  come from the same function the zone pricing uses (one source of truth).
- Reduced-motion and WebGL-failure fallback: a static perspective illustration
  and the facts. Lazy-load the 3D chunk so the seat map stays fast.
- If docs/reference/seat_view/ contains screenshots, match their presentation.
Acceptance: verify in the browser at 1920x1080, click three different seats
(front-side, middle, back-centre), and confirm the camera, facts and price
change. Keep 60 fps on a MacBook Air (instanced seats).

======================================================================
3. PHASE D: REDESIGN THE MANAGER CONSOLE
======================================================================
The current manager side is basic: plain cards, five default Recharts charts, no
motion, no design tokens. Rebuild it as a Revenue Command Center that is beautiful,
interactive and still delivers the requirements (explain every price with data).
Use the frontend-design skill. Add framer-motion. Define design tokens (colours,
type scale, spacing, radius, shadows) once and use them everywhere, for both
roles. Keep the brand identity of the customer site but make the console denser
and calmer. No default chart look: custom tooltips, gradients, direct labels,
annotated peaks, one plain-language "so what" headline above every chart, and
loading skeletons. Smooth number count-ups and transitions between states.

Layout: persistent left rail, top bar with the date, the pricing-mode switch
(Fixed | IDSS, animated, with the effect shown immediately in the KPIs) and the
role switch. A right-side drawer for details instead of full-page navigation.

D1. Command Center (home). KPI ribbon with sparkline and delta vs fixed pricing
    (revenue, occupancy, average price, sold-out risk, empty-show risk). Below it,
    the next 7 days as a calendar heat strip (price index and occupancy). Alerts
    that can be clicked to open the showtime drawer.
D2. Pricing Board. Halls x time slots for the chosen day as an interactive heat
    grid with film poster chips. Hover tooltip: list price, recommended price,
    expected occupancy, forecast band. Filters by film, hall type and status. A
    day scrubber to move through the 14-day window with animated transitions.
D3. Showtime drawer, "Why this price". Tabs or stacked sections:
    - Verdict: the recommendation and the one-sentence reason (template text).
    - Animated waterfall: base list price -> each factor (day, slot, film, season,
      seats booked, rules, seat zone, rounding) -> final price. Same lines as the
      customer's breakdown box; hover shows the reason.
    - Revenue curve with draggable price marker: expected tickets, occupancy and
      revenue update live as the manager drags; list price, recommended price,
      floor and cap are marked; dragging beyond the rules snaps and says why.
    - Demand forecast with the P10-P90 band and the booking pace so far.
    - SHAP drivers as horizontal bars in plain English.
    - Elasticity of this segment with its CI, and the film's rating, votes,
      turnout and price index.
    - Past showtimes like this: a small table with price, occupancy, revenue from
      the simulated history, marked as simulated.
    - Rule trace as chips (bound / not bound).
    - Actions: Approve, Override (price and reason), both written to the log.
D4. Play-a-day simulation. A "Simulate demand" button that streams customer
    bookings at the model's pace for the chosen showtimes: seats fill live, the
    price updates inside the max-change rule, a running revenue line is drawn
    against the fixed-price revenue for the same random draws. Speed control
    (1x, 10x, 60x) and pause. This is the main interactive demo moment.
D5. Films. Bubble chart (turnout on x, price index on y, size = revenue, colour =
    rating), week-of-run decay lines, film cards with poster.
D6. Evidence (this is the course's validation evidence). Animated policy bars P0-P4
    with 95% CI whiskers and a "gap closed" gauge; sensitivity tornado; elasticity
    recovery dot plot (estimate with CI against the truth marker, honest about the
    misses); forecast accuracy (predicted vs actual scatter, WAPE vs baselines);
    calibration overlay (simulated vs real monthly shape); breakdown by segment and
    hall. A visible note: "Results hold inside the simulation; see assumptions".
D7. Rules (knowledge base) with the seat-zone table, validation messages and a
    diff of what changed; Decision Log as a timeline with filters; About with the
    four-component architecture diagram and the assumptions.
All numbers come from reports/results/ or the live engine. Nothing invented.

======================================================================
4. PHASE E: OPTIONAL "PRICING ANALYST" AGENT (only if D is finished by Thursday)
======================================================================
The course does not require an AI agent. It is worth adding only as a small,
grounded assistant that improves explainability. Design constraints:
- Lives in a drawer in the manager console: "Ask the pricing analyst", with
  suggested question chips ("Why is tonight 22:00 priced SAR 52?", "What if I cap
  Standard at 45?", "Which shows might run empty tomorrow?", "How does IDSS pricing
  compare with fixed prices this week?").
- Grounded through tools that call the existing engine: explain_price, what_if,
  risky_shows, compare_policies, film_summary. It never states a number that did
  not come from a tool result. Answers show the tool results as small cards next to
  the text.
- AUGMENT principle: the agent can propose, never change a price. "Draft override"
  creates a Pending item that the manager must approve.
- Offline by default: a deterministic intent router (keywords and patterns) with
  templated answers, so the demo works with no internet. An optional LLM layer
  (ANTHROPIC_API_KEY in .env, off by default) only routes free-text questions to
  those same tools and rephrases the answer. If the key or network is missing it
  silently falls back to the router.
- Tests: every number in an answer equals the tool output; the agent cannot call a
  write endpoint except to create a pending draft.
Cut this phase first if time is short.

======================================================================
5. DOCS AND DELIVERABLE SUPPORT (Friday)
======================================================================
docs/architecture.md (with the Mermaid source of the four-component diagram),
simulation.md, models.md, evaluation.md, assumptions.md, requirements.md (section
1). In our own words, from the real outputs, so they feed the Word report.
scripts/make_figures.py writes each report figure as SVG and 300-dpi PNG plus the
CSV behind it. README numbers must match reports/results.

======================================================================
6. ORDER AND CUT LINE
======================================================================
Sun night   C0 engine fixes and commit the WIP.
Mon 30 Nov  Phase C (3D) and the customer polish it needs.
Tue 1 Dec   D1-D3 (command center, board, drawer).
Wed 2 Dec   D4 (simulation), D5, D6.
Thu 3 Dec   D7, tests, 1920x1080 and 1440x900 QA, offline check; start Phase E only
            if everything above is green.
Fri 4 Dec   Docs, README, clean-clone run. Feature freeze at night.
Sat 5 Dec   Rehearsal and fixes only.
Cut in this order if needed: Phase E, Arabic/RTL, D5 Films, D4 speed control.
Never cut: 3D view, price breakdown, "Why this price" drawer, pricing-mode switch,
Evidence page, docs.
After every phase: tests and linters green, commit, a short summary with key numbers
and an explicit list of anything cut or risky.
