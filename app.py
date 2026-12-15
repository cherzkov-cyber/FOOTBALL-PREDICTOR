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

# ---------------- Custom Styling ----------------
st.markdown("""
<style>
    .stApp { background: linear-gradient(180deg, #0b0f14 0%, #111827 100%); color: #f8fafc; }
    .hero-box {
        background: linear-gradient(135deg, #059669 0%, #0ea5e9 100%);
        padding: 20px 28px;
        border-radius: 16px;
        margin-bottom: 20px;
        box-shadow: 0 8px 24px rgba(0,0,0,0.3);
    }
    .hero-title { font-size: 2.1rem; font-weight: 800; color: #fff; margin: 0; }
    .hero-sub { color: #e0f2fe; font-size: 0.95rem; margin-top: 4px; }
    section[data-testid="stSidebar"] { background: #0f172a; border-right: 1px solid #1e293b; }
    .market-table { width: 100%; border-collapse: collapse; margin-top: 6px; }
    .market-table th, .market-table td {
        padding: 6px 10px;
        border-bottom: 1px solid #1e293b;
        font-size: 0.9rem;
    }
    .market-table th { color: #94a3b8; text-align: left; font-weight: 600; }
    .market-table td { color: #f8fafc; }
    .prob-pill {
        display: inline-block;
        background: #0f172a;
        border: 1px solid #334155;
        border-radius: 8px;
        padding: 4px 10px;
        font-weight: 700;
        color: #38bdf8;
    }
</style>
""", unsafe_allow_html=True)

# ---------------- API Config ----------------
BASE_URL = "https://api.football-data.org/v4"
DEFAULT_TOKEN = ""

try:
    TOKEN = st.secrets.get("FOOTBALL_DATA_TOKEN", DEFAULT_TOKEN)
except Exception:
    TOKEN = DEFAULT_TOKEN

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

    return history, upcoming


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

    # 1X2
    p_home = float(np.tril(grid, -1).sum())
    p_draw = float(np.trace(grid))
    p_away = float(np.triu(grid, 1).sum())

    # Double Chance
    dc_1x = p_home + p_draw
    dc_x2 = p_draw + p_away
    dc_12 = p_home + p_away

    # Draw No Bet
    dnb_home = p_home / (p_home + p_away) if (p_home + p_away) > 0 else 0.0
    dnb_away = p_away / (p_home + p_away) if (p_home + p_away) > 0 else 0.0

    # Over / Under goals
    ou = {}
    for line in [0.5, 1.5, 2.5, 3.5]:
        over = float(grid[total_grid > line].sum())
        under = float(grid[total_grid < line].sum())
        ou[f"Over {line}"] = over
        ou[f"Under {line}"] = under

    # BTTS
    btts_yes = float(grid[1:, 1:].sum())
    btts_no = 1.0 - btts_yes

    # BTTS & Result combos
    btts_matrix = grid.copy()
    btts_matrix[0, :] = 0
    btts_matrix[:, 0] = 0
    btts_home = float(np.tril(btts_matrix, -1).sum())
    btts_draw = float(np.trace(btts_matrix))
    btts_away = float(np.triu(btts_matrix, 1).sum())

    # Correct Score (Top 10)
    scores = []
    for i in range(max_goals + 1):
        for j in range(max_goals + 1):
            scores.append((grid[i, j], f"{i}-{j}"))
    scores.sort(reverse=True)
    top_scores = [(s, p * 100.0) for p, s in scores[:10]]

    # Win to Nil & Clean Sheets
    home_win_to_nil = float(grid[1:, 0].sum())
    away_win_to_nil = float(grid[0, 1:].sum())
    home_clean_sheet = float(grid[:, 0].sum())
    away_clean_sheet = float(grid[0, :].sum())

    # Asian Handicap (half-ball lines, no push)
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

    # Team Totals
    team_totals = {}
    for line in [0.5, 1.5, 2.5]:
        h_over = float(grid[int(line + 0.5):, :].sum()) if line < max_goals else 0.0
        a_over = float(grid[:, int(line + 0.5):].sum()) if line < max_goals else 0.0
        team_totals[f"Home Over {line}"] = h_over
        team_totals[f"Home Under {line}"] = 1.0 - h_over
        team_totals[f"Away Over {line}"] = a_over
        team_totals[f"Away Under {line}"] = 1.0 - a_over

    # Winning Margin
    margin = {
        "Home by 1": float(sum(grid[i, j] for i in range(max_goals + 1) for j in range(max_goals + 1) if i - j == 1)),
        "Home by 2": float(sum(grid[i, j] for i in range(max_goals + 1) for j in range(max_goals + 1) if i - j == 2)),
        "Home by 3+": float(sum(grid[i, j] for i in range(max_goals + 1) for j in range(max_goals + 1) if i - j >= 3)),
        "Draw": p_draw,
        "Away by 1": float(sum(grid[i, j] for i in range(max_goals + 1) for j in range(max_goals + 1) if j - i == 1)),
        "Away by 2": float(sum(grid[i, j] for i in range(max_goals + 1) for j in range(max_goals + 1) if j - i == 2)),
        "Away by 3+": float(sum(grid[i, j] for i in range(max_goals + 1) for j in range(max_goals + 1) if j - i >= 3)),
    }

    # Odd / Even total goals
    even_goals = float(sum(grid[i, j] for i in range(max_goals + 1) for j in range(max_goals + 1) if (i + j) % 2 == 0))
    odd_goals = 1.0 - even_goals

    # Exact Total Goals Bands
    total_bands = {
        "0-1 Goals": float(grid[total_grid <= 1].sum()),
        "2-3 Goals": float(grid[(total_grid >= 2) & (total_grid <= 3)].sum()),
        "4-6 Goals": float(grid[(total_grid >= 4) & (total_grid <= 6)].sum()),
        "7+ Goals": float(grid[total_grid >= 7].sum()),
    }

    # Half-Time / Second-Half split (45% / 55% goal distribution)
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

    # HT/FT 9 combinations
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

    # Ensure all 9 keys exist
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
    rows = []
    for k, v in data.items():
        if isinstance(v, (int, float, np.floating)):
            rows.append((k, f"{float(v)*100:.1f}%"))
    if rows:
        df = pd.DataFrame(rows, columns=["Market", "Probability"])
        st.dataframe(df, use_container_width=True, hide_index=True)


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
                     use_container_width=True, hide_index=True)

    with tabs[4]:
        c1, c2 = st.columns(2)
        with c1:
            render_markets_table("1st Half Result & Goals", markets["1st Half"])
            render_markets_table("2nd Half Result & Goals", markets["2nd Half"])
            st.metric("Both Halves Over 0.5 Goals", f"{markets['Both Halves Over 0.5']*100:.1f}%")
        with c2:
            render_markets_table("HT / FT (9 Combinations)", markets["HT/FT"])


def parse_uploaded_csv(uploaded_file):
    """Parse custom CSV for CAF or extra fixtures/results."""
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
    <div class="hero-sub">football-data.org API • Team Logos • Kickoff Times • All SportyBet-Style Markets</div>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.header("⚙️ Setup")
    league_name = st.selectbox("Select League", list(COMPETITIONS.keys()))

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

# ---------------- Load League Data ----------------
code = COMPETITIONS[league_name]
with st.spinner(f"Loading {league_name}..."):
    history_df, upcoming_df = fetch_matches(code, TOKEN)

if uploaded_hist is not None and not uploaded_hist.empty:
    history_df = pd.concat([history_df, uploaded_hist], ignore_index=True) if not history_df.empty else uploaded_hist
if uploaded_upc is not None and not uploaded_upc.empty:
    upcoming_df = pd.concat([upcoming_df, uploaded_upc], ignore_index=True) if not upcoming_df.empty else uploaded_upc

if history_df.empty:
    st.warning("No finished matches found. Check internet/API or upload a custom CSV.")
    st.stop()

pool, avg_h, avg_a = compute_strengths(history_df)

# Ensure every team in upcoming matches exists in pool
if not upcoming_df.empty:
    for _, row in upcoming_df.iterrows():
        for col in ["HomeTeam", "AwayTeam"]:
            t = str(row.get(col, "")).strip()
            if t and t not in pool:
                pool[t] = {"att_h": 1.0, "def_h": 1.0, "att_a": 1.0, "def_a": 1.0, "matches": 0}

# ---------------- Upcoming Matches Cards ----------------
st.subheader(f"📅 Upcoming Matches & Markets — {league_name}")

if not upcoming_df.empty:
    for _, row in upcoming_df.head(20).iterrows():
        ht = str(row.get("HomeTeam", "")).strip()
        at = str(row.get("AwayTeam", "")).strip()
        if not ht or not at or ht == at:
            continue

        lh = pool[ht]["att_h"] * pool[at]["def_a"] * avg_h
        la = pool[at]["att_a"] * pool[ht]["def_h"] * avg_a
        markets = predict_all_markets(lh, la)

        home_logo = row.get("HomeLogo", "")
        away_logo = row.get("AwayLogo", "")
        kickoff = row.get("Kickoff", "TBA")

        with st.container(border=True):
            c1, c2, c3 = st.columns([2, 2, 2])
            with c1:
                if home_logo:
                    st.image(home_logo, width=48)
                st.markdown(f"**🏠 {ht}**")
            with c2:
                st.markdown(f"**🕒 {kickoff}**")
                st.caption(f"xG: {lh:.2f} — {la:.2f}")
            with c3:
                if away_logo:
                    st.image(away_logo, width=48)
                st.markdown(f"**✈️ {at}**")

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
    st.info("No upcoming fixtures found for this competition.")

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
        lh = pool[home_team]["att_h"] * pool[away_team]["def_a"] * avg_h
        la = pool[away_team]["att_a"] * pool[home_team]["def_h"] * avg_a
        markets = predict_all_markets(lh, la)

        st.markdown(f"### {home_team} vs {away_team}")
        st.caption(f"Expected Goals: {home_team} {lh:.2f} — {la:.2f} {away_team}")
        render_all_markets(markets)
    else:
        st.warning("Pick two different teams.")
else:
    st.info("Not enough teams in database to run manual prediction.")

st.caption("Statistical estimates only — not betting advice. Data by football-data.org.")