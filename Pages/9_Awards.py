"""Awards: a Wrapped-style recap of each month, plus a Year in Review for
each year. Stats come from wrapped_stats.py; the slide deck is built by
wrapped_slides.py and rendered as one self-contained iframe. Only days both
players played are counted."""
import os
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Awards", layout="wide")
from background import set_random_sarah_background
set_random_sarah_background(__file__, lightness_level=0.7)

from utils import load_css
load_css()

import wrapped_stats as W
import wrapped_slides as WS

DECK_HEIGHT = 600
STATS_PATH = "./Data/Timeguessr_Stats.csv"

st.markdown(
    """
    <style>
        .page-title { font-family: 'Poppins', sans-serif; font-weight: 900; font-size: 48px; color: #111;
                      letter-spacing: -1px; margin: 0 0 4px; text-transform: uppercase; text-align: center; }
        .page-sub { text-align: center; color: #696761; font-family: 'Poppins', sans-serif; margin-bottom: 8px; }
        /* Sidebar pill buttons (same look as the other pages' settings) */
        [data-testid="stSidebar"] button[kind="primary"] {
            background-color: #3a3935 !important; color: #eae8dc !important; border-color: #3a3935 !important;
            border-radius: 20px !important; font-weight: 600 !important; }
        [data-testid="stSidebar"] button[kind="secondary"] {
            background-color: #d9d7cc !important; color: #696761 !important; border-color: #d9d7cc !important;
            border-radius: 20px !important; font-weight: 500 !important; }
        [data-testid="stSidebar"] button[kind="secondary"]:hover {
            background-color: #c8c6bb !important; color: #3a3935 !important; border-color: #8f8d85 !important; }
        /* styles.css sets every sidebar descendant to white; re-assert the pill label colours */
        [data-testid="stSidebar"] button[kind="primary"] * { color: #eae8dc !important; }
        [data-testid="stSidebar"] button[kind="secondary"] * { color: #696761 !important; }
        [data-testid="stSidebar"] button[kind="secondary"]:hover * { color: #3a3935 !important; }
        .st-key-wrapped_nav { max-width: 520px; margin: 0 auto; }
    </style>
    """,
    unsafe_allow_html=True,
)


# --- Country lookups (country_converter is slow to build, so cache it) ---
@st.cache_resource
def _converter():
    import country_converter as coco
    return coco.CountryConverter()


@st.cache_data(show_spinner=False)
def iso_code(country, to):
    if not isinstance(country, str) or not country.strip():
        return None
    out = _converter().convert(names=country, to=to, not_found=None)
    return out if isinstance(out, str) else None


def iso2_of(country):
    return iso_code(country, "ISO2")


def lang_of(country, subdivision):
    from languages import SEP, leaves_for
    iso3 = iso_code(country, "ISO3")
    if not iso3:
        return []
    sub = subdivision if isinstance(subdivision, str) else None
    return leaves_for(iso3, sub).split(SEP)


# --- Data ---
@st.cache_data(show_spinner=False)
def load(mtime, system):
    rounds = W.load_rounds(STATS_PATH, system)
    return rounds, W.build_days(rounds)


@st.cache_data(show_spinner="Wrapping it up…")
def deck_html(mtime, system, kind, key_str, today):
    rounds, days = load(mtime, system)
    key = pd.Period(key_str, "M") if kind == "month" else int(key_str)
    S = W.period_stats(rounds, days, kind, key, iso2_of, lang_of, today=today)
    if S is None:
        return None, None
    return WS.build_deck(S, iso2_of, DECK_HEIGHT), S["label"]


def pill_row(options, state_key, default, key_prefix):
    current = st.session_state.get(state_key, default)
    cols = st.columns(len(options))
    for col, (value, label) in zip(cols, options):
        with col:
            if st.button(label, key=f"{key_prefix}_{value}", use_container_width=True,
                         type="primary" if current == value else "secondary"):
                st.session_state[state_key] = value
                st.rerun()
    return current


# --- Sidebar ---
with st.sidebar:
    st.markdown("<h2 style='text-align:center;'>Settings</h2>", unsafe_allow_html=True)
    kind = pill_row([("month", "Monthly"), ("year", "Year in Review")], "wrapped_kind", "month", "wr_kind")
    st.markdown('<hr style="border:none;border-top:1px solid #d9d7cc;margin:1px 24px 12px 24px;">', unsafe_allow_html=True)
    # Shares its state with the Daily page's Real / Old / New selector
    system = pill_row([("Real", "Real"), ("Old", "Old"), ("New", "New")], "score_system", "Real", "wr_sys")

mtime = os.path.getmtime(STATS_PATH) if os.path.exists(STATS_PATH) else 0
rounds, days = load(mtime, system)
if days.empty:
    st.info("No days played by both players yet.")
    st.stop()

# Periods that have at least one shared day, newest first
if kind == "month":
    periods = sorted(days["Date"].dt.to_period("M").unique(), reverse=True)
    options = [str(p) for p in periods]
    fmt = lambda s: pd.Period(s, "M").strftime("%B %Y")
else:
    options = [str(y) for y in sorted(days["Date"].dt.year.unique(), reverse=True)]
    fmt = lambda s: f"{s} Wrapped"

state_key = f"wrapped_sel_{kind}"
if st.session_state.get(state_key) not in options:
    st.session_state[state_key] = options[0]
idx = options.index(st.session_state[state_key])

# --- Header: title + period navigation ---
st.markdown(f'<div class="page-title">{fmt(options[idx])}</div>', unsafe_allow_html=True)
with st.container(key="wrapped_nav"):
    c_prev, c_sel, c_next = st.columns([1, 4, 1], vertical_alignment="center")
    with c_prev:
        if st.button("‹", key="wr_prev", use_container_width=True, disabled=idx >= len(options) - 1,
                     help="Earlier"):
            st.session_state[state_key] = options[idx + 1]
            st.rerun()
    with c_sel:
        st.selectbox("Period", options, key=state_key, format_func=fmt, label_visibility="collapsed")
    with c_next:
        if st.button("›", key="wr_next", use_container_width=True, disabled=idx == 0, help="Later"):
            st.session_state[state_key] = options[idx - 1]
            st.rerun()

today = pd.Timestamp.now().normalize().isoformat()
doc, label = deck_html(mtime, system, kind, st.session_state[state_key], today)
if doc is None:
    st.info("Nothing to show for this period.")
else:
    st.iframe(doc, height=DECK_HEIGHT + 30)
    st.markdown('<div class="page-sub">Click the right side or press → for the next slide, the left side or ← to go back. '
                'Only days you both played are counted.</div>', unsafe_allow_html=True)
