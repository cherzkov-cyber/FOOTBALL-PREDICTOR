import streamlit as st
import pandas as pd
import numpy as np
import math
import requests
from io import StringIO

st.set_page_config(page_title="FOOTBALL PREDICTOR", page_icon="⚽", layout="wide")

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

# Initialize session storage for custom fed data
if "custom_history" not in st.session_state:
    st.session_state.custom_history = []
if "custom_upcoming" not in st.session_state:
    st.session_state.custom_upcoming = []


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_league_csv(league_code: str):
    """
    Fetch current + recent seasons from football-data.co.uk.
    Returns (history_df, upcoming_df).
    """
    seasons = ["2627", "2526", "2425", "2324"]
    history_frames = []
    upcoming_df = pd.DataFrame()

    for idx, season in enumerate(seasons):
        url = f"https://www.football-data.co.uk/mmz4281/{season}/{league_code}.csv"
        try:
            r = requests.get(url, timeout=12)
            if r.status_code != 200 or len(r.content) < 500:
                continue

            df = pd.read_csv(StringIO(r.text), encoding="latin1", on_bad_lines="skip")
            if not {"HomeTeam", "AwayTeam"}.issubset(df.columns):
                continue

            # Recent seasons get higher weight
            df["season_weight"] = 1.0 if idx == 0 else (0.65 if idx == 1 else (0.40 if idx == 2 else 0.25))

            if "FTHG" in df.columns and "FTAG" in df.columns:
                df["FTHG"] = pd.to_numeric(df["FTHG"], errors="coerce")
                df["FTAG"] = pd.to_numeric(df["FTAG"], errors="coerce")

                played = df.dropna(subset=["FTHG", "FTAG"]).copy()
                if not played.empty:
                    history_frames.append(played)

                if idx == 0:
                    unplayed = df[df["FTHG"].isna() | df["FTAG"].isna()].copy()
                    if not unplayed.empty:
                        upcoming_df = unplayed
        except Exception:
            continue

    history_df = pd.concat(history_frames, ignore_index=True) if history_frames else pd.DataFrame()
    return history_df, upcoming_df


def compute_strengths(df: pd.DataFrame):
    """
    Recency-weighted attack/defense strengths blending:
      - 70% goals-based
      - 30% shots-on-target proxy for xG
    """
    if df.empty:
        return {}, 1.4, 1.1

    if "season_weight" not in df.columns:
        df["season_weight"] = 1.0

    df = df.copy()
    df["season_weight"] = pd.to_numeric(df["season_weight"], errors="coerce").fillna(1.0)
    w = df["season_weight"].values
    league_home_avg = float(np.average(df["FTHG"].values, weights=w))
    league_away_avg = float(np.average(df["FTAG"].values, weights=w))

    has_shots = "HST" in df.columns and "AST" in df.columns
    if has_shots:
        df["HST"] = pd.to_numeric(df["HST"], errors="coerce")
        df["AST"] = pd.to_numeric(df["AST"], errors="coerce")
        df_shots = df.dropna(subset=["HST", "AST"])
        if not df_shots.empty:
            w_s = df_shots["season_weight"].values
            avg_hst = float(np.average(df_shots["HST"].values, weights=w_s))
            avg_ast = float(np.average(df_shots["AST"].values, weights=w_s))
        else:
            has_shots = False

    teams = sorted(set(df["HomeTeam"]).union(set(df["AwayTeam"])))
    stats = {}

    for team in teams:
        hg = df[df["HomeTeam"] == team]
        ag = df[df["AwayTeam"] == team]

        wh = hg["season_weight"].values
        wa = ag["season_weight"].values
        w_sum_h = float(wh.sum())
        w_sum_a = float(wa.sum())

        prior = 4.0
        att_h_g = ((np.sum(hg["FTHG"].values * wh) + prior * league_home_avg) / (w_sum_h + prior)) / league_home_avg
        def_h_g = ((np.sum(hg["FTAG"].values * wh) + prior * league_away_avg) / (w_sum_h + prior)) / league_away_avg
        att_a_g = ((np.sum(ag["FTAG"].values * wa) + prior * league_away_avg) / (w_sum_a + prior)) / league_away_avg
        def_a_g = ((np.sum(ag["FTHG"].values * wa) + prior * league_home_avg) / (w_sum_a + prior)) / league_home_avg

        if has_shots:
            hg_s = hg.dropna(subset=["HST", "AST"])
            ag_s = ag.dropna(subset=["HST", "AST"])
            if len(hg_s) > 0 and avg_hst > 0 and avg_ast > 0:
                whs = hg_s["season_weight"].values
                was = ag_s["season_weight"].values
                att_h_s = ((np.sum(hg_s["HST"].values * whs) + prior * avg_hst) / (whs.sum() + prior)) / avg_hst
                def_h_s = ((np.sum(hg_s["AST"].values * whs) + prior * avg_ast) / (whs.sum() + prior)) / avg_ast
                att_a_s = ((np.sum(ag_s["AST"].values * was) + prior * avg_ast) / (was.sum() + prior)) / avg_ast
                def_a_s = ((np.sum(ag_s["HST"].values * was) + prior * avg_hst) / (was.sum() + prior)) / avg_hst

                att_h = 0.70 * att_h_g + 0.30 * att_h_s
                def_h = 0.70 * def_h_g + 0.30 * def_h_s
                att_a = 0.70 * att_a_g + 0.30 * att_a_s
                def_a = 0.70 * def_a_g + 0.30 * def_a_s
            else:
                att_h, def_h, att_a, def_a = att_h_g, def_h_g, att_a_g, def_a_g
        else:
            att_h, def_h, att_a, def_a = att_h_g, def_h_g, att_a_g, def_a_g

        stats[team] = {
            "att_h": float(np.clip(att_h, 0.35, 2.5)),
            "def_h": float(np.clip(def_h, 0.35, 2.5)),
            "att_a": float(np.clip(att_a, 0.35, 2.5)),
            "def_a": float(np.clip(def_a, 0.35, 2.5)),
            "matches": len(hg) + len(ag),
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


def parse_custom_csv(uploaded_file):
    """Parse uploaded CSV into past results & upcoming fixtures."""
    try:
        df = pd.read_csv(uploaded_file, encoding="latin1", on_bad_lines="skip")
        rename_map = {
            "home": "HomeTeam", "Home": "HomeTeam", "home_team": "HomeTeam", "HomeTeam": "HomeTeam",
            "away": "AwayTeam", "Away": "AwayTeam", "away_team": "AwayTeam", "AwayTeam": "AwayTeam",
            "ft_home": "FTHG", "home_goals": "FTHG", "HG": "FTHG", "FTHG": "FTHG",
            "ft_away": "FTAG", "away_goals": "FTAG", "AG": "FTAG", "FTAG": "FTAG",
            "hst": "HST", "HST": "HST", "ast": "AST", "AST": "AST",
            "date": "Date", "Date": "Date", "time": "Time", "Time": "Time",
        }
        df = df.rename(columns=rename_map)
        if not {"HomeTeam", "AwayTeam"}.issubset(df.columns):
            return pd.DataFrame(), pd.DataFrame()

        df["HomeTeam"] = df["HomeTeam"].astype(str).str.strip()
        df["AwayTeam"] = df["AwayTeam"].astype(str).str.strip()
        df["season_weight"] = 1.5  # Custom fed data gets strong weight

        if "FTHG" in df.columns and "FTAG" in df.columns:
            df["FTHG"] = pd.to_numeric(df["FTHG"], errors="coerce")
            df["FTAG"] = pd.to_numeric(df["FTAG"], errors="coerce")
            hist = df.dropna(subset=["FTHG", "FTAG"]).copy()
            upc = df[df["FTHG"].isna() | df["FTAG"].isna()].copy()
            return hist, upc
        return pd.DataFrame(), df
    except Exception:
        return pd.DataFrame(), pd.DataFrame()


def load_league_pool(league_name: str, custom_hist: pd.DataFrame, custom_upc: pd.DataFrame):
    if league_name in DOMESTIC_LEAGUES:
        code = DOMESTIC_LEAGUES[league_name]
        hist, upc = fetch_league_csv(code)
        if custom_hist is not None and not custom_hist.empty:
            hist = pd.concat([hist, custom_hist], ignore_index=True) if not hist.empty else custom_hist
        if custom_upc is not None and not custom_upc.empty:
            upc = pd.concat([upc, custom_upc], ignore_index=True) if not upc.empty else custom_upc
        if hist.empty:
            return None, None, pd.DataFrame()
        strengths, avg_h, avg_a = compute_strengths(hist)
        return strengths, (avg_h, avg_a), upc

    elif league_name == "UEFA Champions League":
        hist_list = []
        for code in DOMESTIC_LEAGUES.values():
            h, _ = fetch_league_csv(code)
            if not h.empty:
                hist_list.append(h)
        if custom_hist is not None and not custom_hist.empty:
            hist_list.append(custom_hist)
        if not hist_list:
            return None, None, pd.DataFrame()
        all_hist = pd.concat(hist_list, ignore_index=True)
        strengths, _, _ = compute_strengths(all_hist)
        return strengths, (1.45, 1.15), (custom_upc if custom_upc is not None else pd.DataFrame())

    elif league_name == "CAF Champions League":
        pool = {}
        for team, (att, dfn) in CAF_TEAMS.items():
            pool[team] = {"att_h": att, "def_h": dfn, "att_a": att * 0.9, "def_a": dfn * 1.1, "matches": 0}
        if custom_hist is not None and not custom_hist.empty:
            c_st, c_ah, c_aa = compute_strengths(custom_hist)
            for t, s in c_st.items():
                pool[t] = s
            return pool, (c_ah, c_aa), (custom_upc if custom_upc is not None else pd.DataFrame())
        return pool, (1.35, 1.00), (custom_upc if custom_upc is not None else pd.DataFrame())

    return None, None, pd.DataFrame()


# Convert session_state lists to DataFrames
manual_hist_df = pd.DataFrame(st.session_state.custom_history)
manual_upc_df = pd.DataFrame(st.session_state.custom_upcoming)

# ---------------- UI ----------------
st.title("⚽ FOOTBALL MATCH PREDICTOR")
st.caption(
    "Recency-weighted Poisson + shots-on-target model using real results and current-season data. "
    "Covers Premier League, La Liga, Bundesliga, Serie A, Eredivisie, UEFA Champions League, and CAF Champions League."
)

leagues = list(DOMESTIC_LEAGUES.keys()) + ["UEFA Champions League", "CAF Champions League"]

with st.sidebar:
    st.header("⚙️ Match Setup")
    league = st.selectbox("Select League", leagues)

    st.divider()
    st.subheader("📥 Feed Data to Model")

    # 1) Upload CSV
    uploaded = st.file_uploader(
        "Upload Results / Fixtures CSV",
        type=["csv"],
        help="Columns: HomeTeam, AwayTeam, FTHG, FTAG (leave FTHG/FTAG blank for upcoming fixtures)"
    )
    uploaded_hist, uploaded_upc = pd.DataFrame(), pd.DataFrame()
    if uploaded is not None:
        uploaded_hist, uploaded_upc = parse_custom_csv(uploaded)
        st.success(f"CSV loaded: {len(uploaded_hist)} past results, {len(uploaded_upc)} fixtures")

    # 2) Manually add a past result or upcoming fixture
    with st.expander("➕ Add Match Manually"):
        h_team = st.text_input("Home Team Name", key="m_home")
        a_team = st.text_input("Away Team Name", key="m_away")
        c1, c2 = st.columns(2)
        h_goals = c1.number_input("Home Goals (blank=fixture)", min_value=0, max_value=20, value=None, step=1)
        a_goals = c2.number_input("Away Goals (blank=fixture)", min_value=0, max_value=20, value=None, step=1)

        if st.button("Add to Model"):
            if h_team.strip() and a_team.strip():
                if h_goals is not None and a_goals is not None:
                    st.session_state.custom_history.append({
                        "HomeTeam": h_team.strip(),
                        "AwayTeam": a_team.strip(),
                        "FTHG": float(h_goals),
                        "FTAG": float(a_goals),
                        "season_weight": 1.5,
                    })
                    st.success(f"Added past result: {h_team} {h_goals}-{a_goals} {a_team}")
                else:
                    st.session_state.custom_upcoming.append({
                        "HomeTeam": h_team.strip(),
                        "AwayTeam": a_team.strip(),
                        "Date": "Manual",
                        "Time": "",
                    })
                    st.success(f"Added upcoming fixture: {h_team} vs {a_team}")
                st.rerun()
            else:
                st.warning("Enter both Home and Away team names.")

        if st.button("Clear Fed Data"):
            st.session_state.custom_history = []
            st.session_state.custom_upcoming = []
            st.rerun()

    if st.button("🔄 Reload Live Data"):
        st.cache_data.clear()
        st.rerun()

# Combine CSV + Manual data
all_custom_hist_list = []
if not uploaded_hist.empty:
    all_custom_hist_list.append(uploaded_hist)
if not manual_hist_df.empty:
    all_custom_hist_list.append(manual_hist_df)
custom_hist_combined = pd.concat(all_custom_hist_list, ignore_index=True) if all_custom_hist_list else pd.DataFrame()

all_custom_upc_list = []
if not uploaded_upc.empty:
    all_custom_upc_list.append(uploaded_upc)
if not manual_upc_df.empty:
    all_custom_upc_list.append(manual_upc_df)
custom_upc_combined = pd.concat(all_custom_upc_list, ignore_index=True) if all_custom_upc_list else pd.DataFrame()

with st.spinner(f"Loading current data for {league}…"):
    pool, avgs, upcoming = load_league_pool(league, custom_hist_combined, custom_upc_combined)

if not pool:
    st.error("Could not load data. Check internet connection or try another league.")
    st.stop()

teams = sorted(pool.keys())
avg_h, avg_a = avgs

# Pre-compute upcoming fixture predictions
upcoming_rows = []
if upcoming is not None and not upcoming.empty:
    for _, row in upcoming.iterrows():
        ht = str(row.get("HomeTeam", "")).strip()
        at = str(row.get("AwayTeam", "")).strip()
        if ht in pool and at in pool and ht != at:
            lh = pool[ht]["att_h"] * pool[at]["def_a"] * avg_h
            la = pool[at]["att_a"] * pool[ht]["def_h"] * avg_a
            r = predict_match(lh, la)
            upcoming_rows.append({
                "Date": str(row.get("Date", "")),
                "Time": str(row.get("Time", "")),
                "Home": ht,
                "Away": at,
                "Home Win %": round(r["p_home"] * 100, 1),
                "Draw %": round(r["p_draw"] * 100, 1),
                "Away Win %": round(r["p_away"] * 100, 1),
                "Over 2.5 %": round(r["p_over_2_5"] * 100, 1),
                "BTTS %": round(r["p_btts"] * 100, 1),
                "xG Home": round(lh, 2),
                "xG Away": round(la, 2),
            })

# Manual team selector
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
st.caption(f"Matches in database: {home_team}: {hs.get('matches', 0)} | {away_team}: {as_.get('matches', 0)}")

c1, c2, c3 = st.columns(3)
c1.metric(f"🏠 {home_team} Win", f"{res['p_home']*100:.1f}%")
c2.metric("🤝 Draw", f"{res['p_draw']*100:.1f}%")
c3.metric(f"✈️ {away_team} Win", f"{res['p_away']*100:.1f}%")

c4, c5 = st.columns(2)
c4.metric("⚽ Over 2.5 Goals", f"{res['p_over_2_5']*100:.1f}%")
c5.metric("🥅 Both Teams to Score (BTTS)", f"{res['p_btts']*100:.1f}%")

st.markdown("### 🎯 Most Likely Scorelines")
score_df = pd.DataFrame(res["top_scores"], columns=["Scoreline", "Probability"])
st.dataframe(score_df, width="stretch", hide_index=True)

st.divider()
st.subheader(f"📅 Upcoming Fixtures Predictions — {league}")
if upcoming_rows:
    st.dataframe(pd.DataFrame(upcoming_rows), width="stretch", hide_index=True)
else:
    st.info("No unplayed fixtures found automatically for this league. Use the sidebar 'Add Match Manually' or upload a fixtures CSV to predict upcoming matches.")

st.caption("Statistical estimates only —  betting advice at your own risk.")