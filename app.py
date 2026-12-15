import streamlit as st
import pandas as pd
import numpy as np
import math
import requests
from io import StringIO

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
    .match-card {
        background: #161f2e;
        border: 1px solid #263449;
        border-radius: 14px;
        padding: 16px;
        margin-bottom: 14px;
    }
</style>
""", unsafe_allow_html=True)

# ---------------- NativeStats Competition Codes ----------------
NATIVE_LEAGUES = {
    "Premier League (England)": "PL",
    "La Liga (Spain)": "PD",
    "Bundesliga (Germany)": "BL1",
    "Serie A (Italy)": "SA",
    "Eredivisie (Netherlands)": "DED",
    "UEFA Champions League": "CL",
}


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_native_stats(league_code: str):
    """Fetch recent matches and upcoming fixtures from NativeStats."""
    url = f"https://native-stats.org/competition/{league_code}/"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        r = requests.get(url, headers=headers, timeout=15)
        if r.status_code != 200:
            return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
        tables = pd.read_html(StringIO(r.text), flavor="lxml")
    except Exception:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

    recent_df, upcoming_df, standings_df = pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

    for t in tables:
        cols = [str(c).lower() for c in t.columns]
        # Detect recent or upcoming match table
        if any("date" in c for c in cols) and any("score" in c for c in cols):
            t = t.copy()
            t.columns = ["Date", "Teams", "Score", "Odds"][:len(t.columns)]
            # Split teams: "Arsenal - Aston Villa"
            if "Teams" in t.columns:
                teams_split = t["Teams"].str.split(" - ", n=1, expand=True)
                if teams_split.shape[1] == 2:
                    t["HomeTeam"] = teams_split[0].str.strip()
                    t["AwayTeam"] = teams_split[1].str.strip()
            # Score: "2:0"
            if "Score" in t.columns:
                scores = t["Score"].astype(str).str.split(":", expand=True)
                if scores.shape[1] == 2:
                    t["FTHG"] = pd.to_numeric(scores[0], errors="coerce")
                    t["FTAG"] = pd.to_numeric(scores[1], errors="coerce")
            # Separate finished vs upcoming
            if "FTHG" in t.columns and t["FTHG"].notna().any():
                recent_df = t.dropna(subset=["FTHG", "FTAG"]).copy()
            else:
                upcoming_df = t.copy()
        elif any("pos" in c for c in cols) or "pts" in cols:
            standings_df = t.copy()

    return recent_df, upcoming_df, standings_df


def compute_strengths(df: pd.DataFrame):
    if df.empty:
        return {}, 1.4, 1.1
    df = df.copy()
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
    over_2_5 = float(sum(matrix[i, j] for i in range(max_goals + 1) for j in range(max_goals + 1) if i + j > 2.5))
    btts = float(sum(matrix[i, j] for i in range(1, max_goals + 1) for j in range(1, max_goals + 1)))
    scores = sorted([(matrix[i, j], f"{i}-{j}") for i in range(max_goals + 1) for j in range(max_goals + 1)], reverse=True)
    top_scores = [(s, f"{p*100:.1f}%") for p, s in scores[:3]]
    return {"p_home": p_home, "p_draw": p_draw, "p_away": p_away, "p_over_2_5": over_2_5, "p_btts": btts, "top_scores": top_scores}


# ---------------- Sidebar ----------------
st.markdown("""
<div class="hero-box">
    <div class="hero-title">⚽ FOOTBALL MATCH PREDICTOR</div>
    <div class="hero-sub">NativeStats 2026/27 data • Recent & Upcoming Matches • Standings • CSVs</div>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.header("⚙️ Setup")
    league = st.selectbox("Select League", list(NATIVE_LEAGUES.keys()))

    st.divider()
    st.subheader("📥 Upload Custom CSV")
    uploaded = st.file_uploader("Upload CSV (CAF or custom fixtures)", type=["csv"])
    if uploaded is not None:
        df_up = pd.read_csv(uploaded)
        st.success(f"Loaded {len(df_up)} rows from CSV")

    if st.button("🔄 Reload Data"):
        st.cache_data.clear()
        st.rerun()

if league in NATIVE_LEAGUES:
    code = NATIVE_LEAGUES[league]
    with st.spinner(f"Fetching {league} from NativeStats..."):
        recent_df, upcoming_df, standings_df = fetch_native_stats(code)
else:
    recent_df, upcoming_df, standings_df = pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

if recent_df.empty:
    st.warning("Could not parse NativeStats data for this league. Please try another competition or upload a CSV.")
    st.stop()

pool, avg_h, avg_a = compute_strengths(recent_df)

# ---------------- Upcoming Matches Cards ----------------
st.subheader(f"📅 Next Matches & Predictions — {league}")

if not upcoming_df.empty:
    for _, row in upcoming_df.head(15).iterrows():
        ht = str(row.get("HomeTeam", "")).strip()
        at = str(row.get("AwayTeam", "")).strip()
        if not ht or not at or ht == at:
            continue
        if ht not in pool:
            pool[ht] = {"att_h": 1.0, "def_h": 1.0, "att_a": 1.0, "def_a": 1.0, "matches": 0}
        if at not in pool:
            pool[at] = {"att_h": 1.0, "def_h": 1.0, "att_a": 1.0, "def_a": 1.0, "matches": 0}

        lh = pool[ht]["att_h"] * pool[at]["def_a"] * avg_h
        la = pool[at]["att_a"] * pool[ht]["def_h"] * avg_a
        res = predict_match(lh, la)

        with st.container():
            st.markdown('<div class="match-card">', unsafe_allow_html=True)
            c1, c2, c3 = st.columns([2, 2, 2])
            with c1:
                st.markdown(f"**🏠 {ht}**")
            with c2:
                st.markdown(f"**🕒 {row.get('Date', 'TBA')}**")
                st.caption(f"xG: {lh:.2f} — {la:.2f}")
            with c3:
                st.markdown(f"**✈️ {at}**")
            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("Home", f"{res['p_home']*100:.1f}%")
            m2.metric("Draw", f"{res['p_draw']*100:.1f}%")
            m3.metric("Away", f"{res['p_away']*100:.1f}%")
            m4.metric("Over 2.5", f"{res['p_over_2_5']*100:.1f}%")
            m5.metric("BTTS", f"{res['p_btts']*100:.1f}%")
            st.caption("🎯 Top scores: " + " | ".join([f"{s} ({p})" for s, p in res["top_scores"]]))
            st.markdown('</div>', unsafe_allow_html=True)
else:
    st.info("No upcoming fixtures parsed. Check the NativeStats table structure or upload a CSV.")

# ---------------- Standings / Recent Results Tabs ----------------
tab1, tab2 = st.tabs(["📊 Recent Results", "🏆 Standings"])

with tab1:
    st.dataframe(recent_df[["Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG"]], use_container_width=True)

with tab2:
    if not standings_df.empty:
        st.dataframe(standings_df, use_container_width=True)
    else:
        st.info("Standings table not found for this page.")

st.caption("Model estimates only — not betting advice. Data parsed from NativeStats.")