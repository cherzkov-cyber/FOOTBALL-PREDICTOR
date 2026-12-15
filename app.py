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

# ---------------- Config ----------------
BASE_URL = "https://api.football-data.org/v4"
APIFY_ACTOR = "complex_intricate_networks~google-news-sports-scraper"
DIXON_COLES_RHO = -0.13

# TheSportsDB free key & EPL league ID
TSDB_BASE = "https://www.thesportsdb.com/api/v1/json/123"
TSDB_EPL_ID = "4328"

EPL_UK_URLS = [
    "https://www.football-data.co.uk/mmz4281/2627/E0.csv",
    "https://www.football-data.co.uk/mmz4281/2526/E0.csv",
]
EPL_FIXTURES_UK_URL = "https://www.football-data.co.uk/fixtures.csv"


def get_secret(name: str) -> str:
    try:
        return str(st.secrets.get(name, "")).strip()
    except Exception:
        return ""


TOKEN = get_secret("FOOTBALL_DATA_TOKEN")
APIFY_TOKEN = get_secret("APIFY_TOKEN")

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

ALL_LEAGUES = list(API_COMPETITIONS.keys()) + list(CSV_COMPETITIONS.keys()) + ["CAF Champions League"]

CAF_TEAMS = {
    "Al Ahly (EGY)": (1.45, 0.65),
    "Zamalek (EGY)": (1.25, 0.75),
    "Wydad Casablanca (MAR)": (1.30, 0.70),
    "Raja Casablanca (MAR)": (1.20, 0.75),
    "Esperance de Tunis (TUN)": (1.30, 0.68),
    "Etoile du Sahel (TUN)": (1.15, 0.80),
    "Mamelodi Sundowns (RSA)": (1.35, 0.68),
    "Orlando Pirates (RSA)": (1.15, 0.80),
    "TP Mazembe (COD)": (1.25, 0.75),
    "AS Vita Club (COD)": (1.10, 0.85),
    "Simba SC (TAN)": (1.15, 0.82),
    "Young Africans (TAN)": (1.10, 0.85),
    "Petro de Luanda (ANG)": (1.20, 0.75),
    "CR Belouizdad (ALG)": (1.10, 0.85),
    "MC Alger (ALG)": (1.15, 0.80),
    "RS Berkane (MAR)": (1.20, 0.72),
    "Al Hilal Omdurman (SUD)": (1.15, 0.80),
}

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
    """Team badge via TheSportsDB search (free key 123)."""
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
    """Fetch next & past events for a league from TheSportsDB (free v1)."""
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


# ---------------- football-data.co.uk EPL ONLY ----------------
@st.cache_data(ttl=3600, show_spinner=False)
def fetch_epl_uk_data():
    frames = []
    for url in EPL_UK_URLS:
        try:
            r = requests.get(url, timeout=15)
            if r.status_code == 200 and len(r.content) > 100:
                df = pd.read_csv(StringIO(r.text), encoding="latin1", on_bad_lines="skip")
                if "HomeTeam" in df.columns and "AwayTeam" in df.columns:
                    df["SeasonRank"] = 0 if "2627" in url else 1
                    frames.append(df)
        except Exception:
            continue
    try:
        rf = requests.get(EPL_FIXTURES_UK_URL, timeout=15)
        if rf.status_code == 200 and len(rf.content) > 100:
            fdf = pd.read_csv(StringIO(rf.text), encoding="latin1", on_bad_lines="skip")
            if "Div" in fdf.columns:
                fdf = fdf[fdf["Div"].astype(str).str.upper() == "E0"].copy()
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
    for c in ["FTHG", "FTAG", "HST", "AST", "HS", "AS"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    for c in ["B365H", "B365D", "B365A", "PSH", "PSD", "PSA", "AvgH", "AvgD", "AvgA",
              "MaxH", "MaxD", "MaxA", "B365>2.5", "B365<2.5", "Avg>2.5", "Avg<2.5"]:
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
            for col in ["B365H", "B365D", "B365A", "AvgH", "AvgD", "AvgA",
                        "MaxH", "MaxD", "MaxA", "B365>2.5", "B365<2.5", "Avg>2.5", "Avg<2.5"]:
                if col in match.index and pd.notna(match[col]):
                    out.at[idx, col] = match[col]
    return out


# ---------------- Live Scores (football-data.org) ----------------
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


# ---------------- Data Fetchers (Other Leagues) ----------------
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


# ---------------- Value Bet Logic ----------------
def calculate_value(model_prob: float, decimal_odds: float):
    if not decimal_odds or decimal_odds <= 1.01:
        return None
    implied = 1.0 / decimal_odds
    ev = (model_prob * decimal_odds) - 1.0
    kelly = ((model_prob * decimal_odds) - 1.0) / (decimal_odds - 1.0) if decimal_odds > 1 else 0.0
    return {"implied_prob": implied, "ev_pct": ev * 100.0, "quarter_kelly_pct": max(kelly * 0.25 * 100.0, 0.0)}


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


def render_value_calculator(markets: dict, ht: str, at: str, kickoff: str, row: pd.Series):
    """Auto value bet calculator using football-data.co.uk odds if present, else manual."""
    with st.expander("💰 Value Bet Calculator vs Bookmaker Odds"):
        # Auto odds from football-data.co.uk if available
        auto_h = row.get("AvgH", np.nan) if "AvgH" in row else np.nan
        auto_d = row.get("AvgD", np.nan) if "AvgD" in row else np.nan
        auto_a = row.get("AvgA", np.nan) if "AvgA" in row else np.nan
        auto_o25 = row.get("Avg>2.5", np.nan) if "Avg>2.5" in row else np.nan
        if pd.notna(auto_h) and auto_h > 1:
            st.success("Odds auto-loaded from football-data.co.uk (Market Average)")
        c1, c2, c3 = st.columns(3)
        odd_h = c1.number_input(f"{ht} Win Odds", min_value=1.01, value=float(auto_h) if pd.notna(auto_h) and auto_h > 1 else 1.80, step=0.01, key=f"oh_{ht}_{at}_{kickoff}")
        odd_d = c2.number_input("Draw Odds", min_value=1.01, value=float(auto_d) if pd.notna(auto_d) and auto_d > 1 else 3.50, step=0.01, key=f"od_{ht}_{at}_{kickoff}")
        odd_a = c3.number_input(f"{at} Win Odds", min_value=1.01, value=float(auto_a) if pd.notna(auto_a) and auto_a > 1 else 4.00, step=0.01, key=f"oa_{ht}_{at}_{kickoff}")
        c4, c5 = st.columns(2)
        odd_o25 = c4.number_input("Over 2.5 Odds", min_value=1.01, value=float(auto_o25) if pd.notna(auto_o25) and auto_o25 > 1 else 1.75, step=0.01, key=f"o25_{ht}_{at}_{kickoff}")
        odd_btts = c5.number_input("BTTS Yes Odds", min_value=1.01, value=1.80, step=0.01, key=f"btts_{ht}_{at}_{kickoff}")
        imp_h, imp_d, imp_a = 1/odd_h, 1/odd_d, 1/odd_a
        overround = (imp_h + imp_d + imp_a - 1.0) * 100.0
        st.caption(f"Bookmaker 1X2 margin (overround): **{overround:.1f}%**")
        checks = [
            ("Home Win", markets["1X2"]["Home"], odd_h),
            ("Draw", markets["1X2"]["Draw"], odd_d),
            ("Away Win", markets["1X2"]["Away"], odd_a),
            ("Over 2.5", markets["Over/Under"]["Over 2.5"], odd_o25),
            ("BTTS Yes", markets["BTTS"]["Yes"], odd_btts),
        ]
        rows = []
        for label, mprob, odds in checks:
            v = calculate_value(mprob, odds)
            if v:
                status = "✅ VALUE" if v["ev_pct"] >= 5.0 else ("⚠️ Marginal" if v["ev_pct"] > 0 else "❌ No edge")
                rows.append({
                    "Market": label,
                    "Model %": f"{mprob*100:.1f}%",
                    "Bookmaker Fair %": f"{(v['implied_prob']/(imp_h+imp_d+imp_a)*100) if label in ['Home Win','Draw','Away Win'] else v['implied_prob']*100:.1f}%",
                    "Odds": f"{odds:.2f}",
                    "EV %": f"{v['ev_pct']:+.1f}%",
                    "¼ Kelly": f"{v['quarter_kelly_pct']:.1f}%",
                    "Verdict": status,
                })
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)


# ---------------- Live Scores Panel ----------------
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
                if r["HomeLogo"].startswith("http"):
                    try:
                        st.image(r["HomeLogo"], width=40)
                    except Exception:
                        pass
                st.markdown(f"**🏠 {r['Home']}**")
            with c2:
                st.markdown(f"### {r['Score']}")
                st.caption(f"`{r['Status']} {r['Minute']}'`")
            with c3:
                if r["AwayLogo"].startswith("http"):
                    try:
                        st.image(r["AwayLogo"], width=40)
                    except Exception:
                        pass
                st.markdown(f"**✈️ {r['Away']}**")


# ---------------- Sidebar ----------------
st.markdown("""
<div class="hero-box">
    <div class="hero-title">⚽ RESAM FOOTY</div>
    <div class="hero-sub">TheSportsDB + football-data.co.uk EPL Odds • Dixon-Coles • All SportyBet Markets • Live Scores</div>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.header("⚙️ Setup")
    league_name = st.selectbox("Select League", ALL_LEAGUES)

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
        st.caption("⚠️ No Apify token entered (news adjustment off)")

    st.divider()
    st.subheader("📥 Upload CSV (CAF / Extra Fixtures)")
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

if league_name == "Premier League (England)":
    # Prefer football-data.co.uk E0 for EPL (includes odds)
    with st.spinner("Loading Premier League from football-data.co.uk + TheSportsDB..."):
        history_df, upcoming_df = fetch_epl_uk_data()
        if not history_df.empty:
            pool, avg_h, avg_a = compute_strengths(history_df)
        # Also pull TheSportsDB next events to enrich fixtures
        tsdb_next, tsdb_past = fetch_tsdb_league_events(TSDB_EPL_ID)
        if not tsdb_next.empty:
            # Map to upcoming schema
            tsdb_up = pd.DataFrame({
                "HomeTeam": tsdb_next.get("strHomeTeam", ""),
                "AwayTeam": tsdb_next.get("strAwayTeam", ""),
                "Kickoff": tsdb_next.get("strTimestamp", tsdb_next.get("dateEvent", "TBA")),
            })
            tsdb_up["HomeTeam"] = tsdb_up["HomeTeam"].astype(str).str.strip()
            tsdb_up["AwayTeam"] = tsdb_up["AwayTeam"].astype(str).str.strip()
            if upcoming_df.empty:
                upcoming_df = tsdb_up
            else:
                # Merge & dedupe with UK fixtures
                upcoming_df = pd.concat([upcoming_df, tsdb_up], ignore_index=True).drop_duplicates(
                    subset=["HomeTeam", "AwayTeam", "Kickoff"]
                ).reset_index(drop=True)
        if not tsdb_past.empty and history_df.empty:
            # Fallback if UK CSV empty
            tsdb_hist = pd.DataFrame({
                "HomeTeam": tsdb_past.get("strHomeTeam", ""),
                "AwayTeam": tsdb_past.get("strAwayTeam", ""),
                "FTHG": pd.to_numeric(tsdb_past.get("intHomeScore"), errors="coerce"),
                "FTAG": pd.to_numeric(tsdb_past.get("intAwayScore"), errors="coerce"),
                "Kickoff": tsdb_past.get("strTimestamp", tsdb_past.get("dateEvent", "TBA")),
            }).dropna(subset=["FTHG", "FTAG"])
            if not tsdb_hist.empty:
                history_df = tsdb_hist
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

elif league_name == "CAF Champions League":
    pool = {t: {"att_h": a, "def_h": d, "att_a": a * 0.9, "def_a": d * 1.1,
                "mom_att": 1.0, "mom_def": 1.0, "matches": 0}
            for t, (a, d) in CAF_TEAMS.items()}
    avg_h, avg_a = 1.35, 1.00

# Merge uploaded CSV
if not uploaded_hist.empty:
    history_df = pd.concat([history_df, uploaded_hist], ignore_index=True) if not history_df.empty else uploaded_hist
    c_pool, c_h, c_a = compute_strengths(uploaded_hist)
    pool.update(c_pool)
    avg_h, avg_a = c_h, c_a
if not uploaded_upc.empty:
    upcoming_df = pd.concat([upcoming_df, uploaded_upc], ignore_index=True) if not upcoming_df.empty else uploaded_upc

# Attach football-data.co.uk odds to EPL upcoming
if league_name == "Premier League (England)" and not upcoming_df.empty:
    uk_hist, uk_upc = fetch_epl_uk_data()
    if not uk_upc.empty:
        upcoming_df = attach_uk_odds(upcoming_df, uk_upc)

if not upcoming_df.empty:
    upcoming_df = upcoming_df.head(20).copy()

# Ensure all upcoming teams in pool & logos via TheSportsDB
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

# ---------------- Live Scores Panel ----------------
if league_name in API_COMPETITIONS and TOKEN:
    live_scores_panel(league_name)
    st.divider()

# ---------------- Upcoming Matches ----------------
st.subheader(f"📅 Upcoming Matches & Markets — {league_name}")

if not upcoming_df.empty:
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

            st.caption(
                f"Confidence — Home: {confidence_badge(markets['1X2']['Home'])} | "
                f"Over 2.5: {confidence_badge(markets['Over/Under']['Over 2.5'])} | "
                f"BTTS: {confidence_badge(markets['BTTS']['Yes'])}"
            )

            top_str = " | ".join([f"{s} ({p:.1f}%)" for s, p in markets["Correct Score"][:3]])
            st.caption(f"🎯 Top scorelines: {top_str}")

            # Value Bet Calculator (auto odds for EPL)
            render_value_calculator(markets, ht, at, kickoff, row)

            with st.expander("📊 View All Markets (SportyBet Style)"):
                render_all_markets(markets)
else:
    st.info("No upcoming fixtures found for this competition. Upload a CSV in the sidebar to add fixtures.")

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

st.caption("Statistical estimates only — not betting advice. Data by football-data.org, football-data.co.uk, TheSportsDB, open-matchday & Apify.")