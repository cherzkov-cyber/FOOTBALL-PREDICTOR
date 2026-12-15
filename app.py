import streamlit as st
import pandas as pd
import numpy as np
import math
import re
import requests
from datetime import datetime
from io import StringIO

st.set_page_config(
    page_title="MORBIUS",
    page_icon="🧬",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# ---------------- MORBIUS SportyBet Mobile Styling ----------------
st.markdown("""
<style>
    .block-container { padding-top: 0.5rem; padding-bottom: 6rem; max-width: 500px; margin: auto; }
    .stApp { background: #0a0e14; color: #f1f5f9; font-family: "Times New Roman", Times, serif; }
    h1, h2, h3, h4, h5, h6, p, div, label, button, select, input {
        font-family: "Times New Roman", Times, serif;
    }
    /* Protect Streamlit material icons from serif override */
    span[data-testid="stIconMaterial"],
    .material-symbols-rounded,
    [data-testid="stExpanderToggleIcon"],
    [class*="material-symbols"] {
        font-family: "Material Symbols Rounded", "Material Icons", sans-serif !important;
    }
    .sb-header {
        background: #131a24; padding: 10px 14px; border-bottom: 1px solid #1f2a37;
        display: flex; justify-content: space-between; align-items: center;
        margin: -1rem -1rem 10px -1rem; border-radius: 0 0 10px 10px;
    }
    .sb-logo { font-size: 1.25rem; font-weight: 800; color: #00b74a; letter-spacing: -0.5px; }
    .sb-balance { font-size: 0.72rem; color: #8b98a8; background: #1f2a37; padding: 3px 8px; border-radius: 12px; }
    .sb-pill {
        display: inline-block; background: #1f2a37; color: #cbd5e1; padding: 5px 12px;
        border-radius: 20px; font-size: 0.72rem; font-weight: 600; margin-right: 6px; margin-bottom: 8px;
    }
    .sb-pill.active { background: #00b74a; color: #000; }
    .sb-league {
        background: #131a24; padding: 8px 12px; border-radius: 8px 8px 0 0;
        border: 1px solid #1f2a37; border-bottom: none; font-size: 0.82rem;
        font-weight: 700; color: #00b74a; display: flex; justify-content: space-between;
        align-items: center; margin-top: 10px;
    }
    .sb-league-meta { font-size: 0.68rem; color: #8b98a8; font-weight: 400; }
    .sb-match {
        background: #131a24; border: 1px solid #1f2a37; border-top: none;
        padding: 10px 12px; margin-bottom: 0;
    }
    .sb-match:last-child { border-radius: 0 0 8px 8px; margin-bottom: 10px; }
    .sb-teams { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
    .sb-team { font-size: 0.82rem; font-weight: 700; color: #f1f5f9; width: 42%; display: flex; align-items: center; gap: 5px; }
    .sb-team.away { text-align: right; justify-content: flex-end; }
    .sb-team img { width: 20px; height: 20px; object-fit: contain; }
    .sb-time { font-size: 0.68rem; color: #8b98a8; text-align: center; width: 16%; }
    .sb-score { font-size: 1rem; font-weight: 800; color: #00b74a; text-align: center; width: 20%; }
    .sb-live-dot {
        display: inline-block; width: 8px; height: 8px; background: #ef4444;
        border-radius: 50%; margin-right: 4px; animation: pulse 1.5s infinite;
    }
    @keyframes pulse { 0% { opacity: 1; } 50% { opacity: 0.3; } 100% { opacity: 1; } }
    .sb-odds-row { display: flex; gap: 5px; margin-top: 6px; }
    .sb-odds {
        flex: 1; background: #1f2a37; border: 1px solid #2d3a4a; border-radius: 6px;
        padding: 6px 2px; text-align: center; font-size: 0.72rem; font-weight: 700; color: #f1f5f9;
    }
    .sb-odds span { display: block; font-size: 0.58rem; color: #8b98a8; font-weight: 400; margin-bottom: 1px; }
    .sb-odds.value { border-color: #00b74a; background: #0d2818; color: #4ade80; }
    .sb-odds.model { border-color: #334155; color: #cbd5e1; }
    .sb-meta { font-size: 0.65rem; color: #8b98a8; margin-top: 5px; line-height: 1.45; }
    .sb-badge {
        display: inline-block; background: #1f2a37; padding: 2px 6px;
        border-radius: 4px; font-size: 0.62rem; margin-right: 4px; color: #cbd5e1;
    }
    .form-pill {
        display: inline-block; width: 16px; height: 16px; line-height: 16px; text-align: center;
        border-radius: 4px; font-size: 0.6rem; font-weight: 800; margin-right: 2px;
    }
    .form-pill.w { background: #0a3b1f; color: #4ade80; }
    .form-pill.d { background: #3b2a0a; color: #fbbf24; }
    .form-pill.l { background: #3b0a0a; color: #f87171; }
    .sb-social a { color: #00b74a; font-size: 0.76rem; margin-right: 8px; text-decoration: none; }
    .sb-bottom-nav {
        position: fixed; bottom: 0; left: 0; right: 0;
        background: #131a24; border-top: 1px solid #1f2a37;
        display: flex; justify-content: space-around;
        padding: 6px 0; z-index: 999; max-width: 500px; margin: auto;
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
FIXTURES_UK_URL = "https://www.football-data.co.uk/fixtures.csv"
VALUE_EV_THRESHOLD = 5.0

UK_LEAGUE_CODES = {
    "Premier League (England)": "E0",
    "La Liga (Spain)": "SP1",
    "Bundesliga (Germany)": "D1",
    "Serie A (Italy)": "I1",
    "Eredivisie (Netherlands)": "N1",
    "Ligue 1 (France)": "F1",
}

API_COMPETITIONS = {
    "Premier League (England)": "PL",
    "La Liga (Spain)": "PD",
    "Bundesliga (Germany)": "BL1",
    "Serie A (Italy)": "SA",
    "Eredivisie (Netherlands)": "DED",
    "Ligue 1 (France)": "FL1",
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

ALL_LEAGUES = list(UK_LEAGUE_CODES.keys()) + list(CSV_COMPETITIONS.keys())

ALL_ODDS_COLS = [
    "B365H", "B365D", "B365A", "B365>2.5", "B365<2.5", "B365BTTS",
    "PSH", "PSD", "PSA", "PS>2.5", "PS<2.5", "PSBTTS",
    "BFH", "BFD", "BFA", "WHH", "WHD", "WHA",
    "AvgH", "AvgD", "AvgA", "Avg>2.5", "Avg<2.5", "AvgBTTS",
    "MaxH", "MaxD", "MaxA", "Max>2.5", "Max<2.5", "MaxBTTS",
]

# ---------------- Canonical Team Resolver ----------------
def _clean(s: str) -> str:
    s = str(s or "").lower().strip()
    s = s.replace("&", "and")
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s

TEAM_CANON = {
    # England
    "hull city afc": "hull", "hull city": "hull", "hull": "hull",
    "tottenham hotspur fc": "tottenham", "tottenham hotspur": "tottenham", "tottenham": "tottenham", "spurs": "tottenham",
    "brentford fc": "brentford", "brentford": "brentford",
    "newcastle united fc": "newcastle", "newcastle united": "newcastle", "newcastle utd": "newcastle", "newcastle": "newcastle",
    "manchester city": "man city", "man city": "man city",
    "manchester united": "man united", "man united": "man united", "man utd": "man united",
    "nottingham forest": "nottm forest", "nott m forest": "nottm forest", "nottm forest": "nottm forest",
    "brighton and hove albion": "brighton", "brighton hove albion": "brighton", "brighton": "brighton",
    "afc bournemouth": "bournemouth", "bournemouth": "bournemouth",
    "wolverhampton wanderers": "wolves", "wolves": "wolves",
    "west ham united": "west ham", "west ham": "west ham",
    "leeds united": "leeds", "leeds": "leeds",
    "sheffield united": "sheffield utd", "sheffield utd": "sheffield utd",
    "coventry city": "coventry", "coventry": "coventry",
    "ipswich town": "ipswich", "ipswich": "ipswich",
    "sunderland afc": "sunderland", "sunderland": "sunderland",
    "arsenal fc": "arsenal", "arsenal": "arsenal",
    "aston villa": "aston villa",
    "chelsea fc": "chelsea", "chelsea": "chelsea",
    "crystal palace": "crystal palace",
    "everton fc": "everton", "everton": "everton",
    "fulham fc": "fulham", "fulham": "fulham",
    "liverpool fc": "liverpool", "liverpool": "liverpool",
    "burnley fc": "burnley", "burnley": "burnley",
    # Spain
    "real madrid cf": "real madrid", "real madrid": "real madrid",
    "fc barcelona": "barcelona", "barcelona": "barcelona", "barca": "barcelona",
    "atletico de madrid": "atletico madrid", "atletico madrid": "atletico madrid", "ath madrid": "atletico madrid",
    "athletic club": "athletic bilbao", "athletic bilbao": "athletic bilbao", "ath bilbao": "athletic bilbao",
    "real sociedad": "real sociedad", "sociedad": "real sociedad",
    "real betis": "real betis", "betis": "real betis",
    "villarreal cf": "villarreal", "villarreal": "villarreal",
    "sevilla fc": "sevilla", "sevilla": "sevilla",
    "valencia cf": "valencia", "valencia": "valencia",
    # Germany
    "fc bayern munchen": "bayern munich", "bayern munich": "bayern munich", "bayern": "bayern munich",
    "borussia dortmund": "dortmund", "dortmund": "dortmund", "bvb": "dortmund",
    "bayer 04 leverkusen": "leverkusen", "bayer leverkusen": "leverkusen", "leverkusen": "leverkusen",
    "rb leipzig": "leipzig", "leipzig": "leipzig",
    "eintracht frankfurt": "frankfurt", "frankfurt": "frankfurt",
    "borussia monchengladbach": "m gladbach", "m gladbach": "m gladbach", "m gladbach": "m gladbach",
    # Italy
    "inter milan": "inter", "fc internazionale milano": "inter", "inter": "inter",
    "ac milan": "milan", "milan": "milan",
    "juventus fc": "juventus", "juventus": "juventus", "juve": "juventus",
    "ssc napoli": "napoli", "napoli": "napoli",
    "as roma": "roma", "roma": "roma",
    "ss lazio": "lazio", "lazio": "lazio",
    "atalanta bc": "atalanta", "atalanta": "atalanta",
    "acf fiorentina": "fiorentina", "fiorentina": "fiorentina",
    # Netherlands
    "psv eindhoven": "psv", "psv": "psv",
    "afc ajax": "ajax", "ajax": "ajax",
    "feyenoord rotterdam": "feyenoord", "feyenoord": "feyenoord",
    "az alkmaar": "az", "az": "az",
    # France
    "paris saint germain": "psg", "paris saint germain fc": "psg", "psg": "psg",
    "olympique de marseille": "marseille", "olympique marseille": "marseille", "marseille": "marseille",
    "olympique lyonnais": "lyon", "lyon": "lyon",
    "losc lille": "lille", "lille": "lille",
    "as monaco": "monaco", "monaco": "monaco",
}


def canon(name: str) -> str:
    c = _clean(name)
    if not c:
        return ""
    if c in TEAM_CANON:
        return TEAM_CANON[c]
    # strip common suffixes
    c2 = re.sub(r"\b(fc|afc|cf|sc|club|city|united|utd|town|albion|hotspur|wanderers|rovers|athletic)\b", "", c)
    c2 = re.sub(r"\s+", " ", c2).strip()
    if c2 in TEAM_CANON:
        return TEAM_CANON[c2]
    return c2 if c2 else c


def get_secret(name: str) -> str:
    try:
        return str(st.secrets.get(name, "")).strip()
    except Exception:
        return ""


TOKEN = get_secret("FOOTBALL_DATA_TOKEN")
APIFY_TOKEN = get_secret("APIFY_TOKEN")


# ---------------- TheSportsDB: Logos + Social Media ----------------
@st.cache_data(ttl=86400, show_spinner=False)
def get_team_profile(team_name: str):
    clean = str(team_name).split("(")[0].strip()
    if not clean:
        return {}
    try:
        url = f"{TSDB_BASE}/searchteams.php?t={requests.utils.quote(clean)}"
        r = requests.get(url, timeout=8)
        if r.status_code == 200:
            teams = r.json().get("teams")
            if teams:
                t = teams[0]
                return {
                    "badge": t.get("strTeamBadge") or t.get("strTeamLogo") or "",
                    "facebook": t.get("strFacebook") or "",
                    "instagram": t.get("strInstagram") or "",
                    "twitter": t.get("strTwitter") or "",
                    "youtube": t.get("strYoutube") or "",
                    "location": t.get("strLocation") or "",
                }
    except Exception:
        pass
    return {}


# ---------------- Open-Meteo Weather ----------------
@st.cache_data(ttl=86400, show_spinner=False)
def get_coords(location: str):
    if not location:
        return None, None
    try:
        geo = requests.get(
            f"https://geocoding-api.open-meteo.com/v1/search?name={requests.utils.quote(location)}&count=1",
            timeout=8,
        ).json()
        res = geo.get("results")
        if res:
            return res[0]["latitude"], res[0]["longitude"]
    except Exception:
        pass
    return None, None


@st.cache_data(ttl=3600, show_spinner=False)
def get_match_weather(lat: float, lon: float):
    try:
        url = (
            f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
            f"&current=temperature_2m,precipitation,wind_speed_10m&timezone=auto"
        )
        r = requests.get(url, timeout=10)
        if r.status_code == 200:
            cur = r.json().get("current", {})
            return {
                "temp": cur.get("temperature_2m"),
                "precip": cur.get("precipitation"),
                "wind": cur.get("wind_speed_10m"),
            }
    except Exception:
        pass
    return {}


# ---------------- FPL Injuries (Canonical Keyed) ----------------
@st.cache_data(ttl=3600, show_spinner=False)
def fetch_fpl_injuries():
    try:
        r = requests.get("https://fantasy.premierleague.com/api/bootstrap-static/", timeout=15)
        if r.status_code != 200:
            return {}
        data = r.json()
        team_map = {}
        for t in data.get("teams", []):
            ckey = canon(t.get("name", "")) or canon(t.get("short_name", ""))
            team_map[t["id"]] = ckey
        counts = {}
        for el in data.get("elements", []):
            status = el.get("status", "")
            cost = el.get("now_cost", 0) or 0
            chance = el.get("chance_of_playing_next_round")
            if status in ("i", "s") and (cost >= 45 or (chance is not None and chance <= 50)):
                ckey = team_map.get(el.get("team"), "")
                if ckey:
                    counts[ckey] = counts.get(ckey, 0) + 1
        return counts
    except Exception:
        return {}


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
        if isinstance(art, dict) and art.get("sentimentScore") is not None:
            try:
                s = float(art["sentimentScore"])
                if 1.0 <= s <= 5.0:
                    s = (s - 3.0) / 2.0
                scores.append(max(-1.0, min(1.0, s)))
            except Exception:
                continue
    if not scores:
        return 0.0, "Neutral"
    avg = float(sum(scores) / len(scores))
    label = "Positive" if avg > 0.2 else ("Negative" if avg < -0.2 else "Neutral")
    return avg, label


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
        df["Kickoff"] = d.dt.strftime("%Y-%m-%d") + " " + t.fillna("15:00")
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
        df = df.sort_values(["SeasonRank", "Kickoff"]).reset_index(drop=True)
    history = df[df["IsFinished"]].copy()
    upcoming = df[~df["IsFinished"]].drop_duplicates(subset=["HomeTeam", "AwayTeam", "Kickoff"]).copy()
    return history, upcoming


def attach_uk_odds(upcoming_df: pd.DataFrame, uk_upcoming: pd.DataFrame) -> pd.DataFrame:
    if upcoming_df.empty or uk_upcoming.empty:
        return upcoming_df
    out = upcoming_df.copy()
    uk = uk_upcoming.copy()
    uk["_hk"] = uk["HomeTeam"].apply(canon)
    uk["_ak"] = uk["AwayTeam"].apply(canon)
    lookup = {(r["_hk"], r["_ak"]): r for _, r in uk.iterrows()}
    for idx, row in out.iterrows():
        hk = canon(row.get("HomeTeam", ""))
        ak = canon(row.get("AwayTeam", ""))
        match = lookup.get((hk, ak))
        if match is None:
            for (h, a), mr in lookup.items():
                if h == hk and a == ak:
                    match = mr
                    break
        if match is not None:
            for col in ALL_ODDS_COLS:
                if col in match.index and pd.notna(match[col]):
                    out.at[idx, col] = match[col]
    return out


@st.cache_data(ttl=30, show_spinner=False)
def fetch_live_matches(code: str, token: str):
    if not token:
        return pd.DataFrame()
    try:
        r = requests.get(
            f"{BASE_URL}/competitions/{code}/matches",
            headers={"X-Auth-Token": token},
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
        h = m.get("homeTeam", {}) or {}
        a = m.get("awayTeam", {}) or {}
        sc = m.get("score", {}).get("fullTime", {}) or {}
        rows.append({
            "Home": h.get("name", ""),
            "Away": a.get("name", ""),
            "Score": f"{sc.get('home', 0)} - {sc.get('away', 0)}",
            "Status": m.get("status", ""),
            "Minute": m.get("minute", ""),
        })
    return pd.DataFrame(rows)


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_api_matches(code: str, token: str):
    if not token:
        return pd.DataFrame(), pd.DataFrame()
    try:
        r = requests.get(f"{BASE_URL}/competitions/{code}/matches", headers={"X-Auth-Token": token}, timeout=20)
        if r.status_code == 403:
            return pd.DataFrame(), pd.DataFrame()
        r.raise_for_status()
        data = r.json()
    except Exception:
        return pd.DataFrame(), pd.DataFrame()
    rows = []
    for m in data.get("matches", []):
        utc = m.get("utcDate", "")
        try:
            kickoff = datetime.fromisoformat(utc.replace("Z", "+00:00")).strftime("%Y-%m-%d %H:%M")
        except Exception:
            kickoff = utc
        h = m.get("homeTeam", {}) or {}
        a = m.get("awayTeam", {}) or {}
        sc = m.get("score", {}).get("fullTime", {}) or {}
        fin = m.get("status", "") == "FINISHED"
        rows.append({
            "HomeTeam": h.get("name", "Unknown"),
            "AwayTeam": a.get("name", "Unknown"),
            "HomeLogo": h.get("crest", ""),
            "AwayLogo": a.get("crest", ""),
            "Kickoff": kickoff,
            "Status": m.get("status", ""),
            "FTHG": sc.get("home") if fin else np.nan,
            "FTAG": sc.get("away") if fin else np.nan,
            "IsFinished": fin,
        })
    df = pd.DataFrame(rows)
    if df.empty:
        return df, df
    hist = df[df["IsFinished"] & df["FTHG"].notna() & df["FTAG"].notna()].copy()
    upc = df[~df["IsFinished"]].copy()
    hist["FTHG"] = pd.to_numeric(hist["FTHG"], errors="coerce")
    hist["FTAG"] = pd.to_numeric(hist["FTAG"], errors="coerce")
    hist = hist.dropna(subset=["FTHG", "FTAG"])
    if not hist.empty:
        hist = hist.sort_values("Kickoff").reset_index(drop=True)
    if not upc.empty:
        upc = upc.sort_values("Kickoff").reset_index(drop=True)
    return hist, upc


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_open_matchday_csv(urls):
    if isinstance(urls, str):
        urls = [urls]

    def _get(cands):
        for u in cands:
            try:
                r = requests.get(u, timeout=15)
                if r.status_code == 200 and len(r.content) > 50:
                    return r.text
            except Exception:
                continue
        return None

    res_txt = _get(urls)
    fix_cands = []
    for u in urls:
        fix_cands.extend([
            u.replace("results_2627.csv", "fixtures_2627.csv"),
            u.replace("results_2627.csv", "fixtures.csv"),
        ])
    fix_txt = _get(fix_cands)

    def _parse(text, default_upc=False):
        if not text:
            return pd.DataFrame()
        try:
            first = text.splitlines()[0].lower()
            has_hdr = ("home" in first and "away" in first) or ("hometeam" in first)
            if has_hdr:
                df = pd.read_csv(StringIO(text), on_bad_lines="skip").rename(columns={
                    "home": "HomeTeam", "HomeTeam": "HomeTeam",
                    "away": "AwayTeam", "AwayTeam": "AwayTeam",
                    "ft_home": "FTHG", "FTHG": "FTHG",
                    "ft_away": "FTAG", "FTAG": "FTAG",
                    "ft_result": "FTR", "FTR": "FTR",
                    "date": "MatchDate", "time": "MatchTime",
                })
                if {"MatchDate", "MatchTime"}.issubset(df.columns):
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
                df.columns = cols[:len(df.columns)] if len(df.columns) <= len(cols) else cols + [f"Extra{i}" for i in range(len(df.columns) - len(cols))]
                def md(row):
                    try:
                        y, m, d = int(row["Year"]), int(row["Month"]), int(row["Day"])
                        if y < 100:
                            y += 2000
                        return f"{y:04d}-{m:02d}-{d:02d} {str(row.get('Time', '00:00')).strip()}"
                    except Exception:
                        return "TBA"
                df["Kickoff"] = df.apply(md, axis=1)
        except Exception:
            return pd.DataFrame()
        if df.empty:
            return df
        df["HomeTeam"] = df.get("HomeTeam", "").astype(str).str.strip()
        df["AwayTeam"] = df.get("AwayTeam", "").astype(str).str.strip()
        df = df[(df["HomeTeam"] != "") & (df["AwayTeam"] != "") & (df["HomeTeam"] != "nan") & (df["AwayTeam"] != "nan")]
        if "FTR" not in df.columns:
            df["FTR"] = ""
        df["FTR"] = df["FTR"].astype(str).str.upper()
        df["FTHG"] = pd.to_numeric(df.get("FTHG"), errors="coerce")
        df["FTAG"] = pd.to_numeric(df.get("FTAG"), errors="coerce")
        if default_upc:
            df["IsFinished"] = False
        else:
            has_sc = df["FTHG"].notna() & df["FTAG"].notna()
            has_res = df["FTR"].isin(["H", "D", "A"])
            future = pd.to_datetime(df["Kickoff"], errors="coerce") > pd.Timestamp.now()
            df["IsFinished"] = (has_sc & has_res) & (~future)
        return df

    h = _parse(res_txt, False)
    f = _parse(fix_txt, True)
    hist = h[h["IsFinished"]].copy() if not h.empty else pd.DataFrame()
    upc_r = h[~h["IsFinished"]].copy() if not h.empty else pd.DataFrame()
    upc = pd.concat([upc_r, f], ignore_index=True) if not f.empty else upc_r
    if not upc.empty:
        upc = upc.drop_duplicates(subset=["HomeTeam", "AwayTeam", "Kickoff"]).sort_values("Kickoff").reset_index(drop=True)
    if not hist.empty:
        hist = hist.sort_values("Kickoff").reset_index(drop=True)
    return hist, upc


# ---------------- Sharp De-vig + Value Logic ----------------
def devig_power(odds_list):
    if any(not o or o <= 1.01 for o in odds_list):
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
    return ([f / fs for f in fair] if fs > 0 else fair), overround


def calculate_value(model_prob: float, odds: float, fair_prob: float = None):
    if not odds or pd.isna(odds) or odds <= 1.01:
        return None
    implied = 1.0 / odds
    ev = model_prob * odds - 1.0
    kelly = (model_prob * odds - 1.0) / (odds - 1.0)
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
    df = df.copy().reset_index(drop=True)
    df["_hc"] = df["HomeTeam"].apply(canon)
    df["_ac"] = df["AwayTeam"].apply(canon)
    n = len(df)
    weights = np.linspace(0.5, 1.5, n) if n > 1 else np.array([1.0])
    home_avg = float(np.average(df["FTHG"].values, weights=weights)) or 1.4
    away_avg = float(np.average(df["FTAG"].values, weights=weights)) or 1.1

    has_shots = "HST" in df.columns and "AST" in df.columns
    if has_shots:
        ds = df.dropna(subset=["HST", "AST"])
        if not ds.empty:
            ws = ds["season_weight"].values if "season_weight" in ds.columns else np.ones(len(ds))
            avg_hst = float(np.average(ds["HST"].values, weights=ws))
            avg_ast = float(np.average(ds["AST"].values, weights=ws))
        else:
            has_shots = False

    teams = sorted(set(df["_hc"]).union(set(df["_ac"])))
    stats = {}
    for team in teams:
        if not team:
            continue
        hg = df[df["_hc"] == team]
        ag = df[df["_ac"] == team]
        wh = weights[:len(hg)] if len(hg) > 0 else np.array([1.0])
        wa = weights[:len(ag)] if len(ag) > 0 else np.array([1.0])
        prior = 4.0
        att_h_g = ((np.sum(hg["FTHG"].values * wh) + prior * home_avg) / (wh.sum() + prior)) / home_avg
        def_h_g = ((np.sum(hg["FTAG"].values * wh) + prior * away_avg) / (wh.sum() + prior)) / away_avg
        att_a_g = ((np.sum(ag["FTAG"].values * wa) + prior * away_avg) / (wa.sum() + prior)) / away_avg
        def_a_g = ((np.sum(ag["FTHG"].values * wa) + prior * home_avg) / (wa.sum() + prior)) / home_avg

        if has_shots and avg_hst > 0 and avg_ast > 0:
            hs = hg.dropna(subset=["HST", "AST"])
            as_ = ag.dropna(subset=["HST", "AST"])
            att_h_s = ((np.sum(hs["HST"].values * weights[:len(hs)]) + prior * avg_hst) / (weights[:len(hs)].sum() + prior)) / avg_hst if len(hs) > 0 else att_h_g
            def_h_s = ((np.sum(hs["AST"].values * weights[:len(hs)]) + prior * avg_ast) / (weights[:len(hs)].sum() + prior)) / avg_ast if len(hs) > 0 else def_h_g
            att_a_s = ((np.sum(as_["AST"].values * weights[:len(as_)]) + prior * avg_ast) / (weights[:len(as_)].sum() + prior)) / avg_ast if len(as_) > 0 else att_a_g
            def_a_s = ((np.sum(as_["HST"].values * weights[:len(as_)]) + prior * avg_hst) / (weights[:len(as_)].sum() + prior)) / avg_hst if len(as_) > 0 else def_a_g
            att_h = 0.70 * att_h_g + 0.30 * att_h_s
            def_h = 0.70 * def_h_g + 0.30 * def_h_s
            att_a = 0.70 * att_a_g + 0.30 * att_a_s
            def_a = 0.70 * def_a_g + 0.30 * def_a_s
        else:
            att_h, def_h, att_a, def_a = att_h_g, def_h_g, att_a_g, def_a_g

        tm = df[(df["_hc"] == team) | (df["_ac"] == team)].tail(5)
        if len(tm) >= 3:
            gf, ga = [], []
            for _, r in tm.iterrows():
                if r["_hc"] == team:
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
    tot = grid.sum()
    return grid / tot if tot > 0 else grid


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

    ou = {}
    for line in [0.5, 1.5, 2.5, 3.5]:
        ou[f"Over {line}"] = float(grid[total_grid > line].sum())
        ou[f"Under {line}"] = float(grid[total_grid < line].sum())

    btts_yes = float(grid[1:, 1:].sum())
    btts_no = 1.0 - btts_yes
    bm = grid.copy()
    bm[0, :] = 0
    bm[:, 0] = 0
    btts_home = float(np.tril(bm, -1).sum())
    btts_draw = float(np.trace(bm))
    btts_away = float(np.triu(bm, 1).sum())

    scores = sorted(
        [(grid[i, j], f"{i}-{j}") for i in range(max_goals + 1) for j in range(max_goals + 1)],
        reverse=True,
    )
    top_scores = [(s, p * 100.0) for p, s in scores[:10]]

    h_cs = float(grid[:, 0].sum())
    a_cs = float(grid[0, :].sum())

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

    tt = {}
    for line in [0.5, 1.5, 2.5]:
        ho = float(grid[int(line + 0.5):, :].sum()) if line < max_goals else 0.0
        ao = float(grid[:, int(line + 0.5):].sum()) if line < max_goals else 0.0
        tt[f"Home Over {line}"] = ho
        tt[f"Home Under {line}"] = 1.0 - ho
        tt[f"Away Over {line}"] = ao
        tt[f"Away Under {line}"] = 1.0 - ao

    even = float(sum(grid[i, j] for i in range(max_goals + 1) for j in range(max_goals + 1) if (i + j) % 2 == 0))
    bands = {
        "0-1 Goals": float(grid[total_grid <= 1].sum()),
        "2-3 Goals": float(grid[(total_grid >= 2) & (total_grid <= 3)].sum()),
        "4-6 Goals": float(grid[(total_grid >= 4) & (total_grid <= 6)].sum()),
        "7+ Goals": float(grid[total_grid >= 7].sum()),
    }

    lam_h1, lam_a1 = lam_h * 0.45, lam_a * 0.45
    lam_h2, lam_a2 = lam_h * 0.55, lam_a * 0.55
    max_ht = 5
    g1 = dixon_coles_grid(lam_h1, lam_a1, DIXON_COLES_RHO * 0.5, max_ht)
    g2 = dixon_coles_grid(lam_h2, lam_a2, DIXON_COLES_RHO * 0.5, max_ht)
    ht_h, ht_d, ht_a = float(np.tril(g1, -1).sum()), float(np.trace(g1)), float(np.triu(g1, 1).sum())
    sh_h, sh_d, sh_a = float(np.tril(g2, -1).sum()), float(np.trace(g2)), float(np.triu(g2, 1).sum())
    ks_ht = np.arange(0, max_ht + 1)
    tot_ht = np.add.outer(ks_ht, ks_ht)
    ht_o05, ht_o15 = float(g1[tot_ht > 0.5].sum()), float(g1[tot_ht > 1.5].sum())
    sh_o05, sh_o15 = float(g2[tot_ht > 0.5].sum()), float(g2[tot_ht > 1.5].sum())
    both_h_o05 = ht_o05 * sh_o05

    def rl(hg, ag):
        if hg > ag:
            return "Home"
        if hg == ag:
            return "Draw"
        return "Away"

    htft = {}
    for h1 in range(max_ht + 1):
        for a1 in range(max_ht + 1):
            p1 = g1[h1, a1]
            if p1 == 0:
                continue
            r1 = rl(h1, a1)
            for h2 in range(max_ht + 1):
                for a2 in range(max_ht + 1):
                    p2 = g2[h2, a2]
                    if p2 == 0:
                        continue
                    key = f"HT {r1} / FT {rl(h1 + h2, a1 + a2)}"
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
        "Over/Under": ou,
        "BTTS": {"Yes": btts_yes, "No": btts_no},
        "BTTS & Result": {"BTTS & Home": btts_home, "BTTS & Draw": btts_draw, "BTTS & Away": btts_away},
        "Correct Score": top_scores,
        "Clean Sheet": {"Home": h_cs, "Away": a_cs},
        "Asian Handicap": ah,
        "Team Totals": tt,
        "Odd/Even": {"Odd": 1.0 - even, "Even": even},
        "Total Goal Bands": bands,
        "1st Half": {"Home": ht_h, "Draw": ht_d, "Away": ht_a, "Over 0.5": ht_o05, "Over 1.5": ht_o15},
        "2nd Half": {"Home": sh_h, "Draw": sh_d, "Away": sh_a, "Over 0.5": sh_o05, "Over 1.5": sh_o15},
        "Both Halves Over 0.5": both_h_o05,
        "HT/FT": htft,
    }


# ---------------- Context Factors ----------------
def build_league_table(history_df: pd.DataFrame):
    if history_df.empty:
        return pd.DataFrame()
    df = history_df.copy()
    df["_hc"] = df["HomeTeam"].apply(canon)
    df["_ac"] = df["AwayTeam"].apply(canon)
    if "SeasonRank" in df.columns:
        cur = df[df["SeasonRank"] == df["SeasonRank"].min()].copy()
        if len(cur) < 10:
            cur = df
    else:
        cur = df
    keys = sorted(set(cur["_hc"]).union(set(cur["_ac"])))
    rows = []
    for k in keys:
        if not k:
            continue
        hg = cur[cur["_hc"] == k]
        ag = cur[cur["_ac"] == k]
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
        rows.append({"Key": k, "Team": k.title(), "P": w + d + l, "W": w, "D": d, "L": l, "GF": gf, "GA": ga, "GD": gf - ga, "Pts": w * 3 + d})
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
    hk, ak = canon(ht), canon(at)
    if history_df.empty or not hk or not ak:
        return pd.DataFrame(), {"avg_goals": 2.5, "btts_rate": 0.5, "home_rate": 0.45, "away_rate": 0.30, "played": 0}
    df = history_df.copy()
    df["_hc"] = df["HomeTeam"].apply(canon)
    df["_ac"] = df["AwayTeam"].apply(canon)
    m = df[((df["_hc"] == hk) & (df["_ac"] == ak)) | ((df["_hc"] == ak) & (df["_ac"] == hk))].tail(5).copy()
    if m.empty:
        return m, {"avg_goals": 2.5, "btts_rate": 0.5, "home_rate": 0.45, "away_rate": 0.30, "played": 0}
    tg = m["FTHG"] + m["FTAG"]
    btts = ((m["FTHG"] > 0) & (m["FTAG"] > 0)).mean()
    hw = ((m["_hc"] == hk) & (m["FTHG"] > m["FTAG"])).sum() + ((m["_ac"] == hk) & (m["FTAG"] > m["FTHG"])).sum()
    aw = ((m["_hc"] == ak) & (m["FTHG"] > m["FTAG"])).sum() + ((m["_ac"] == ak) & (m["FTAG"] > m["FTHG"])).sum()
    return m, {
        "avg_goals": float(tg.mean()),
        "btts_rate": float(btts),
        "home_rate": float(hw / len(m)),
        "away_rate": float(aw / len(m)),
        "played": int(len(m)),
    }


def get_form_string(history_df: pd.DataFrame, team: str, last_n: int = 5):
    ck = canon(team)
    if history_df.empty or not ck:
        return "—", 0, 0, 0
    df = history_df.copy()
    df["_hc"] = df["HomeTeam"].apply(canon)
    df["_ac"] = df["AwayTeam"].apply(canon)
    if "Kickoff" in df.columns:
        df = df.sort_values("Kickoff")
    m = df[(df["_hc"] == ck) | (df["_ac"] == ck)].tail(last_n)
    res, gf, ga = [], 0, 0
    for _, r in m.iterrows():
        if r["_hc"] == ck:
            gf += r["FTHG"]
            ga += r["FTAG"]
            res.append("W" if r["FTHG"] > r["FTAG"] else ("D" if r["FTHG"] == r["FTAG"] else "L"))
        else:
            gf += r["FTAG"]
            ga += r["FTHG"]
            res.append("W" if r["FTAG"] > r["FTHG"] else ("D" if r["FTAG"] == r["FTHG"] else "L"))
    return ("-".join(res[::-1]) if res else "—"), int(gf), int(ga), len(res)


def get_rest_info(history_df: pd.DataFrame, team: str, kickoff_str: str):
    ck = canon(team)
    if history_df.empty or "Kickoff" not in history_df.columns or not ck:
        return 7, "✅ Normal", 1.0
    df = history_df.copy()
    df["_hc"] = df["HomeTeam"].apply(canon)
    df["_ac"] = df["AwayTeam"].apply(canon)
    df["Kickoff_dt"] = pd.to_datetime(df["Kickoff"], errors="coerce")
    m = df[((df["_hc"] == ck) | (df["_ac"] == ck)) & df["Kickoff_dt"].notna()].sort_values("Kickoff_dt")
    if m.empty:
        return 7, "✅ Normal", 1.0
    ref = pd.to_datetime(kickoff_str, errors="coerce")
    if pd.isna(ref):
        ref = pd.Timestamp.now()
    days = max(0, int((ref - m["Kickoff_dt"].iloc[-1]).days))
    if days < 4:
        return days, "⚡ Congested", 0.94
    if days > 10:
        return days, "🌍 Int. Break", 1.02
    return days, "✅ Normal", 1.0


def match_importance(ht: str, at: str, table: pd.DataFrame):
    if table.empty:
        return "🟡 Medium", 1.0
    hk, ak = canon(ht), canon(at)
    hr = table[table["Key"] == hk]
    ar = table[table["Key"] == ak]
    if hr.empty or ar.empty:
        return "🟡 Medium", 1.0
    hp, ap = int(hr["Pos"].iloc[0]), int(ar["Pos"].iloc[0])
    hz, az = str(hr["Zone"].iloc[0]), str(ar["Zone"].iloc[0])
    if ("Relegation" in hz and "Relegation" in az) or (abs(hp - ap) <= 2 and ("Relegation" in hz or "Relegation" in az)):
        return "🔥 Relegation 6-Pointer", 0.96
    if ("UCL" in hz or "Title" in hz) and ("UCL" in hz or "Title" in hz) and abs(hp - ap) <= 3:
        return "🔥 Top-4 Clash", 1.02
    if "Relegation" in hz or "Relegation" in az:
        return "🟠 Survival Battle", 0.98
    return "🟡 Medium", 1.0


# ---------------- UI Helpers ----------------
def render_markets_table(title: str, data: dict):
    st.markdown(f"**{title}**")
    rows = [(k, f"{float(v)*100:.1f}%") for k, v in data.items() if isinstance(v, (int, float, np.floating))]
    if rows:
        st.dataframe(pd.DataFrame(rows, columns=["Market", "Prob"]), width="stretch", hide_index=True)


def form_pills_html(form_str: str) -> str:
    if not form_str or form_str == "—":
        return '<span class="sb-badge">Form N/A</span>'
    out = []
    for ch in form_str.split("-"):
        cls = "w" if ch == "W" else ("d" if ch == "D" else "l")
        out.append(f'<span class="form-pill {cls}">{ch}</span>')
    return "".join(out)


def build_social_html(profile: dict) -> str:
    if not profile:
        return ""
    items = []
    for key, emoji in [("twitter", "🐦"), ("instagram", "📸"), ("facebook", "📘"), ("youtube", "▶️")]:
        url = str(profile.get(key, "") or "").strip()
        if url:
            if not url.startswith("http"):
                url = "https://" + url
            items.append(f'<a href="{url}" target="_blank">{emoji}</a>')
    return "".join(items)


def display_odds_or_model(book_val, model_prob, label_cls=""):
    if pd.notna(book_val) and float(book_val) > 1.01:
        return f'<div class="sb-odds {label_cls}"><span>BOOK</span>{float(book_val):.2f}</div>'
    fair = (1.0 / model_prob) if model_prob > 0 else 0.0
    return f'<div class="sb-odds model"><span>MODEL</span>{fair:.2f}</div>'


def render_sb_match_card(item: dict, use_news: bool, apify_token: str):
    ht = item["ht"]
    at = item["at"]
    kickoff = item["kickoff"]
    lh = float(item["lh"])
    la = float(item["la"])
    markets = item["markets"]
    row = item["row"]
    h_form = item["h_form"]
    a_form = item["a_form"]
    h_rest = item["h_rest"]
    a_rest = item["a_rest"]
    imp_label = item["imp_label"]
    h2h_stats = item["h2h_stats"]
    home_profile = item["home_profile"]
    away_profile = item["away_profile"]
    weather_info = item["weather_info"]
    ic_h = item["ic_h"]
    ic_a = item["ic_a"]

    oh = row.get("MaxH", row.get("AvgH", row.get("B365H", np.nan)))
    od = row.get("MaxD", row.get("AvgD", row.get("B365D", np.nan)))
    oa = row.get("MaxA", row.get("AvgA", row.get("B365A", np.nan)))
    oo25 = row.get("Max>2.5", row.get("Avg>2.5", row.get("B365>2.5", np.nan)))
    obtts = row.get("MaxBTTS", row.get("AvgBTTS", row.get("B365BTTS", np.nan)))

    hv = ""
    if pd.notna(oh) and oh > 1.01:
        v = calculate_value(markets["1X2"]["Home"], float(oh))
        if v and v["ev_pct"] >= VALUE_EV_THRESHOLD:
            hv = "value"
    dv = ""
    if pd.notna(od) and od > 1.01:
        v = calculate_value(markets["1X2"]["Draw"], float(od))
        if v and v["ev_pct"] >= VALUE_EV_THRESHOLD:
            dv = "value"
    av = ""
    if pd.notna(oa) and oa > 1.01:
        v = calculate_value(markets["1X2"]["Away"], float(oa))
        if v and v["ev_pct"] >= VALUE_EV_THRESHOLD:
            av = "value"

    badge_h = f'<img src="{home_profile["badge"]}" />' if home_profile.get("badge") else "🏠"
    badge_a = f'<img src="{away_profile["badge"]}" />' if away_profile.get("badge") else "✈️"

    odds_html = (
        display_odds_or_model(oh, markets["1X2"]["Home"], hv)
        + display_odds_or_model(od, markets["1X2"]["Draw"], dv)
        + display_odds_or_model(oa, markets["1X2"]["Away"], av)
        + display_odds_or_model(oo25, markets["Over/Under"]["Over 2.5"])
        + display_odds_or_model(obtts, markets["BTTS"]["Yes"])
    )

    soc_h = build_social_html(home_profile)
    soc_a = build_social_html(away_profile)

    w_html = ""
    if weather_info:
        w_html = (
            f"🌤️ Temp {weather_info.get('temp', '—')}°C | "
            f"💧 {weather_info.get('precip', '—')}mm | "
            f"💨 {weather_info.get('wind', '—')} km/h"
        )

    inj_text = f"🏥 Injuries — {ht}: {ic_h} | {at}: {ic_a}" if (ic_h or ic_a) else "🏥 Injuries: None reported"

    html = f"""
    <div class="sb-league">
        <span>⚽ {ht} vs {at}</span>
        <span class="sb-league-meta">{imp_label}</span>
    </div>
    <div class="sb-match">
        <div class="sb-teams">
            <div class="sb-team">{badge_h} {ht}</div>
            <div class="sb-time">🕒 {kickoff}</div>
            <div class="sb-team away">{at} {badge_a}</div>
        </div>
        <div class="sb-meta">
            {form_pills_html(h_form)} <span class="sb-badge">{h_rest}</span>
            &nbsp;vs&nbsp;
            {form_pills_html(a_form)} <span class="sb-badge">{a_rest}</span>
        </div>
        <div class="sb-odds-row">
            {odds_html}
        </div>
        <div class="sb-meta" style="margin-top:6px;">
            🎯 xG: {lh:.2f} — {la:.2f} | H2H: {h2h_stats.get('avg_goals', 2.5):.1f} goals, BTTS {h2h_stats.get('btts_rate', 0.5)*100:.0f}%
        </div>
        <div class="sb-meta">{w_html}</div>
        <div class="sb-meta">{inj_text}</div>
        <div class="sb-social" style="margin-top:4px;">{soc_h} {soc_a}</div>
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

        if use_news and apify_token:
            sk = f"sent_{ht}_{at}_{kickoff}"
            if st.button("📰 Fetch News Sentiment", key=f"bn_{ht}_{at}_{kickoff}"):
                with st.spinner("Fetching sentiment..."):
                    hs, hl = fetch_team_sentiment(ht, apify_token)
                    as_, al = fetch_team_sentiment(at, apify_token)
                    st.session_state[sk] = (hs, hl, as_, al)
                st.rerun()
            if sk in st.session_state:
                hs, hl, as_, al = st.session_state[sk]
                st.caption(f"📰 {ht}: {hl} ({hs:+.2f}) | {at}: {al} ({as_:+.2f})")

        st.markdown("**💰 Value Bet Calculator**")
        default_h = float(oh) if pd.notna(oh) and oh > 1.01 else (1.0 / max(markets["1X2"]["Home"], 0.01))
        default_d = float(od) if pd.notna(od) and od > 1.01 else (1.0 / max(markets["1X2"]["Draw"], 0.01))
        default_a = float(oa) if pd.notna(oa) and oa > 1.01 else (1.0 / max(markets["1X2"]["Away"], 0.01))
        c1, c2, c3 = st.columns(3)
        odd_h = c1.number_input("Home", min_value=1.01, value=round(default_h, 2), step=0.01, key=f"oh_{ht}_{at}_{kickoff}")
        odd_d = c2.number_input("Draw", min_value=1.01, value=round(default_d, 2), step=0.01, key=f"od_{ht}_{at}_{kickoff}")
        odd_a = c3.number_input("Away", min_value=1.01, value=round(default_a, 2), step=0.01, key=f"oa_{ht}_{at}_{kickoff}")

        fair, ovr = devig_power([odd_h, odd_d, odd_a])
        st.caption(f"Margin: {ovr:.1f}% | Fair: {fair[0]*100:.1f}% / {fair[1]*100:.1f}% / {fair[2]*100:.1f}%")

        rows = []
        for label, mp, od_, fp in [
            ("Home", markets["1X2"]["Home"], odd_h, fair[0]),
            ("Draw", markets["1X2"]["Draw"], odd_d, fair[1]),
            ("Away", markets["1X2"]["Away"], odd_a, fair[2]),
        ]:
            v = calculate_value(mp, od_, fp)
            if v:
                status = "✅ VALUE" if v["ev_pct"] >= VALUE_EV_THRESHOLD else ("⚠️ Marginal" if v["ev_pct"] > 0 else "❌ No edge")
                rows.append({
                    "Market": label,
                    "Model %": f"{mp*100:.1f}%",
                    "Fair %": f"{fp*100:.1f}%",
                    "Odds": f"{od_:.2f}",
                    "EV %": f"{v['ev_pct']:+.1f}%",
                    "Verdict": status,
                })
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

        st.markdown("**📋 All Markets**")
        tabs = st.tabs(["1X2", "Goals", "BTTS", "CS", "HT/FT"])
        with tabs[0]:
            render_markets_table("1X2", markets["1X2"])
            render_markets_table("Double Chance", markets["Double Chance"])
            render_markets_table("Clean Sheet", markets["Clean Sheet"])
        with tabs[1]:
            render_markets_table("Over/Under", markets["Over/Under"])
            render_markets_table("Team Totals", markets["Team Totals"])
            render_markets_table("Asian Handicap", markets["Asian Handicap"])
            render_markets_table("Total Goal Bands", markets["Total Goal Bands"])
            render_markets_table("Odd/Even", markets["Odd/Even"])
        with tabs[2]:
            render_markets_table("BTTS", markets["BTTS"])
            render_markets_table("BTTS & Result", markets["BTTS & Result"])
        with tabs[3]:
            cs_rows = [(s, f"{p:.1f}%") for s, p in markets["Correct Score"]]
            st.dataframe(pd.DataFrame(cs_rows, columns=["Score", "Prob"]), width="stretch", hide_index=True)
        with tabs[4]:
            render_markets_table("1st Half", markets["1st Half"])
            render_markets_table("2nd Half", markets["2nd Half"])
            st.metric("Both Halves Over 0.5", f"{markets['Both Halves Over 0.5']*100:.1f}%")
            render_markets_table("HT/FT", markets["HT/FT"])


@st.fragment(run_every=60)
def live_strip(league_name: str, token: str):
    code = API_COMPETITIONS.get(league_name)
    if not code or not token:
        return
    ld = fetch_live_matches(code, token)
    if ld.empty:
        return
    st.markdown("### 🔴 LIVE NOW")
    for _, lr in ld.iterrows():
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
    <span class="sb-logo">🧬 MORBIUS</span>
    <span class="sb-balance">⚡ Sharp Edge</span>
</div>
""", unsafe_allow_html=True)

with st.expander("⚙️ Settings, League & Tokens", expanded=False):
    league_name = st.selectbox("Select League", ALL_LEAGUES)
    if not TOKEN:
        ti = st.text_input("football-data.org Token", type="password")
        if ti.strip():
            TOKEN = ti.strip()
    if not APIFY_TOKEN:
        ai = st.text_input("Apify Token (optional)", type="password")
        if ai.strip():
            APIFY_TOKEN = ai.strip()
    use_news = st.checkbox("Enable Apify News Sentiment button", value=True)
    use_weather = st.checkbox("Use Weather Adjustment", value=True)
    use_injuries = st.checkbox("Use FPL Injury Adjustment", value=True)
    if st.button("🔄 Reload Data"):
        st.cache_data.clear()
        st.rerun()

history_df, upcoming_df = pd.DataFrame(), pd.DataFrame()
pool, avg_h, avg_a = {}, 1.4, 1.1

if league_name in UK_LEAGUE_CODES:
    code = UK_LEAGUE_CODES[league_name]
    with st.spinner(f"Loading {league_name}..."):
        history_df, upcoming_df = fetch_uk_league_data(code)
        if not history_df.empty:
            pool, avg_h, avg_a = compute_strengths(history_df)

        # Fallback: if UK fixtures.csv has no upcoming rows, pull upcoming from football-data.org API
        if upcoming_df.empty and TOKEN and league_name in API_COMPETITIONS:
            _, api_upc = fetch_api_matches(API_COMPETITIONS[league_name], TOKEN)
            if not api_upc.empty:
                upcoming_df = api_upc

        # Attach UK multi-bookmaker odds to upcoming
        if not upcoming_df.empty:
            _, uk_upc = fetch_uk_league_data(code)
            if not uk_upc.empty:
                upcoming_df = attach_uk_odds(upcoming_df, uk_upc)

elif league_name in CSV_COMPETITIONS:
    with st.spinner(f"Loading {league_name}..."):
        history_df, upcoming_df = fetch_open_matchday_csv(CSV_COMPETITIONS[league_name])
        if not history_df.empty:
            pool, avg_h, avg_a = compute_strengths(history_df)

if not upcoming_df.empty:
    upcoming_df = upcoming_df.head(20).copy()

league_table = build_league_table(history_df)
fpl_injuries = fetch_fpl_injuries() if use_injuries else {}

if not upcoming_df.empty:
    for idx, row in upcoming_df.iterrows():
        for col in ["HomeTeam", "AwayTeam"]:
            ck = canon(row.get(col, ""))
            if ck and ck not in pool:
                pool[ck] = {
                    "att_h": 1.0, "def_h": 1.0, "att_a": 1.0, "def_a": 1.0,
                    "mom_att": 1.0, "mom_def": 1.0, "matches": 0,
                }

if not pool:
    st.warning("No data loaded. Add FOOTBALL_DATA_TOKEN in Streamlit Secrets or Settings above.")
    st.stop()

if league_name in API_COMPETITIONS and TOKEN:
    live_strip(league_name, TOKEN)

st.markdown("""
<div style="margin-bottom:10px;">
    <span class="sb-pill active">⚽ TODAY'S FOOTBALL</span>
    <span class="sb-pill">🕒 NEXT 3 HOURS</span>
    <span class="sb-pill">🔥 VALUE BETS</span>
</div>
""", unsafe_allow_html=True)

scanner_rows = []
match_items = []

for _, row in upcoming_df.head(15).iterrows():
    ht = str(row.get("HomeTeam", "")).strip()
    at = str(row.get("AwayTeam", "")).strip()
    hk, ak = canon(ht), canon(at)
    if not ht or not at or hk == ak:
        continue
    kickoff = str(row.get("Kickoff", "TBA"))

    hs_pool = pool.get(hk, {"att_h": 1.0, "def_h": 1.0, "att_a": 1.0, "def_a": 1.0, "mom_att": 1.0, "mom_def": 1.0})
    as_pool = pool.get(ak, {"att_h": 1.0, "def_h": 1.0, "att_a": 1.0, "def_a": 1.0, "mom_att": 1.0, "mom_def": 1.0})

    lh_b = hs_pool["att_h"] * as_pool["def_a"] * avg_h * hs_pool["mom_att"] * as_pool["mom_def"]
    la_b = as_pool["att_a"] * hs_pool["def_h"] * avg_a * as_pool["mom_att"] * hs_pool["mom_def"]

    _, h2h_st = get_h2h(history_df, ht, at)
    hm_h, hm_a = 1.0, 1.0
    if h2h_st.get("played", 0) >= 3:
        if h2h_st["home_rate"] >= 0.6:
            hm_h, hm_a = 1.04, 0.97
        elif h2h_st["away_rate"] >= 0.6:
            hm_h, hm_a = 0.97, 1.04
        if h2h_st["avg_goals"] >= 3.2:
            hm_h *= 1.03
            hm_a *= 1.03
        elif h2h_st["avg_goals"] <= 1.8:
            hm_h *= 0.96
            hm_a *= 0.96

    h_days, h_rest, h_fat = get_rest_info(history_df, ht, kickoff)
    a_days, a_rest, a_fat = get_rest_info(history_df, at, kickoff)
    imp_lbl, imp_m = match_importance(ht, at, league_table)

    hp = get_team_profile(ht)
    ap = get_team_profile(at)

    w_m, w_info = 1.0, {}
    if use_weather and hp.get("location"):
        lat, lon = get_coords(hp["location"])
        if lat is not None and lon is not None:
            w_info = get_match_weather(lat, lon)
            if w_info and ((w_info.get("precip") or 0) > 5 or (w_info.get("wind") or 0) > 35):
                w_m = 0.92
            elif w_info and (w_info.get("precip") or 0) > 2:
                w_m = 0.96

    ic_h = fpl_injuries.get(hk, 0) if use_injuries else 0
    ic_a = fpl_injuries.get(ak, 0) if use_injuries else 0
    im_h = 0.93 if ic_h >= 3 else (0.97 if ic_h >= 1 else 1.0)
    im_a = 0.93 if ic_a >= 3 else (0.97 if ic_a >= 1 else 1.0)

    sk = f"sent_{ht}_{at}_{kickoff}"
    hs, as_ = 0.0, 0.0
    if use_news and APIFY_TOKEN and sk in st.session_state:
        hs, _, as_, _ = st.session_state[sk]

    lh = max(lh_b * hm_h * h_fat * imp_m * w_m * im_h * (1.0 + hs * 0.10), 0.2)
    la = max(la_b * hm_a * a_fat * imp_m * w_m * im_a * (1.0 + as_ * 0.10), 0.2)
    markets = predict_all_markets(lh, la)

    h_form, _, _, _ = get_form_string(history_df, ht)
    a_form, _, _, _ = get_form_string(history_df, at)

    match_items.append({
        "row": row,
        "ht": ht,
        "at": at,
        "kickoff": kickoff,
        "lh": lh,
        "la": la,
        "markets": markets,
        "h_form": h_form,
        "a_form": a_form,
        "h_rest": h_rest,
        "a_rest": a_rest,
        "imp_label": imp_lbl,
        "h2h_stats": h2h_st,
        "home_profile": hp,
        "away_profile": ap,
        "weather_info": w_info,
        "ic_h": ic_h,
        "ic_a": ic_a,
    })

    oh = row.get("MaxH", row.get("AvgH", row.get("B365H", np.nan)))
    od = row.get("MaxD", row.get("AvgD", row.get("B365D", np.nan)))
    oa = row.get("MaxA", row.get("AvgA", row.get("B365A", np.nan)))
    if pd.notna(oh) and pd.notna(od) and pd.notna(oa) and oh > 1.01 and od > 1.01 and oa > 1.01:
        fair, ovr = devig_power([oh, od, oa])
        for lab, mp, od_, fp in [
            ("Home", markets["1X2"]["Home"], oh, fair[0]),
            ("Draw", markets["1X2"]["Draw"], od, fair[1]),
            ("Away", markets["1X2"]["Away"], oa, fair[2]),
        ]:
            v = calculate_value(mp, od_, fp)
            if v and v["ev_pct"] >= VALUE_EV_THRESHOLD:
                conf = confidence_badge(mp)
                if "🔴" in conf:
                    continue
                scanner_rows.append({
                    "Match": f"{ht} vs {at}",
                    "Market": lab,
                    "Odds": f"{od_:.2f}",
                    "EV %": round(v["ev_pct"], 1),
                    "Confidence": conf,
                    "Importance": imp_lbl,
                })

if scanner_rows:
    with st.expander("🔥 Lethal Edge Scanner (≥ 5% EV)", expanded=True):
        st.dataframe(
            pd.DataFrame(scanner_rows).sort_values("EV %", ascending=False).reset_index(drop=True),
            width="stretch",
            hide_index=True,
        )

st.subheader(f"📅 {league_name}")
if match_items:
    for item in match_items:
        render_sb_match_card(item, use_news, APIFY_TOKEN)
else:
    st.info("No upcoming fixtures found. Check token or try Europa/Conference League.")

if not league_table.empty:
    with st.expander("🏆 League Table & Zones"):
        st.dataframe(league_table[["Pos", "Team", "P", "Pts", "GD", "Zone"]], width="stretch", hide_index=True)

st.markdown("""
<div class="sb-bottom-nav">
    <div class="sb-nav-item active"><span class="sb-nav-icon">🏠</span>Home</div>
    <div class="sb-nav-item"><span class="sb-nav-icon">📊</span>Live</div>
    <div class="sb-nav-item"><span class="sb-nav-icon">💰</span>Value</div>
    <div class="sb-nav-item"><span class="sb-nav-icon">👤</span>Me</div>
</div>
""", unsafe_allow_html=True)

st.caption("Statistical estimates only — not betting advice. Data by football-data.co.uk, football-data.org, TheSportsDB, open-matchday, Open-Meteo, FPL & Apify.")