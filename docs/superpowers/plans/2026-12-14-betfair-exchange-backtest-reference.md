# Betfair-Exchange Backtest Reference Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stop the production backtest's evidence base from running dry as football-data.co.uk's archived Pinnacle columns disappear, by adding Betfair Exchange closing odds as a second, always-available sharp-market reference the Pinnacle-confirmation filter can be validated and run against — without touching how live prediction currently confirms bets, unless and until a later, separate decision says to.

**Architecture:** The confirmation filter (`compute_value_betting_results`, `select_league_thresholds`) already takes its reference columns as a generic 3-tuple (`pinnacle_odds_cols`) rather than a hardcoded name — so the backtest/threshold side needs no renaming, only (a) the loader reading a new named column set, and (b) a new CLI-selectable value for that existing tuple. The two call sites that *do* hardcode `"PSH"/"PSD"/"PSA"` literally — `main.py:_build_prediction_rows()` (live) and `shadow.py:build_prediction_records()` (shadow ledger) — are deliberately left untouched in this plan; see "Why not also replace live confirmation" below.

**Tech Stack:** Python, pandas, pytest, the existing `main.py` CLI, GitHub Actions (`evaluate.yml`, ~28min walk-forward backtest).

**Spec:** No separate spec document exists for this change — the rationale normally captured in a spec is written out below as "Background" and "Why not also replace live confirmation". This plan is self-contained.

## Global Constraints

- Do not run the full walk-forward backtest (`main.py --per-league --threshold 0.0 ...`) locally — it takes ~28 minutes and belongs on the Evaluate GitHub Actions workflow, per existing project convention (see `autoresearch/GUIDE.md` and recent session memory). Tasks that need its output are written as "trigger the Evaluate workflow and record its output," not as something to execute inline.
- Every ROI/t-stat number that lands in `autoresearch/current.md` or `experiments.md` must come from an actually-executed run, never be estimated or fabricated — follow `autoresearch/EVALUATION.md`'s existing discipline (±5pp ROI / t-stat / season-breadth criteria) for the keep/adopt decision in Task 6.
- Never delete the existing Pinnacle (`PSH/PSD/PSA/PSCH/PSCD/PSCA`) column handling — only add Betfair Exchange alongside it. Older historical seasons only have Pinnacle; recent/current seasons will soon only have Betfair Exchange (football-data.co.uk dropped `PS*` entirely starting with the 2026/27 season files — confirmed: `data/raw/E0_2627.csv` and `data/raw/P1_2627.csv` have zero `PS*` columns, while `data/historical/E0/2425.csv` has both `PS*` and `BFE*`/`BFEC*`). Both must keep working for whichever rows have them.
- `src/data/*.py` docstrings describe these modules as not-a-public-entry-point internals (`_live_odds.py`, `_oddspapi_client.py`) — keep new code following that same module-boundary convention (thin per-bookmaker wrapper module, e.g. `src/data/pinnacle_odds.py` / `src/data/bet365_odds.py`, over the shared `fetch_bookmaker_odds`/`attach_bookmaker_odds` machinery in `_live_odds.py`).

---

## Background

**What's actually breaking, and what isn't.** The Pinnacle-confirmation filter has two separate jobs that are easy to conflate:

1. **Live production** confirms each candidate bet against a live Pinnacle price fetched fresh at prediction time, via a commercial odds aggregator (OddsPapi, falling back to The Odds API — see `src/data/pinnacle_odds.py`, `src/data/_oddspapi_client.py`). This path **does not depend on football-data.co.uk at all** and is not what's disappearing.
2. **Backtesting/threshold calibration** validates and tunes that filter against football-data.co.uk's *archived* `PSH/PSD/PSA` (opening) and `PSCH/PSCD/PSCA` (closing) columns in its historical season files. **This is what's disappearing**: football-data.co.uk has stopped publishing those columns for the current season onward (confirmed empirically — see Global Constraints above). Every season from 2026/27 on will contribute **zero** backtest-validatable bets under the Pinnacle filter, regardless of model quality, and the walk-forward evidence base will only ever shrink from here.

So the urgent, well-bounded problem is #2, not #1. This plan fixes #2 only.

**Why Betfair Exchange.** `BFEH/BFED/BFEA` (back price) and `BFECH/BFECD/BFECA` (closing back price) are present in football-data.co.uk's files at 92-100% coverage across 2024/25, 2025/26, and — critically — **2026/27**, in every top-flight league the project tracks (confirmed against `data/raw/*_2627.csv`). It is a standard sharp-market reference for the same reason Pinnacle is (deep, efficient, used as the de-facto fair-price benchmark in betting research) — it is not a weaker substitute, just a differently-structured one (a two-sided exchange price, not a bookmaker's one-sided quote). Betfair Exchange commission is irrelevant here: this filter only ever reads the reference price to derive a *fair probability* to compare against, never to settle real stake at that price, and an exchange back price already reflects the market's probability before any commission is deducted on a winning bet.

**Why not also replace live confirmation.** Because #1 above isn't broken, swapping it is an unforced, separable risk: it would need (a) proving Betfair Exchange odds are actually fetchable live on the current OddsPapi/TheOddsAPI account for every production league — the exact same kind of account-entitlement check that silently killed the live Bet365 attempt in September 2026 (see `src/data/bet365_odds.py`'s docstring: live-tested, returned zero prices for every fixture, "an account/plan entitlement gap, not 'not priced yet'" — assume nothing about plan coverage without testing it the same way), and (b) a fresh backtest-validated confirmation margin, since Betfair Exchange's effective spread character differs from Pinnacle's and `DEFAULT_PINNACLE_CONFIRMATION_MARGIN = 0.015` was calibrated specifically against Pinnacle. Task 6 below produces the evidence to decide this properly later; it is **out of scope** for this plan and is captured as a follow-on decision point instead of being built out task-by-task.

## File Structure

| File | Role in this plan |
|---|---|
| `src/data/loader.py` | Add `BFEH/BFED/BFEA/BFECH/BFECD/BFECA` to `_OPTIONAL_COLS` so they load from both `data/historical/` and `data/raw/` files, same as the Pinnacle columns already do. |
| `main.py` | Extend `_parse_pinnacle_odds_cols()` (the function behind `--pinnacle-filter`/`--pinnacle-filter-opening`) to recognise a third CLI flag selecting the Betfair Exchange columns. No other `main.py` changes — the rest of the backtest path already consumes whatever 3-tuple this function returns. |
| `src/evaluation/hot_hand.py` | Add `("BFECH", "BFECD", "BFECA")` to the existing `_FAIR_SOURCES` fallback chain, ahead of the Pinnacle entry, so this diagnostic keeps working on seasons that only have Betfair Exchange data. |
| `tests/test_loader.py` | New test: both column sets load and survive independently. |
| `tests/test_workflows.py` / new `tests/test_pinnacle_odds_cols.py` | New test: the new CLI flag resolves to the right column tuple. |
| `tests/test_hot_hand.py` | New test: the fallback chain picks Betfair Exchange when Pinnacle is absent. |
| `autoresearch/current.md`, `autoresearch/experiments.md` | Record the Task 6 experiment and its keep/adopt decision, per existing project convention — not code, but a required deliverable of this plan. |

No files are deleted or restructured; every change is additive.

---

## Task 1: Load Betfair Exchange odds columns alongside Pinnacle's

**Files:**
- Modify: `src/data/loader.py:13` (`_OPTIONAL_COLS`)
- Test: `tests/test_loader.py`

**Interfaces:**
- Consumes: nothing new — `_load_file()` already copies every column named in `_OPTIONAL_COLS` straight through if present, filling `NaN` if absent (see `src/data/loader.py:85-112`).
- Produces: `load_all_data()`'s returned DataFrame now has columns `BFEH, BFED, BFEA, BFECH, BFECD, BFECA` (float, `NaN` where the source file lacks them), on top of the existing `PSH, PSD, PSA, PSCH, PSCD, PSCA`. Every later task in this plan reads these by exact name.

- [ ] **Step 1: Write the failing test**

```python
def test_load_all_data_passes_through_betfair_exchange_odds(tmp_path, monkeypatch):
    _isolate(monkeypatch, tmp_path)
    csv_content = (
        "Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR,B365H,B365D,B365A,"
        "BFEH,BFED,BFEA,BFECH,BFECD,BFECA\n"
        "12/08/2023,Arsenal,Forest,2,1,H,1.8,3.5,5.0,1.78,3.55,5.1,1.72,3.7,5.3\n"
    )
    (tmp_path / "E0_2324.csv").write_text(csv_content)
    df = load_all_data()
    assert df.loc[0, "BFEH"] == 1.78
    assert df.loc[0, "BFED"] == 3.55
    assert df.loc[0, "BFEA"] == 5.1
    assert df.loc[0, "BFECH"] == 1.72
    assert df.loc[0, "BFECD"] == 3.7
    assert df.loc[0, "BFECA"] == 5.3


def test_load_all_data_fills_missing_betfair_exchange_odds_with_nan(tmp_path, monkeypatch):
    """Older seasons only have Pinnacle, not Betfair Exchange -- must not crash or drop rows."""
    _isolate(monkeypatch, tmp_path)
    csv_content = (
        "Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR,B365H,B365D,B365A,PSH,PSD,PSA\n"
        "12/08/2013,Arsenal,Forest,2,1,H,1.8,3.5,5.0,1.75,3.6,5.2\n"
    )
    (tmp_path / "E0_1314.csv").write_text(csv_content)
    df = load_all_data()
    assert len(df) == 1
    assert pd.isna(df.loc[0, "BFEH"])
    assert pd.isna(df.loc[0, "BFECH"])
    assert df.loc[0, "PSH"] == 1.75  # existing Pinnacle column still intact
```

Add both to `tests/test_loader.py`, placed after `test_load_all_data_passes_through_pinnacle_opening_and_closing_odds` (same file, same style — `_isolate` is already defined at the top of that file).

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_loader.py -k betfair_exchange -v`
Expected: FAIL — `KeyError: 'BFEH'` (column doesn't exist yet).

- [ ] **Step 3: Write minimal implementation**

In `src/data/loader.py`, change line 13 from:

```python
_OPTIONAL_COLS = ["PSH", "PSD", "PSA", "PSCH", "PSCD", "PSCA", "HST", "AST"]  # Pinnacle opening/closing odds + shots on target
```

to:

```python
_OPTIONAL_COLS = [
    "PSH", "PSD", "PSA", "PSCH", "PSCD", "PSCA",  # Pinnacle opening/closing odds
    "BFEH", "BFED", "BFEA", "BFECH", "BFECD", "BFECA",  # Betfair Exchange opening/closing back price --
    # football-data.co.uk dropped PS*/PSC* entirely starting with the 2026/27 season files, these are
    # the replacement sharp-market reference (see docs/superpowers/plans/2026-12-14-betfair-exchange-backtest-reference.md)
    "HST", "AST",  # shots on target
]
```

No other code changes needed in this file: `_load_file()` already handles any column in `_OPTIONAL_COLS` generically (fills `NaN` if missing from a given file, line ~108-110 `for c in _OPTIONAL_COLS: if c not in df.columns: df[c] = float("nan")`).

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/python -m pytest tests/test_loader.py -v`
Expected: all pass, including the two new tests and every pre-existing `test_loader.py` test (nothing about existing behaviour changed, only a column list grew).

- [ ] **Step 5: Run the full suite**

Run: `.venv/bin/python -m pytest -q`
Expected: all passing (204+2 = 206 at the point this plan was written; the exact baseline count may have grown by the time this runs — the point is zero regressions, not a specific number).

- [ ] **Step 6: Commit**

```bash
git add src/data/loader.py tests/test_loader.py
git commit -m "loader: load Betfair Exchange odds columns alongside Pinnacle's

football-data.co.uk has stopped publishing PSH/PSD/PSA/PSCH/PSCD/PSCA for
the current season onward (confirmed: zero PS* columns in data/raw/*_2627.csv,
both present in data/historical/*/2425.csv), so the backtest's evidence base
for the Pinnacle-confirmation filter is about to stop growing. BFEH/BFED/BFEA/
BFECH/BFECD/BFECA (Betfair Exchange back price, opening and closing) are
present at 92-100% coverage including the current season and are a standard
sharp-market reference -- loading them is step 1 of adding them as an
alternative confirmation reference (see docs/superpowers/plans/2026-12-14-betfair-exchange-backtest-reference.md).
Additive only: existing Pinnacle columns are untouched.

Co-Authored-By: Claude Sonnet 5 <noreply@anthropic.com>"
```

---

## Task 2: Make the confirmation-reference CLI flag support Betfair Exchange

**Files:**
- Modify: `main.py:129-136` (`_parse_pinnacle_filter`, `_parse_pinnacle_odds_cols`)
- Test: new file `tests/test_pinnacle_odds_cols.py`

**Interfaces:**
- Consumes: nothing new.
- Produces: `_parse_pinnacle_odds_cols()` returns `("BFECH", "BFECD", "BFECA")` when `--pinnacle-filter-betfair-exchange` is passed on the command line, in addition to its existing two return values. Every downstream consumer (`compute_value_betting_results`, `select_league_thresholds`, both already take `pinnacle_odds_cols` as a plain 3-tuple of column names — see `src/evaluation/metrics.py:104`, `src/evaluation/threshold_selector.py:17`) needs no change at all, since they were already written generically.

- [ ] **Step 1: Write the failing test**

Create `tests/test_pinnacle_odds_cols.py`:

```python
import sys

import pytest

from main import _parse_pinnacle_filter, _parse_pinnacle_odds_cols


@pytest.fixture
def clean_argv(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["main.py"])
    yield


def test_default_is_pinnacle_closing_odds(clean_argv):
    assert _parse_pinnacle_odds_cols() == ("PSCH", "PSCD", "PSCA")


def test_opening_flag_selects_pinnacle_opening_odds(clean_argv, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["main.py", "--pinnacle-filter-opening"])
    assert _parse_pinnacle_odds_cols() == ("PSH", "PSD", "PSA")


def test_betfair_exchange_flag_selects_betfair_exchange_closing_odds(clean_argv, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["main.py", "--pinnacle-filter-betfair-exchange"])
    assert _parse_pinnacle_odds_cols() == ("BFECH", "BFECD", "BFECA")


def test_betfair_exchange_flag_also_enables_the_filter(clean_argv, monkeypatch):
    """--pinnacle-filter-betfair-exchange must turn the filter on, matching how
    --pinnacle-filter and --pinnacle-filter-opening already behave -- a caller who
    only passes the betfair flag should not silently get an unfiltered run."""
    monkeypatch.setattr(sys, "argv", ["main.py", "--pinnacle-filter-betfair-exchange"])
    assert _parse_pinnacle_filter() is True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_pinnacle_odds_cols.py -v`
Expected: `test_default_is_pinnacle_closing_odds` and `test_opening_flag_selects_pinnacle_opening_odds` PASS already (existing behaviour); `test_betfair_exchange_flag_selects_betfair_exchange_closing_odds` and `test_betfair_exchange_flag_also_enables_the_filter` FAIL (new flag not recognised yet, falls through to the `PSCH/PSCD/PSCA` default and `_parse_pinnacle_filter` returns `False`).

- [ ] **Step 3: Write minimal implementation**

In `main.py`, change:

```python
def _parse_pinnacle_filter() -> bool:
    return "--pinnacle-filter" in sys.argv or "--pinnacle-filter-opening" in sys.argv


def _parse_pinnacle_odds_cols() -> tuple[str, str, str]:
    if "--pinnacle-filter-opening" in sys.argv:
        return ("PSH", "PSD", "PSA")
    return ("PSCH", "PSCD", "PSCA")
```

to:

```python
def _parse_pinnacle_filter() -> bool:
    return (
        "--pinnacle-filter" in sys.argv
        or "--pinnacle-filter-opening" in sys.argv
        or "--pinnacle-filter-betfair-exchange" in sys.argv
    )


def _parse_pinnacle_odds_cols() -> tuple[str, str, str]:
    """Which 3 odds columns the confirmation filter reads as its sharp-market
    reference. "Pinnacle" in these flag names is now a slight misnomer for the
    betfair-exchange option -- kept rather than renamed everywhere ("pinnacle_"
    is threaded through main.py, metrics.py, threshold_selector.py and shadow.py
    as a parameter/variable name) to keep this change additive and low-risk; see
    docs/superpowers/plans/2026-12-14-betfair-exchange-backtest-reference.md.
    """
    if "--pinnacle-filter-opening" in sys.argv:
        return ("PSH", "PSD", "PSA")
    if "--pinnacle-filter-betfair-exchange" in sys.argv:
        return ("BFECH", "BFECD", "BFECA")
    return ("PSCH", "PSCD", "PSCA")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/python -m pytest tests/test_pinnacle_odds_cols.py -v`
Expected: all 4 PASS.

- [ ] **Step 5: Run the full suite**

Run: `.venv/bin/python -m pytest -q`
Expected: all passing, zero regressions.

- [ ] **Step 6: Commit**

```bash
git add main.py tests/test_pinnacle_odds_cols.py
git commit -m "main: add --pinnacle-filter-betfair-exchange CLI flag

Lets the backtest/threshold-calibration path validate against Betfair
Exchange closing odds (BFECH/BFECD/BFECA) instead of Pinnacle's
(PSCH/PSCD/PSCA), using the exact same compute_value_betting_results/
select_league_thresholds machinery -- both already take pinnacle_odds_cols
as a plain 3-tuple of column names, so no other code changes were needed.
Step 2 of docs/superpowers/plans/2026-12-14-betfair-exchange-backtest-reference.md.

Co-Authored-By: Claude Sonnet 5 <noreply@anthropic.com>"
```

---

## Task 3: Extend the hot-hand diagnostic's fallback chain

**Files:**
- Modify: `src/evaluation/hot_hand.py:31` (`_FAIR_SOURCES`)
- Test: `tests/test_hot_hand.py`

**Interfaces:**
- Consumes: `BFECH/BFECD/BFECA` columns from Task 1.
- Produces: `_FAIR_SOURCES` now tries Betfair Exchange closing odds before falling back to `CustomMax*`/`B365*`, same shape as the existing tuple-of-tuples.

- [ ] **Step 1: Write the failing test**

Find the existing test(s) in `tests/test_hot_hand.py` that exercise `_FAIR_SOURCES`/`_valid_triple` fallback behaviour (read the file first — this plan was written without assuming its exact current test names). Add:

```python
def test_fair_sources_prefers_betfair_exchange_closing_odds_when_pinnacle_missing():
    """A 2026/27-style row (no PS* columns at all, since football-data.co.uk
    dropped them) must still get a fair probability from BFEC*, not fall all the
    way through to CustomMax/B365."""
    from src.evaluation.hot_hand import _FAIR_SOURCES, _valid_triple

    row = pd.Series({
        "PSCH": float("nan"), "PSCD": float("nan"), "PSCA": float("nan"),
        "BFECH": 1.72, "BFECD": 3.7, "BFECA": 5.3,
        "CustomMaxH": 1.80, "CustomMaxD": 3.6, "CustomMaxA": 5.0,
        "B365H": 1.78, "B365D": 3.55, "B365A": 5.1,
    })
    chosen = next(cols for cols in _FAIR_SOURCES if _valid_triple(row, cols))
    assert chosen == ("BFECH", "BFECD", "BFECA")
```

(Import `pandas as pd` at the top of the test file if not already imported — check first.)

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/python -m pytest tests/test_hot_hand.py -k betfair -v`
Expected: FAIL — `next()` raises `StopIteration` or picks `CustomMaxH` tuple instead, since `("BFECH", ...)` isn't in `_FAIR_SOURCES` yet.

- [ ] **Step 3: Write minimal implementation**

In `src/evaluation/hot_hand.py`, change:

```python
_FAIR_SOURCES = (("PSCH", "PSCD", "PSCA"), ("CustomMaxH", "CustomMaxD", "CustomMaxA"),
                 ("B365H", "B365D", "B365A"))
```

to:

```python
_FAIR_SOURCES = (("PSCH", "PSCD", "PSCA"), ("BFECH", "BFECD", "BFECA"),
                  ("CustomMaxH", "CustomMaxD", "CustomMaxA"), ("B365H", "B365D", "B365A"))
```

(Pinnacle stays first — older rows that have both should keep using the originally-validated reference; Betfair Exchange only takes over once Pinnacle is actually absent, which is exactly the 2026/27-onward case this plan exists for.)

Also update the module docstring at the top of the file (currently: `"Fair probabilities are vig-stripped from Pinnacle closing odds (PSCH/PSCD/PSCA) where all three are present, else CustomMax{H,D,A}, else B365{H,D,A}..."`) to mention the new middle fallback step, so the docstring keeps matching the code.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/python -m pytest tests/test_hot_hand.py -v`
Expected: all pass, including every pre-existing test in this file (the change only adds a tuple in the middle of a fallback chain — any row that previously matched `PSCH` or fell through to `CustomMax*` behaves identically).

- [ ] **Step 5: Run the full suite**

Run: `.venv/bin/python -m pytest -q`
Expected: all passing.

- [ ] **Step 6: Commit**

```bash
git add src/evaluation/hot_hand.py tests/test_hot_hand.py
git commit -m "hot_hand: fall back to Betfair Exchange closing odds before CustomMax/B365

Same rationale as the loader/CLI changes in this plan: football-data.co.uk
has stopped publishing Pinnacle odds for the current season, and this
diagnostic's fair-probability source would otherwise silently skip straight
to the weaker CustomMax/B365 fallback for every 2026/27-onward row. Pinnacle
stays first in the chain so already-validated rows are unaffected.

Co-Authored-By: Claude Sonnet 5 <noreply@anthropic.com>"
```

---

## Task 4: Push the three commits and verify on `main`

**Files:** none (integration/verification task only).

- [ ] **Step 1:** Confirm which branch you're on and that it's clean: `git status`.
- [ ] **Step 2:** Run the full suite one more time from a clean checkout state: `.venv/bin/python -m pytest -q`. Expected: all passing.
- [ ] **Step 3:** Push to `main`, then fast-forward `dev` to match (this project's established convention as of 2026-12-13 — both branches must stay in sync; see git history around commits `a393cfd`/`34200d6`/`fe24f4b` for the pattern): `git push origin main`, then `git checkout dev && git merge origin/main --ff-only && git push origin dev`.
- [ ] **Step 4:** No further commit here — this task is verification/sync only.

---

## Task 5: Trigger the Evaluate workflow with the new flag and record its output

**Files:**
- No code files — this task produces data (new backtest artifacts) and a recorded observation, not a commit of new logic.

This task cannot be executed by an autonomous worker without GitHub Actions access (`gh auth` was not available in the session that wrote this plan — confirm it's available before starting, or hand this step to the user). It is written out fully so whoever has that access can run it mechanically.

- [ ] **Step 1:** Via `gh workflow run evaluate.yml` (or the GitHub Actions UI's "Run workflow" button, `workflow_dispatch`), trigger two separate runs of `main.py --per-league --threshold 0.0`, each in its own sandbox/branch so their `reports/backtest_bets.csv` outputs don't clobber each other:
  - Run A: current default behaviour — add `--pinnacle-filter` (existing flag, Pinnacle closing odds reference, exactly what `evaluate.yml` already runs today). This is the control.
  - Run B: `--pinnacle-filter-betfair-exchange` (the new flag from Task 2) instead of `--pinnacle-filter`.
- [ ] **Step 2:** Both runs must use the **same walk-forward test-season window** so their bet counts/ROI are directly comparable — don't let the Betfair-Exchange run silently pick up an extra season just because it has more data available; if you want to also measure that effect, do it as an explicit separate Run C, not conflated with the apples-to-apples Run A vs Run B comparison.
- [ ] **Step 3:** Record, for both runs: total bets, ROI, stability (`t-stat`), and the per-league breakdown (same shape as the tables already in `autoresearch/current.md`'s "Pinnacle-confirmation filter" section). Also record each run's bet count **specifically for the 2025/26 and 2026/27 seasons** — the number that matters most here is whether Run B produces materially more bets than Run A in exactly the seasons where Pinnacle data is sparse/absent, since that's the entire point of this change.
- [ ] **Step 4:** No commit in this step — Task 6 is where the results get written into the permanent record.

---

## Task 6: Decide keep/adopt and record the experiment

**Files:**
- Modify: `autoresearch/experiments.md` (append a new `## EXP-<date>-NNN` entry)
- Modify: `autoresearch/current.md` (update the "Pinnacle-confirmation filter" section and the "Active hypotheses" list)

Follow `autoresearch/EVALUATION.md`'s existing decision discipline exactly — this task is a research-record write-up, not a code change, so there are no test steps; the "test" is the evaluation criteria below being checked honestly against Task 5's real numbers.

- [ ] **Step 1:** Using Task 5's recorded numbers, apply the keep/adopt criteria:
  - **Adopt Betfair Exchange as an additional valid reference** (not a replacement — see Background) if Run B's bet count for 2025/26+2026/27 combined is materially higher than Run A's for the same seasons (the entire motivation), **and** Run B's overall ROI doesn't fall by more than `EVALUATION.md`'s existing "+5pp = meaningful regression" bar relative to Run A, **and** Run B's `t-stat` stays at or above the existing significance screen (`|t| > 2`, matching every other filter decision already recorded in `current.md`).
  - **Do not adopt** (record as a rejected/deferred experiment instead) if Run B's ROI or t-stat is meaningfully worse than Run A's, even if the bet count is much higher — a reference that approves more bets but at materially worse quality is not a fix, per the same "huge swing / thin sample reads as noise, more bets at worse quality is not progress" discipline this project already applies to league-selection decisions (e.g. the Belgium/Scotland treatment in `current.md`'s league-selection table).
- [ ] **Step 2:** Write the `EXP-<date>-NNN` entry in `autoresearch/experiments.md` following the existing format in that file (hypothesis, baseline, results table, analysis, decision) — copy the structure of the most recent `EXP-` entry rather than inventing a new one.
- [ ] **Step 3:** Update `autoresearch/current.md`'s "Pinnacle-confirmation filter" section to state plainly which reference(s) the production backtest now uses, and update the "Active hypotheses" list to close out hypothesis 5 (closing-vs-live-odds question) and this plan's own motivating question (archive-gap resolution) with the actual outcome — don't leave a stale "queued" note sitting next to a now-answered question.
- [ ] **Step 4:** If adopted: decide (and record the decision, with reasoning, in the same `current.md` update) whether `evaluate.yml` should switch its default flag from `--pinnacle-filter` to `--pinnacle-filter-betfair-exchange`, keep running both every week for comparison, or something else — this is a judgment call for whoever reviews Task 5's numbers, not something this plan can pre-decide without the real data.
- [ ] **Step 5: Commit**

```bash
git add autoresearch/experiments.md autoresearch/current.md
git commit -m "autoresearch: record Betfair-Exchange-reference backtest experiment and decision

Co-Authored-By: Claude Sonnet 5 <noreply@anthropic.com>"
```

- [ ] **Step 6:** Push and sync `main`/`dev` the same way as Task 4.

---

## Explicitly Out of Scope (follow-on decision points, not tasks)

- **Switching live prediction's confirmation source** (`main.py:_build_prediction_rows`'s hardcoded `row.get("PSH")` etc., `shadow.py:build_prediction_records`'s hardcoded `fixture.get("PSH")` etc.) from Pinnacle to Betfair Exchange. Needs: (a) a live-fetch module (`src/data/betfair_exchange_odds.py`, trivial to write given `_live_odds.py`'s existing generic `fetch_bookmaker_odds`/`attach_bookmaker_odds` — the real work is step (b)), (b) **first** confirming Betfair Exchange odds are actually returned by the current OddsPapi/TheOddsAPI account for every production league, the same way the Bet365 attempt was live-tested and found to silently return nothing (`src/data/bet365_odds.py` docstring) — do not assume coverage, test it exactly that way before writing any wiring code, and (c) its own backtest-validated confirmation margin (not an assumed carryover of `0.015`, which was calibrated against Pinnacle specifically).
- **Renaming every `pinnacle_`-prefixed parameter/variable/CLI-flag** (`pinnacle_confirmation_margin`, `pinnacle_odds_cols`, `pinnacle_confirmed`, `--pinnacle-filter*`, the `report.py` UI's "Pinnacle" button/label, `DEFAULT_PINNACLE_CONFIRMATION_MARGIN`) to a source-neutral name. Purely cosmetic, high blast radius (touches `main.py`, `metrics.py`, `threshold_selector.py`, `shadow.py`, `report.py`, `config.py`), and worth doing only if/when the live-confirmation swap above actually happens and "Pinnacle" stops being an accurate label for what the live filter does. Doing it now, before that decision, risks a large diff for no behavioural benefit.
- **Retiring `data/diagnostics/pinnacle_vig_history.csv` tracking** (`main.py:_run_track_pinnacle_vig`) or adding an equivalent Betfair Exchange vig tracker. That tool answers a different, still-open question (how live-fetched Pinnacle odds drift as kickoff approaches, vs. the archived closing line) that this plan doesn't touch.

## Self-Review

**Spec coverage:** Background's two numbered problems are both addressed — #2 (backtest evidence base) by Tasks 1-2-5-6; #1 (live confirmation) is explicitly deferred with reasoning, as the user asked for a plan on "getting off football-data Pinnacle" which — per Background — is accurately scoped to the backtest/archive side, not live betting mechanics.

**Placeholder scan:** every step has literal code or an exact command; Task 5/6 have no code because they are data-collection/record-keeping tasks by nature, and are written as literal procedures rather than vague instructions.

**Type consistency:** `pinnacle_odds_cols` stays a plain `tuple[str, str, str]` everywhere (Task 2 produces the same type `metrics.py`/`threshold_selector.py` already consume); `_FAIR_SOURCES` stays a tuple of 3-tuples of column-name strings (Task 3 matches the existing shape exactly).
