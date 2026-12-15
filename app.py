import streamlit as st
import pandas as pd
import numpy as np
import math
import requests
from io import StringIO

st.set_page_config(page_title="Football Predictor", page_icon="⚽", layout="wide")

# ---------------- League configuration ----------------
DOMESTIC_LEAGUES = {
    "Premier League (England)": "E0",
    "La Liga (Spain)": "SP1",
    "Bundesliga (Germany)": "D1",
    "Serie A (Italy)": "I1",
    "Eredivisie (Netherlands)": "N1",
}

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

# ---------------- Data loading ----------------
@st.cache_data(ttl=3600, show_spinner=False)
def fetch_domestic_data(league_code: str) -> pd.DataFrame:
    seasons = ["2627", "2526", "2425", "2324"]
    frames = []
    for s in seasons:
        url = f"https://www.football-data.co.uk/mmz4281/{s}/{league_code}.csv"
        try:
            r = requests.get(url, timeout=12)
            if r.status_code == 200 and len(r.content) > 500:
                df = pd.read_csv(StringIO(r.text), encoding="latin1", on_bad_lines="skip")
                needed = {"HomeTeam", "AwayTeam", "FTHG", "FTAG"}
                if needed.issubset(df.columns):
                    sub = df[["HomeTeam", "AwayTeam", "FTHG", "FTAG"]].copy()
                    sub["FTHG"] = pd.to_numeric(sub["FTHG"], errors="coerce")
                    sub["FTAG"] = pd.to_numeric(sub["FTAG"], errors="coerce")
                    sub = sub.dropna()
                    if not sub.empty:
                        frames.append(sub)
                        if len(frames) >= 2:
                            break
        except Exception:
            continue
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def compute_strengths(df: pd.DataFrame):
    league_home_avg = df["FTHG"].mean()
    league_away_avg = df["FTAG"].mean()

    teams = sorted(set(df["HomeTeam"]).union(set(df["AwayTeam"])))
    stats = {}

    for team in teams:
        home_games = df[df["HomeTeam"] == team]
        away_games = df[df["AwayTeam"] == team]

        n_h = len(home_games)
        n_a = len(away_games)
        prior = 5.0

        att_h = ((home_games["FTHG"].sum() + prior * league_home_avg) / (n_h + prior)) / league_home_avg
        def_h = ((home_games["FTAG"].sum() + prior * league_away_avg) / (n_h + prior)) / league_away_avg
        att_a = ((away_games["FTAG"].sum() + prior * league_away_avg) / (n_a + prior)) / league_away_avg
        def_a = ((away_games["FTHG"].sum() + prior * league_home_avg) / (n_a + prior)) / league_home_avg

        stats[team] = {
            "att_h": float(np.clip(att_h, 0.3, 2.5)),
            "def_h": float(np.clip(def_h, 0.3, 2.5)),
            "att_a": float(np.clip(att_a, 0.3, 2.5)),
            "def_a": float(np.clip(def_a, 0.3, 2.5)),
        }

    return stats, league_home_avg, league_away_avg


def predict_match(lam_h: float, lam_a: float):
    max_goals = 10
    ks = np.arange(0, max_goals + 1)
    facts = np.array([math.factorial(int(k)) for k in ks])

    p_h = np.exp(-lam_h) * (lam_h ** ks) / facts
    p_a = np.exp(-lam_a) * (lam_a ** ks) / facts
    matrix = np.outer(p_h, p_a)
    matrix /= matrix.sum()

    p_home = float(np.tril(matrix, -1).sum())
    p_draw = float(np.trace(matrix))
    p_away = float(np.triu(matrix, 1).sum())

    over_2_5 = 0.0
    btts = 0.0
    scores = []
    for i in range(max_goals + 1):
        for j in range(max_goals + 1):
            prob = matrix[i, j]
            if i + j > 2.5:
                over_2_5 += prob
            if i >= 1 and j >= 1:
                btts += prob
            scores.append((prob, f"{i}-{j}"))

    scores.sort(reverse=True)
    top_scores = [(s, f"{p*100:.1f}%") for p, s in scores[:3]]

    return {
        "p_home": p_home,
        "p_draw": p_draw,
        "p_away": p_away,
        "p_over_2_5": over_2_5,
        "p_btts": btts,
        "top_scores": top_scores,
    }


def load_league_pool(league_name: str):
    if league_name in DOMESTIC_LEAGUES:
        code = DOMESTIC_LEAGUES[league_name]
        df = fetch_domestic_data(code)
        if df.empty:
            return None, None
        strengths, avg_h, avg_a = compute_strengths(df)
        return strengths, (avg_h, avg_a)

    elif league_name == "UEFA Champions League":
        pool = {}
        for code in DOMESTIC_LEAGUES.values():
            df = fetch_domestic_data(code)
            if df.empty:
                continue
            st_map, _, _ = compute_strengths(df)
            for team, s in st_map.items():
                pool[team] = s
        if not pool:
            return None, None
        return pool, (1.45, 1.15)

    elif league_name == "CAF Champions League":
        pool = {}
        for team, (att, dfn) in CAF_TEAMS.items():
            pool[team] = {
                "att_h": att,
                "def_h": dfn,
                "att_a": att * 0.9,
                "def_a": dfn * 1.1,
            }
        return pool, (1.35, 1.00)

    return None, None


# ---------------- UI ----------------
st.title("⚽ Football Match Predictor")
st.caption(
    "Statistical Poisson model based on real recent match results. "
    "Covers Premier League, La Liga, Bundesliga, Serie A, Eredivisie, "
    "UEFA Champions League, and CAF Champions League."
)

leagues = list(DOMESTIC_LEAGUES.keys()) + ["UEFA Champions League", "CAF Champions League"]

with st.sidebar:
    st.header("⚙️ Match Setup")
    league = st.selectbox("Select League", leagues)
    if st.button("🔄 Reload Data"):
        st.cache_data.clear()
        st.rerun()

with st.spinner(f"Loading data for {league}…"):
    pool, avgs = load_league_pool(league)

if not pool:
    st.error("Could not load data from football-data.co.uk. Check your internet connection and try again.")
    st.stop()

teams = sorted(pool.keys())
avg_h, avg_a = avgs

col1, col2 = st.columns(2)
with col1:
    home_team = st.selectbox("🏠 Home Team", teams, index=0)
with col2:
    default_away = 1 if len(teams) > 1 else 0
    away_team = st.selectbox("✈️ Away Team", teams, index=default_away)

if home_team == away_team:
    st.warning("Please select two different teams.")
    st.stop()

hs = pool[home_team]
as_ = pool[away_team]

lam_h = hs["att_h"] * as_["def_a"] * avg_h
lam_a = as_["att_a"] * hs["def_h"] * avg_a

res = predict_match(lam_h, lam_a)

st.subheader(f"{home_team} vs {away_team}")
st.markdown(f"**Expected Goals (xG):** {home_team} `{lam_h:.2f}` — `{lam_a:.2f}` {away_team}")

c1, c2, c3 = st.columns(3)
c1.metric(f"🏠 {home_team} Win", f"{res['p_home']*100:.1f}%")
c2.metric("🤝 Draw", f"{res['p_draw']*100:.1f}%")
c3.metric(f"✈️ {away_team} Win", f"{res['p_away']*100:.1f}%")

c4, c5 = st.columns(2)
c4.metric("⚽ Over 2.5 Goals", f"{res['p_over_2_5']*100:.1f}%")
c5.metric("🥅 Both Teams to Score (BTTS)", f"{res['p_btts']*100:.1f}%")

st.markdown("### 🎯 Most Likely Scorelines")
score_df = pd.DataFrame(res["top_scores"], columns=["Scoreline", "Probability"])
st.dataframe(score_df, use_container_width=True, hide_index=True)

st.caption("Statistical estimates only — not betting advice.")