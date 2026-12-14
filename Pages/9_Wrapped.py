"""Wrapped: a recap of each month, plus a Year in Review for each year.
Stats come from wrapped_stats.py; the slide deck is built by
wrapped_slides.py and rendered as one self-contained iframe. Only days both
players played are counted, and a month or year is only shown once it has
ended."""
import os
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Wrapped", layout="wide")
from background import set_random_sarah_background
# True only on the run where the user just navigated onto this page
just_entered = set_random_sarah_background(__file__, lightness_level=0.7)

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
                      letter-spacing: -1px; margin: 0; text-transform: uppercase; text-align: center; }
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

        /* PERIOD SELECTOR: doubles as the page title, like the Daily page's
           Edition Date. An invisible selectbox covers the title text, so
           clicking the title opens a list of months (or years). Its own
           element container is the one positioned absolutely, for the same
           reason as on the Daily page. The dropdown list itself renders
           outside this box, so it stays visible. */
        .st-key-wrapped_period_stack {
            position: relative; width: max-content; max-width: 95%;
            margin: 0 auto 8px auto; padding-bottom: 10px; border-bottom: 4px double #ccc;
        }
        .st-key-wrapped_period_stack [class*="st-key-wrapped_period_"]:not(.st-key-wrapped_period_stack) {
            position: absolute; top: 0; left: 0; right: 0; bottom: 0; z-index: 2;
        }
        .st-key-wrapped_period_stack div[data-testid="stSelectbox"],
        .st-key-wrapped_period_stack div[data-testid="stSelectbox"] > div,
        .st-key-wrapped_period_stack div[data-baseweb="select"],
        .st-key-wrapped_period_stack div[data-baseweb="select"] > div {
            height: 100% !important; width: 100% !important;
        }
        .st-key-wrapped_period_stack div[data-testid="stSelectbox"] > label { display: none; }
        .st-key-wrapped_period_stack div[data-baseweb="select"] > div {
            background: transparent !important; border: none !important; box-shadow: none !important;
            cursor: pointer !important;
        }
        .st-key-wrapped_period_stack div[data-baseweb="select"] * {
            color: transparent !important; caret-color: transparent !important; cursor: pointer !important;
        }
        .st-key-wrapped_period_stack div[data-baseweb="select"] svg { display: none !important; }
        .st-key-wrapped_period_stack .wrapped-period-overlay {
            z-index: 1; display: flex; align-items: center; justify-content: center;
            pointer-events: none; user-select: none; transition: color 0.15s;
        }
        .st-key-wrapped_period_stack:hover .wrapped-period-overlay { color: #b23931; }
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
def deck_html(mtime, system, kind, key_str, cutoff):
    rounds, days = load(mtime, system)
    # Keep the unfinished month/year out of rankings and comparisons too
    days = days[days["Date"] < pd.Timestamp(cutoff)]
    key = pd.Period(key_str, "M") if kind == "month" else int(key_str)
    S = W.period_stats(rounds, days, kind, key, iso2_of, lang_of)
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
    kind = pill_row([("month", "Month"), ("year", "Year")], "wrapped_kind", "month", "wr_kind")
    st.markdown('<hr style="border:none;border-top:1px solid #d9d7cc;margin:1px 24px 12px 24px;">', unsafe_allow_html=True)
    # Shares its state with the Daily page's Real / Old / New selector
    system = pill_row([("Real", "Real"), ("Old", "Old"), ("New", "New")], "score_system", "Real", "wr_sys")

mtime = os.path.getmtime(STATS_PATH) if os.path.exists(STATS_PATH) else 0
rounds, days = load(mtime, system)
if days.empty:
    st.info("No days played by both players yet.")
    st.stop()

# Only finished periods with at least one shared day are offered, newest
# first. `cutoff` is the first day of the month/year still being played.
today = pd.Timestamp.now().normalize()
cutoff = today.replace(day=1) if kind == "month" else today.replace(month=1, day=1)
finished = days.loc[days["Date"] < cutoff, "Date"]
if finished.empty:
    st.info(f"The first {kind} isn't over yet. Check back once it ends.")
    st.stop()

if kind == "month":
    options = [str(p) for p in sorted(finished.dt.to_period("M").unique(), reverse=True)]
    fmt = lambda k: pd.Period(k, "M").strftime("%B %Y")
else:
    options = [str(y) for y in sorted(finished.dt.year.unique(), reverse=True)]
    fmt = lambda k: f"{k} Wrapped"

# --- Header: the period title IS the selector, like the Daily page ---
sel_key = f"wrapped_period_{kind}"
keep_key = f"_kept_{sel_key}"  # survives switching Month <-> Year (widget state doesn't)
picked = st.session_state.get(sel_key, st.session_state.get(keep_key))
if just_entered or picked not in options:
    # Fresh arrival (or nothing valid picked yet): open on the latest finished period
    picked = options[0]
st.session_state[sel_key] = picked

with st.container(key="wrapped_period_stack"):
    key_str = st.selectbox("Period", options, format_func=fmt, label_visibility="collapsed", key=sel_key)
    st.session_state[keep_key] = key_str
    title = fmt(key_str)
    st.markdown(f'<div class="page-title wrapped-period-overlay">{title}</div>', unsafe_allow_html=True)

doc, label = deck_html(mtime, system, kind, key_str, cutoff.isoformat())
if doc is None:
    st.info("Nothing to show for this period.")
else:
    st.iframe(doc, height=DECK_HEIGHT + 30)
    st.markdown(f'<div class="page-sub">Click the title to pick a different {kind}. '
                'Click the right side or press → for the next slide, the left side or ← to go back. '
                'Only days you both played are counted.</div>', unsafe_allow_html=True)
