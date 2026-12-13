# Current autoresearch state

## Current best

`EXP-20260810-002` (2026-08-10) is the latest state: the Pinnacle-confirmation filter is now **live** and `PRODUCTION_LEAGUES` was re-chosen from a production-methodology screen (real per-league calibrated thresholds + max-edge/overround caps + the filter, using `PSH/PSD/PSA` — the realistic opening-odds proxy for live fetching) across all 11 supported leagues.

New production set: **England (E0), Netherlands (N1), Greece (G1), France (F1)**. Portugal (P1) was dropped.

**Update 2026-08-28 (`EXP-20260828-001`):** Portugal (P1) was re-added to `PRODUCTION_LEAGUES`, per explicit user direction, after an all-leagues-production re-screen (same calibrated-threshold methodology as this section's table) showed it flat-to-slightly-positive (+3.01% ROI, 135 bets) — the weakest of the resulting five kept leagues, but not the clearly-negative case the other six non-production leagues showed. Current production set was then **E0, N1, G1, F1, P1**; see `experiments.md` for the full screen results and the live team-alias verification.

**Update 2026-11-01 (`EXP-20261101-001`):** Greece (G1) dropped from `PRODUCTION_LEAGUES`, per explicit user direction, after the user noticed the live Predict page's monthly performance table had no G1 entries for the last few months. Current production set became **E0, N1, F1, P1**.

**Correction, 2026-12-13:** the root cause recorded above was wrong. It's true football-data.co.uk stopped publishing Pinnacle odds (`PSH/PSD/PSA`) for G1 after 2025-10-26, but G1's bet count had *already* collapsed three weeks earlier — its B365 1X2 overround passed `DEFAULT_MAX_OVERROUND=0.07` in only 1/21 matches in October 2025, down from ~90-100% a year earlier. **The binding constraint for both G1 and P1 is `max_overround`, not a Pinnacle data gap.** Bet365 widened its margin on both leagues' 1X2 markets from ~5.5-6.5% to ~8% starting around August/September 2025 and never came back down (confirmed directly against `data/historical/{P1,G1}` and `data/raw/{P1,G1}_2627.csv`: P1's overround-pass-rate went 92% (2024/25) → 73% (Aug 2025) → 14% (Sep 2025) → 0-9% every month since; G1 shows the same shape, one month earlier). This also resolves the "Portugal zero-bets puzzle" noted below as deferred — same mechanism, not a separate open question.

This means neither league is a bad model finding: the committed backtest's full-history P1 ROI (+34.2%, 87 bets) and G1 ROI (+19.2%, 83 bets) are overwhelmingly 2024/25-season bets (87% and 95% of each league's bet count respectively) from before the cap started binding — i.e. both leagues still work when the cap lets them through, they just almost never get the chance now. `PRODUCTION_LEAGUES` is left at **E0, N1, F1, P1** (P1 kept, G1 stays dropped) rather than changed again on this note alone: dropping P1 too would discard a historically-strong league over a cap value, and raising/relaxing the cap needs the real walk-forward backtest to size safely (a relaxed cap could as easily admit genuinely-widened, no-longer-efficient markets as it could un-block good ones — the in-cap population shows no ROI gradient by overround band, which doesn't by itself say which way bets *outside* the current cap would go). **Queued as the next experiment** (not yet run): replace the flat `DEFAULT_MAX_OVERROUND` with a per-league relative cap (e.g. each league's trailing-season 70th-percentile overround, floored at 0.07 and capped around 0.10) in `src/evaluation/eligibility.py`/`metrics.py`, re-run the production backtest via the Evaluate workflow, and keep only if production bets rise materially, total ROI falls ≤5pp, t-stat stays ≥2.5, and no top-3 league's (E0/N1/F1) own ROI moves more than ~2pp (if it does, the relaxed cap is letting in junk, not just un-blocking P1/G1). Falsified if P1/G1's newly-admitted bets come in flat-or-negative — that would mean the wider margin really does mark unbettable markets, not just a pricing-policy change.

Per-league result from the screen (opening-odds proxy, real thresholds/caps):

| League | Bets | ROI | Decision |
|---|---:|---:|---|
| Netherlands | 190 | +16.27% | keep |
| England | 44 | +17.93% | keep |
| Greece | 33 | +3.36% | keep |
| France | 34 | −0.21% | **added** — flat under this test, but the user's judgment is that live Predict runs close to kickoff will trend nearer Pinnacle's closing line than this worst-case opening-odds proxy |
| Portugal | 36 | −0.53% | **dropped** — flat/slightly negative under both the closing-odds and opening-odds proxies |
| Belgium, Scotland | 20–28 | +75–78% | **not added** — huge swings on tiny samples, read as noise per `EVALUATION.md`'s own small-sample guidance |
| Germany, Italy, Spain, Turkey | 29–206 | −7% to −19% | not added — clear, well-sampled negatives |

(League-selection numbers above are from the opening-odds screen used to decide the allowlist; the reference *performance* number for this league set has since moved to the closing-odds/veto-on-missing result below — see "Pinnacle-confirmation filter.")

All-market diagnostic (11 leagues, no max-edge/overround cap, filter off — informational, not a decision metric):

| Metric | `threshold=0.0` |
|---|---:|
| Accuracy | 0.518 |
| ROI | −4.35% |
| Stability | −0.0290 |
| t-statistic | −2.76 |
| Bets | 9,096 / 9,906 (91.8%) |

### Pinnacle-confirmation filter — now live (updated 2026-08-10, `EXP-20260810-004`)

**Current reference performance** (production portfolio, `E0/N1/G1/F1`, closing odds `PSCH/PSCD/PSCA`, veto-on-missing-data):

| League | Bets | ROI |
|---|---:|---:|
| England | 175 | +8.16% |
| France | 106 | +24.97% |
| Greece | 87 | +9.95% |
| Netherlands | 171 | +41.79% |
| **Total** | **539** | **+22.42%** |

Stability 0.1475, t-stat **+3.42** (crosses significance). Per-season: 2023/24 +24.58% (328 bets), 2024/25 +19.40% (168 bets), 2025/26 +17.81% (43 bets, truncated — see archive gap below). **All 3 seasons profitable with consistent magnitude** — the strongest season-breadth result of any Pinnacle-filter variant tested.

**History of how this number was reached:** `EXP-20260810-001` first validated the filter on closing odds with the original "skip check if Pinnacle data missing" null-handling (745 bets, +15.46%, t-stat 2.81). `EXP-20260810-002` re-tested with `PSH/PSD/PSA` (opening odds — the only kind a live snapshot can ever produce) under the same null-handling, weaker but still positive (303 bets, +13.11%, t-stat 1.42, below significance). Per explicit user direction, `EXP-20260810-004` then **inverted the null-handling**: missing Pinnacle data now **vetoes** the bet instead of letting it through unfiltered — tightening "only bet when Pinnacle actually confirms" to mean what it says.

**Archive gap discovered while testing this:** football-data.co.uk's historical Pinnacle-odds coverage (both opening and closing columns) drops to a flat **0% for all four production leagues from mid-January 2026 onward**, and hasn't recovered as of this run (2026-08-10). This is why the 2025/26 season contributes only 43 bets instead of a full season's worth. **This does not affect live betting** — live Pinnacle odds come from The Odds API independently, fetched fresh at prediction time, unrelated to football-data.co.uk's archive. It only limits how much of the current season can be used as backtest evidence. Given this, and since closing vs. opening odds show the identical coverage gap (so switching doesn't dodge the problem), the user chose closing odds as the reference methodology anyway — explicitly optimistic (a live snapshot is never a true closing line), with the live-vs-closing comparison below still the open question.

`pinnacle_confirmation_margin=DEFAULT_PINNACLE_CONFIRMATION_MARGIN` (0.015) remains wired into every live call site in `main.py:_run_predict()` (`_build_prediction_rows`, `_print_predictions`, `_save_predictions_csv`); the null-handling inversion applies automatically since it lives in the shared filter logic. `reports/backtest_bets.csv` reflects this run. **Correction, 2026-12-13:** this previously said "all three," but there is a fourth call site — `_record_shadow_predictions()` → `build_prediction_records()` (`src/evaluation/shadow.py`), which feeds the forward shadow ledger. It had never had the margin threaded through at all, so `is_value_bet` in `data/shadow/predictions.csv` was measuring a strictly looser, separately-shown-worse strategy than live prediction actually bets. Fixed 2026-12-13: `build_prediction_records` now takes the same `pinnacle_confirmation_margin` and main.py passes it through.

**Follow-ups queued** (see Active hypotheses): (1) once enough live Predict runs have accumulated, check how close live-fetched Pinnacle odds actually land to closing-line behavior — this run's headline number is explicitly optimistic pending that check; (2) keep an eye on whether football-data.co.uk's Pinnacle coverage resumes for future seasons (the mid-January 2026 cutoff may or may not be permanent).

**Updated 2026-08-23 (`EXP-20260823-002`) — threshold grid capped at 0.05, same Pinnacle-filter/closing-odds methodology:**

| League | Bets | ROI |
|---|---:|---:|
| England | 174 | +9.94% |
| France | 182 | +16.53% |
| Greece | 142 | +16.57% |
| Netherlands | 173 | +35.52% |
| **Total** | **671** | **+19.73%** |

Stability 0.1287, t-stat **+3.33** (still crosses significance). Bet count up 35.6% vs. the 539-bet table above, on the same league set and filter — the table above is now historical context for how the Pinnacle filter itself was validated, not the current reference number. See `EXP-20260823-002` for why this was kept despite lower per-bet ROI/stability than the pre-cap grid (deliberate volume-for-stability trade-off, on explicit user direction).

**Updated 2026-08-28 (`EXP-20260828-001`) — Portugal (P1) added, same threshold grid/Pinnacle-filter/closing-odds methodology:**

| League | Bets | ROI |
|---|---:|---:|
| England | 166 | +5.90% |
| France | 139 | +18.17% |
| Greece | 145 | +9.89% |
| Netherlands | 163 | +38.75% |
| Portugal | 135 | +3.01% |
| **Total** | **748** | **+15.59%** |

Total ROI down from +19.73% to +15.59% (Portugal's weaker per-bet ROI dilutes the blend, as expected — this was a volume/coverage decision on explicit user direction, not a metric-improvement one; see `EXP-20260828-001` in `experiments.md`). Also confirmed via a live Odds API diff that all 5 production leagues' team-name alias tables are current — the only unmapped names anywhere (E0, F1, G1, P1) are newly promoted clubs with no historical rows to alias against, not real mismatches; N1 had none at all.

## Verified configuration

- Training: one LightGBM model with isotonic calibration per league and test season (`--per-league`), using three walk-forward test seasons (`TEST_SEASONS = 3`; only seasons with ≥1,000 rows count as a completed test season — see `EXP-20260810-005` — so an in-progress season, e.g. a handful of 2026/27 fixtures, can never silently displace a full season from the window).
- Model: `n_estimators=400`, `learning_rate=0.05`, `num_leaves=31`, `min_child_samples=20`, `reg_lambda=0.05`.
- Calibration: isotonic, `cv=10`, `ensemble=False`.
- Features: 34 features covering EWM form, Elo, Elo momentum, market probabilities and overround, league identity (one-hot per `SUPPORTED_LEAGUES` entry except the `I1` reference — `EXP-20260828-002`), head-to-head, draw rate, market bias, match balance, and attack/defence ratings. The league-identity one-hot columns are constant (zero-variance, unused by tree splits) within every per-league model, i.e. under both the live prediction pipeline and the standard `--per-league` research methodology — they only matter for the dormant global (single shared model) mode.
- Betting edge: model probability minus vig-normalized B365 fair probability.
- Filters: maximum odds `5.0`, maximum edge `0.20`, and maximum overround `0.07`.
- Diagnostics: `compute_season_breadth` (per-season profitability breadth, printed by `main.py`'s primary comparison as "SEASON BREADTH" — flags a change that only looks good pooled because one strong season masks several weak ones; require ≥3/4 profitable seasons) supplements the pooled ROI/stability/t-stat metrics as of 2026-08-10.
- Evaluation leagues: England, Germany, Spain, Italy, France, Netherlands, Portugal, Greece, Scotland, Belgium, and Turkey. The research headline and report default include every observed supported league at the fixed CLI threshold.
- Production leagues: England (`E0`), Netherlands (`N1`), France (`F1`), and Portugal (`P1`). Only these leagues may appear in live predictions. Re-chosen 2026-08-10 (`EXP-20260810-002`) — Portugal was dropped, France added; Portugal re-added 2026-08-28 (`EXP-20260828-001`); Greece (`G1`) dropped 2026-11-01 (`EXP-20261101-001`); see "Current best" above.
- Thresholds: backtesting calibrates one threshold per supported league from prior test seasons over `_THRESHOLD_GRID = [0.0, 0.01, 0.02, 0.03, 0.04, 0.05]` (capped at 0.05, down from 0.10 — `EXP-20260823-002`, 2026-08-23) and writes `models/league_thresholds.json`; the production simulation and live prediction use those thresholds only for production leagues.
- Pinnacle: live odds fetched for production leagues and attached to fixtures (`src/data/pinnacle_odds.py`, with date-aware matching against `commence_time` to avoid attaching the wrong matchweek). OddsPapi became the primary live-odds provider on 2026-11-01, falling back to The Odds API (`src/data/_oddspapi_client.py`) — this paragraph previously said "via The Odds API" unconditionally, which is now only the fallback path. The confirmation filter is validated (`EXP-20260810-001`/`-002`) and **live** as of 2026-08-10 (see "Pinnacle-confirmation filter" above).
- Staking: flat one unit per backtest bet.

Executable betting defaults live in `src/config.py`. Model and feature parameters live in `src/model/train.py` and `src/model/features.py`.

## Canonical commands

```bash
# Primary research comparison
uv run python main.py --per-league --threshold 0.0

# Normal backtest CLI defaults (global model, threshold 0.03)
uv run python main.py

# Per-league comparison with the Pinnacle-confirmation filter on (closing odds, historical validation)
uv run python main.py --per-league --threshold 0.0 --pinnacle-filter

# Same, but using PSH/PSD/PSA (opening odds) -- the realistic proxy for live fetching
uv run python main.py --per-league --threshold 0.0 --pinnacle-filter-opening

# Screen every supported league under the real production methodology (diagnostic only)
uv run python main.py --per-league --threshold 0.0 --pinnacle-filter-opening --all-leagues-production

# Overreaction / market-bias diagnostics (all standalone, no training) -- EXP-2026090[9,10]
uv run python main.py --hot-hand-diagnostic        # EXP-20260909-001 (rejected)
uv run python main.py --cod-diagnostic             # EXP-20260910-001 (feature reverted)
uv run python main.py --rest-diagnostic            # EXP-20260910-003 (rejected)
uv run python main.py --triads-diagnostic          # EXP-20260910-004 (rejected)

# Pinnacle-confirmation margin sweep over the production portfolio (one train, then sweep)
uv run python main.py --pinnacle-margin-sweep      # EXP-20260910-005

# Production prediction shortcut (saved league thresholds, CLI default 0.03 as fallback)
./predict.sh

# Tests
uv run pytest tests/ -v
```

## Active hypotheses

These ideas are not recorded as completed experiments in the consolidated ledger:

1. Add referee tendency features if stable historical coverage can be obtained.
2. Test an ensemble only if its component model adds independent out-of-sample signal.
3. Evaluate an xG-surplus feature after acquiring consistent historical coverage for all target leagues.
4. ~~Fix `main.py:_run_compare_vig`'s per-league breakdown `KeyError: 'league'`.~~ **DONE — KEPT, `EXP-20260910-002` (2026-09-10).** The bet DataFrame already carries `league` (from `compute_value_betting_results`); the redundant re-merge against `eval_df` collided (`league_x`/`league_y`). Extracted to module-level `_compare_vig_league_roi`, reads the column directly; `--compare-vig` runs end-to-end again. Regression test added.
5. Once enough live Predict runs have accumulated, check how close live-fetched Pinnacle odds (`PSH/PSD/PSA` via `attach_pinnacle_odds`) actually land to historical closing-line behavior in practice — the reference performance number (`EXP-20260810-004`) is explicitly optimistic (uses closing odds `PSCH/PSCD/PSCA`, which a live snapshot can never truly be) pending this check. If live odds don't track closing-line behavior well, reconsider France's inclusion in `PRODUCTION_LEAGUES` (added on a flat opening-odds result, per user judgment about live timing).
6. Keep an eye on whether football-data.co.uk's Pinnacle-odds coverage (both `PSH/PSD/PSA` and `PSCH/PSCD/PSCA`) resumes for future seasons — it dropped to 0% for all four production leagues from mid-January 2026 onward and hadn't recovered as of `EXP-20260810-004` (2026-08-10). Does not affect live betting (The Odds API is independent), but limits backtest evidence for the current season until/unless it resumes.
7. Populate the `ODDS_API_TEAM_ALIASES` tables for `D1`, `SP1`, `I1`, `SC0`, `B1`, `T1` only if `PRODUCTION_LEAGUES` widens to include one of them — a live diff was run for all six on 2026-08-28 (`EXP-20260828-001`) purely as part of the all-leagues-production financial screen and found real gaps (13 unmapped in D1, 13 in SP1, 4 in I1, 2 in SC0, 11 in B1, 11 in T1), but none of those six leagues were added, so the tables were deliberately left unpopulated — re-diff live (names go stale season to season) before actually promoting any of them, don't reuse this run's list unchanged.
8. The all-market season-breadth diagnostic already fails (0/3 profitable) at the current verified baseline, independent of any feature — this is a known, pre-existing property of the diagnostic (see `EXP-20260810-003`'s correction), not a new problem. Worth keeping in mind so a future iteration doesn't mistake "season breadth still fails" for evidence against that iteration's own change, the way `EXP-20260810-003` initially did.
9. ~~Contrarian "hot hand fallacy" momentum signal.~~ **DONE — REJECTED at the diagnostic stage, `EXP-20260909-001` (2026-09-09).** Step 1 (standalone diagnostic, `--hot-hand-diagnostic`) run on all 11 leagues / 2013–2026 across six rating constructions (window 6 & 5 × vig-stripped trailing / raw `1/odds` trailing / cumulative-season). Backing the colder team loses 3.3–4.0% ROI everywhere (t ≈ −4 to −5 vs zero, ~the vig); colder beats hotter by only ~1–2pp with paired t ≈ 0.2–1.3 (never significant; article claimed p=0.002); the only significant single-league result (Belgium, paired t −2.27) contradicts the hypothesis. Did not replicate → per the plan's step 4, stopped before any feature work. The diagnostic tool is kept.
10. ~~Pinnacle-confirmation margin.~~ **DONE — 0.015 CONFIRMED, no change, `EXP-20260910-005` (2026-09-10).** Formal sweep (`--pinnacle-margin-sweep`, new tool): margin ∈ {none, 0.0, 0.005, 0.010, **0.015**, 0.020, 0.025, 0.030} → ROI {−0.9%, +12.3%, +12.4%, +12.5%, **+17.7%**, +18.5%, +20.0%, +18.6%} / t {−0.35, +3.13, +2.92, +2.69, **+3.42**, +3.20, +3.14, +2.67} / bets {3295, 1537, 1279, 1024, **821**, 637, 483, 376}. 0.015 has the highest t-stat and near-highest ROI with every production league positive; lowering it fails the volume-for-ROI rule's ≤5pp ROI-decline cap (0.005/0.010 both breach it); raising it sheds volume for marginal ROI. No code change beyond the sweep tool. (Supersedes the informal 2026-08-29 sweep; absolute numbers shifted with more current-season data but the curve shape held.)

11. ~~COD season-luck quantile (Wheatcroft 2020).~~ **DONE — diagnostic borderline, feature REVERTED, `EXP-20260910-001` (2026-09-10).** Step-1 diagnostic (`--cod-diagnostic`, kept as a tool) found a *real, monotone* market bias — ROI of backing a side falls cleanly from +0.0% (lowest-COD decile) to −8.6% (highest, t −5.6), and fading the higher-COD side vs the lower-COD side has paired t +2.80 — but the low-COD long side is only break-even against real prices, and it is negative in `N1`/`G1` (profitable pockets are B1 +17.5%/t2.3 and F1, i.e. exactly Wheatcroft's leagues; the plan's ≥2-of-`N1/P1/B1` gate is met in only B1). Step 2 tested anyway: `cod_diff` in `FEATURE_COLS` made all-market ROI −3.26%→−5.31%, stability and t-stat both worse, 2/11 leagues improved → reverted; `features.py` byte-identical to before. Overlaps `market_bias`.
12. **Sharp-vs-soft line *structure*, beyond the static Pinnacle-confirmation filter.** The current filter is binary ("does Pinnacle fair prob beat B365 fair prob by `DEFAULT_PINNACLE_CONFIRMATION_MARGIN`"). Literature (e.g. [statsbet.org — reading sharp money movement](https://statsbet.org/blog/dropping-odds-explained); closing-line-value research generally) says the *magnitude* and *direction* of the sharp/soft divergence carry more than a threshold crossing. We already fetch B365 + Pinnacle live and have historical `PS*`/`PSC*`, so these are cheap filter/staking refinements, not new data:
   - **(a) Size-graded confirmation:** scale conviction / stake with the Pinnacle-minus-B365 fair-prob gap instead of pass/fail. Test as a staking rule first (ROI% is stake-invariant under flat, so measure via a Kelly-style or banded stake and report bankroll-growth + drawdown, not just ROI).
   - **(b) Dispersion filter:** require B365 to be an outlier vs Pinnacle *and* vs the `CustomMax` multi-book consensus — i.e. only bet when the soft price we're taking is loose relative to *both* sharp references, not just Pinnacle.
   - **(c) Pinnacle drift:** did Pinnacle move toward our side between open and close (`PSH → PSCH`)? Historical only for backtest; live we only get one snapshot, but the daily vig tracker (`data/diagnostics/pinnacle_vig_history.csv`) is starting to accumulate intra-week movement.
   - **Not** a re-run of `EXP-20260810-003` (which added *historical team-level* open→close movement as a *model feature* and failed) — this is using *this match's* live sharp-line structure as a *bet filter*, the same mechanism that already works for us.
   - **Plan:** extend the existing `--pinnacle-filter` backtest path with each variant behind its own flag; compare on the 5-league production portfolio (closing-odds methodology, per `EXP-20260828-001`) against the current binary filter as baseline. Keep bar: `EVALUATION.md` including the volume-for-ROI trade rule. Main risk: heavy overlap with the existing confirmation filter — a variant only earns its place if it beats the binary filter, not just beats no-filter.
13. **Lower-priority leads from the 2026-09-09 literature scan:**
    - ~~Non-transitive triads (van Ours 2025).~~ **DONE — REJECTED (soft), `EXP-20260910-004`.** `--triads-diagnostic` (kept as a tool): with a loose "any third team forms a cycle" definition, 64% of matches flag; backing the market underdog is −8.2% in-triad vs −9.7% not-in-triad, gap +1.6pp at Welch t +0.77 (noise). Only E0 non-negative (+1.6%), weakly consistent with the paper's EPL focus. Revisit only with a much tighter triad definition (third team a common recent opponent; restrict to near-pick'em matches).
    - ~~Asymmetric rest disadvantage.~~ **DONE — REJECTED, `EXP-20260910-003`.** `--rest-diagnostic` (kept as a tool): 137–369 qualifying spots across all thresholds (cross-competition congestion is invisible in single-league data), backing the rested underdog loses 9–22% and the paired t is *negative* at every cut — the domestic market prices short rest fine.
    - **Asian-Handicap-implied 1X2 as the edge baseline** (from *Forecasting soccer matches with betting odds: a tale of two markets*, Int. J. Forecasting 2025, [ScienceDirect](https://www.sciencedirect.com/science/article/pii/S0169207024000670)): AH markets show no favourite-longshot bias and concentrate sharp money; a 1X2 fair prob derived from AH + totals lines may be a cleaner `baseline_prob` than vig-stripped B365 1X2. Infrastructure change (better baseline that every downstream edge calc inherits), not a feature. football-data.co.uk carries AH/totals columns in many files — check coverage across our leagues/seasons first. **Still open.**
    - **xG mean reversion** (Wilkens, *Can simple models predict football*, 2026, [link](https://journals.sagepub.com/doi/10.1177/22150218261416681); ~10% avg-odds / ~15% best-odds ROI on Bundesliga): strongest single academic lead but blocked on data — Understat/FBref xG covers the big-5 leagues, not `N1/P1/G1`. Already tracked as item 3; supporting evidence for why it's worth doing *if* the production set ever changes or as an evaluation-only signal. **Still open (blocked on data).**

Cleared this iteration: item 1 (all-market baseline re-run) done in `EXP-20260804-001`; item 6 (fair vs raw edge baseline) tested and reverted in `EXP-20260804-002`; Pinnacle-confirmation filter re-verified and kept at the backtest level in `EXP-20260810-001`, then re-validated against the realistic opening-odds proxy and made live in `EXP-20260810-002`; opening-to-closing market movement tested (as a live-computable, lagged team-level feature) and reverted in `EXP-20260810-003`; Pinnacle filter tightened to veto on missing data and reference methodology switched to closing odds in `EXP-20260810-004`; walk-forward test-season selection fixed to exclude in-progress seasons, `TEST_SEASONS` set to 3 explicitly in `EXP-20260810-005` (also incidentally fixed the all-market season-breadth diagnostic, now 3/3 PASS instead of the pre-existing 0/3 noted in item 8 below — that item is now historical, from before this fix); item 7's live team-alias diff was run for all six non-production leagues in `EXP-20260828-001`, and Portugal (P1) was added back to `PRODUCTION_LEAGUES` from that same screen — item 7 itself stays open for the other six since none of them were promoted; item 9 (contrarian hot-hand fallacy) replicated as a standalone diagnostic in `EXP-20260909-001` and was rejected — it did not reproduce on our leagues, so no feature was built (the `--hot-hand-diagnostic` tool is kept).

Cleared 2026-09-10 (five iterations): item 11 COD season-luck — diagnostic found a real monotone bias but not a bettable/feature-able one, `cod_diff` feature reverted (`EXP-20260910-001`); item 4 `_run_compare_vig` crash fixed and kept (`EXP-20260910-002`); item 13 asymmetric rest rejected (`EXP-20260910-003`) and non-transitive triads rejected-soft (`EXP-20260910-004`); item 10 Pinnacle margin swept and 0.015 confirmed unchanged (`EXP-20260910-005`). Four new standalone diagnostic tools kept (`--cod-diagnostic`, `--rest-diagnostic`, `--triads-diagnostic`, `--pinnacle-margin-sweep`), all isolated from the model/backtest/predict paths. Item 13's AH-implied-1X2 baseline and xG (item 3) sub-items remain open; items 12 (sharp-line structure) untouched.

## File responsibilities

- `GUIDE.md`: iteration procedure.
- `EVALUATION.md`: stable evaluation and decision rules.
- `current.md`: this current snapshot and active queue.
- `experiments.md`: append-only historical record.
