from pathlib import Path

import pandas as pd

from src.config import LEAGUE_NAMES

RAW_DIR = Path("data/raw")
# Finished-season archive committed to the repo (data/historical/<league>/<season>.csv);
# see src.data.download for why it's split out from RAW_DIR.
HISTORICAL_DIR = Path("data/historical")

REQUIRED_COLS = ["Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG", "FTR", "B365H", "B365D", "B365A"]
_OPTIONAL_COLS = ["PSH", "PSD", "PSA", "PSCH", "PSCD", "PSCA", "HST", "AST"]  # Pinnacle opening/closing odds + shots on target

# All non-Betfair bookmaker columns used for CustomMax computation (BFE* excluded)
_BK_COLS_H = ["B365H", "BFDH", "BMGMH", "BVH", "BWH", "CLH", "LBH", "PSH", "WHH", "VCH", "SJH", "IWH", "GBH", "SBH"]
_BK_COLS_D = ["B365D", "BFDD", "BMGMD", "BVD", "BWD", "CLD", "LBD", "PSD", "WHD", "VCD", "SJD", "IWD", "GBD", "SBD"]
_BK_COLS_A = ["B365A", "BFDA", "BMGMA", "BVA", "BWA", "CLA", "LBA", "PSA", "WHA", "VCA", "SJA", "IWA", "GBA", "SBA"]

_LEAGUE_MAP = {code: name.lower() for code, name in LEAGUE_NAMES.items()}
_FIXTURE_ODDS_COLS = ["B365H", "B365D", "B365A"]
_FIXTURE_PINNACLE_COLS = ["PSH", "PSD", "PSA"]

# Column → readable bookmaker name (BFE* excluded throughout)
_BK_COL_TO_NAME: dict[str, str] = {}
for _suffix, _name in [
    ("B365", "Bet365"), ("BFD", "Betfair"), ("BMGM", "BetMGM"), ("BV", "Bwin"),
    ("BW", "Betway"), ("CL", "Coral"), ("LB", "Ladbrokes"), ("PS", "Pinnacle"),
    ("WH", "Wm Hill"), ("VC", "VC Bet"), ("SJ", "Stan James"),
    ("IW", "Interwetten"), ("GB", "Gamebookers"), ("SB", "Sportingbet"),
]:
    _BK_COL_TO_NAME[f"{_suffix}H"] = _name
    _BK_COL_TO_NAME[f"{_suffix}D"] = _name
    _BK_COL_TO_NAME[f"{_suffix}A"] = _name


def _parse_dates(series: pd.Series) -> pd.Series:
    """Parse a football-data.co.uk Date column without pandas' per-row dateutil fallback.

    Source files use `DD/MM/YY` in older seasons and `DD/MM/YYYY` in newer ones, but
    each file/column is internally consistent. Passing dayfirst=True with no explicit
    format makes pandas fall back to parsing every value individually via dateutil
    (slow, and emits a UserWarning) even when the column is uniform. Picking the format
    from the first non-null value keeps parsing fast and silent.
    """
    first_valid = series.dropna().astype(str).iloc[:1]
    if first_valid.empty:
        return pd.to_datetime(series, dayfirst=True, errors="coerce")
    fmt = "%d/%m/%Y" if len(first_valid.iloc[0]) > 8 else "%d/%m/%y"
    parsed = pd.to_datetime(series, format=fmt, errors="coerce")
    # Fall back for any rows that didn't match the inferred format (rare/malformed rows).
    unparsed = parsed.isna() & series.notna()
    if unparsed.any():
        parsed.loc[unparsed] = pd.to_datetime(series[unparsed], dayfirst=True, errors="coerce")
    return parsed


def _parse_filename(path: Path) -> tuple[str, str]:
    # filename like E0_2324.csv → league=E0, season=2324
    stem = path.stem  # "E0_2324"
    parts = stem.split("_", 1)
    return parts[0], parts[1]


def _iter_season_files() -> list[tuple[Path, str, str]]:
    """Return (path, league, season) for every tracked season file, one per
    (league, season).

    Finished seasons live under data/historical/<league>/<season>.csv (committed,
    immutable); the current and previous season are instead refreshed at runtime
    into data/raw/<league>_<season>.csv by update_current_season(). A season gets
    archived into data/historical (see archive_finished_seasons()) without its
    data/raw file necessarily being deleted first, so a raw file can still be
    sitting on disk for a season that historical now also has -- in that case
    historical is authoritative (committed, immutable) and the raw file must be
    skipped, not appended: both sources were otherwise concatenated unconditionally,
    silently doubling every row of any season present in both (confirmed locally:
    132 duplicated (league, season) keys, ~48% of all loaded rows).
    """
    files = [
        (path, league_dir.name, path.stem)
        for league_dir in sorted(p for p in HISTORICAL_DIR.glob("*") if p.is_dir())
        for path in sorted(league_dir.glob("*.csv"))
    ]
    historical_keys = {(league, season) for _, league, season in files}
    for path in sorted(RAW_DIR.glob("*.csv")):
        if path.stem == "fixtures":
            continue
        league, season = _parse_filename(path)
        if (league, season) in historical_keys:
            continue
        files.append((path, league, season))
    return files


def _load_file(path: Path, league: str, season: str) -> pd.DataFrame | None:
    try:
        df = pd.read_csv(path, encoding="latin-1", low_memory=False)
    except Exception:
        return None
    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        return None
    optional_present = [c for c in _OPTIONAL_COLS if c in df.columns]

    # Compute CustomMax{H/D/A}: best available non-BFE odds per row
    custom_parts = {}
    for bk_cols, custom_col in [
        (_BK_COLS_H, "CustomMaxH"),
        (_BK_COLS_D, "CustomMaxD"),
        (_BK_COLS_A, "CustomMaxA"),
    ]:
        avail = [c for c in bk_cols if c in df.columns]
        if avail:
            custom_parts[custom_col] = df[avail].apply(pd.to_numeric, errors="coerce").max(axis=1)
        else:
            custom_parts[custom_col] = float("nan")

    custom_df = pd.DataFrame(custom_parts, index=df.index)
    custom_cols = list(custom_parts.keys())
    df = pd.concat([df[REQUIRED_COLS + optional_present], custom_df], axis=1)
    for c in _OPTIONAL_COLS:
        if c not in df.columns:
            df[c] = float("nan")
    df = df.dropna(subset=["FTR", "FTHG", "FTAG", "B365H", "B365D", "B365A"])
    df = df[df["FTR"].isin(["H", "D", "A"])]
    df["league"] = league
    df["season"] = season
    df["Date"] = _parse_dates(df["Date"])
    df = df.dropna(subset=["Date"])
    return df


def load_fixtures(now: pd.Timestamp | None = None) -> pd.DataFrame:
    """Load upcoming fixtures from data/raw/fixtures.csv, filtered to tracked leagues
    and to today-or-later (football-data.co.uk's "upcoming fixtures" file isn't
    pruned the moment a match kicks off, so without this a fixture from earlier this
    matchweek can still be sitting in the file after it's already been played --
    harmless for the odds columns football-data.co.uk itself ships in the file, but
    live bookmaker odds genuinely can't be fetched for a match already in play/over,
    which silently zeroed out those fixtures downstream (no Pinnacle confirmation ->
    no value bet, regardless of model edge). `now` is injectable for tests; real
    callers always use the actual current time.
    """
    if now is None:
        now = pd.Timestamp.now()
    today = pd.Timestamp(now).normalize()

    path = RAW_DIR / "fixtures.csv"
    if not path.exists():
        raise FileNotFoundError(
            "fixtures.csv not found — run with --predict to download it first"
        )
    df = pd.read_csv(path, encoding="utf-8-sig", low_memory=False)
    df = df[df["Div"].isin(_LEAGUE_MAP)].copy()
    missing_odds = [c for c in _FIXTURE_ODDS_COLS if c not in df.columns]
    if missing_odds:
        raise ValueError(f"fixtures.csv missing columns: {missing_odds}")
    df["Date"] = _parse_dates(df["Date"])
    df = df.dropna(subset=["Date", "HomeTeam", "AwayTeam"] + _FIXTURE_ODDS_COLS)
    past = df["Date"] < today
    if past.any():
        print(f"Dropping {past.sum()} fixture(s) already on/before today ({today.date()}) "
              "from fixtures.csv")
    df = df[~past]
    for col in _FIXTURE_ODDS_COLS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=_FIXTURE_ODDS_COLS)
    df["league"] = df["Div"]  # use league code matching training data format (E0, D1, etc.)
    # Include pre-match Pinnacle odds when available (null-safe: filter skipped when absent)
    for c in _FIXTURE_PINNACLE_COLS:
        if c not in df.columns:
            df[c] = float("nan")

    # Compute CustomMax{H/D/A} and which bookmaker offers that best price
    custom_parts: dict[str, pd.Series] = {}
    for bk_cols, val_col, bk_col in [
        (_BK_COLS_H, "CustomMaxH", "CustomMaxBkH"),
        (_BK_COLS_D, "CustomMaxD", "CustomMaxBkD"),
        (_BK_COLS_A, "CustomMaxA", "CustomMaxBkA"),
    ]:
        avail = [c for c in bk_cols if c in df.columns]
        if avail:
            numeric = df[avail].apply(pd.to_numeric, errors="coerce")
            custom_parts[val_col] = numeric.max(axis=1)
            custom_parts[bk_col] = numeric.idxmax(axis=1).map(_BK_COL_TO_NAME).fillna("")
        else:
            custom_parts[val_col] = float("nan")
            custom_parts[bk_col] = ""

    custom_df = pd.DataFrame(custom_parts, index=df.index)
    keep_cols = ["Date", "HomeTeam", "AwayTeam", "league", "Div"] + _FIXTURE_ODDS_COLS + _FIXTURE_PINNACLE_COLS
    return pd.concat([df[keep_cols], custom_df], axis=1).reset_index(drop=True)


def load_all_data() -> pd.DataFrame:
    frames = []
    for path, league, season in _iter_season_files():
        df = _load_file(path, league, season)
        if df is not None and len(df) > 0:
            frames.append(df)
    if not frames:
        return pd.DataFrame(columns=REQUIRED_COLS + ["league", "season"])
    combined = pd.concat(frames, ignore_index=True)
    combined = combined.sort_values("Date").reset_index(drop=True)
    return combined
