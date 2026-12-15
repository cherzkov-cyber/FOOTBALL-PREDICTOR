import streamlit as st
import pandas as pd
import numpy as np
import math
import re
import requests
from datetime import datetime
from io import StringIO

st.set_page_config(
    page_title="RESAM FOOTY",
    page_icon="⚽",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# ---------------- SportyBet Mobile Styling ----------------
st.markdown("""
<style>
    .block-container { padding-top: 0.5rem; padding-bottom: 5rem; max-width: 500px; margin: auto; }

    .stApp {
        background: #0a0e14;
        color: #f1f5f9;
        font-family: "Times New Roman", Times, serif;
    }
    h1, h2, h3, h4, h5, h6, p, div, span, label, button, select, input {
        font-family: "Times New Roman", Times, serif !important;
    }

    .sb-header {
        background: #131a24;
        padding: 10px 14px;
        border-bottom: 1px solid #1f2a37;
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin: -1rem -1rem 10px -1rem;
        border-radius: 0 0 10px 10px;
    }
    .sb-logo { font-size: 1.25rem; font-weight: 800; color: #00b74a; letter-spacing: -0.5px; }
    .sb-balance { font-size: 0.75rem; color: #8b98a8; background: #1f2a37; padding: 3px 8px; border-radius: 12px; }

    .sb-pill {
        display: inline-block;
        background: #1f2a37;
        color: #cbd5e1;
        padding: 5px 12px;
        border-radius: 20px;
        font-size: 0.72rem;
        font-weight: 600;
        margin-right: 6px;
        margin-bottom: 8px;
    }
    .sb-pill.active { background: #00b74a; color: #000; }

    .sb-league {
        background: #131a24;
        padding: 8px 12px;
        border-radius: 8px 8px 0 0;
        border: 1px solid #1f2a37;
        border-bottom: none;
        font-size: 0.82rem;
        font-weight: 700;
        color: #00b74a;
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-top: 8px;
    }
    .sb-league-meta { font-size: 0.68rem; color: #8b98a8; font-weight: 400; }

    .sb-match {
        background: #131a24;
        border: 1px solid #1f2a37;
        border-top: none;
        padding: 10px 12px;
        margin-bottom: 0;
    }
    .sb-match:last-child { border-radius: 0 0 8px 8px; margin-bottom: 10px; }

    .sb-teams { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
    .sb-team { font-size: 0.82rem; font-weight: 700; color: #f1f5f9; width: 42%; }
    .sb-team.away { text-align: right; }
    .sb-time { font-size: 0.7rem; color: #8b98a8; text-align: center; width: 16%; }
    .sb-score { font-size: 1rem; font-weight: 800; color: #00b74a; text-align: center; width: 20%; }
    .sb-live-dot {
        display: inline-block; width: 8px; height: 8px; background: #ef4444;
        border-radius: 50%; margin-right: 4px; animation: pulse 1.5s infinite;
    }
    @keyframes pulse { 0% { opacity: 1; } 50% { opacity: 0.3; } 100% { opacity: 1; } }

    .sb-odds-row { display: flex; gap: 5px; margin-top: 6px; }
    .sb-odds {
        flex: 1;
        background: #1f2a37;
        border: 1px solid #2d3a4a;
        border-radius: 6px;
        padding: 6px 2px;
        text-align: center;
        font-size: 0.72rem;
        font-weight: 700;
        color: #f1f5f9;
    }
    .sb-odds span { display: block; font-size: 0.6rem; color: #8b98a8; font-weight: 400; margin-bottom: 1px; }
    .sb-odds.value { border-color: #00b74a; background: #0d2818; color: #4ade80; }

    .sb-meta { font-size: 0.65rem; color: #8b98a8; margin-top: 5px; line-height: 1.4; }
    .sb-badge {
        display: inline-block;
        background: #1f2a37;
        padding: 2px 6px;
        border-radius: 4px;
        font-size: 0.62rem;
        margin-right: 4px;
        color: #cbd5e1;
    }
    .sb-bottom-nav {
        position: fixed; bottom: 0; left: 0; right: 0;
        background: #131a24; border-top: 1px solid #1f2a37;
        display: flex; justify-content: space-around;
        padding: 6px 0; z-index: 999;
        max-width: 500px; margin: auto;
    }
    .sb-nav-item { text-align: center; font-size: 0.62rem; color: #8b98a8; }
    .sb-nav-item.active { color: #00b74a; font-weight: 700; }
    .sb-nav-icon { font-size: 1.05rem; display: block; }

    section[data-testid="stSidebar"] { display: none; }
    #MainMenu, footer, header { visibility: hidden; }
</style>
""", unsafe_allow_html=True)

# ---------------- Configuration ----------------
BASE_URL = "https://api.football-data.org/v4"
APIFY_ACTOR = "complex_intricate_networks~google-news-sports-scraper"
DIXON_COLES_RHO = -0.13
TSDB_BASE = "https://www.thesportsdb.com/api/v1/json/123"
TSDB_EPL_ID = "4328"
FIXTURES_UK_URL = "https://www.football-data.co.uk/fixtures.csv"

# Embedded fallbacks so app works immediately after pasting
DEFAULT_FOOTBALL_TOKEN = ""
DEFAULT_APIFY_TOKEN = ""

UK_LEAGUE_CODES = {
    "Premier League (England)": "E0",
    "La Liga (Spain)": "SP1",
    "Bundesliga (Germany)": "D1",
    "Serie A (Italy)": "I1",
    "Eredivisie (Netherlands)": "N1",
    "Ligue 1 (France)": "F1",
}

ALL_ODDS_COLS = [
    "B365H", "B365D", "B365A", "B365>2.5", "B365<2.5", "B365BTTS",
    "PSH", "PSD", "PSA", "PS>2.5", "PS<2.5", "PSBTTS",
    "BFH", "BFD", "BFA", "WHH", "WHD", "WHA",
    "AvgH", "AvgD", "AvgA", "Avg>2.5", "Avg<2.5", "AvgBTTS",
    "MaxH", "MaxD", "MaxA", "Max>2.5", "Max<2.5", "MaxBTTS",
]


def get_secret(name: str, default: str = "") -> str:
    try:
        val = str(st.secrets.get(name, "")).strip()
        return val if val else default
    except Exception:
        return default


TOKEN = get_secret("FOOTBALL_DATA_TOKEN", DEFAULT_FOOTBALL_TOKEN)
APIFY_TOKEN = get_secret("APIFY_TOKEN", DEFAULT_APIFY_TOKEN)

API_COMPETITIONS = {
    "Premier League (England)": "PL",
    "La Liga (Spain)": "PD",
    "Bundesliga (Germany)": "BL1",
    "Serie A (Italy)": "SA",
    "Eredivisie (Netherlands)": "DED",
    "Ligue 1 (France)": "FL1",
    "UEFA Champions League": "CL",
}

CSV_COMPETITIONS = {
    "UEFA Europa League": [
        "https://raw.githubusercontent.com/oladeeayo/open-matchday/master/data/UEFA_1_europa-league/results_2627.csv",
        "https://raw.githubusercontent.com/oladeeayo/open-matchday/master/data/UEFA_2_europa-league/results_2627.csv",
    ],
    "UEFA Conference League": [
        "https://raw.githubusercontent.com/oladeeayo/open-matchday/master/data/UEFA_1_conference-league/results_2627.csv",
        "https://raw.githubusercontent.com/oladeeayo/open-matchday/master/data/UEFA_3_conference-league/results_2627.csv",
    ],
}

ALL_LEAGUES = list(UK_LEAGUE_CODES.keys()) + ["UEFA Champions League"] + list(CSV_COMPETITIONS.keys())

TEAM_ALIASES = {
    "man city": "manchester city", "man united": "manchester united", "man utd": "manchester united",
    "spurs": "tottenham hotspur", "tottenham": "tottenham hotspur", "newcastle": "newcastle united",
    "brighton": "brighton & hove albion", "nott'm forest": "nottingham forest", "nottm forest": "nottingham forest",
    "wolves": "wolverhampton wanderers", "west ham": "west ham united", "leeds": "leeds united",
    "bournemouth": "afc bournemouth", "sheffield utd": "sheffield united", "hull": "hull city",
    "ipswich": "ipswich town", "coventry": "coventry city",
}


def norm_team(name: str) -> str:
    s = str(name or "").lower().strip()
    s = s.replace("&", "and")
    s = re.sub(r"\bfc\b|\bafc\b|\bclub\b", "", s)
    s = re.sub(r"[^a-z0-9\s]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return TEAM_ALIASES.get(s, s)


# ---------------- TheSportsDB Logos ----------------
@st.cache_data(ttl=86400, show_spinner=False)
def get_team_logo(team_name: str) -> str:
    clean = str(team_name).split("(")[0].strip()
    if not clean:
        return ""
    try:
        url = f"{TSDB_BASE}/searchteams.php?t={requests.utils.quote(clean)}"
        r = requests.get(url, timeout=8)
        if r.status_code == 200:
            teams = r.json().get("teams")
            if teams:
                return teams[0].get("strTeamBadge") or teams[0].get("strTeamLogo") or ""
    except Exception:
        pass
    return ""


# ---------------- Apify Sentiment ----------------
@st.cache_data(ttl=1800, show_spinner=False)
def fetch_team_sentiment(team_name: str, apify_token: str):
    if not apify_token:
        return 0.0, "Neutral"
    url = f"https://api.apify.com/v2/acts/{APIFY_ACTOR}/run-sync-get-dataset-items?token={apify_token}"
    payload = {"keywords": [team_name], "sentiment": True}
    try:
        r = requests.post(url, json=payload, timeout=60)
        if r.status_code not in (200, 201):
            return 0.0, "Neutral"
        articles = r.json()
    except Exception:
        return 0.0, "Neutral"
    if not isinstance(articles, list) or not articles:
        return 0.0, "Neutral"
    scores = []
    for art in articles:
        if not isinstance(art, dict):
            continue
        score = art.get("sentimentScore")
        if score is None:
            continue
        try:
            s = float(score)
            if 1.0 <= s <= 5.0:
                s = (s - 3.0) / 2.0
            scores.append(max(-1.0, min(1.0, s)))
        except Exception:
            continue
    if not scores:
        return 0.0, "Neutral"
    avg_score = float(sum(scores) / len(scores))
    label = "Positive" if avg_score > 0.2 else ("Negative" if avg_score < -0.2 else "Neutral")
    return avg_score, label


# ---------------- Data Loaders ----------------
@st.cache_data(ttl=3600, show_spinner=False)
def fetch_uk_league_data(league_code: str):
    urls = [
        f"https://www.football-data.co.uk/mmz4281/2627/{league_code}.csv",
        f"https://www.football-data.co.uk/mmz4281/2526/{league_code}.csv",
    ]
    frames = []
    for idx, url in enumerate(urls):
        try:
            r = requests.get(url, timeout=15)
            if r.status_code == 200 and len(r.content) > 100:
                df = pd.read_csv(StringIO(r.text), encoding="latin1", on_bad_lines="skip")
                if "HomeTeam" in df.columns and "AwayTeam" in df.columns:
                    df["SeasonRank"] = idx
                    frames.append(df)
        except Exception:
            continue
    try:
        rf = requests.get(FIXTURES_UK_URL, timeout=15)
        if rf.status_code == 200 and len(rf.content) > 100:
            fdf = pd.read_csv(StringIO(rf.text), encoding="latin1", on_bad_lines="skip")
            if "Div" in fdf.columns:
                fdf = fdf[fdf["Div"].astype(str).str.upper() == league_code.upper()].copy()
                if not fdf.empty:
                    fdf["SeasonRank"] = 0
                    frames.append(fdf)
    except Exception:
        pass
    if not frames:
        return pd.DataFrame(), pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df["HomeTeam"] = df["HomeTeam"].astype(str).str.strip()
    df["AwayTeam"] = df["AwayTeam"].astype(str).str.strip()
    if "Date" in df.columns:
        d = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce")
        t = df["Time"].astype(str).str.strip() if "Time" in df.columns else "15:00"
        df["Kickoff"] = d.dt.strftime("%Y-%m-%d") + " " + t
    else:
        df["Kickoff"] = "TBA"
    for c in ["FTHG", "FTAG", "HST", "AST", "HS", "AS"] + ALL_ODDS_COLS:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    if "FTR" not in df.columns:
        df["FTR"] = ""
    df["FTR"] = df["FTR"].astype(str).str.upper()
    has_score = df["FTHG"].notna() & df["FTAG"].notna() if {"FTHG", "FTAG"}.issubset(df.columns) else False
    df["IsFinished"] = (df["FTR"].isin(["H", "D", "A"]) & has_score) if isinstance(has_score, pd.Series) else False
    if "SeasonRank" in df.columns:
        df = df.sort_values(["SeasonRank", "Kickoff"], ascending=[True, True]).reset_index(drop=True)
    history = df[df["IsFinished"]].copy()
    upcoming = df[~df["IsFinished"]].copy()
    if not upcoming.empty:
        upcoming = upcoming.drop_duplicates(subset=["HomeTeam", "AwayTeam", "Kickoff"])
    return history, upcoming


@st.cache_data(ttl=30, show_spinner=False)
def fetch_live_matches(code: str, token: str):
    if not token:
        return pd.DataFrame()
    headers = {"X-Auth-Token": token}
    try:
        r = requests.get(
            f"{BASE_URL}/competitions/{code}/matches",
            headers=headers,
            params={"status": "IN_PLAY,PAUSED"},
            timeout=15,
        )
        if r.status_code != 200:
            return pd.DataFrame()
        data = r.json()
    except Exception:
        return pd.DataFrame()
    rows = []
    for m in data.get("matches", []):
        home = m.get("homeTeam", {}) or {}
        away = m.get("awayTeam", {}) or {}
        score = m.get("score", {}).get("fullTime", {}) or {}
        rows.append({
            "Home": home.get("name", ""),
            "Away": away.get("name", ""),
            "HomeLogo": home.get("crest", ""),
            "AwayLogo": away.get("crest", ""),
            "Score": f"{score.get('home', 0)} - {score.get('away', 0)}",
            "Status": m.get("status", ""),
            "Minute": m.get("minute", ""),
        })
    return pd.DataFrame(rows)


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_api_matches(code: str, token: str):
    if not token:
        return pd.DataFrame(), pd.DataFrame()
    headers = {"X-Auth-Token": token}
    try:
        r = requests.get(f"{BASE_URL}/competitions/{code}/matches", headers=headers, timeout=20)
        if r.status_code == 403:
            st.error("Invalid API token or competition not included in your plan.")
            return pd.DataFrame(), pd.DataFrame()
        r.raise_for_status()
        data = r.json()
    except Exception as e:
        st.error(f"API error: {e}")
        return pd.DataFrame(), pd.DataFrame()
    rows = []
    for m in data.get("matches", []):
        utc_date = m.get("utcDate", "")
        try:
            dt = datetime.fromisoformat(utc_date.replace("Z", "+00:00"))
            kickoff = dt.strftime("%Y-%m-%d %H:%M")
        except Exception:
            kickoff = utc_date
        home = m.get("homeTeam", {}) or {}
        away = m.get("awayTeam", {}) or {}
        score = m.get("score", {}).get("fullTime", {}) or {}
        status = m.get("status", "")
        finished = status == "FINISHED"
        rows.append({
            "HomeTeam": home.get("name", "Unknown"),
            "AwayTeam": away.get("name", "Unknown"),
            "HomeLogo": home.get("crest", ""),
            "AwayLogo": away.get("crest", ""),
            "Kickoff": kickoff,
            "Status": status,
            "FTHG": score.get("home") if finished else np.nan,
            "FTAG": score.get("away") if finished else np.nan,
            "IsFinished": finished,
        })
    df = pd.DataFrame(rows)
    if df.empty:
        return df, df
    history = df[df["IsFinished"] & df["FTHG"].notna() & df["FTAG"].notna()].copy()
    upcoming = df[~df["IsFinished"]].copy()
    history["FTHG"] = pd.to_numeric(history["FTHG"], errors="coerce")
    history["FTAG"] = pd.to_numeric(history["FTAG"], errors="coerce")
    history = history.dropna(subset=["FTHG", "FTAG"])
    if not history.empty:
        history = history.sort_values("Kickoff").reset_index(drop=True)
    if not upcoming.empty:
        upcoming = upcoming.sort_values("Kickoff").reset_index(drop=True)
    return history, upcoming


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_open_matchday_csv(urls):
    if isinstance(urls, str):
        urls = [urls]

    def _get_text(candidates):
        for u in candidates:
            try:
                r = requests.get(u, timeout=15)
                if r.status_code == 200 and len(r.content) > 50:
                    return r.text
            except Exception:
                continue
        return None

    results_text = _get_text(urls)
    fixture_candidates = []
    for u in urls:
        fixture_candidates.extend([
            u.replace("results_2627.csv", "fixtures_2627.csv"),
            u.replace("results_2627.csv", "fixtures.csv"),
        ])
    fixtures_text = _get_text(fixture_candidates)

    def _parse_csv(text, default_upcoming=False):
        if not text:
            return pd.DataFrame()
        try:
            first_line = text.splitlines()[0].lower()
            has_header = ("home" in first_line and "away" in first_line) or ("hometeam" in first_line)
            if has_header:
                df = pd.read_csv(StringIO(text), on_bad_lines="skip")
                df = df.rename(columns={
                    "home": "HomeTeam", "HomeTeam": "HomeTeam",
                    "away": "AwayTeam", "AwayTeam": "AwayTeam",
                    "ft_home": "FTHG", "FTHG": "FTHG",
                    "ft_away": "FTAG", "FTAG": "FTAG",
                    "ft_result": "FTR", "FTR": "FTR",
                    "home_target": "HST", "away_target": "AST",
                    "date": "MatchDate", "time": "MatchTime",
                })
                if "MatchDate" in df.columns and "MatchTime" in df.columns:
                    df["Kickoff"] = (df["MatchDate"].astype(str).str.strip() + " " + df["MatchTime"].astype(str).str.strip()).str.strip()
                else:
                    df["Kickoff"] = "TBA"
            else:
                df = pd.read_csv(StringIO(text), header=None, on_bad_lines="skip")
                cols = [
                    "Day", "Month", "Year", "Time", "HomeTeam", "AwayTeam",
                    "FTHG", "FTAG", "FTR", "HTHG", "HTAG", "HTR",
                    "HS", "AS", "HST", "AST", "HC", "AC", "HF", "AF", "HY", "AY", "HR", "AR"
                ]
                if len(df.columns) <= len(cols):
                    df.columns = cols[:len(df.columns)]
                else:
                    df.columns = cols + [f"Extra{i}" for i in range(len(df.columns) - len(cols))]

                def make_date(row):
                    try:
                        day, month, year = int(row["Day"]), int(row["Month"]), int(row["Year"])
                        if year < 100:
                            year += 2000
                        return f"{year:04d}-{month:02d}-{day:02d} {str(row.get('Time', '00:00')).strip()}"
                    except Exception:
                        return "TBA"

                df["Kickoff"] = df.apply(make_date, axis=1)
        except Exception:
            return pd.DataFrame()

        if df.empty:
            return df
        df["HomeTeam"] = df.get("HomeTeam", "").astype(str).str.strip()
        df["AwayTeam"] = df.get("AwayTeam", "").astype(str).str.strip()
        df = df[(df["HomeTeam"] != "") & (df["AwayTeam"] != "") & (df["HomeTeam"] != "nan") & (df["AwayTeam"] != "nan")]
        if "FTR" not in df.columns:
            df["FTR"] = ""
        df["FTR"] = df["FTR"].astype(str).str.strip().str.upper()
        df["FTHG"] = pd.to_numeric(df.get("FTHG"), errors="coerce")
        df["FTAG"] = pd.to_numeric(df.get("FTAG"), errors="coerce")
        for c in ["HST", "AST", "HS", "AS"]:
            if c in df.columns:
                df[c] = pd.to_numeric(df[c], errors="coerce")
        if default_upcoming:
            df["IsFinished"] = False
        else:
            has_score = df["FTHG"].notna() & df["FTAG"].notna()
            has_res = df["FTR"].isin(["H", "D", "A"])
            kickoff_dt = pd.to_datetime(df["Kickoff"], errors="coerce")
            future = kickoff_dt > pd.Timestamp.now()
            df["IsFinished"] = (has_score & has_res) & (~future)
        return df

    hist_df = _parse_csv(results_text, default_upcoming=False)
    fix_df = _parse_csv(fixtures_text, default_upcoming=True)
    history = hist_df[hist_df["IsFinished"]].copy() if not hist_df.empty else pd.DataFrame()
    upc_from_results = hist_df[~hist_df["IsFinished"]].copy() if not hist_df.empty else pd.DataFrame()
    upcoming = pd.concat([upc_from_results, fix_df], ignore_index=True) if not fix_df.empty else upc_from_results
    if not upcoming.empty:
        upcoming = upcoming.drop_duplicates(subset=["HomeTeam", "AwayTeam", "Kickoff"]).sort_values("Kickoff").reset_index(drop=True)
    if not history.empty:
        history = history.sort_values("Kickoff").reset_index(drop=True)
    return history, upcoming


# ---------------- Sharp De-vig + Value Logic ----------------
def devig_power(odds_list):
    valid = [o for o in odds_list if o and o > 1.01]
    if len(valid) != len(odds_list):
        return [1.0 / len(odds_list)] * len(odds_list), 0.0
    implied = [1.0 / o for o in odds_list]
    s = sum(implied)
    overround = (s - 1.0) * 100.0
    if s <= 1.0001:
        return [p / s for p in implied], overround
    lo, hi = 0.01, 1.0
    for _ in range(40):
        mid = (lo + hi) / 2.0
        if sum(p ** mid for p in implied) > 1.0:
            lo = mid
        else:
            hi = mid
    k = (lo + hi) / 2.0
    fair = [p ** k for p in implied]
    fs = sum(fair)
    if fs > 0:
        fair = [f / fs for f in fair]
    return fair, overround


def calculate_value(model_prob: float, decimal_odds: float, fair_prob: float = None):
    if not decimal_odds or pd.isna(decimal_odds) or decimal_odds <= 1.01:
        return None
    implied = 1.0 / decimal_odds
    ev = (model_prob * decimal_odds) - 1.0
    kelly = ((model_prob * decimal_odds) - 1.0) / (decimal_odds - 1.0) if decimal_odds > 1 else 0.0
    return {
        "implied_prob": implied,
        "fair_prob": fair_prob if fair_prob is not None else implied,
        "ev_pct": ev * 100.0,
        "quarter_kelly_pct": max(kelly * 0.25 * 100.0, 0.0),
    }


# ---------------- Model ----------------
def compute_strengths(df: pd.DataFrame):
    if df.empty:
        return {}, 1.4, 1.1
    df = df.reset_index(drop=True)
    n = len(df)
    weights = np.linspace(0.5, 1.5, n) if n > 1 else np.array([1.0])
    home_avg = float(np.average(df["FTHG"].values, weights=weights)) or 1.4
    away_avg = float(np.average(df["FTAG"].values, weights=weights)) or 1.1

    has_shots = "HST" in df.columns and "AST" in df.columns
    if has_shots:
        df_shots = df.dropna(subset=["HST", "AST"])
        if not df_shots.empty:
            ws = df_shots["season_weight"].values if "season_weight" in df_shots.columns else np.ones(len(df_shots))
            avg_hst = float(np.average(df_shots["HST"].values, weights=ws))
            avg_ast = float(np.average(df_shots["AST"].values, weights=ws))
        else:
            has_shots = False

    teams = sorted(set(df["HomeTeam"]).union(set(df["AwayTeam"])))
    stats = {}
    for team in teams:
        hg = df[df["HomeTeam"] == team]
        ag = df[df["AwayTeam"] == team]
        wh = weights[:len(hg)] if len(hg) > 0 else np.array([1.0])
        wa = weights[:len(ag)] if len(ag) > 0 else np.array([1.0])
        prior = 4.0
        att_h_g = ((np.sum(hg["FTHG"].values * wh) + prior * home_avg) / (wh.sum() + prior)) / home_avg
        def_h_g = ((np.sum(hg["FTAG"].values * wh) + prior * away_avg) / (wh.sum() + prior)) / away_avg
        att_a_g = ((np.sum(ag["FTAG"].values * wa) + prior * away_avg) / (wa.sum() + prior)) / away_avg
        def_a_g = ((np.sum(ag["FTHG"].values * wa) + prior * home_avg) / (wa.sum() + prior)) / home_avg

        if has_shots and avg_hst > 0 and avg_ast > 0:
            hg_s = hg.dropna(subset=["HST", "AST"])
            ag_s = ag.dropna(subset=["HST", "AST"])
            if len(hg_s) > 0:
                whs = weights[:len(hg_s)]
                att_h_s = ((np.sum(hg_s["HST"].values * whs) + prior * avg_hst) / (whs.sum() + prior)) / avg_hst
                def_h_s = ((np.sum(hg_s["AST"].values * whs) + prior * avg_ast) / (whs.sum() + prior)) / avg_ast
            else:
                att_h_s, def_h_s = att_h_g, def_h_g
            if len(ag_s) > 0:
                was = weights[:len(ag_s)]
                att_a_s = ((np.sum(ag_s["AST"].values * was) + prior * avg_ast) / (was.sum() + prior)) / avg_ast
                def_a_s = ((np.sum(ag_s["HST"].values * was) + prior * avg_hst) / (was.sum() + prior)) / avg_hst
            else:
                att_a_s, def_a_s = att_a_g, def_a_g
            att_h = 0.70 * att_h_g + 0.30 * att_h_s
            def_h = 0.70 * def_h_g + 0.30 * def_h_s
            att_a = 0.70 * att_a_g + 0.30 * att_a_s
            def_a = 0.70 * def_a_g + 0.30 * def_a_s
        else:
            att_h, def_h, att_a, def_a = att_h_g, def_h_g, att_a_g, def_a_g

        team_matches = df[(df["HomeTeam"] == team) | (df["AwayTeam"] == team)].tail(5)
        if len(team_matches) >= 3:
            gf, ga = [], []
            for _, r in team_matches.iterrows():
                if r["HomeTeam"] == team:
                    gf.append(r["FTHG"])
                    ga.append(r["FTAG"])
                else:
                    gf.append(r["FTAG"])
                    ga.append(r["FTHG"])
            mom_att = np.clip((np.mean(gf) + 0.5) / (home_avg + 0.5), 0.90, 1.10)
            mom_def = np.clip((np.mean(ga) + 0.5) / (away_avg + 0.5), 0.90, 1.10)
        else:
            mom_att, mom_def = 1.0, 1.0

        stats[team] = {
            "att_h": float(np.clip(att_h, 0.35, 2.5)),
            "def_h": float(np.clip(def_h, 0.35, 2.5)),
            "att_a": float(np.clip(att_a, 0.35, 2.5)),
            "def_a": float(np.clip(def_a, 0.35, 2.5)),
            "mom_att": float(mom_att),
            "mom_def": float(mom_def),
            "matches": len(hg) + len(ag),
        }
    return stats, home_avg, away_avg


def dixon_coles_grid(lam_h: float, lam_a: float, rho: float = DIXON_COLES_RHO, max_goals: int = 10):
    ks = np.arange(0, max_goals + 1)
    facts = np.array([math.factorial(int(k)) for k in ks])
    p_h = np.exp(-lam_h) * (lam_h ** ks) / facts
    p_a = np.exp(-lam_a) * (lam_a ** ks) / facts
    grid = np.outer(p_h, p_a)
    rho = float(np.clip(rho, -0.20, 0.20))

    def tau(x, y):
        if x == 0 and y == 0:
            return 1.0 - lam_h * lam_a * rho
        if x == 0 and y == 1:
            return 1.0 + lam_h * rho
        if x == 1 and y == 0:
            return 1.0 + lam_a * rho
        if x == 1 and y == 1:
            return 1.0 - rho
        return 1.0

    for i in range(max_goals + 1):
        for j in range(max_goals + 1):
            grid[i, j] *= max(tau(i, j), 0.01)
    total = grid.sum()
    if total > 0:
        grid /= total
    return grid


def confidence_badge(prob: float) -> str:
    if prob >= 0.65:
        return "🔥"
    if prob >= 0.55:
        return "🟡"
    return "🔴"


def predict_all_markets(lam_h: float, lam_a: float):
    max_goals = 10
    grid = dixon_coles_grid(lam_h, lam_a, DIXON_COLES_RHO, max_goals)
    ks = np.arange(0, max_goals + 1)
    total_grid = np.add.outer(ks, ks)

    p_home = float(np.tril(grid, -1).sum())
    p_draw = float(np.trace(grid))
    p_away = float(np.triu(grid, 1).sum())
    dc_1x, dc_x2, dc_12 = p_home + p_draw, p_draw + p_away, p_home + p_away
    dnb_home = p_home / (p_home + p_away) if (p_home + p_away) > 0 else 0.0
    dnb_away = p_away / (p_home + p_away) if (p_home + p_away) > 0 else 0.0

    ou = {}
    for line in [0.5, 1.5, 2.5, 3.5]:
        ou[f"Over {line}"] = float(grid[total_grid > line].sum())
        ou[f"Under {line}"] = float(grid[total_grid < line].sum())

    btts_yes = float(grid[1:, 1:].sum())
    btts_no = 1.0 - btts_yes
    btts_matrix = grid.copy()
    btts_matrix[0, :] = 0
    btts_matrix[:, 0] = 0
    btts_home = float(np.tril(btts_matrix, -1).sum())
    btts_draw = float(np.trace(btts_matrix))
    btts_away = float(np.triu(btts_matrix, 1).sum())

    scores = sorted(
        [(grid[i, j], f"{i}-{j}") for i in range(max_goals + 1) for j in range(max_goals + 1)],
        reverse=True,
    )
    top_scores = [(s, p * 100.0) for p, s in scores[:10]]

    home_win_to_nil = float(grid[1:, 0].sum())
    away_win_to_nil = float(grid[0, 1:].sum())
    home_clean_sheet = float(grid[:, 0].sum())
    away_clean_sheet = float(grid[0, :].sum())

    ah = {
        "Home -1.5": float(grid[ks[:, None] - ks[None, :] >= 2].sum()),
        "Home -0.5": p_home,
        "Home +0.5": p_home + p_draw,
        "Home +1.5": 1.0 - float(grid[ks[None, :] - ks[:, None] >= 2].sum()),
        "Away -1.5": float(grid[ks[None, :] - ks[:, None] >= 2].sum()),
        "Away -0.5": p_away,
        "Away +0.5": p_away + p_draw,
        "Away +1.5": 1.0 - float(grid[ks[:, None] - ks[None, :] >= 2].sum()),
    }

    team_totals = {}
    for line in [0.5, 1.5, 2.5]:
        h_over = float(grid[int(line + 0.5):, :].sum()) if line < max_goals else 0.0
        a_over = float(grid[:, int(line + 0.5):].sum()) if line < max_goals else 0.0
        team_totals[f"Home Over {line}"] = h_over
        team_totals[f"Home Under {line}"] = 1.0 - h_over
        team_totals[f"Away Over {line}"] = a_over
        team_totals[f"Away Under {line}"] = 1.0 - a_over

    margin = {
        "Home by 1": float(sum(grid[i, j] for i in range(max_goals + 1) for j in range(max_goals + 1) if i - j == 1)),
        "Home by 2": float(sum(grid[i, j] for i in range(max_goals + 1) for j in range(max_goals + 1) if i - j == 2)),
        "Home by 3+": float(sum(grid[i, j] for i in range(max_goals + 1) for j in range(max_goals + 1) if i - j >= 3)),
        "Draw": p_draw,
        "Away by 1": float(sum(grid[i, j] for i in range(max_goals + 1) for j in range(max_goals + 1) if j - i == 1)),
        "Away by 2": float(sum(grid[i, j] for i in range(max_goals + 1) for j in range(max_goals + 1) if j - i == 2)),
        "Away by 3+": float(sum(grid[i, j] for i in range(max_goals + 1) for j in range(max_goals + 1) if j - i >= 3)),
    }

    even_goals = float(sum(grid[i, j] for i in range(max_goals + 1) for j in range(max_goals + 1) if (i + j) % 2 == 0))
    odd_goals = 1.0 - even_goals

    total_bands = {
        "0-1 Goals": float(grid[total_grid <= 1].sum()),
        "2-3 Goals": float(grid[(total_grid >= 2) & (total_grid <= 3)].sum()),
        "4-6 Goals": float(grid[(total_grid >= 4) & (total_grid <= 6)].sum()),
        "7+ Goals": float(grid[total_grid >= 7].sum()),
    }

    lam_h1, lam_a1 = lam_h * 0.45, lam_a * 0.45
    lam_h2, lam_a2 = lam_h * 0.55, lam_a * 0.55
    max_ht = 5
    grid1 = dixon_coles_grid(lam_h1, lam_a1, DIXON_COLES_RHO * 0.5, max_ht)
    grid2 = dixon_coles_grid(lam_h2, lam_a2, DIXON_COLES_RHO * 0.5, max_ht)
    ht_home, ht_draw, ht_away = float(np.tril(grid1, -1).sum()), float(np.trace(grid1)), float(np.triu(grid1, 1).sum())
    sh_home, sh_draw, sh_away = float(np.tril(grid2, -1).sum()), float(np.trace(grid2)), float(np.triu(grid2, 1).sum())
    ks_ht = np.arange(0, max_ht + 1)
    tot_ht = np.add.outer(ks_ht, ks_ht)
    ht_over_05, ht_over_15 = float(grid1[tot_ht > 0.5].sum()), float(grid1[tot_ht > 1.5].sum())
    sh_over_05, sh_over_15 = float(grid2[tot_ht > 0.5].sum()), float(grid2[tot_ht > 1.5].sum())
    both_halves_over_05 = ht_over_05 * sh_over_05

    def res_label(hg, ag):
        if hg > ag:
            return "Home"
        if hg == ag:
            return "Draw"
        return "Away"

    htft = {}
    for h1 in range(max_ht + 1):
        for a1 in range(max_ht + 1):
            p1 = grid1[h1, a1]
            if p1 == 0:
                continue
            r1 = res_label(h1, a1)
            for h2 in range(max_ht + 1):
                for a2 in range(max_ht + 1):
                    p2 = grid2[h2, a2]
                    if p2 == 0:
                        continue
                    r2 = res_label(h1 + h2, a1 + a2)
                    key = f"HT {r1} / FT {r2}"
                    htft[key] = htft.get(key, 0.0) + float(p1 * p2)

    for k in [
        "HT Home / FT Home", "HT Home / FT Draw", "HT Home / FT Away",
        "HT Draw / FT Home", "HT Draw / FT Draw", "HT Draw / FT Away",
        "HT Away / FT Home", "HT Away / FT Draw", "HT Away / FT Away",
    ]:
        htft.setdefault(k, 0.0)

    return {
        "1X2": {"Home": p_home, "Draw": p_draw, "Away": p_away},
        "Double Chance": {"1X": dc_1x, "12": dc_12, "X2": dc_x2},
        "Draw No Bet": {"Home": dnb_home, "Away": dnb_away},
        "Over/Under": ou,
        "BTTS": {"Yes": btts_yes, "No": btts_no},
        "BTTS & Result": {"BTTS & Home": btts_home, "BTTS & Draw": btts_draw, "BTTS & Away": btts_away},
        "Correct Score": top_scores,
        "Win to Nil": {"Home": home_win_to_nil, "Away": away_win_to_nil},
        "Clean Sheet": {"Home": home_clean_sheet, "Away": away_clean_sheet},
        "Asian Handicap": ah,
        "Team Totals": team_totals,
        "Winning Margin": margin,
        "Odd/Even": {"Odd": odd_goals, "Even": even_goals},
        "Total Goal Bands": total_bands,
        "1st Half": {"Home": ht_home, "Draw": ht_draw, "Away": ht_away, "Over 0.5": ht_over_05, "Over 1.5": ht_over_15},
        "2nd Half": {"Home": sh_home, "Draw": sh_draw, "Away": sh_away, "Over 0.5": sh_over_05, "Over 1.5": sh_over_15},
        "Both Halves Over 0.5": both_halves_over_05,
        "HT/FT": htft,
    }


# ---------------- Context Factors ----------------
def build_league_table(history_df: pd.DataFrame):
    if history_df.empty:
        return pd.DataFrame()
    df = history_df.copy()
    if "SeasonRank" in df.columns:
        current = df[df["SeasonRank"] == df["SeasonRank"].min()].copy()
        if len(current) < 10:
            current = df
    else:
        current = df
    teams = sorted(set(current["HomeTeam"]).union(set(current["AwayTeam"])))
    rows = []
    for t in teams:
        hg = current[current["HomeTeam"] == t]
        ag = current[current["AwayTeam"] == t]
        w = d = l = gf = ga = 0
        for _, r in hg.iterrows():
            fh, fa = r["FTHG"], r["FTAG"]
            gf += fh
            ga += fa
            if fh > fa:
                w += 1
            elif fh == fa:
                d += 1
            else:
                l += 1
        for _, r in ag.iterrows():
            fh, fa = r["FTHG"], r["FTAG"]
            gf += fa
            ga += fh
            if fa > fh:
                w += 1
            elif fa == fh:
                d += 1
            else:
                l += 1
        pts = w * 3 + d
        rows.append({"Team": t, "P": w + d + l, "W": w, "D": d, "L": l, "GF": gf, "GA": ga, "GD": gf - ga, "Pts": pts})
    table = pd.DataFrame(rows).sort_values(["Pts", "GD", "GF"], ascending=False).reset_index(drop=True)
    table["Pos"] = range(1, len(table) + 1)
    n = len(table)

    def zone(pos):
        if pos <= 1:
            return "🏆 Title"
        if pos <= 4:
            return "🌍 UCL"
        if pos <= 6:
            return "🌍 Europa"
        if pos >= n - 2:
            return "⚠️ Relegation"
        return "Mid-table"

    table["Zone"] = table["Pos"].apply(zone)
    return table


def get_h2h(history_df: pd.DataFrame, ht: str, at: str):
    if history_df.empty:
        return pd.DataFrame(), {"avg_goals": 2.5, "btts_rate": 0.5, "home_rate": 0.45, "away_rate": 0.30, "played": 0}
    m = history_df[
        ((history_df["HomeTeam"] == ht) & (history_df["AwayTeam"] == at)) |
        ((history_df["HomeTeam"] == at) & (history_df["AwayTeam"] == ht))
    ].tail(5).copy()
    if m.empty:
        return m, {"avg_goals": 2.5, "btts_rate": 0.5, "home_rate": 0.45, "away_rate": 0.30, "played": 0}
    total_g = m["FTHG"] + m["FTAG"]
    btts = ((m["FTHG"] > 0) & (m["FTAG"] > 0)).mean()
    ht_wins = ((m["HomeTeam"] == ht) & (m["FTHG"] > m["FTAG"])).sum() + ((m["AwayTeam"] == ht) & (m["FTAG"] > m["FTHG"])).sum()
    at_wins = ((m["HomeTeam"] == at) & (m["FTHG"] > m["FTAG"])).sum() + ((m["AwayTeam"] == at) & (m["FTAG"] > m["FTHG"])).sum()
    draws = len(m) - ht_wins - at_wins
    return m, {
        "avg_goals": float(total_g.mean()),
        "btts_rate": float(btts),
        "home_rate": float(ht_wins / len(m)),
        "away_rate": float(at_wins / len(m)),
        "draw_rate": float(draws / len(m)),
        "played": int(len(m)),
    }


def get_form_string(history_df: pd.DataFrame, team: str, last_n: int = 5):
    if history_df.empty:
        return "—", 0, 0, 0
    df = history_df.copy()
    if "Kickoff" in df.columns:
        df = df.sort_values("Kickoff")
    m = df[(df["HomeTeam"] == team) | (df["AwayTeam"] == team)].tail(last_n)
    res = []
    gf = ga = 0
    for _, r in m.iterrows():
        if r["HomeTeam"] == team:
            gf += r["FTHG"]
            ga += r["FTAG"]
            res.append("W" if r["FTHG"] > r["FTAG"] else ("D" if r["FTHG"] == r["FTAG"] else "L"))
        else:
            gf += r["FTAG"]
            ga += r["FTHG"]
            res.append("W" if r["FTAG"] > r["FTHG"] else ("D" if r["FTAG"] == r["FTHG"] else "L"))
    return "-".join(res[::-1]) if res else "—", int(gf), int(ga), len(res)


def get_rest_info(history_df: pd.DataFrame, team: str, kickoff_str: str):
    if history_df.empty or "Kickoff" not in history_df.columns:
        return 7, "✅ Normal", 1.0
    df = history_df.copy()
    df["Kickoff_dt"] = pd.to_datetime(df["Kickoff"], errors="coerce")
    m = df[((df["HomeTeam"] == team) | (df["AwayTeam"] == team)) & df["Kickoff_dt"].notna()].sort_values("Kickoff_dt")
    if m.empty:
        return 7, "✅ Normal", 1.0
    last_dt = m["Kickoff_dt"].iloc[-1]
    ref_dt = pd.to_datetime(kickoff_str, errors="coerce")
    if pd.isna(ref_dt):
        ref_dt = pd.Timestamp.now()
    days = max(0, int((ref_dt - last_dt).days))
    if days < 4:
        return days, "⚡ Congested", 0.94
    if days > 10:
        return days, "🌍 Int. Break", 1.02
    return days, "✅ Normal", 1.0


def match_importance(ht: str, at: str, table: pd.DataFrame):
    if table.empty:
        return "🟡 Medium", 1.0
    hrow = table[table["Team"] == ht]
    arow = table[table["Team"] == at]
    if hrow.empty or arow.empty:
        return "🟡 Medium", 1.0
    hp, ap = int(hrow["Pos"].iloc[0]), int(arow["Pos"].iloc[0])
    hz, az = str(hrow["Zone"].iloc[0]), str(arow["Zone"].iloc[0])
    if ("Relegation" in hz and "Relegation" in az) or (abs(hp - ap) <= 2 and ("Relegation" in hz or "Relegation" in az)):
        return "🔥 Relegation 6-Pointer", 0.96
    if ("UCL" in hz or "Title" in hz) and ("UCL" in hz or "Title" in hz) and abs(hp - ap) <= 3:
        return "🔥 Top-4 / Title Clash", 1.02
    if "Europa" in hz and "Europa" in az:
        return "🟠 Europe Chase", 1.0
    if "Relegation" in hz or "Relegation" in az:
        return "🟠 Survival Battle", 0.98
    return "🟡 Medium", 1.0


# ---------------- UI Helpers ----------------
def render_markets_table(title: str, data: dict):
    st.markdown(f"**{title}**")
    rows = [(k, f"{float(v)*100:.1f}%") for k, v in data.items() if isinstance(v, (int, float, np.floating))]
    if rows:
        st.dataframe(pd.DataFrame(rows, columns=["Market", "Prob"]), width="stretch", hide_index=True)


def safe_odds(val):
    if pd.isna(val) or float(val) <= 1.01:
        return "—"
    return f"{float(val):.2f}"


def render_sb_match_card(ht, at, kickoff, lh, la, markets, row,
                         h_form, a_form, h_rest, a_rest, imp_label, h2h_stats):
    oh = row.get("MaxH", row.get("AvgH", row.get("B365H", np.nan)))
    od = row.get("MaxD", row.get("AvgD", row.get("B365D", np.nan)))
    oa = row.get("MaxA", row.get("AvgA", row.get("B365A", np.nan)))
    oo25 = row.get("Max>2.5", row.get("Avg>2.5", row.get("B365>2.5", np.nan)))
    obtts = row.get("MaxBTTS", row.get("AvgBTTS", row.get("B365BTTS", np.nan)))

    home_ev = ""
    if pd.notna(oh) and oh > 1.01:
        v = calculate_value(markets["1X2"]["Home"], float(oh))
        if v and v["ev_pct"] >= 5:
            home_ev = "value"
    draw_ev = ""
    if pd.notna(od) and od > 1.01:
        v = calculate_value(markets["1X2"]["Draw"], float(od))
        if v and v["ev_pct"] >= 5:
            draw_ev = "value"
    away_ev = ""
    if pd.notna(oa) and oa > 1.01:
        v = calculate_value(markets["1X2"]["Away"], float(oa))
        if v and v["ev_pct"] >= 5:
            away_ev = "value"

    html = f"""
    <div class="sb-league">
        <span>⚽ {ht} vs {at}</span>
        <span class="sb-league-meta">{imp_label}</span>
    </div>
    <div class="sb-match">
        <div class="sb-teams">
            <div class="sb-team">🏠 {ht}</div>
            <div class="sb-time">🕒 {kickoff}</div>
            <div class="sb-team away">{at} ✈️</div>
        </div>
        <div class="sb-meta">
            <span class="sb-badge">Form: {h_form}</span>
            <span class="sb-badge">vs {a_form}</span>
            <span class="sb-badge">{h_rest}</span>
            <span class="sb-badge">{a_rest}</span>
        </div>
        <div class="sb-odds-row">
            <div class="sb-odds {home_ev}"><span>1</span>{safe_odds(oh)}</div>
            <div class="sb-odds {draw_ev}"><span>X</span>{safe_odds(od)}</div>
            <div class="sb-odds {away_ev}"><span>2</span>{safe_odds(oa)}</div>
            <div class="sb-odds"><span>O2.5</span>{safe_odds(oo25)}</div>
            <div class="sb-odds"><span>BTTS</span>{safe_odds(obtts)}</div>
        </div>
        <div class="sb-meta" style="margin-top:6px;">
            🎯 xG: {lh:.2f} — {la:.2f} | H2H: {h2h_stats.get('avg_goals', 2.5):.1f} goals, BTTS {h2h_stats.get('btts_rate', 0.5)*100:.0f}%
        </div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

    with st.expander("📊 All Markets & Value Calculator"):
        m1, m2, m3 = st.columns(3)
        m1.metric("Home", f"{markets['1X2']['Home']*100:.1f}%", help=confidence_badge(markets["1X2"]["Home"]))
        m2.metric("Draw", f"{markets['1X2']['Draw']*100:.1f}%", help=confidence_badge(markets["1X2"]["Draw"]))
        m3.metric("Away", f"{markets['1X2']['Away']*100:.1f}%", help=confidence_badge(markets["1X2"]["Away"]))

        m4, m5 = st.columns(2)
        m4.metric("Over 2.5", f"{markets['Over/Under']['Over 2.5']*100:.1f}%", help=confidence_badge(markets["Over/Under"]["Over 2.5"]))
        m5.metric("BTTS Yes", f"{markets['BTTS']['Yes']*100:.1f}%", help=confidence_badge(markets["BTTS"]["Yes"]))

        st.markdown("**💰 Value Bet Calculator**")
        c1, c2, c3 = st.columns(3)
        odd_h = c1.number_input("Home", min_value=1.01, value=float(oh) if pd.notna(oh) and oh > 1.01 else 1.80, step=0.01, key=f"oh_{ht}_{at}_{kickoff}")
        odd_d = c2.number_input("Draw", min_value=1.01, value=float(od) if pd.notna(od) and od > 1.01 else 3.50, step=0.01, key=f"od_{ht}_{at}_{kickoff}")
        odd_a = c3.number_input("Away", min_value=1.01, value=float(oa) if pd.notna(oa) and oa > 1.01 else 4.00, step=0.01, key=f"oa_{ht}_{at}_{kickoff}")

        fair_1x2, overround = devig_power([odd_h, odd_d, odd_a])
        st.caption(f"Margin: {overround:.1f}% | Fair: Home {fair_1x2[0]*100:.1f}% / Draw {fair_1x2[1]*100:.1f}% / Away {fair_1x2[2]*100:.1f}%")

        checks = [
            ("Home", markets["1X2"]["Home"], odd_h, fair_1x2[0]),
            ("Draw", markets["1X2"]["Draw"], odd_d, fair_1x2[1]),
            ("Away", markets["1X2"]["Away"], odd_a, fair_1x2[2]),
        ]
        rows = []
        for label, mprob, odds, fairp in checks:
            v = calculate_value(mprob, odds, fairp)
            if v:
                status = "✅ VALUE" if v["ev_pct"] >= 5.0 else ("⚠️ Marginal" if v["ev_pct"] > 0 else "❌ No edge")
                rows.append({
                    "Market": label,
                    "Model %": f"{mprob*100:.1f}%",
                    "Fair %": f"{fairp*100:.1f}%",
                    "Odds": f"{odds:.2f}",
                    "EV %": f"{v['ev_pct']:+.1f}%",
                    "Verdict": status,
                })
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

        st.markdown("**📋 All Markets**")
        tabs = st.tabs(["1X2", "Goals", "BTTS", "CS", "HT/FT"])
        with tabs[0]:
            render_markets_table("1X2", markets["1X2"])
            render_markets_table("Double Chance", markets["Double Chance"])
            render_markets_table("Draw No Bet", markets["Draw No Bet"])
        with tabs[1]:
            render_markets_table("Over/Under", markets["Over/Under"])
            render_markets_table("Team Totals", markets["Team Totals"])
        with tabs[2]:
            render_markets_table("BTTS", markets["BTTS"])
            render_markets_table("BTTS & Result", markets["BTTS & Result"])
        with tabs[3]:
            cs_rows = [(s, f"{p:.1f}%") for s, p in markets["Correct Score"]]
            st.dataframe(pd.DataFrame(cs_rows, columns=["Score", "Prob"]), width="stretch", hide_index=True)
        with tabs[4]:
            render_markets_table("1st Half", markets["1st Half"])
            render_markets_table("2nd Half", markets["2nd Half"])
            render_markets_table("HT/FT", markets["HT/FT"])


@st.fragment(run_every=60)
def live_strip(league_name: str, token: str):
    code = API_COMPETITIONS.get(league_name)
    if not code or not token:
        return
    live_df = fetch_live_matches(code, token)
    if live_df.empty:
        return
    st.markdown("### 🔴 LIVE NOW")
    for _, lr in live_df.iterrows():
        st.markdown(f"""
        <div class="sb-match" style="border-radius:8px; margin-bottom:6px;">
            <div class="sb-teams">
                <div class="sb-team">🏠 {lr['Home']}</div>
                <div class="sb-score"><span class="sb-live-dot"></span>{lr['Score']}</div>
                <div class="sb-team away">{lr['Away']} ✈️</div>
            </div>
            <div class="sb-meta">⏱️ {lr['Minute']}' — {lr['Status']}</div>
        </div>
        """, unsafe_allow_html=True)


# ---------------- Main App ----------------
st.markdown("""
<div class="sb-header">
    <span class="sb-logo">RESAM FOOTY</span>
    <span class="sb-balance">⚡ Sharp Edge</span>
</div>
""", unsafe_allow_html=True)

# Top controls (accessible directly without hidden sidebar)
with st.expander("⚙️ Settings & League", expanded=False):
    league_name = st.selectbox("Select League", ALL_LEAGUES)
    min_ev = st.slider("Min EV % for Value Scanner", 0.0, 15.0, 5.0, 0.5)
    use_news = st.checkbox("Use Apify News Sentiment", value=bool(APIFY_TOKEN))
    if st.button("🔄 Reload Data"):
        st.cache_data.clear()
        st.rerun()

# Default league if expander not touched
if "league_name" not in locals():
    league_name = ALL_LEAGUES[0]
if "min_ev" not in locals():
    min_ev = 5.0
if "use_news" not in locals():
    use_news = bool(APIFY_TOKEN)

history_df, upcoming_df = pd.DataFrame(), pd.DataFrame()
pool, avg_h, avg_a = {}, 1.4, 1.1

if league_name in UK_LEAGUE_CODES:
    code = UK_LEAGUE_CODES[league_name]
    with st.spinner(f"Loading {league_name}..."):
        history_df, upcoming_df = fetch_uk_league_data(code)
        if not history_df.empty:
            pool, avg_h, avg_a = compute_strengths(history_df)
elif league_name in API_COMPETITIONS:
    code = API_COMPETITIONS[league_name]
    with st.spinner(f"Loading {league_name}..."):
        history_df, upcoming_df = fetch_api_matches(code, TOKEN)
    if not history_df.empty:
        pool, avg_h, avg_a = compute_strengths(history_df)
elif league_name in CSV_COMPETITIONS:
    urls = CSV_COMPETITIONS[league_name]
    with st.spinner(f"Loading {league_name}..."):
        history_df, upcoming_df = fetch_open_matchday_csv(urls)
    if not history_df.empty:
        pool, avg_h, avg_a = compute_strengths(history_df)

if not upcoming_df.empty:
    upcoming_df = upcoming_df.head(20).copy()

league_table = build_league_table(history_df)

if not upcoming_df.empty:
    for idx, row in upcoming_df.iterrows():
        ht = str(row.get("HomeTeam", "")).strip()
        at = str(row.get("AwayTeam", "")).strip()
        if ht and ht not in pool:
            pool[ht] = {"att_h": 1.0, "def_h": 1.0, "att_a": 1.0, "def_a": 1.0, "mom_att": 1.0, "mom_def": 1.0, "matches": 0}
        if at and at not in pool:
            pool[at] = {"att_h": 1.0, "def_h": 1.0, "att_a": 1.0, "def_a": 1.0, "mom_att": 1.0, "mom_def": 1.0, "matches": 0}
        if "HomeLogo" not in upcoming_df.columns or pd.isna(row.get("HomeLogo")) or not str(row.get("HomeLogo", "")).startswith("http"):
            upcoming_df.at[idx, "HomeLogo"] = get_team_logo(ht)
        if "AwayLogo" not in upcoming_df.columns or pd.isna(row.get("AwayLogo")) or not str(row.get("AwayLogo", "")).startswith("http"):
            upcoming_df.at[idx, "AwayLogo"] = get_team_logo(at)

if not pool:
    st.warning("No data loaded. Try another league or check API token.")
    st.stop()

# Live strip
if league_name in API_COMPETITIONS and TOKEN:
    live_strip(league_name, TOKEN)

# Section pills
st.markdown("""
<div style="margin-bottom:10px;">
    <span class="sb-pill active">⚽ TODAY'S FOOTBALL</span>
    <span class="sb-pill">🕒 NEXT 3 HOURS</span>
    <span class="sb-pill">🔥 VALUE BETS</span>
</div>
""", unsafe_allow_html=True)

# Precompute scanner + matches
scanner_rows = []
match_items = []

for _, row in upcoming_df.head(15).iterrows():
    ht = str(row.get("HomeTeam", "")).strip()
    at = str(row.get("AwayTeam", "")).strip()
    if not ht or not at or ht == at:
        continue
    kickoff = str(row.get("Kickoff", "TBA"))

    lh_base = pool[ht]["att_h"] * pool[at]["def_a"] * avg_h * pool[ht]["mom_att"] * pool[at]["mom_def"]
    la_base = pool[at]["att_a"] * pool[ht]["def_h"] * avg_a * pool[at]["mom_att"] * pool[ht]["mom_def"]

    h2h_df, h2h_stats = get_h2h(history_df, ht, at)
    h2h_mult_h, h2h_mult_a = 1.0, 1.0
    if h2h_stats.get("played", 0) >= 3:
        if h2h_stats["home_rate"] >= 0.6:
            h2h_mult_h = 1.04
            h2h_mult_a = 0.97
        elif h2h_stats["away_rate"] >= 0.6:
            h2h_mult_h = 0.97
            h2h_mult_a = 1.04
        if h2h_stats["avg_goals"] >= 3.2:
            h2h_mult_h *= 1.03
            h2h_mult_a *= 1.03
        elif h2h_stats["avg_goals"] <= 1.8:
            h2h_mult_h *= 0.96
            h2h_mult_a *= 0.96

    h_days, h_rest, h_fatigue = get_rest_info(history_df, ht, kickoff)
    a_days, a_rest, a_fatigue = get_rest_info(history_df, at, kickoff)
    imp_label, imp_mult = match_importance(ht, at, league_table)

    home_sent, home_label = (fetch_team_sentiment(ht, APIFY_TOKEN) if use_news and APIFY_TOKEN else (0.0, "Neutral"))
    away_sent, away_label = (fetch_team_sentiment(at, APIFY_TOKEN) if use_news and APIFY_TOKEN else (0.0, "Neutral"))

    lh = max(lh_base * h2h_mult_h * h_fatigue * imp_mult * (1.0 + home_sent * 0.10), 0.2)
    la = max(la_base * h2h_mult_a * a_fatigue * imp_mult * (1.0 + away_sent * 0.10), 0.2)
    markets = predict_all_markets(lh, la)

    h_form, _, _, _ = get_form_string(history_df, ht)
    a_form, _, _, _ = get_form_string(history_df, at)

    match_items.append({
        "row": row, "ht": ht, "at": at, "kickoff": kickoff,
        "lh": lh, "la": la, "markets": markets,
        "h_form": h_form, "a_form": a_form,
        "h_rest": h_rest, "a_rest": a_rest,
        "imp_label": imp_label, "h2h_stats": h2h_stats,
    })

    # Scanner check
    oh = row.get("MaxH", row.get("AvgH", row.get("B365H", np.nan)))
    od = row.get("MaxD", row.get("AvgD", row.get("B365D", np.nan)))
    oa = row.get("MaxA", row.get("AvgA", row.get("B365A", np.nan)))
    if pd.notna(oh) and pd.notna(od) and pd.notna(oa) and oh > 1.01 and od > 1.01 and oa > 1.01:
        fair_1x2, overround = devig_power([oh, od, oa])
        for label, mprob, odds, fairp in [
            ("Home", markets["1X2"]["Home"], oh, fair_1x2[0]),
            ("Draw", markets["1X2"]["Draw"], od, fair_1x2[1]),
            ("Away", markets["1X2"]["Away"], oa, fair_1x2[2]),
        ]:
            v = calculate_value(mprob, odds, fairp)
            if v and v["ev_pct"] >= min_ev:
                conf = confidence_badge(mprob)
                if "🔴" in conf:
                    continue
                scanner_rows.append({
                    "Match": f"{ht} vs {at}",
                    "Market": label,
                    "Odds": f"{odds:.2f}",
                    "EV %": round(v["ev_pct"], 1),
                    "Confidence": conf,
                    "Importance": imp_label,
                })

# Lethal Edge Scanner
if scanner_rows:
    with st.expander("🔥 Lethal Edge Scanner (Best Value Bets)", expanded=True):
        st.dataframe(
            pd.DataFrame(scanner_rows).sort_values("EV %", ascending=False).reset_index(drop=True),
            width="stretch",
            hide_index=True,
        )

# Match cards
st.subheader(f"📅 {league_name}")
if match_items:
    for item in match_items:
        render_sb_match_card(
            item["ht"], item["at"], item["kickoff"],
            item["lh"], item["la"], item["markets"], item["row"],
            item["h_form"], item["a_form"],
            item["h_rest"], item["a_rest"],
            item["imp_label"], item["h2h_stats"],
        )
else:
    st.info("No upcoming fixtures found for this league.")

# League table
if not league_table.empty:
    with st.expander("🏆 League Table & Zones"):
        st.dataframe(league_table[["Pos", "Team", "P", "Pts", "GD", "Zone"]], width="stretch", hide_index=True)

# Bottom nav
st.markdown("""
<div class="sb-bottom-nav">
    <div class="sb-nav-item active"><span class="sb-nav-icon">🏠</span>Home</div>
    <div class="sb-nav-item"><span class="sb-nav-icon">📊</span>Live</div>
    <div class="sb-nav-item"><span class="sb-nav-icon">💰</span>Value</div>
    <div class="sb-nav-item"><span class="sb-nav-icon">👤</span>Me</div>
</div>
""", unsafe_allow_html=True)

st.caption("Statistical estimates only — not betting advice. Data by football-data.co.uk, football-data.org, TheSportsDB, open-matchday & Apify.")