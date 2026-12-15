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
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------- Styling + Times New Roman ----------------
st.markdown("""
<style>
    html, body, .stApp, .stMarkdown, p, div, span,
    h1, h2, h3, h4, h5, h6,
    label, input, textarea, select, button,
    section[data-testid="stSidebar"] *,
    [data-testid="stMetricValue"], [data-testid="stMetricLabel"],
    [data-testid="stWidgetLabel"], .stButton > button {
        font-family: "Times New Roman", Times, serif !important;
    }
    .stApp { background: linear-gradient(180deg, #0b0f14 0%, #111827 100%); color: #f8fafc; }
    .hero-box {
        background: linear-gradient(135deg, #059669 0%, #0ea5e9 100%);
        padding: 20px 28px; border-radius: 16px; margin-bottom: 20px;
        box-shadow: 0 8px 24px rgba(0,0,0,0.3);
    }
    .hero-title { font-size: 2.1rem; font-weight: 800; color: #fff; margin: 0; }
    .hero-sub { color: #e0f2fe; font-size: 0.95rem; margin-top: 4px; }
    section[data-testid="stSidebar"] { background: #0f172a; border-right: 1px solid #1e293b; }
</style>
""", unsafe_allow_html=True)

# ---------------- Configuration ----------------
BASE_URL = "https://api.football-data.org/v4"
APIFY_ACTOR = "complex_intricate_networks~google-news-sports-scraper"
DIXON_COLES_RHO = -0.13

TSDB_BASE = "https://www.thesportsdb.com/api/v1/json/123"
TSDB_EPL_ID = "4328"

FIXTURES_UK_URL = "https://www.football-data.co.uk/fixtures.csv"

# Domestic leagues available on football-data.co.uk with full multi-bookmaker odds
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
    "BFH", "BFD", "BFA",
    "WHH", "WHD", "WHA",
    "AvgH", "AvgD", "AvgA", "Avg>2.5", "Avg<2.5", "AvgBTTS",
    "MaxH", "MaxD", "MaxA", "Max>2.5", "Max<2.5", "MaxBTTS",
]


def get_secret(name: str) -> str:
    try:
        return str(st.secrets.get(name, "")).strip()
    except Exception:
        return ""


TOKEN = get_secret("FOOTBALL_DATA_TOKEN")
APIFY_TOKEN = get_secret("APIFY_TOKEN")

# football-data.org API (live scores + UCL)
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
    "man city": "manchester city",
    "man united": "manchester united",
    "man utd": "manchester united",
    "spurs": "tottenham hotspur",
    "tottenham": "tottenham hotspur",
    "newcastle": "newcastle united",
    "brighton": "brighton & hove albion",
    "nott'm forest": "nottingham forest",
    "nottm forest": "nottingham forest",
    "wolves": "wolverhampton wanderers",
    "west ham": "west ham united",
    "leeds": "leeds united",
    "bournemouth": "afc bournemouth",
    "sheffield utd": "sheffield united",
    "hull": "hull city",
    "ipswich": "ipswich town",
    "coventry": "coventry city",
    "ath madrid": "atletico madrid",
    "ath bilbao": "athletic bilbao",
    "sociedad": "real sociedad",
    "betis": "real betis",
    "dortmund": "borussia dortmund",
    "bayern munich": "bayern munich",
    "m'gladbach": "borussia monchengladbach",
    "inter": "inter milan",
    "milan": "ac milan",
    "roma": "as roma",
    "lazio": "ss lazio",
    "psv": "psv eindhoven",
    "ajax": "ajax",
    "feyenoord": "feyenoord",
    "psg": "paris saint-germain",
    "marseille": "olympique marseille",
    "lyon": "olympique lyonnais",
    "lille": "lille",
}


def norm_team(name: str) -> str:
    s = str(name or "").lower().strip()
    s = s.replace("&", "and")
    s = re.sub(r"\bfc\b|\bafc\b|\bclub\b", "", s)
    s = re.sub(r"[^a-z0-9\s]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return TEAM_ALIASES.get(s, s)


# ---------------- TheSportsDB ----------------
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


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_tsdb_league_events(league_id: str = TSDB_EPL_ID):
    next_df, past_df = pd.DataFrame(), pd.DataFrame()
    try:
        rn = requests.get(f"{TSDB_BASE}/eventsnextleague.php?id={league_id}", timeout=12)
        if rn.status_code == 200:
            ev = rn.json().get("events")
            if ev:
                next_df = pd.DataFrame(ev)
    except Exception:
        pass
    try:
        rp = requests.get(f"{TSDB_BASE}/eventspastleague.php?id={league_id}", timeout=12)
        if rp.status_code == 200:
            ev = rp.json().get("events")
            if ev:
                past_df = pd.DataFrame(ev)
    except Exception:
        pass
    return next_df, past_df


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


# ---------------- football-data.co.uk Multi-League Loader ----------------
@st.cache_data(ttl=3600, show_spinner=False)
def fetch_uk_league_data(league_code: str):
    """Fetch results + upcoming fixtures + multi-bookmaker odds from football-data.co.uk."""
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

    # Upcoming fixtures from fixtures.csv filtered by Div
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


def attach_uk_odds(upcoming_df: pd.DataFrame, uk_upcoming: pd.DataFrame) -> pd.DataFrame:
    if upcoming_df.empty or uk_upcoming.empty:
        return upcoming_df
    out = upcoming_df.copy()
    uk = uk_upcoming.copy()
    uk["_hk"] = uk["HomeTeam"].apply(norm_team)
    uk["_ak"] = uk["AwayTeam"].apply(norm_team)
    odds_lookup = {}
    for _, r in uk.iterrows():
        odds_lookup[(r["_hk"], r["_ak"])] = r
    for idx, row in out.iterrows():
        hk = norm_team(row.get("HomeTeam", ""))
        ak = norm_team(row.get("AwayTeam", ""))
        match = odds_lookup.get((hk, ak))
        if match is None:
            for (h, a), mr in odds_lookup.items():
                if h == hk or a == ak:
                    match = mr
                    break
        if match is not None:
            for col in ALL_ODDS_COLS:
                if col in match.index and pd.notna(match[col]):
                    out.at[idx, col] = match[col]
    return out


# ---------------- Live Scores ----------------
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


# ---------------- Other League Fetchers ----------------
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
            u.replace("results_2627.csv", "schedule_2627.csv"),
            u.replace("results_2627.csv", "upcoming_2627.csv"),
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
                    "home": "HomeTeam", "Home": "HomeTeam", "HomeTeam": "HomeTeam",
                    "away": "AwayTeam", "Away": "AwayTeam", "AwayTeam": "AwayTeam",
                    "ft_home": "FTHG", "FTHG": "FTHG",
                    "ft_away": "FTAG", "FTAG": "FTAG",
                    "ft_result": "FTR", "FTR": "FTR",
                    "home_target": "HST", "away_target": "AST",
                    "date": "MatchDate", "Date": "MatchDate",
                    "time": "MatchTime", "Time": "MatchTime",
                })
                if "MatchDate" in df.columns and "MatchTime" in df.columns:
                    df["Kickoff"] = (df["MatchDate"].astype(str).str.strip() + " " + df["MatchTime"].astype(str).str.strip()).str.strip()
                else:
                    df["Kickoff"] = "TBA"
            else:
                df = pd.read_csv(StringIO(text), header=None, on_bad_lines="skip")
                cols = ["Day", "Month", "Year", "Time", "HomeTeam", "AwayTeam",
                        "FTHG", "FTAG", "FTR", "HTHG", "HTAG", "HTR",
                        "HS", "AS", "HST", "AST", "HC", "AC", "HF", "AF", "HY", "AY", "HR", "AR"]
                df.columns = cols[:len(df.columns)] if len(df.columns) <= len(cols) else cols + [f"Extra{i}" for i in range(len(df.columns) - len(cols))]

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


# ---------------- SHARP DE-VIG ENGINE (Power Method) ----------------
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
        total = sum(p ** mid for p in implied)
        if total > 1.0:
            lo = mid
        else:
            hi = mid
    k = (lo + hi) / 2.0
    fair = [p ** k for p in implied]
    fair_sum = sum(fair)
    if fair_sum > 0:
        fair = [f / fair_sum for f in fair]
    return fair, overround


def calculate_value(model_prob: float, decimal_odds: float, fair_prob: float = None):
    if not decimal_odds or decimal_odds <= 1.01:
        return None
    implied = 1.0 / decimal_odds
    ev = (model_prob * decimal_odds) - 1.0
    kelly = ((model_prob * decimal_odds) - 1.0) / (decimal_odds - 1.0) if decimal_odds > 1 else 0.0
    edge_vs_fair = (model_prob - fair_prob) * 100.0 if fair_prob is not None else None
    return {
        "implied_prob": implied,
        "fair_prob": fair_prob if fair_prob is not None else implied,
        "edge_vs_fair_pct": edge_vs_fair,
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
    home_avg = float(np.average(df["FTHG"].values, weights=weights))
    away_avg = float(np.average(df["FTAG"].values, weights=weights))
    if home_avg <= 0:
        home_avg = 1.4
    if away_avg <= 0:
        away_avg = 1.1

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
                    gf.append(r["FTHG"]); ga.append(r["FTAG"])
                else:
                    gf.append(r["FTAG"]); ga.append(r["FTHG"])
            mom_att = np.clip((np.mean(gf) + 0.5) / (home_avg + 0.5), 0.90, 1.10)
            mom_def = np.clip((np.mean(ga) + 0.5) / (away_avg + 0.5), 0.90, 1.10)
        else:
            mom_att, mom_def = 1.0, 1.0

        stats[team] = {
            "att_h": float(np.clip(att_h, 0.35, 2.5)),
            "def_h": float(np.clip(def_h, 0.35, 2.5)),
            "att_a": float(np.clip(att_a, 0.35, 2.5)),
            "def_a": float(np.clip(def_a, 0.35, 2.5)),
            "mom_att": float(mom_att), "mom_def": float(mom_def),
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
        if x == 0 and y == 0: return 1.0 - lam_h * lam_a * rho
        if x == 0 and y == 1: return 1.0 + lam_h * rho
        if x == 1 and y == 0: return 1.0 + lam_a * rho
        if x == 1 and y == 1: return 1.0 - rho
        return 1.0
    for i in range(max_goals + 1):
        for j in range(max_goals + 1):
            grid[i, j] *= max(tau(i, j), 0.01)
    total = grid.sum()
    if total > 0:
        grid /= total
    return grid


def confidence_badge(prob: float) -> str:
    if prob >= 0.65: return "🔥 High"
    if prob >= 0.55: return "🟡 Medium"
    return "🔴 Low"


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
    btts_matrix = grid.copy(); btts_matrix[0, :] = 0; btts_matrix[:, 0] = 0
    btts_home = float(np.tril(btts_matrix, -1).sum())
    btts_draw = float(np.trace(btts_matrix))
    btts_away = float(np.triu(btts_matrix, 1).sum())
    scores = sorted([(grid[i, j], f"{i}-{j}") for i in range(max_goals + 1) for j in range(max_goals + 1)], reverse=True)
    top_scores = [(s, p * 100.0) for p, s in scores[:10]]
    home_win_to_nil = float(grid[1:, 0].sum())
    away_win_to_nil = float(grid[0, 1:].sum())
    home_clean_sheet = float(grid[:, 0].sum())
    away_clean_sheet = float(grid[0, :].sum())
    ah = {
        "Home -1.5": float(grid[ks[:, None] - ks[None, :] >= 2].sum()),
        "Home -0.5": p_home, "Home +0.5": p_home + p_draw,
        "Home +1.5": 1.0 - float(grid[ks[None, :] - ks[:, None] >= 2].sum()),
        "Away -1.5": float(grid[ks[None, :] - ks[:, None] >= 2].sum()),
        "Away -0.5": p_away, "Away +0.5": p_away + p_draw,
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
    ks_ht = np.arange(0, max_ht + 1); tot_ht = np.add.outer(ks_ht, ks_ht)
    ht_over_05, ht_over_15 = float(grid1[tot_ht > 0.5].sum()), float(grid1[tot_ht > 1.5].sum())
    sh_over_05, sh_over_15 = float(grid2[tot_ht > 0.5].sum()), float(grid2[tot_ht > 1.5].sum())
    both_halves_over_05 = ht_over_05 * sh_over_05
    def res_label(hg, ag):
        if hg > ag: return "Home"
        if hg == ag: return "Draw"
        return "Away"
    htft = {}
    for h1 in range(max_ht + 1):
        for a1 in range(max_ht + 1):
            p1 = grid1[h1, a1]
            if p1 == 0: continue
            r1 = res_label(h1, a1)
            for h2 in range(max_ht + 1):
                for a2 in range(max_ht + 1):
                    p2 = grid2[h2, a2]
                    if p2 == 0: continue
                    r2 = res_label(h1 + h2, a1 + a2)
                    key = f"HT {r1} / FT {r2}"
                    htft[key] = htft.get(key, 0.0) + float(p1 * p2)
    for k in ["HT Home / FT Home", "HT Home / FT Draw", "HT Home / FT Away",
              "HT Draw / FT Home", "HT Draw / FT Draw", "HT Draw / FT Away",
              "HT Away / FT Home", "HT Away / FT Draw", "HT Away / FT Away"]:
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


def render_markets_table(title: str, data: dict):
    st.markdown(f"**{title}**")
    rows = [(k, f"{float(v)*100:.1f}%") for k, v in data.items() if isinstance(v, (int, float, np.floating))]
    if rows:
        st.dataframe(pd.DataFrame(rows, columns=["Market", "Probability"]), width="stretch", hide_index=True)


def render_all_markets(markets: dict):
    tabs = st.tabs(["1X2 & Handicaps", "Goals & Totals", "BTTS & Score", "Correct Score", "Half-Time / FT"])
    with tabs[0]:
        c1, c2 = st.columns(2)
        with c1:
            render_markets_table("1X2", markets["1X2"])
            render_markets_table("Double Chance", markets["Double Chance"])
            render_markets_table("Draw No Bet", markets["Draw No Bet"])
        with c2:
            render_markets_table("Asian Handicap", markets["Asian Handicap"])
            render_markets_table("Winning Margin", markets["Winning Margin"])
            render_markets_table("Win to Nil / Clean Sheet", {
                "Home Win to Nil": markets["Win to Nil"]["Home"],
                "Away Win to Nil": markets["Win to Nil"]["Away"],
                "Home Clean Sheet": markets["Clean Sheet"]["Home"],
                "Away Clean Sheet": markets["Clean Sheet"]["Away"],
            })
    with tabs[1]:
        c1, c2 = st.columns(2)
        with c1:
            render_markets_table("Over / Under Goals", markets["Over/Under"])
            render_markets_table("Total Goal Bands", markets["Total Goal Bands"])
        with c2:
            render_markets_table("Team Totals", markets["Team Totals"])
            render_markets_table("Odd / Even Goals", markets["Odd/Even"])
    with tabs[2]:
        c1, c2 = st.columns(2)
        with c1:
            render_markets_table("Both Teams to Score (BTTS)", markets["BTTS"])
        with c2:
            render_markets_table("BTTS & Match Result", markets["BTTS & Result"])
    with tabs[3]:
        cs_rows = [(score, f"{prob:.1f}%") for score, prob in markets["Correct Score"]]
        st.dataframe(pd.DataFrame(cs_rows, columns=["Correct Score", "Probability"]), width="stretch", hide_index=True)
    with tabs[4]:
        c1, c2 = st.columns(2)
        with c1:
            render_markets_table("1st Half Result & Goals", markets["1st Half"])
            render_markets_table("2nd Half Result & Goals", markets["2nd Half"])
            st.metric("Both Halves Over 0.5 Goals", f"{markets['Both Halves Over 0.5']*100:.1f}%")
        with c2:
            render_markets_table("HT / FT (9 Combinations)", markets["HT/FT"])


# ---------------- Multi-Bookmaker Odds Table ----------------
def render_bookmaker_comparison(row: pd.Series):
    books = {
        "Bet365": ("B365H", "B365D", "B365A"),
        "Pinnacle (Sharp)": ("PSH", "PSD", "PSA"),
        "Betfair Exchange": ("BFH", "BFD", "BFA"),
        "William Hill": ("WHH", "WHD", "WHA"),
        "Market Average": ("AvgH", "AvgD", "AvgA"),
        "Market Max (Best)": ("MaxH", "MaxD", "MaxA"),
    }
    rows = []
    for name, (ch, cd, ca) in books.items():
        h = row.get(ch, np.nan) if ch in row else np.nan
        d = row.get(cd, np.nan) if cd in row else np.nan
        a = row.get(ca, np.nan) if ca in row else np.nan
        if pd.notna(h) and float(h) > 1.01:
            rows.append({
                "Bookmaker": name,
                "Home": f"{float(h):.2f}",
                "Draw": f"{float(d):.2f}" if pd.notna(d) else "—",
                "Away": f"{float(a):.2f}" if pd.notna(a) else "—",
            })
    if rows:
        st.markdown("**🏦 Bookmaker Odds Comparison (1X2)**")
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

    extra = []
    for label, col in [
        ("Bet365 Over 2.5", "B365>2.5"),
        ("Pinnacle Over 2.5", "PS>2.5"),
        ("Avg Over 2.5", "Avg>2.5"),
        ("Max Over 2.5", "Max>2.5"),
        ("Bet365 BTTS Yes", "B365BTTS"),
        ("Avg BTTS Yes", "AvgBTTS"),
        ("Max BTTS Yes", "MaxBTTS"),
    ]:
        if col in row and pd.notna(row[col]) and float(row[col]) > 1.01:
            extra.append({"Market": label, "Odds": f"{float(row[col]):.2f}"})
    if extra:
        st.markdown("**🏦 Bookmaker Odds — Goals & BTTS**")
        st.dataframe(pd.DataFrame(extra), width="stretch", hide_index=True)


# ---------------- Value Bet Calculator ----------------
def render_value_calculator(markets: dict, ht: str, at: str, kickoff: str, row: pd.Series):
    with st.expander("💰 Lethal Value Bet Calculator (Sharp De-vig + EV + ¼ Kelly)"):
        render_bookmaker_comparison(row)

        auto_h = row.get("MaxH", row.get("AvgH", row.get("B365H", np.nan)))
        auto_d = row.get("MaxD", row.get("AvgD", row.get("B365D", np.nan)))
        auto_a = row.get("MaxA", row.get("AvgA", row.get("B365A", np.nan)))
        auto_o25 = row.get("Max>2.5", row.get("Avg>2.5", row.get("B365>2.5", np.nan)))
        auto_btts = row.get("MaxBTTS", row.get("AvgBTTS", row.get("B365BTTS", np.nan)))

        if pd.notna(auto_h) and auto_h > 1.01 and pd.notna(auto_d) and pd.notna(auto_a):
            st.success("✅ Odds auto-loaded (using Market Max / Best available price by default)")

        c1, c2, c3 = st.columns(3)
        odd_h = c1.number_input(f"{ht} Win Odds", min_value=1.01, value=float(auto_h) if pd.notna(auto_h) and auto_h > 1.01 else 1.80, step=0.01, key=f"oh_{ht}_{at}_{kickoff}")
        odd_d = c2.number_input("Draw Odds", min_value=1.01, value=float(auto_d) if pd.notna(auto_d) and auto_d > 1.01 else 3.50, step=0.01, key=f"od_{ht}_{at}_{kickoff}")
        odd_a = c3.number_input(f"{at} Win Odds", min_value=1.01, value=float(auto_a) if pd.notna(auto_a) and auto_a > 1.01 else 4.00, step=0.01, key=f"oa_{ht}_{at}_{kickoff}")

        c4, c5 = st.columns(2)
        odd_o25 = c4.number_input("Over 2.5 Odds", min_value=1.01, value=float(auto_o25) if pd.notna(auto_o25) and auto_o25 > 1.01 else 1.80, step=0.01, key=f"o25_{ht}_{at}_{kickoff}")
        odd_btts = c5.number_input("BTTS Yes Odds", min_value=1.01, value=float(auto_btts) if pd.notna(auto_btts) and auto_btts > 1.01 else 1.85, step=0.01, key=f"btts_{ht}_{at}_{kickoff}")

        fair_1x2, overround = devig_power([odd_h, odd_d, odd_a])
        st.caption(f"**Bookmaker 1X2 Margin:** `{overround:.1f}%` | **Sharp Power De-vig Fair Probs:** Home `{fair_1x2[0]*100:.1f}%` / Draw `{fair_1x2[1]*100:.1f}%` / Away `{fair_1x2[2]*100:.1f}%`")

        checks = [
            ("Home Win", markets["1X2"]["Home"], odd_h, fair_1x2[0]),
            ("Draw", markets["1X2"]["Draw"], odd_d, fair_1x2[1]),
            ("Away Win", markets["1X2"]["Away"], odd_a, fair_1x2[2]),
            ("Over 2.5", markets["Over/Under"]["Over 2.5"], odd_o25, 1.0 / odd_o25),
            ("BTTS Yes", markets["BTTS"]["Yes"], odd_btts, 1.0 / odd_btts),
        ]
        rows = []
        for label, mprob, odds, fairp in checks:
            v = calculate_value(mprob, odds, fairp)
            if v:
                status = "✅ VALUE" if v["ev_pct"] >= 5.0 else ("⚠️ Marginal" if v["ev_pct"] > 0 else "❌ No edge")
                rows.append({
                    "Market": label,
                    "Model %": f"{mprob*100:.1f}%",
                    "Sharp Fair %": f"{fairp*100:.1f}%",
                    "Odds": f"{odds:.2f}",
                    "EV %": f"{v['ev_pct']:+.1f}%",
                    "¼ Kelly": f"{v['quarter_kelly_pct']:.1f}%",
                    "Verdict": status,
                })
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)


# ---------------- Backtest with ROI ----------------
def run_backtest(history_df: pd.DataFrame, test_size: int = 50):
    if history_df is None or len(history_df) < 30:
        return None
    df = history_df.reset_index(drop=True)
    n = len(df)
    test_n = min(test_size, max(10, int(n * 0.30)))
    start_idx = n - test_n
    if start_idx < 15:
        return None
    correct_1x2 = correct_btts = correct_o25 = total = 0
    brier_btts, brier_o25 = [], []
    bets = wins = 0
    staked = profit = 0.0
    for i in range(start_idx, n):
        train_df = df.iloc[:i]
        pool, avg_h, avg_a = compute_strengths(train_df)
        ht = str(df.iloc[i]["HomeTeam"]).strip()
        at = str(df.iloc[i]["AwayTeam"]).strip()
        if ht not in pool or at not in pool or ht == at:
            continue
        lh = max(pool[ht]["att_h"] * pool[at]["def_a"] * avg_h * pool[ht]["mom_att"], 0.2)
        la = max(pool[at]["att_a"] * pool[ht]["def_h"] * avg_a * pool[at]["mom_att"], 0.2)
        mk = predict_all_markets(lh, la)
        fthg = float(df.iloc[i]["FTHG"])
        ftag = float(df.iloc[i]["FTAG"])
        actual_1x2 = "Home" if fthg > ftag else ("Draw" if fthg == ftag else "Away")
        pred_1x2 = max(mk["1X2"], key=mk["1X2"].get)
        actual_btts = 1.0 if (fthg > 0 and ftag > 0) else 0.0
        pred_btts = 1.0 if mk["BTTS"]["Yes"] >= 0.5 else 0.0
        actual_o25 = 1.0 if (fthg + ftag) > 2.5 else 0.0
        pred_o25 = 1.0 if mk["Over/Under"]["Over 2.5"] >= 0.5 else 0.0
        correct_1x2 += 1 if actual_1x2 == pred_1x2 else 0
        correct_btts += 1 if actual_btts == pred_btts else 0
        correct_o25 += 1 if actual_o25 == pred_o25 else 0
        brier_btts.append((mk["BTTS"]["Yes"] - actual_btts) ** 2)
        brier_o25.append((mk["Over/Under"]["Over 2.5"] - actual_o25) ** 2)
        total += 1
        row = df.iloc[i]
        odds_h = row.get("AvgH", row.get("B365H", np.nan))
        odds_d = row.get("AvgD", row.get("B365D", np.nan))
        odds_a = row.get("AvgA", row.get("B365A", np.nan))
        if pd.notna(odds_h) and pd.notna(odds_d) and pd.notna(odds_a) and odds_h > 1.01:
            ev_h = mk["1X2"]["Home"] * odds_h - 1.0
            ev_d = mk["1X2"]["Draw"] * odds_d - 1.0
            ev_a = mk["1X2"]["Away"] * odds_a - 1.0
            best_ev, best_side, best_odd = max([(ev_h, "Home", odds_h), (ev_d, "Draw", odds_d), (ev_a, "Away", odds_a)], key=lambda x: x[0])
            if best_ev >= 0.05:
                bets += 1
                staked += 1.0
                if actual_1x2 == best_side:
                    wins += 1
                    profit += (best_odd - 1.0)
                else:
                    profit -= 1.0
    if total == 0:
        return None
    roi = (profit / staked * 100.0) if staked > 0 else 0.0
    return {
        "tested_matches": total,
        "acc_1x2": correct_1x2 / total,
        "acc_btts": correct_btts / total,
        "acc_o25": correct_o25 / total,
        "brier_btts": float(np.mean(brier_btts)),
        "brier_o25": float(np.mean(brier_o25)),
        "value_bets": bets,
        "value_wins": wins,
        "roi_pct": roi,
    }


# ---------------- Live Panel ----------------
@st.fragment(run_every=60)
def live_scores_panel(league_name: str):
    code = API_COMPETITIONS.get(league_name)
    if not code:
        return
    st.markdown(f"### 🔴 LIVE SCORES — {league_name} (auto-refresh 60s)")
    live_df = fetch_live_matches(code, TOKEN)
    if live_df.empty:
        st.caption("No live matches right now.")
        return
    for _, r in live_df.iterrows():
        with st.container(border=True):
            c1, c2, c3 = st.columns([2, 2, 2])
            with c1:
                if str(r["HomeLogo"]).startswith("http"):
                    try:
                        st.image(r["HomeLogo"], width=40)
                    except Exception:
                        pass
                st.markdown(f"**🏠 {r['Home']}**")
            with c2:
                st.markdown(f"### {r['Score']}")
                st.caption(f"`{r['Status']} {r['Minute']}'`")
            with c3:
                if str(r["AwayLogo"]).startswith("http"):
                    try:
                        st.image(r["AwayLogo"], width=40)
                    except Exception:
                        pass
                st.markdown(f"**✈️ {r['Away']}**")


# ---------------- Sidebar ----------------
st.markdown("""
<div class="hero-box">
    <div class="hero-title">⚽ RESAM FOOTY</div>
    <div class="hero-sub">Multi-Bookmaker Odds for EPL, La Liga, Bundesliga, Serie A, Eredivisie, Ligue 1 • Sharp Power De-vig • Lethal Edge Scanner • UCL/Europa/Conference</div>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.header("⚙️ Setup")
    league_name = st.selectbox("Select League", ALL_LEAGUES)

    min_ev = st.slider("Min EV % for Value Scanner", 0.0, 15.0, 5.0, 0.5)

    if not TOKEN:
        st.divider()
        st.subheader("🔑 API Token")
        manual_token = st.text_input("football-data.org Token", type="password")
        if manual_token.strip():
            TOKEN = manual_token.strip()
    if not APIFY_TOKEN:
        manual_apify = st.text_input("Apify Token (optional)", type="password")
        if manual_apify.strip():
            APIFY_TOKEN = manual_apify.strip()

    st.divider()
    st.subheader("📰 Apify News Sentiment")
    use_news = st.checkbox("Adjust predictions with news sentiment", value=bool(APIFY_TOKEN))
    if APIFY_TOKEN:
        st.caption("✅ Apify token loaded")
    else:
        st.caption("⚠️ No Apify token entered")

    st.divider()
    st.subheader("📥 Upload CSV (Extra Fixtures)")
    uploaded = st.file_uploader("CSV with HomeTeam, AwayTeam, FTHG, FTAG", type=["csv"])
    uploaded_hist, uploaded_upc = pd.DataFrame(), pd.DataFrame()
    if uploaded is not None:
        try:
            up_df = pd.read_csv(uploaded, encoding="latin1", on_bad_lines="skip")
            rename = {
                "home": "HomeTeam", "Home": "HomeTeam", "home_team": "HomeTeam", "HomeTeam": "HomeTeam",
                "away": "AwayTeam", "Away": "AwayTeam", "away_team": "AwayTeam", "AwayTeam": "AwayTeam",
                "ft_home": "FTHG", "home_goals": "FTHG", "HG": "FTHG", "FTHG": "FTHG",
                "ft_away": "FTAG", "away_goals": "FTAG", "AG": "FTAG", "FTAG": "FTAG",
            }
            up_df = up_df.rename(columns=rename)
            if {"HomeTeam", "AwayTeam"}.issubset(up_df.columns):
                up_df["HomeTeam"] = up_df["HomeTeam"].astype(str).str.strip()
                up_df["AwayTeam"] = up_df["AwayTeam"].astype(str).str.strip()
                if "FTHG" in up_df.columns and "FTAG" in up_df.columns:
                    up_df["FTHG"] = pd.to_numeric(up_df["FTHG"], errors="coerce")
                    up_df["FTAG"] = pd.to_numeric(up_df["FTAG"], errors="coerce")
                    uploaded_hist = up_df.dropna(subset=["FTHG", "FTAG"]).copy()
                    uploaded_upc = up_df[up_df["FTHG"].isna() | up_df["FTAG"].isna()].copy()
                else:
                    uploaded_upc = up_df.copy()
                st.success(f"Loaded: {len(uploaded_hist)} results, {len(uploaded_upc)} fixtures")
        except Exception as e:
            st.warning(f"CSV parse error: {e}")

    if st.button("🔄 Reload Data"):
        st.cache_data.clear()
        st.rerun()

if not TOKEN and league_name in API_COMPETITIONS:
    st.error("football-data.org token missing. Add FOOTBALL_DATA_TOKEN in Streamlit Secrets or enter it in the sidebar.")
    st.stop()

# ---------------- Load Competition ----------------
history_df, upcoming_df = pd.DataFrame(), pd.DataFrame()
pool, avg_h, avg_a = {}, 1.4, 1.1

if league_name in UK_LEAGUE_CODES:
    # Load results + fixtures + multi-bookmaker odds from football-data.co.uk
    code = UK_LEAGUE_CODES[league_name]
    with st.spinner(f"Loading {league_name} ({code}) from football-data.co.uk..."):
        history_df, upcoming_df = fetch_uk_league_data(code)
        if not history_df.empty:
            pool, avg_h, avg_a = compute_strengths(history_df)

elif league_name in API_COMPETITIONS:
    code = API_COMPETITIONS[league_name]
    with st.spinner(f"Loading {league_name} from football-data.org..."):
        history_df, upcoming_df = fetch_api_matches(code, TOKEN)
    if not history_df.empty:
        pool, avg_h, avg_a = compute_strengths(history_df)

elif league_name in CSV_COMPETITIONS:
    urls = CSV_COMPETITIONS[league_name]
    with st.spinner(f"Loading {league_name} from open-matchday..."):
        history_df, upcoming_df = fetch_open_matchday_csv(urls)
    if not history_df.empty:
        pool, avg_h, avg_a = compute_strengths(history_df)

# Merge uploaded CSV
if not uploaded_hist.empty:
    history_df = pd.concat([history_df, uploaded_hist], ignore_index=True) if not history_df.empty else uploaded_hist
    c_pool, c_h, c_a = compute_strengths(uploaded_hist)
    pool.update(c_pool)
    avg_h, avg_a = c_h, c_a
if not uploaded_upc.empty:
    upcoming_df = pd.concat([upcoming_df, uploaded_upc], ignore_index=True) if not upcoming_df.empty else uploaded_upc

# Attach UK odds for UCL/other if available (rare)
if league_name not in UK_LEAGUE_CODES and not upcoming_df.empty and league_name in API_COMPETITIONS:
    pass

if not upcoming_df.empty:
    upcoming_df = upcoming_df.head(20).copy()

# Ensure all upcoming teams in pool & attach logos via TheSportsDB
if not upcoming_df.empty:
    for idx, row in upcoming_df.iterrows():
        ht = str(row.get("HomeTeam", "")).strip()
        at = str(row.get("AwayTeam", "")).strip()
        if ht and ht not in pool:
            pool[ht] = {"att_h": 1.0, "def_h": 1.0, "att_a": 1.0, "def_a": 1.0,
                        "mom_att": 1.0, "mom_def": 1.0, "matches": 0}
        if at and at not in pool:
            pool[at] = {"att_h": 1.0, "def_h": 1.0, "att_a": 1.0, "def_a": 1.0,
                        "mom_att": 1.0, "mom_def": 1.0, "matches": 0}
        if "HomeLogo" not in upcoming_df.columns or pd.isna(row.get("HomeLogo")) or not str(row.get("HomeLogo", "")).startswith("http"):
            upcoming_df.at[idx, "HomeLogo"] = get_team_logo(ht)
        if "AwayLogo" not in upcoming_df.columns or pd.isna(row.get("AwayLogo")) or not str(row.get("AwayLogo", "")).startswith("http"):
            upcoming_df.at[idx, "AwayLogo"] = get_team_logo(at)

if not pool:
    st.warning("No data loaded. Check your API token or try another competition / upload CSV.")
    st.stop()

# ---------------- Live Scores ----------------
if league_name in API_COMPETITIONS and TOKEN:
    live_scores_panel(league_name)
    st.divider()

# ---------------- Pre-compute predictions & Lethal Edge Scanner ----------------
match_cache = []
scanner_rows = []

for _, row in upcoming_df.head(20).iterrows():
    ht = str(row.get("HomeTeam", "")).strip()
    at = str(row.get("AwayTeam", "")).strip()
    if not ht or not at or ht == at:
        continue

    lh_base = pool[ht]["att_h"] * pool[at]["def_a"] * avg_h * pool[ht]["mom_att"] * pool[at]["mom_def"]
    la_base = pool[at]["att_a"] * pool[ht]["def_h"] * avg_a * pool[at]["mom_att"] * pool[ht]["mom_def"]

    home_sent, home_label = 0.0, "Neutral"
    away_sent, away_label = 0.0, "Neutral"
    if use_news and APIFY_TOKEN:
        home_sent, home_label = fetch_team_sentiment(ht, APIFY_TOKEN)
        away_sent, away_label = fetch_team_sentiment(at, APIFY_TOKEN)

    lh = max(lh_base * (1.0 + home_sent * 0.10), 0.2)
    la = max(la_base * (1.0 + away_sent * 0.10), 0.2)
    markets = predict_all_markets(lh, la)

    match_cache.append((row, ht, at, lh, la, markets, home_sent, home_label, away_sent, away_label))

    oh = row.get("MaxH", row.get("AvgH", row.get("B365H", np.nan)))
    od = row.get("MaxD", row.get("AvgD", row.get("B365D", np.nan)))
    oa = row.get("MaxA", row.get("AvgA", row.get("B365A", np.nan)))
    oo25 = row.get("Max>2.5", row.get("Avg>2.5", row.get("B365>2.5", np.nan)))
    obtts = row.get("MaxBTTS", row.get("AvgBTTS", row.get("B365BTTS", np.nan)))

    if pd.notna(oh) and pd.notna(od) and pd.notna(oa) and oh > 1.01 and od > 1.01 and oa > 1.01:
        fair_1x2, overround = devig_power([oh, od, oa])
        checks = [
            ("Home Win", markets["1X2"]["Home"], oh, fair_1x2[0]),
            ("Draw", markets["1X2"]["Draw"], od, fair_1x2[1]),
            ("Away Win", markets["1X2"]["Away"], oa, fair_1x2[2]),
        ]
        if pd.notna(oo25) and oo25 > 1.01:
            checks.append(("Over 2.5", markets["Over/Under"]["Over 2.5"], oo25, 1.0 / oo25))
        if pd.notna(obtts) and obtts > 1.01:
            checks.append(("BTTS Yes", markets["BTTS"]["Yes"], obtts, 1.0 / obtts))

        for label, mprob, odds, fairp in checks:
            v = calculate_value(mprob, odds, fairp)
            if v and v["ev_pct"] >= min_ev:
                conf = confidence_badge(mprob)
                if "🔴" in conf:
                    continue
                scanner_rows.append({
                    "Match": f"{ht} vs {at}",
                    "Kickoff": str(row.get("Kickoff", "TBA")),
                    "Market": label,
                    "Model %": f"{mprob*100:.1f}%",
                    "Sharp Fair %": f"{fairp*100:.1f}%",
                    "Best Odds": f"{odds:.2f}",
                    "EV %": round(v["ev_pct"], 1),
                    "¼ Kelly %": round(v["quarter_kelly_pct"], 1),
                    "Margin %": round(overround, 1),
                    "Confidence": conf,
                })

# ---------------- Lethal Edge Scanner UI ----------------
if scanner_rows:
    st.subheader("🔥 Lethal Edge Scanner (Best Value Bets)")
    scan_df = pd.DataFrame(scanner_rows).sort_values("EV %", ascending=False).reset_index(drop=True)
    st.dataframe(scan_df, width="stretch", hide_index=True)
    st.caption(f"Showing bets with EV ≥ {min_ev:.1f}% using best available bookmaker odds. Only bet if EV ≥ 5%, confidence ≥ Medium, margin < 8%.")
    st.divider()

# ---------------- Upcoming Matches ----------------
st.subheader(f"📅 Upcoming Matches & Markets — {league_name}")

if match_cache:
    for row, ht, at, lh, la, markets, home_sent, home_label, away_sent, away_label in match_cache:
        home_logo = str(row.get("HomeLogo", "") or "").strip()
        away_logo = str(row.get("AwayLogo", "") or "").strip()
        kickoff = str(row.get("Kickoff", "TBA"))

        with st.container(border=True):
            c1, c2, c3 = st.columns([2, 2, 2])
            with c1:
                if home_logo.startswith("http"):
                    try:
                        st.image(home_logo, width=48)
                    except Exception:
                        pass
                st.markdown(f"**🏠 {ht}**")
                if use_news and APIFY_TOKEN:
                    st.caption(f"📰 {home_label} ({home_sent:+.2f})")
            with c2:
                st.markdown(f"**🕒 {kickoff}**")
                st.caption(f"xG: {lh:.2f} — {la:.2f}")
            with c3:
                if away_logo.startswith("http"):
                    try:
                        st.image(away_logo, width=48)
                    except Exception:
                        pass
                st.markdown(f"**✈️ {at}**")
                if use_news and APIFY_TOKEN:
                    st.caption(f"📰 {away_label} ({away_sent:+.2f})")

            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("Home", f"{markets['1X2']['Home']*100:.1f}%", help=confidence_badge(markets["1X2"]["Home"]))
            m2.metric("Draw", f"{markets['1X2']['Draw']*100:.1f}%", help=confidence_badge(markets["1X2"]["Draw"]))
            m3.metric("Away", f"{markets['1X2']['Away']*100:.1f}%", help=confidence_badge(markets["1X2"]["Away"]))
            m4.metric("Over 2.5", f"{markets['Over/Under']['Over 2.5']*100:.1f}%", help=confidence_badge(markets["Over/Under"]["Over 2.5"]))
            m5.metric("BTTS Yes", f"{markets['BTTS']['Yes']*100:.1f}%", help=confidence_badge(markets["BTTS"]["Yes"]))

            # Show best available bookmaker odds if present
            if "MaxH" in row and pd.notna(row["MaxH"]) and float(row["MaxH"]) > 1.01:
                st.caption(
                    f"🏦 Best Available Odds — Home `{row['MaxH']:.2f}` | Draw `{row['MaxD']:.2f}` | Away `{row['MaxA']:.2f}`"
                    + (f" | Over 2.5 `{row['Max>2.5']:.2f}`" if "Max>2.5" in row and pd.notna(row["Max>2.5"]) else "")
                    + (f" | BTTS `{row['MaxBTTS']:.2f}`" if "MaxBTTS" in row and pd.notna(row["MaxBTTS"]) else "")
                )

            st.caption(
                f"Confidence — Home: {confidence_badge(markets['1X2']['Home'])} | "
                f"Over 2.5: {confidence_badge(markets['Over/Under']['Over 2.5'])} | "
                f"BTTS: {confidence_badge(markets['BTTS']['Yes'])}"
            )

            top_str = " | ".join([f"{s} ({p:.1f}%)" for s, p in markets["Correct Score"][:3]])
            st.caption(f"🎯 Top scorelines: {top_str}")

            render_value_calculator(markets, ht, at, kickoff, row)

            with st.expander("📊 View All Markets (SportyBet Style)"):
                render_all_markets(markets)
else:
    st.info("No upcoming fixtures found for this competition. Upload a CSV in the sidebar to add fixtures.")

# ---------------- Backtest ----------------
if not history_df.empty and len(history_df) >= 30:
    with st.expander("📈 Model Backtest (Accuracy + Simulated Value Betting ROI)"):
        st.caption("Walk-forward test using historical bookmaker odds (Avg/Bet365) to simulate flat-stake betting when EV ≥ 5%.")
        if st.button("Run Backtest"):
            with st.spinner("Running backtest..."):
                bt = run_backtest(history_df)
            if bt:
                c1, c2, c3 = st.columns(3)
                c1.metric("1X2 Accuracy", f"{bt['acc_1x2']*100:.1f}%")
                c2.metric("BTTS Accuracy", f"{bt['acc_btts']*100:.1f}%")
                c3.metric("Over 2.5 Accuracy", f"{bt['acc_o25']*100:.1f}%")

                c4, c5, c6 = st.columns(3)
                c4.metric("BTTS Brier", f"{bt['brier_btts']:.3f}")
                c5.metric("Over 2.5 Brier", f"{bt['brier_o25']:.3f}")
                c6.metric("Value Bets / Wins", f"{bt['value_bets']} / {bt['value_wins']}")

                st.metric("Simulated ROI % (1X2 Value Bets)", f"{bt['roi_pct']:+.1f}%")
            else:
                st.info("Not enough matches to backtest.")

# ---------------- Manual Match Predictor ----------------
st.divider()
st.subheader("🎯 Custom Match Predictor — All Markets")

teams = sorted(pool.keys())
if len(teams) >= 2:
    c1, c2 = st.columns(2)
    with c1:
        home_team = st.selectbox("🏠 Home Team", teams, index=0)
    with c2:
        away_team = st.selectbox("✈️ Away Team", teams, index=1)

    if home_team != away_team:
        lh_base = pool[home_team]["att_h"] * pool[away_team]["def_a"] * avg_h * pool[home_team]["mom_att"] * pool[away_team]["mom_def"]
        la_base = pool[away_team]["att_a"] * pool[home_team]["def_h"] * avg_a * pool[away_team]["mom_att"] * pool[home_team]["mom_def"]

        home_sent, home_label = 0.0, "Neutral"
        away_sent, away_label = 0.0, "Neutral"
        if use_news and APIFY_TOKEN:
            home_sent, home_label = fetch_team_sentiment(home_team, APIFY_TOKEN)
            away_sent, away_label = fetch_team_sentiment(away_team, APIFY_TOKEN)

        lh = max(lh_base * (1.0 + home_sent * 0.10), 0.2)
        la = max(la_base * (1.0 + away_sent * 0.10), 0.2)
        markets = predict_all_markets(lh, la)

        st.markdown(f"### {home_team} vs {away_team}")
        st.caption(f"Expected Goals: {home_team} {lh:.2f} — {la:.2f} {away_team}")

        c1, c2, c3 = st.columns(3)
        c1.metric("🏠 Home", f"{markets['1X2']['Home']*100:.1f}%")
        c2.metric("🤝 Draw", f"{markets['1X2']['Draw']*100:.1f}%")
        c3.metric("✈️ Away", f"{markets['1X2']['Away']*100:.1f}%")
        c4, c5 = st.columns(2)
        c4.metric("⚽ Over 2.5", f"{markets['Over/Under']['Over 2.5']*100:.1f}%")
        c5.metric("🥅 BTTS Yes", f"{markets['BTTS']['Yes']*100:.1f}%")

        st.caption(
            f"Confidence — Home: {confidence_badge(markets['1X2']['Home'])} | "
            f"Over 2.5: {confidence_badge(markets['Over/Under']['Over 2.5'])} | "
            f"BTTS: {confidence_badge(markets['BTTS']['Yes'])}"
        )

        if use_news and APIFY_TOKEN:
            st.caption(f"📰 News Sentiment — {home_team}: {home_label} ({home_sent:+.2f}) | {away_team}: {away_label} ({away_sent:+.2f})")

        render_all_markets(markets)
    else:
        st.warning("Pick two different teams.")
else:
    st.info("Not enough teams in database to run manual prediction.")

st.caption("Statistical estimates only — not betting advice. Data by football-data.co.uk, football-data.org, TheSportsDB, open-matchday & Apify.")