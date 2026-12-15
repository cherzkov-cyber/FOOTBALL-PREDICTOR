import streamlit as st
import pandas as pd
import numpy as np
import math
import requests
from datetime import datetime

st.set_page_config(
    page_title="FOOTBALL PREDICTOR",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .stApp { background: linear-gradient(180deg, #0b0f14 0%, #111827 100%); color: #f8fafc; }
    .hero-box { background: linear-gradient(135deg, #059669 0%, #0ea5e9 100%); padding: 20px 28px; border-radius: 16px; margin-bottom: 20px; }
    .hero-title { font-size: 2rem; font-weight: 800; color: #fff; margin: 0; }
    .hero-sub { color: #e0f2fe; font-size: 0.95rem; margin-top: 4px; }
    section[data-testid="stSidebar"] { background: #0f172a; border-right: 1px solid #1e293b; }
</style>
""", unsafe_allow_html=True)

BASE_URL = "https://api.football-data.org/v4"

COMPETITIONS = {
    "Premier League (England)": "PL",
    "La Liga (Spain)": "PD",
    "Bundesliga (Germany)": "BL1",
    "Serie A (Italy)": "SA",
    "Eredivisie (Netherlands)": "DED",
    "UEFA Champions League": "CL",
    "Ligue 1 (France)": "FL1",
}


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_matches(code: str, token: str):
    headers = {"X-Auth-Token": token}
    try:
        r = requests.get(
            f"{BASE_URL}/competitions/{code}/matches",
            headers=headers,
            timeout=20,
        )
        if r.status_code == 403:
            st.error("Invalid API token or competition not included in your free plan.")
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

    return history, upcoming


def compute_strengths(df: pd.DataFrame):
    if df.empty:
        return {}, 1.4, 1.1

    df = df.reset_index(drop=True)
    n = len(df)
    weights = np.linspace(0.5, 1.5, n) if n > 1 else np.array([1.0])

    home_avg = float(np.average(df["FTHG"].values, weights=weights))
    away_avg = float(np.average(df["FTAG"].values, weights=weights))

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

    over_2_5 = float(sum(
        matrix[i, j]
        for i in range(max_goals + 1)
        for j in range(max_goals + 1)
        if i + j > 2.5
    ))
    btts = float(sum(
        matrix[i, j]
        for i in range(1, max_goals + 1)
        for j in range(1, max_goals + 1)
    ))

    scores = sorted(
        [(matrix[i, j], f"{i}-{j}") for i in range(max_goals + 1) for j in range(max_goals + 1)],
        reverse=True,
    )
    top_scores = [(s, f"{p*100:.1f}%") for p, s in scores[:3]]

    return {
        "p_home": p_home,
        "p_draw": p_draw,
        "p_away": p_away,
        "p_over_2_5": over_2_5,
        "p_btts": btts,
        "top_scores": top_scores,
    }


st.markdown("""
<div class="hero-box">
    <div class="hero-title">⚽ FOOTBALL MATCH PREDICTOR</div>
    <div class="hero-sub">football-data.org API • Fixtures • Logos • Kickoff Times • Predictions</div>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.header("⚙️ Setup")
    token = st.text_input(
        "football-data.org API Token",
        type="password",
        help="Register free at football-data.org/client/register"
    )
    league_name = st.selectbox("Select League", list(COMPETITIONS.keys()))

    st.divider()
    st.subheader("📥 Upload Custom CSV (CAF / extra fixtures)")
    uploaded = st.file_uploader("CSV with HomeTeam, AwayTeam, FTHG, FTAG", type=["csv"])
    custom_df = pd.DataFrame()
    if uploaded is not None:
        custom_df = pd.read_csv(uploaded)
        st.success(f"Loaded {len(custom_df)} rows")

    if st.button("🔄 Reload Data"):
        st.cache_data.clear()
        st.rerun()

if not token:
    st.info("👈 Enter your football-data.org API token in the sidebar to load live data.")
    st.stop()

code = COMPETITIONS[league_name]

with st.spinner(f"Loading {league_name} from football-data.org..."):
    history_df, upcoming_df = fetch_matches(code, token)

if history_df.empty:
    st.warning("No finished matches found. Check your token or try another competition.")
    st.stop()

pool, avg_h, avg_a = compute_strengths(history_df)

st.subheader(f"📅 Upcoming Matches — {league_name}")

if not upcoming_df.empty:
    for _, row in upcoming_df.head(20).iterrows():
        ht = row["HomeTeam"]
        at = row["AwayTeam"]

        if ht not in pool:
            pool[ht] = {"att_h": 1.0, "def_h": 1.0, "att_a": 1.0, "def_a": 1.0, "matches": 0}
        if at not in pool:
            pool[at] = {"att_h": 1.0, "def_h": 1.0, "att_a": 1.0, "def_a": 1.0, "matches": 0}

        lh = pool[ht]["att_h"] * pool[at]["def_a"] * avg_h
        la = pool[at]["att_a"] * pool[ht]["def_h"] * avg_a
        res = predict_match(lh, la)

        with st.container(border=True):
            c1, c2, c3 = st.columns([2, 2, 2])
            with c1:
                if row["HomeLogo"]:
                    st.image(row["HomeLogo"], width=50)
                st.markdown(f"**🏠 {ht}**")
            with c2:
                st.markdown(f"**🕒 {row['Kickoff']}**")
                st.caption(f"xG: {lh:.2f} — {la:.2f}")
            with c3:
                if row["AwayLogo"]:
                    st.image(row["AwayLogo"], width=50)
                st.markdown(f"**✈️ {at}**")

            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("Home", f"{res['p_home']*100:.1f}%")
            m2.metric("Draw", f"{res['p_draw']*100:.1f}%")
            m3.metric("Away", f"{res['p_away']*100:.1f}%")
            m4.metric("Over 2.5", f"{res['p_over_2_5']*100:.1f}%")
            m5.metric("BTTS", f"{res['p_btts']*100:.1f}%")

            st.caption("🎯 " + " | ".join([f"{s} ({p})" for s, p in res["top_scores"]]))
else:
    st.info("No upcoming fixtures found for this competition.")

if not custom_df.empty:
    st.divider()
    st.subheader("📥 Custom CSV Predictions")
    st.dataframe(custom_df, use_container_width=True)

st.caption("Statistical estimates only — not betting advice. Data by football-data.org.")