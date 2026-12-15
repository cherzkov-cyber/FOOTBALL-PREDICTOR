import streamlit as st
import pandas as pd
import numpy as np
import math
import requests
from datetime import datetime
from io import StringIO

st.set_page_config(
    page_title="RESAM FOOTY",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------- Custom Styling + Times New Roman ----------------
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

    .stApp {
        background: linear-gradient(180deg, #0b0f14 0%, #111827 100%);
        color: #f8fafc;
    }
    .hero-box {
        background: linear-gradient(135deg, #059669 0%, #0ea5e9 100%);
        padding: 20px 28px;
        border-radius: 16px;
        margin-bottom: 20px;
        box-shadow: 0 8px 24px rgba(0,0,0,0.3);
    }
    .hero-title { font-size: 2.1rem; font-weight: 800; color: #fff; margin: 0; }
    .hero-sub { color: #e0f2fe; font-size: 0.95rem; margin-top: 4px; }
    section[data-testid="stSidebar"] {
        background: #0f172a;
        border-right: 1px solid #1e293b;
    }
</style>
""", unsafe_allow_html=True)

# ---------------- Configuration ----------------
BASE_URL = "https://api.football-data.org/v4"
APIFY_ACTOR = "complex_intricate_networks~google-news-sports-scraper"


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


# ---------------- Logos ----------------
@st.cache_data(ttl=86400, show_spinner=False)
def get_team_logo(team_name: str) -> str:
    clean = str(team_name).split("(")[0].strip()
    if not clean:
        return ""
    try:
        url = f"https://www.thesportsdb.com/api/v1/json/3/searchteams.php?t={requests.utils.quote(clean)}"
        r = requests.get(url, timeout=8)
        if r.status_code == 200:
            teams = r.json().get("teams")
            if teams:
                return teams[0].get("strTeamBadge") or teams[0].get("strTeamLogo") or ""
    except Exception:
        pass
    return ""


# ---------------- Apify News Sentiment ----------------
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
            s = max(-1.0, min(1.0, s))
            scores.append(s)
        except Exception:
            continue

    if not scores:
        return 0.0, "Neutral"

    avg_score = float(sum(scores) / len(scores))
    if avg_score > 0.2:
        label = "Positive"
    elif avg_score < -0.2:
        label = "Negative"
    else:
        label = "Neutral"

    return avg_score, label


# ---------------- Data Fetchers ----------------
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

    if not upcoming.empty:
        upcoming = upcoming.sort_values("Kickoff").reset_index(drop=True)

    return history, upcoming


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_open_matchday_csv(urls):
    """Fetch results_2627.csv and fixtures_2627.csv from open-matchday."""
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

    # Try multiple possible fixture filenames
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
                    "date": "MatchDate", "Date": "MatchDate",
                    "time": "MatchTime", "Time": "MatchTime",
                })
                if "MatchDate" in df.columns and "MatchTime" in df.columns:
                    df["Kickoff"] = (
                        df["MatchDate"].astype(str).str.strip()
                        + " "
                        + df["MatchTime"].astype(str).str.strip()
                    ).str.strip()
                else:
                    df["Kickoff"] = "TBA"
            else:
                df = pd.read_csv(StringIO(text), header=None, on_bad_lines="skip")
                cols = [
                    "Day", "Month", "Year", "Time", "HomeTeam", "AwayTeam",
                    "FTHG", "FTAG", "FTR", "HTHG", "HTAG", "HTR",
                    "HS", "AS", "HST", "AST", "HC", "AC",
                    "HF", "AF", "HY", "AY", "HR", "AR"
                ]
                if len(df.columns) <= len(cols):
                    df.columns = cols[:len(df.columns)]
                else:
                    df.columns = cols + [f"Extra{i}" for i in range(len(df.columns) - len(cols))]

                def make_date(row):
                    try:
                        day = int(row["Day"])
                        month = int(row["Month"])
                        year = int(row["Year"])
                        if year < 100:
                            year += 2000
                        time_str = str(row.get("Time", "00:00")).strip()
                        return f"{year:04d}-{month:02d}-{day:02d} {time_str}"
                    except Exception:
                        return "TBA"

                df["Kickoff"] = df.apply(make_date, axis=1)
        except Exception:
            return pd.DataFrame()

        if df.empty:
            return df

        df["HomeTeam"] = df.get("HomeTeam", "").astype(str).str.strip()
        df["AwayTeam"] = df.get("AwayTeam", "").astype(str).str.strip()
        df = df[
            (df["HomeTeam"] != "") & (df["AwayTeam"] != "")
            & (df["HomeTeam"] != "nan") & (df["AwayTeam"] != "nan")
        ]

        if "FTR" not in df.columns:
            df["FTR"] = ""
        df["FTR"] = df["FTR"].astype(str).str.strip().str.upper()

        df["FTHG"] = pd.to_numeric(df.get("FTHG"), errors="coerce")
        df["FTAG"] = pd.to_numeric(df.get("FTAG"), errors="coerce")

        if default_upcoming:
            df["IsFinished"] = False
        else:
            has_score = df["FTHG"].notna() & df["FTAG"].notna()
            has_res = df["FTR"].isin(["H", "D", "A"])
            # If kickoff is in the future, treat as upcoming even if 0-0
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
        # Remove duplicate rows if same match appears in both files
        upcoming = upcoming.drop_duplicates(subset=["HomeTeam", "AwayTeam", "Kickoff"])
        upcoming = upcoming.sort_values("Kickoff").reset_index(drop=True)

    return history, upcoming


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

    teams = sorted(set(df["HomeTeam"]).union(set(df["AwayTeam"])))
    stats = {}

    for team in teams:
        hg = df[df["HomeTeam"] == team]
        ag = df[df["AwayTeam"] == team]
        wh = weights[:len(hg)] if len(hg) > 0 else np.array([1.0])
        wa = weights[:len(ag)] if len(ag) > 0 else np.array([1.0])
        prior = 4.0

        att_h = ((np.sum(hg["FTHG"].values * wh) + prior * home_avg) / (wh.sum() + prior)) / home_avg
        def_h = ((np.sum(hg["FTAG"].values * wh) + prior * away_avg) / (wh.sum() + prior)) / away_avg
        att_a = ((np.sum(ag["FTAG"].values * wa) + prior * away_avg) / (wa.sum() + prior)) / away_avg
        def_a = ((np.sum(ag["FTHG"].values * wa) + prior * home_avg) / (wa.sum() + prior)) / home_avg

        stats[team] = {
            "att_h": float(np.clip(att_h, 0.35, 2.5)),
            "def_h": float(np.clip(def_h, 0.35, 2.5)),
            "att_a": float(np.clip(att_a, 0.35, 2.5)),
            "def_a": float(np.clip(def_a, 0.35, 2.5)),
            "matches": len(hg) + len(ag),
        }

    return stats, home_avg, away_avg


def poisson_grid(lam_h: float, lam_a: float, max_goals: int = 10):
    ks = np.arange(0, max_goals + 1)
    facts = np.array([math.factorial(int(k)) for k in ks])
    p_h = np.exp(-lam_h) * (lam_h ** ks) / facts
    p_a = np.exp(-lam_a) * (lam_a ** ks) / facts
    grid = np.outer(p_h, p_a)
    total = grid.sum()
    if total > 0:
        grid /= total
    return grid


def predict_all_markets(lam_h: float, lam_a: float):
    max_goals = 10
    grid = poisson_grid(lam_h, lam_a, max_goals)
    ks = np.arange(0, max_goals + 1)
    total_grid = np.add.outer(ks, ks)

    p_home = float(np.tril(grid, -1).sum())
    p_draw = float(np.trace(grid))
    p_away = float(np.triu(grid, 1).sum())

    dc_1x = p_home + p_draw
    dc_x2 = p_draw + p_away
    dc_12 = p_home + p_away

    dnb_home = p_home / (p_home + p_away) if (p_home + p_away) > 0 else 0.0
    dnb_away = p_away / (p_home + p_away) if (p_home + p_away) > 0 else 0.0

    ou = {}
    for line in [0.5, 1.5, 2.5, 3.5]:
        over = float(grid[total_grid > line].sum())
        under = float(grid[total_grid < line].sum())
        ou[f"Over {line}"] = over
        ou[f"Under {line}"] = under

    btts_yes = float(grid[1:, 1:].sum())
    btts_no = 1.0 - btts_yes

    btts_matrix = grid.copy()
    btts_matrix[0, :] = 0
    btts_matrix[:, 0] = 0
    btts_home = float(np.tril(btts_matrix, -1).sum())
    btts_draw = float(np.trace(btts_matrix))
    btts_away = float(np.triu(btts_matrix, 1).sum())

    scores = []
    for i in range(max_goals + 1):
        for j in range(max_goals + 1):
            scores.append((grid[i, j], f"{i}-{j}"))
    scores.sort(reverse=True)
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
    grid1 = poisson_grid(lam_h1, lam_a1, max_ht)
    grid2 = poisson_grid(lam_h2, lam_a2, max_ht)

    ht_home = float(np.tril(grid1, -1).sum())
    ht_draw = float(np.trace(grid1))
    ht_away = float(np.triu(grid1, 1).sum())

    sh_home = float(np.tril(grid2, -1).sum())
    sh_draw = float(np.trace(grid2))
    sh_away = float(np.triu(grid2, 1).sum())

    ks_ht = np.arange(0, max_ht + 1)
    tot_ht = np.add.outer(ks_ht, ks_ht)
    ht_over_05 = float(grid1[tot_ht > 0.5].sum())
    ht_over_15 = float(grid1[tot_ht > 1.5].sum())
    sh_over_05 = float(grid2[tot_ht > 0.5].sum())
    sh_over_15 = float(grid2[tot_ht > 1.5].sum())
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


def render_markets_table(title: str, data: dict):
    st.markdown(f"**{title}**")
    rows = []
    for k, v in data.items():
        if isinstance(v, (int, float, np.floating)):
            rows.append((k, f"{float(v)*100:.1f}%"))
    if rows:
        df = pd.DataFrame(rows, columns=["Market", "Probability"])
        st.dataframe(df, width="stretch", hide_index=True)


def render_all_markets(markets: dict):
    tabs = st.tabs([
        "1X2 & Handicaps",
        "Goals & Totals",
        "BTTS & Score",
        "Correct Score",
        "Half-Time / FT",
    ])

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
        st.dataframe(pd.DataFrame(cs_rows, columns=["Correct Score", "Probability"]),
                     width="stretch", hide_index=True)

    with tabs[4]:
        c1, c2 = st.columns(2)
        with c1:
            render_markets_table("1st Half Result & Goals", markets["1st Half"])
            render_markets_table("2nd Half Result & Goals", markets["2nd Half"])
            st.metric("Both Halves Over 0.5 Goals", f"{markets['Both Halves Over 0.5']*100:.1f}%")
        with c2:
            render_markets_table("HT / FT (9 Combinations)", markets["HT/FT"])


def parse_uploaded_csv(uploaded_file):
    try:
        df = pd.read_csv(uploaded_file, encoding="latin1", on_bad_lines="skip")
        rename_map = {
            "home": "HomeTeam", "Home": "HomeTeam", "home_team": "HomeTeam", "HomeTeam": "HomeTeam",
            "away": "AwayTeam", "Away": "AwayTeam", "away_team": "AwayTeam", "AwayTeam": "AwayTeam",
            "ft_home": "FTHG", "home_goals": "FTHG", "HG": "FTHG", "FTHG": "FTHG",
            "ft_away": "FTAG", "away_goals": "FTAG", "AG": "FTAG", "FTAG": "FTAG",
            "date": "Kickoff", "Date": "Kickoff", "Kickoff": "Kickoff",
        }
        df = df.rename(columns=rename_map)
        if not {"HomeTeam", "AwayTeam"}.issubset(df.columns):
            return pd.DataFrame(), pd.DataFrame()

        df["HomeTeam"] = df["HomeTeam"].astype(str).str.strip()
        df["AwayTeam"] = df["AwayTeam"].astype(str).str.strip()

        if "FTHG" in df.columns and "FTAG" in df.columns:
            df["FTHG"] = pd.to_numeric(df["FTHG"], errors="coerce")
            df["FTAG"] = pd.to_numeric(df["FTAG"], errors="coerce")
            hist = df.dropna(subset=["FTHG", "FTAG"]).copy()
            upc = df[df["FTHG"].isna() | df["FTAG"].isna()].copy()
            return hist, upc
        return pd.DataFrame(), df
    except Exception:
        return pd.DataFrame(), pd.DataFrame()


# ---------------- Sidebar ----------------
st.markdown("""
<div class="hero-box">
    <div class="hero-title">⚽ RESAM FOOTY</div>
    <div class="hero-sub">Leagues + UCL + Europa + Conference + CAF • Apify News Sentiment • Logos • All SportyBet Markets</div>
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
        uploaded_hist, uploaded_upc = parse_uploaded_csv(uploaded)
        st.success(f"Loaded: {len(uploaded_hist)} results, {len(uploaded_upc)} fixtures")

    if st.button("🔄 Reload Data"):
        st.cache_data.clear()
        st.rerun()

if not TOKEN and league_name in API_COMPETITIONS:
    st.error("football-data.org token missing. Add FOOTBALL_DATA_TOKEN in Streamlit Secrets or enter it in the sidebar.")
    st.stop()

# ---------------- Load Competition ----------------
history_df, upcoming_df = pd.DataFrame(), pd.DataFrame()
pool, avg_h, avg_a = {}, 1.4, 1.1

if league_name in API_COMPETITIONS:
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
    pool = {t: {"att_h": a, "def_h": d, "att_a": a * 0.9, "def_a": d * 1.1, "matches": 0}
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

if not upcoming_df.empty:
    upcoming_df = upcoming_df.head(20).copy()

if not upcoming_df.empty:
    for idx, row in upcoming_df.iterrows():
        ht = str(row.get("HomeTeam", "")).strip()
        at = str(row.get("AwayTeam", "")).strip()

        if ht and ht not in pool:
            pool[ht] = {"att_h": 1.0, "def_h": 1.0, "att_a": 1.0, "def_a": 1.0, "matches": 0}
        if at and at not in pool:
            pool[at] = {"att_h": 1.0, "def_h": 1.0, "att_a": 1.0, "def_a": 1.0, "matches": 0}

        if "HomeLogo" not in upcoming_df.columns or pd.isna(row.get("HomeLogo")) or not str(row.get("HomeLogo", "")).startswith("http"):
            upcoming_df.at[idx, "HomeLogo"] = get_team_logo(ht)
        if "AwayLogo" not in upcoming_df.columns or pd.isna(row.get("AwayLogo")) or not str(row.get("AwayLogo", "")).startswith("http"):
            upcoming_df.at[idx, "AwayLogo"] = get_team_logo(at)

if not pool:
    st.warning("No data loaded. Check your API token or try another competition / upload CSV.")
    st.stop()

# ---------------- Upcoming Matches ----------------
st.subheader(f"📅 Upcoming Matches & Markets — {league_name}")

if not upcoming_df.empty:
    for _, row in upcoming_df.head(20).iterrows():
        ht = str(row.get("HomeTeam", "")).strip()
        at = str(row.get("AwayTeam", "")).strip()
        if not ht or not at or ht == at:
            continue

        lh_base = pool[ht]["att_h"] * pool[at]["def_a"] * avg_h
        la_base = pool[at]["att_a"] * pool[ht]["def_h"] * avg_a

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
            m1.metric("Home", f"{markets['1X2']['Home']*100:.1f}%")
            m2.metric("Draw", f"{markets['1X2']['Draw']*100:.1f}%")
            m3.metric("Away", f"{markets['1X2']['Away']*100:.1f}%")
            m4.metric("Over 2.5", f"{markets['Over/Under']['Over 2.5']*100:.1f}%")
            m5.metric("BTTS Yes", f"{markets['BTTS']['Yes']*100:.1f}%")

            top_str = " | ".join([f"{s} ({p:.1f}%)" for s, p in markets["Correct Score"][:3]])
            st.caption(f"🎯 Top scorelines: {top_str}")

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
        lh_base = pool[home_team]["att_h"] * pool[away_team]["def_a"] * avg_h
        la_base = pool[away_team]["att_a"] * pool[home_team]["def_h"] * avg_a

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
        if use_news and APIFY_TOKEN:
            st.caption(f"📰 News Sentiment — {home_team}: {home_label} ({home_sent:+.2f}) | {away_team}: {away_label} ({away_sent:+.2f})")

        render_all_markets(markets)
    else:
        st.warning("Pick two different teams.")
else:
    st.info("Not enough teams in database to run manual prediction.")

st.caption("Statistical estimates only — not betting advice. Data by football-data.org, open-matchday & Apify.")