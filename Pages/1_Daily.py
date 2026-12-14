import math
import os
import streamlit as st
import pandas as pd
import numpy as np
from pathlib import Path
import datetime
import json
import re
import country_converter as coco
from streamlit.components.v1 import html as components_html
import data_sync

# --- Configuration ---
st.set_page_config(page_title="The Daily Guessr", layout="wide")
from background import set_random_sarah_background
# True only on the run where the user just navigated onto this page (not on
# reruns triggered by interacting with a widget already on it) — used below
# to snap the Edition Date back to today every time the page is (re)entered.
just_entered_daily_page = set_random_sarah_background(__file__, lightness_level=0.7)

# Global Initialization to drastically improve load speeds. CountryConverter()
# parses a large name/alias lookup table on construction (tens of ms); cached
# as a resource so that cost is paid once per session instead of on every
# single rerun (every widget interaction reruns this whole script).
@st.cache_resource
def _get_country_converter():
    return coco.CountryConverter()

cc_obj = _get_country_converter()

# --- Load External CSS ---
from utils import load_css
load_css()

# --- Score Submission setup (merged from the old Score Submission page) ---
try:
    from Score_Update import score_update
except ImportError:
    def score_update(): pass

try:
    from aggregation import update_averages_csv_entry, update_community_averages_csv_entry
except ImportError:
    def update_averages_csv_entry(*args, **kwargs): pass
    def update_community_averages_csv_entry(*args, **kwargs): pass

try:
    with open("config.json", encoding="utf-8") as f:
        config = json.load(f)
except FileNotFoundError:
    config = {}

score_update()

# --- Player theme: the one place these colours are defined ---
PLAYER_COLORS = {"Michael": "#221e8f", "Sarah": "#8a005c", "Community": "#6c757d"}
PLAYER_TINTS = {"Michael": "#dde5eb", "Sarah": "#edd3df", "Community": "#e9ecef"}
st.markdown("<style>:root {" + "".join(
    f"--{name.lower()}: {PLAYER_COLORS[name]}; --{name.lower()}-tint: {PLAYER_TINTS[name]};"
    for name in PLAYER_COLORS) + "}</style>", unsafe_allow_html=True)

# --- Internal Styling ---
NEWS_STYLES = """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Poppins:wght@500;600;700;800;900&display=swap');
        
        html { scroll-behavior: smooth; }
        .news-container { width: 100%; margin: 0 auto; padding: 40px 0; box-sizing: border-box; }
        /* the divider between Actuals and Michael/Sarah/Community defaults to a
           much larger margin than the rest of this page's tightened spacing —
           scoped to the main content area so the sidebar's own hr (styled
           separately, inline) is untouched */
        section[data-testid="stMain"] hr { margin: 6px 0 !important; }
        
        .back-to-top { position: fixed; bottom: 30px; right: 30px; background-color: #333; color: white !important; width: 50px; height: 50px; border-radius: 25px; display: flex; align-items: center; justify-content: center; text-decoration: none !important; font-size: 24px; box-shadow: 0 4px 12px rgba(0,0,0,0.2); z-index: 1000; transition: transform 0.2s, background-color 0.2s; }
        .back-to-top:hover { transform: scale(1.1); background-color: #000; color: white !important; }

        .page-title { font-family: 'Poppins', sans-serif; font-weight: 900; font-size: 48px; color: #111; letter-spacing: -1px; margin: 0; text-transform: uppercase; text-align: center; }
        
        /* FORECAST SECTION — flat colour-tinted cards, no shadow/border/internal
           dividers, matching the Michael / Sarah / Community / Actuals boxes
           above (plain pastel background per card, no white sub-sections). */
        .forecast-container { width: 100%; margin: -8px auto 28px auto; box-sizing: border-box; display: flex; flex-direction: column; gap: 24px; }
        .forecast-row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 24px; }
        .forecast-card { border-radius: 12px; padding: 0; overflow: hidden; display: flex; flex-direction: column; }
        .fc-header { padding: 16px 20px 8px 20px; display: flex; align-items: center; gap: 10px; }
        .fc-icon { font-size: 20px; }
        .fc-title { font-family: 'Poppins', sans-serif; font-weight: 700; font-size: 16px; text-transform: uppercase; letter-spacing: 0.5px; }
        /* Total/Geo/Time score cards: closer to the plain, bigger-text look of
           the Michael/Sarah/Community boxes than the other forecast cards */
        .score-card-header { padding: 10px 12px 4px 12px; }
        .score-card-header .fc-title { font-size: 20px; text-transform: none; letter-spacing: normal; }
        .score-card-header .fc-icon { font-size: 20px; }
        .score-card .hbar-group { padding: 6px 12px; }

        /* Per-round M/S/C bars, embedded inside a forecast card */
        .hbar-group { padding: 8px 20px; }
        .hbar-row { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
        .hbar-row:last-child { margin-bottom: 0; }
        .hbar-lbl { width: 22px; flex-shrink: 0; font-weight: 700; font-size: 0.8rem; text-align: center; white-space: nowrap; }
        .hbar-track { flex: 1; min-width: 0; height: 16px; background-color: #b0afaa; border-radius: 5px; overflow: hidden; display: flex; flex-direction: row; }
        .bar-section-title { font-size: 10px; font-weight: 700; color: #767676; text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 8px; }
        .pct-bar-track { flex: 1; min-width: 0; height: 16px; background-color: #fff; border: 1px solid #ddd; border-radius: 5px; overflow: hidden; position: relative; box-sizing: border-box; }
        .wm-marker { position: absolute; top: 1px; bottom: 1px; width: 3px; border-radius: 2px; transform: translateX(-50%); }
        .wm-all-vals { width: 44px; flex-shrink: 0; display: flex; flex-direction: column; align-items: flex-end; justify-content: center; line-height: 1.05; gap: 1px; }
        .wm-all-vals span { font-size: 0.62rem; }
        .pct-bar-fill { height: 100%; }

        /* Win Margin block: size of today's win + its percentile vs all games
           and vs just that winner's own wins — top of the Total/Geo/Time cards */
        .wm-win-size { font-family: 'Poppins', sans-serif; font-weight: 800; font-size: 19px; text-align: center; padding: 2px 12px 12px 12px; }
        .wm-record-note { font-size: 11px; font-weight: 500; color: #555; margin: -2px 0 9px 30px; line-height: 1.35; }

        .fc-momentum-grid { display: grid; grid-template-columns: 1fr 1fr; padding: 6px 8px 0 8px; }
        .fc-mom-box { padding: 9px 10px; text-align: center; }
        .fc-mom-label { font-family: 'Inter', sans-serif; font-size: 10px; font-weight: 700; color: #767676; text-transform: uppercase; letter-spacing: 1px; }
        /* Momentum box: leader name + the exact average lead front and
           center (bold, big), then a compact 2-stat strip below (days
           they've held the average, and the margin needed to flip it). */
        .mom-leader-name { font-family: 'Poppins', sans-serif; font-weight: 800; font-size: 12px; text-transform: uppercase; letter-spacing: 0.4px; margin-bottom: 2px; }
        .mom-trend { display: flex; align-items: baseline; justify-content: center; gap: 6px; font-family: 'Poppins', sans-serif; font-weight: 700; font-size: 15px; margin-bottom: 2px; }
        .mom-trend-arrow { color: #bbb; font-weight: 600; font-size: 12px; }
        .mom-avg-val { font-family: 'Poppins', sans-serif; font-weight: 900; font-size: 22px; line-height: 1.15; }
        .mom-avg-unit { font-family: 'Inter', sans-serif; font-size: 9px; font-weight: 700; color: #999; text-transform: uppercase; letter-spacing: 0.4px; margin-bottom: 6px; }
        .mom-stats-row { display: flex; justify-content: center; gap: 14px; border-top: 1px dashed rgba(0,0,0,0.15); padding-top: 7px; margin-top: 2px; }
        .mom-stat-val { font-family: 'Poppins', sans-serif; font-weight: 800; font-size: 13px; color: #222; line-height: 1.2; }
        .mom-stat-lbl { font-family: 'Inter', sans-serif; font-size: 8.5px; font-weight: 700; color: #767676; text-transform: uppercase; letter-spacing: 0.3px; margin-top: 3px; }
        .fc-mom-empty { font-family: 'Inter', sans-serif; font-size: 11px; color: #999; font-style: italic; }

        .fc-streaks { padding: 10px 20px 16px 20px; flex-grow: 1; }
        .fc-streaks-title { font-family: 'Inter', sans-serif; font-size: 11px; font-weight: 700; color: #666; text-transform: uppercase; letter-spacing: 0.5px; }
        /* A section title (momentum window label, "Win Streak", "Active
           Score Runs") plus its status badge (flip / streak-ended), sitting
           on the same line instead of a bubble below it — so a flip or a
           streak ending never adds height, keeping the Total/Geo/Time cards
           in a row the same height regardless of which of them has one
           today. Margin that used to live on the title itself moves to this
           row so spacing stays identical whether a badge is present or not.
           The title is pinned to one line (ellipsis if a narrow card ever
           squeezes it) and the badges never shrink, so a badge can't force
           the title to wrap onto a second line and grow the row — that would
           reintroduce the exact misalignment this whole approach avoids. */
        .fc-section-title-row { display: flex; align-items: center; justify-content: center; gap: 6px; }
        .fc-mom-box .fc-section-title-row { margin-bottom: 6px; }
        .fc-streaks .fc-section-title-row { justify-content: flex-start; margin-bottom: 10px; }
        .fc-section-title-row .fc-streaks-title, .fc-section-title-row .fc-mom-label { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0; }
        .fc-section-badges { display: flex; align-items: center; gap: 5px; flex-shrink: 0; }
        /* A streak-ended badge is an SVG (not the 🛑 emoji) so its color can
           be set per player via `currentColor` — emoji glyphs render in their
           own fixed color and ignore CSS color entirely. The flip badge stays
           emoji since it isn't tied to a single "stopped" player the same way. */
        .fc-section-badge { display: inline-flex; line-height: 1; cursor: default; filter: drop-shadow(0 1px 1.5px rgba(0,0,0,0.35)); }
        .fc-section-badge.fc-badge-emoji { font-size: 19px; }
        .fc-streak-item { display: flex; align-items: center; justify-content: space-between; font-family: 'Inter', sans-serif; font-size: 12px; margin-bottom: 6px; padding-bottom: 6px; border-bottom: 1px dashed rgba(0,0,0,0.12); }
        .fc-streak-item:last-child { border-bottom: none; margin-bottom: 0; padding-bottom: 0; }
        .fc-streak-name { font-weight: 600; color: #333; }
        .fc-streak-val { font-weight: 700; color: #000; }
        .fc-streak-meta { font-size: 10px; color: #767676; }
        /* Win Streak block: a big bold count + player name up top, then a
           compact 3-stat strip (times reached / last hit / gap to PB) below
           — large and scannable instead of a dense sentence. */
        .ws-block { padding: 2px 0 0 0; }
        .ws-main { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; }
        .ws-flame { font-size: 26px; line-height: 1; }
        .ws-count { font-family: 'Poppins', sans-serif; font-weight: 900; font-size: 40px; line-height: 1; }
        .ws-player-block { display: flex; flex-direction: column; gap: 1px; }
        .ws-player-name { font-family: 'Poppins', sans-serif; font-weight: 800; font-size: 15px; text-transform: uppercase; letter-spacing: 0.5px; }
        .ws-player-label { font-family: 'Inter', sans-serif; font-size: 10px; font-weight: 700; color: #767676; text-transform: uppercase; letter-spacing: 0.5px; }
        .ws-stats-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px 4px; text-align: center; border-top: 1px dashed rgba(0,0,0,0.15); padding-top: 10px; }
        .ws-stat-val { font-family: 'Poppins', sans-serif; font-weight: 800; font-size: 17px; color: #222; line-height: 1.2; }
        .ws-stat-sep { color: #bbb; font-weight: 600; margin: 0 3px; }
        .ws-stat-sub { font-family: 'Inter', sans-serif; font-size: 9px; color: #999; margin-top: 1px; }
        .ws-stat-lbl { font-family: 'Inter', sans-serif; font-size: 9px; font-weight: 700; color: #767676; text-transform: uppercase; letter-spacing: 0.4px; margin-top: 3px; }
        .ws-badge-row { border-top: 1px dashed rgba(0,0,0,0.15); padding-top: 10px; text-align: center; }
        .ws-badge-record { font-family: 'Poppins', sans-serif; font-weight: 800; font-size: 13px; color: #27ae60; }
        .ws-badge-sub { font-family: 'Inter', sans-serif; font-size: 10.5px; color: #767676; margin-top: 3px; }
        .ws-badge-sub b { color: #333; font-weight: 700; }
        /* Active Score Runs can stack several ws-blocks (one per player/
           threshold) in the same card, unlike the single Win Streak block —
           so give every block after the first a divider to separate them. */
        .fc-run-block + .fc-run-block { border-top: 1px dashed rgba(0,0,0,0.15); margin-top: 14px; padding-top: 14px; }

        .fc-cat-total { background-color: #f7f0d9; }
        .fc-cat-total .fc-title { color: #a5760a; }
        .fc-cat-time { background-color: #ece2f4; }
        .fc-cat-time .fc-title { color: #8e44ad; }
        .fc-cat-geo { background-color: #dcefdf; }
        .fc-cat-geo .fc-title { color: #1f8a4c; }
        
        /* Player/community color tags, still used inside the round-by-round
           table below. */
        .p-michael { color: var(--michael); }
        .p-sarah { color: var(--sarah); }
        .p-tie { color: #666; }
        .p-community { color: var(--community); }

        /* ROUND-BY-ROUND TABLE (top of each edition): rounds = rows,
           dimensions = columns. The table IS the card — no padding gap and
           no separate title bar between the frame and the table, so the
           table's own header row sits flush against the frame instead of
           looking like a table sitting inside a box. `overflow: hidden`
           clips the table's square corners to the frame's rounded ones. */
        .round-strip { background: #fff; border: 3px solid #333; border-radius: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.05); scroll-margin-top: 50px; overflow: hidden; }
        .round-table-wrap { overflow-x: auto; }
        .round-table { width: 100%; border-collapse: collapse; font-family: 'Inter', sans-serif; }
        .round-table th { background: #f4f4f6; font-size: 12px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.5px; color: #999; padding: 10px 12px; text-align: left; border-bottom: 1px solid #e5e5e5; white-space: nowrap; }
        .round-table td { padding: 8px 9px; border-bottom: 1px solid #f0f0f0; border-left: 1px solid #f4f4f4; vertical-align: top; font-size: 10px; }
        .round-table td:first-child, .round-table th:first-child { border-left: none; }
        .round-table tr:last-child td { border-bottom: none; }
        .round-table tbody tr.alt td { background: #fbfbfb; }
        .round-table tbody tr.rt-hdrrow:not(:first-child) td { border-top: 2px solid #e2e2e2; }
        .rt-round { min-width: 190px; }
        .rt-cell { min-width: 104px; }
        /* per-round dimension header row (value + appearance count + Rare/New) */
        .round-table td.rt-dimhdr { border-bottom: 2px solid #e6e6e6; padding-bottom: 6px; }
        .rt-dh-val { display: block; font-size: 11px; font-weight: 800; color: #222; line-height: 1.15; margin-bottom: 3px; }
        .rt-appc { display: block; font-size: 8px; font-weight: 700; color: #9a9a9a; text-transform: uppercase; letter-spacing: 0.3px; }
        .rt-gap { display: block; font-size: 8px; font-weight: 700; color: #c47a1e; margin-top: 2px; }
        .rt-type-hdr { color: #bbb; font-size: 8px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.4px; }
        /* score-type sub-row column */
        .rt-type { min-width: 82px; }
        .rt-type-lbl { display: block; font-weight: 800; font-size: 10px; text-transform: uppercase; letter-spacing: 0.4px; color: #555; }
        .rt-type-swing { display: block; font-size: 9px; font-weight: 700; margin-top: 3px; color: #999; }
        .rt-type-total .rt-type-lbl { color: #444; }
        .rt-type-geo   .rt-type-lbl { color: #1b6b86; }
        .rt-type-time  .rt-type-lbl { color: #7a4f9e; }
        .round-table td.rt-type-geo  { box-shadow: inset 3px 0 0 #bcdbe5; }
        .round-table td.rt-type-time { box-shadow: inset 3px 0 0 #ddccea; }
        .rt-loc { display: block; font-size: 15px; font-weight: 600; color: #444; line-height: 1.3; margin: 0 0 4px; }
        .rt-loc img { width: 17px !important; height: auto; vertical-align: -2px; margin-right: 4px; }
        .rt-score-line { display: block; font-family: 'Poppins', sans-serif; font-weight: 700; font-size: 11px; color: #333; white-space: nowrap; line-height: 1.6; }
        .rt-score-lbl { display: inline-block; width: 34px; color: #999; font-weight: 800; }
        .rt-extra { margin-top: 10px; padding-top: 8px; border-top: 1px dashed #e0e0e0; }
        /* value-level (New / Rare) markers, shown in the round's dimension header row */
        .rt-mk { display: inline-block; font-size: 8px; font-weight: 800; padding: 1px 5px; border-radius: 3px; color: #fff; margin: 3px 4px 0 0; text-transform: uppercase; letter-spacing: 0.4px; }
        .rt-mk-new  { background: #5db300; }
        .rt-mk-milestone { background: #8e44ad; }
        .rt-mk-rare { background: #e8952e; }
        /* mini "Top ___" milestone block at the bottom of a round's cell, mirroring
           the milestone breakdown chip shown in Daily Updates */
        .rt-ms-block { }
        .rt-ms-row { margin-bottom: 6px; }
        .rt-ms-row:last-child { margin-bottom: 0; }
        .rt-ms-icon { margin-right: 3px; }
        .rt-ms-dim { display: inline-block; font-size: 8px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.4px; color: #8e44ad; background: #f2e6fa; border: 1px solid #e1bee7; padding: 1px 5px; border-radius: 3px; margin-right: 5px; }
        .rt-ms-det { font-size: 10px; font-weight: 700; color: #555; }
        .rt-ms-chip { margin-top: 4px; font-size: 10px; color: #6a1b9a; background-color: #f3e5f5; padding: 3px 7px; border-radius: 4px; display: inline-block; font-weight: 500; border: 1px solid #e1bee7; }
        .rb-dash { color: #bbb; margin: 0 3px; }
        .rb-score-na { color: #aaa; font-weight: 500; font-style: italic; }
        .rb-approx { color: #b0a89e; font-weight: 700; margin-right: 1px; }
        .rt-state { display: block; font-size: 11px; font-weight: 700; color: #444; line-height: 1.4; }
        /* NEW / FLIP / MILESTONE / RARE: prominent badge + whole-cell highlight (tint priority: flip > new > milestone > rare) */
        .round-table td.rt-cell-new  { background: #edf8db !important; box-shadow: inset 4px 0 0 #5db300; }
        .round-table td.rt-cell-flip { background: #fde3df !important; box-shadow: inset 4px 0 0 #c0392b; }
        .round-table td.rt-cell-milestone { background: #f2e6fa !important; box-shadow: inset 4px 0 0 #8e44ad; }
        .round-table td.rt-cell-rare { background: #fdf1de !important; box-shadow: inset 4px 0 0 #e8952e; }
        .rb-tag { display: inline-block; font-size: 9px; font-weight: 800; padding: 2px 6px; border-radius: 4px; margin: 5px 4px 0 0; letter-spacing: 0.6px; text-transform: uppercase; color: #fff; }
        .rb-tag-flip { background: #c0392b; box-shadow: 0 1px 3px rgba(192,57,43,0.4); }
        /* Missed flip: hollow "flip that didn't happen" — no cell tint, badge only */
        .rb-tag-missed { background: #fff; color: #c0392b; border: 1px dashed #c0392b; }
        .rt-dir { display: inline-block; font-size: 9px; font-weight: 800; padding: 2px 5px; border-radius: 3px; margin: 5px 0 0 0; letter-spacing: 0.5px; color: #fff; }
        .rt-dir-m { background: var(--michael); }
        .rt-dir-s { background: var(--sarah); }
        .rt-dir-t { background: #999; }
        .rt-dir-missed { background: transparent; color: #b0453a; border: 1px dashed #cf9b95; }
        .rt-cell-new .rt-dh-val, .rt-cell-milestone .rt-dh-val, .rt-cell-rare .rt-dh-val { color: #111; }
        .rb-swing { font-weight: 700; }
        .rb-was { display: block; font-size: 9px; color: #8a8a8a; font-weight: 600; font-style: italic; margin-top: 1px; }
        .rb-na { color: #ccc; }

        /* EDITION DATE SELECTOR: doubles as the page title. The real date_input
           is kept for click/keyboard behavior but made invisible; a prominent
           overlay (".page-title"-styled) showing the formatted date sits on
           top of it (clicking the text opens the native calendar).
           The overlay stays in normal flow (its text sizes the box); the
           invisible date input is absolutely positioned to exactly cover
           that box. This intentionally avoids CSS Grid's "1fr / 1/1" stacking
           trick — grid tracks auto-sized against percentage-width children
           are handled inconsistently enough across browser engines that it
           could size the real (invisible) input down to zero width on some
           machines, leaving nothing there to actually click. Plain absolute
           positioning against an explicit position:relative ancestor has no
           such ambiguity.
           The absolute positioning is applied to Streamlit's own element
           container (".st-key-edition_date_input", auto-named from the
           widget's key) rather than the "stDateInput" div nested inside it —
           that wrapper is itself "position: relative" by default, so it (not
           our outer stack) would otherwise become the real containing block;
           and since it's an empty shell with no in-flow content of its own
           once its only child is pulled out via position:absolute, it
           collapses to 0 height, taking our "top:0; bottom:0" stretch down
           to 0 with it. */
        .st-key-edition_date_stack {
            position: relative;
            width: max-content;
            max-width: 95%;
            margin: 0 auto 8px auto;
            padding-bottom: 10px;
            border-bottom: 4px double #ccc;
        }
        .st-key-edition_date_stack .st-key-edition_date_input {
            position: absolute;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            z-index: 2;
        }
        .st-key-edition_date_stack div[data-testid="stDateInput"] {
            height: 100%;
            width: 100%;
            display: flex;
            align-items: center;
        }
        .st-key-edition_date_stack div[data-testid="stDateInput"] > label {
            display: none;
        }
        .st-key-edition_date_stack div[data-testid="stDateInput"] > div {
            height: 100%;
            width: 100%;
        }
        .st-key-edition_date_stack div[data-testid="stDateInput"] > div,
        .st-key-edition_date_stack div[data-baseweb="input"],
        .st-key-edition_date_stack div[data-baseweb="base-input"] {
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
            padding: 0 !important;
            min-height: auto !important;
        }
        .st-key-edition_date_stack div[data-baseweb="input"],
        .st-key-edition_date_stack div[data-baseweb="base-input"] {
            display: flex !important;
            align-items: center !important;
            height: 100% !important;
            width: 100% !important;
        }
        .st-key-edition_date_stack input[data-testid="stDateInputField"] {
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
            outline: none !important;
            padding: 0 !important;
            width: 100%;
            height: 100%;
            color: transparent !important;
            caret-color: transparent !important;
            cursor: pointer !important;
            text-align: center;
        }
        .st-key-edition_date_stack .edition-date-overlay {
            z-index: 1;
            display: flex;
            align-items: center;
            justify-content: center;
            pointer-events: none;
            user-select: none;
            transition: color 0.15s;
        }
        .st-key-edition_date_stack:hover .edition-date-overlay {
            color: #b23931;
        }

        @media (max-width: 900px) {
            .forecast-row { grid-template-columns: 1fr; }
        }

        /* Sidebar settings pill buttons — same as the Comparison page */
        [data-testid="stSidebar"] button[data-testid="stBaseButton-primary"],
        [data-testid="stSidebar"] button[kind="primary"] {
            background-color: #3a3935 !important;
            color: #eae8dc !important;
            border-color: #3a3935 !important;
            border-radius: 20px !important;
            font-weight: 600 !important;
        }
        [data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"],
        [data-testid="stSidebar"] button[kind="secondary"] {
            background-color: #d9d7cc !important;
            color: #696761 !important;
            border-color: #d9d7cc !important;
            border-radius: 20px !important;
            font-weight: 500 !important;
        }
        [data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"]:hover,
        [data-testid="stSidebar"] button[kind="secondary"]:hover {
            background-color: #c8c6bb !important;
            color: #3a3935 !important;
            border-color: #8f8d85 !important;
        }
        [data-testid="stSidebar"] button[data-testid="stBaseButton-primary"] *,
        [data-testid="stSidebar"] button[kind="primary"] * {
            color: #eae8dc !important;
        }
        [data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"] *,
        [data-testid="stSidebar"] button[kind="secondary"] * {
            color: #696761 !important;
        }
        [data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"]:hover *,
        [data-testid="stSidebar"] button[kind="secondary"]:hover * {
            color: #3a3935 !important;
        }
    </style>
"""
st.markdown(NEWS_STYLES, unsafe_allow_html=True)

# --- Score Submission styles (merged from the old Score Submission page) ---
SUBMISSION_STYLES = """
    <style>
        /* Compact Toggles */
        .stToggle {
            margin-top: 0px !important;
        }

        /* Force color and alignment on Toggle Labels */
        div[data-testid="stToggle"] p,
        div[data-testid="stToggle"] label p,
        div[data-testid="stWidgetLabel"] p {
            font-size: 14px !important;
            font-weight: 400 !important;
            color: #db5049 !important;
            margin: 0 !important;
            padding: 0 !important;
        }

        /* Responsive Score Box */
        .score-box {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            width: 100%;
            height: 39px;
            padding: 0 10px;
            margin-top: 0px;
            border-radius: 6px;
            font-size: 0.9rem;
            font-weight: 600;
            box-sizing: border-box;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }

        /* Section titles (Michael / Sarah / Community / Actuals) */
        .section-title {
            font-family: 'Poppins', sans-serif;
            font-weight: 700;
            font-size: 26px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            text-align: center;
            margin: 0;
        }
        div[class*="st-key-hdr_box_"] { min-height: 50px; }

        /* One line per round: column headings, round number, score slots */
        .row-head { font-size: 12px; font-weight: 600; color: #555; text-align: center; }
        .round-no { font-weight: 700; text-align: center; white-space: nowrap; }
        .score-chip { padding: 0 2px; }
        .field-label { font-size: 14px; color: #31333f !important; margin: 0 0 6px 0; }
        /* Streamlit pulls markdown up from below, which would leave these
           sitting lower than the inputs on the same line */
        div[data-testid="stMarkdownContainer"]:has(> .score-chip, > .round-no) { margin-bottom: 0 !important; }

        /* Tight spacing inside a round's line so the values are not cut off */
        div[class*="st-key-round_box_"] div[data-testid="stHorizontalBlock"] { gap: 0.4rem; }
        div[class*="st-key-round_box_"] input { padding-left: 0.4rem; padding-right: 0.4rem; }
        /* The Michael / Sarah / Community columns wrap rather than get too
           narrow to hold a line */
        .st-key-entry_grid > div > div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"],
        .st-key-entry_buttons > div > div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] { min-width: min(300px, 100%); }

        /* Score box themes */
        .sb-michael, .sb-sarah, .sb-community, .sb-neutral, .sb-pending, .sb-good, .sb-bad { border-left: 4px solid currentColor; }
        .sb-michael { background: var(--michael-tint); color: var(--michael); }
        .sb-sarah { background: var(--sarah-tint); color: var(--sarah); }
        .sb-community { background: var(--community-tint); color: var(--community); }
        .sb-neutral { background: #e9ecef; color: #6c757d; }
        .sb-pending { background: #bcb0ff; color: var(--michael); }
        .sb-good { background: #dcefdf; color: #1f8a4c; }
        .sb-bad { background: #f5d9d8; color: #b03a2e; }

        /* Status line under each section */
        .entry-status { text-align: center; font-size: 12px; font-weight: 600; margin: 4px 0; }
        .entry-status.idle { color: #767676; }
        .entry-status.good { color: #1f8a4c; }
        .entry-status.bad { color: #b03a2e; }

    </style>
"""
st.markdown(SUBMISSION_STYLES, unsafe_allow_html=True)

# --- Data Loading ---
@st.cache_data
def load_data(filepath: str = "./Data/Timeguessr_Stats.csv", mtime: float = 0, require_both: bool = True, system: str = "Real") -> pd.DataFrame:
    try:
        data = pd.read_csv(filepath)
        data["Date"] = pd.to_datetime(data["Date"], errors="coerce")
        data = data.sort_values("Date").reset_index(drop=True)
        if system in ("Old", "New"):
            # Re-score the whole history under one system: every score column
            # becomes its "(Old)"/"(New)" version (blank where that system
            # can't be computed, e.g. squares-only rounds). Community values
            # were recorded in each day's own system and can't be converted, so
            # they are kept only for days from that system (see below).
            for p in ["Michael", "Sarah"]:
                for stem in ["Geography Score", "Geography Score (Min)", "Geography Score (Max)",
                             "Time Score", "Time Score (Min)", "Time Score (Max)",
                             "Round Score", "Total Score"]:
                    alt = f"{p} {stem} ({system})"
                    data[f"{p} {stem}"] = data[alt] if alt in data.columns else np.nan
            # Community values can't be converted between systems, so they're
            # kept only for days that were actually scored under the selected
            # one: Old = before the scoring update, New = from it onward.
            _in_system = (data["Date"] < pd.Timestamp("2026-10-19")) if system == "Old" else (data["Date"] >= pd.Timestamp("2026-10-19"))
            for c in ("Community Round Score", "Community Average",
                      "Community Geography Score", "Community Time Score"):
                if c in data.columns:
                    data[c] = data[c].where(_in_system)
        for p in ["Michael", "Sarah"]:
            t_col = f"{p} Total Score"
            if t_col in data.columns and data[t_col].dtype == object:
                 data[t_col] = data[t_col].astype(str).str.replace(',', '')
            if t_col in data.columns: 
                data[t_col] = pd.to_numeric(data[t_col], errors='coerce')
            
            for cat in ["Geography", "Time"]:
                mean_c = f"{p} {cat} Score (Mean)"
                base_c = f"{p} {cat} Score"
                
                # Use the Mean column natively if available
                if mean_c in data.columns:
                    if data[mean_c].dtype == object:
                        data[mean_c] = data[mean_c].astype(str).str.replace(',', '')
                    data[base_c] = pd.to_numeric(data[mean_c], errors='coerce')
                # Fallback to the basic score column
                elif base_c in data.columns:
                    if data[base_c].dtype == object:
                        data[base_c] = data[base_c].astype(str).str.replace(',', '')
                    data[base_c] = pd.to_numeric(data[base_c], errors='coerce')
            
            if f"{p} Total Score" not in data.columns or data[f"{p} Total Score"].isna().all():
                data[f"{p} Total Score"] = data.groupby("Date")[f"{p} Geography Score"].transform('sum') + \
                                           data.groupby("Date")[f"{p} Time Score"].transform('sum')

        if require_both:
            # Used for historical momentum/streak/record tracking, which is only
            # meaningful for days both players actually completed.
            m_dates = data[data['Michael Total Score'].notna()]['Date'].dt.date.unique()
            s_dates = data[data['Sarah Total Score'].notna()]['Date'].dt.date.unique()
            shared = set(m_dates).intersection(set(s_dates))
            data = data[data['Date'].dt.date.isin(shared)].copy()

        if "Year" in data.columns:
            data["Year"] = pd.to_numeric(data["Year"], errors='coerce')

        return data
    except Exception as e:
        st.error(f"Error loading data: {e}"); return pd.DataFrame()

# --- Actuals helpers (merged from the old Score Submission page) ---
COUNTRY_ALIASES = {
    "Russia": "Russian Federation", "Ivory Coast": "Côte d'Ivoire",
    "South Korea": "Korea, Republic of", "North Korea": "Korea, Democratic People's Republic of",
    "Vietnam": "Viet Nam", "Syria": "Syrian Arab Republic",
    "Laos": "Lao People's Democratic Republic", "Bolivia": "Bolivia, Plurinational State of",
    "Venezuela": "Venezuela, Bolivarian Republic of", "Iran": "Iran, Islamic Republic of",
    "Moldova": "Moldova, Republic of", "Tanzania": "Tanzania, United Republic of",
    "Palestine": "Palestine, State of", "Brunei": "Brunei Darussalam",
    "Congo": "Congo, Republic of the", "Democratic Republic of the Congo": "Congo, The Democratic Republic of the",
    "Macau": "Macao", "Taiwan": "Taiwan, Province of China",
    "Cape Verde": "Cabo Verde", "Vatican City": "Holy See (Vatican City State)",
    "Turkey": "Türkiye", "Bosnia": "Bosnia and Herzegovina",
    "Bosnia & Herzegovina": "Bosnia and Herzegovina",
}

def get_flag_url(country_name):
    import pycountry
    fallback_url = "https://twemoji.maxcdn.com/v/latest/svg/1f1fa-1f1f3.svg"
    if not country_name or pd.isna(country_name): return fallback_url
    name_str = COUNTRY_ALIASES.get(country_name.strip(), country_name.strip())
    try:
        country = pycountry.countries.lookup(name_str)
        code = country.alpha_2.upper()
        codepoints = "-".join([f"1f1{format(ord(c) - ord('A') + 0xE6, 'x')}" for c in code])
        return f"https://twemoji.maxcdn.com/v/latest/svg/{codepoints}.svg"
    except LookupError: return fallback_url

def get_flag_emoji(country_name):
    return f'<img src="{get_flag_url(country_name)}" width="20" style="vertical-align:middle;"/>'

UK_TERRITORY_ISOS = set(
    'JEY GGY IMN GIB AIA BMU CYM FLK IOT MSR PCN SGS SHN TCA VGB'.split())

@st.cache_data
def load_map_subdivisions(mtime):
    import pycountry
    _ = mtime  # cache-busting key only
    path = "./Data/Custom_World_Map_New.json"
    if not os.path.exists(path):
        return {}
    with open(path, encoding='utf-8') as f:
        gj = json.load(f)
    iso_to_names = {}
    for feature in gj.get('features', []):
        props = feature.get('properties', {})
        iso3 = str(props.get('ISO3', '')).strip()
        name = str(props.get('NAME', '')).strip()
        if iso3 and name:
            iso_to_names.setdefault(iso3, set()).add(name)

    # A country only gets a dropdown at all once it has more than one raw
    # shape/name — unrelated to the self-naming fix below, that's the
    # existing bar for "there's an actual choice worth presenting" and stays
    # exactly as it always has.
    iso3_country_name = {}
    result = {}
    for iso, names in iso_to_names.items():
        if len(names) <= 1:
            continue
        # Some countries carry a pseudo-subdivision standing in for "the rest
        # of the mainland, no specific subdivision tracked" — named either
        # after the country's own ISO3 code (Finland's "FIN")
        # or spelled out in full. That's exactly what leaving the Subdivision
        # dropdown blank already means, so it's dropped from the option list
        # here rather than offered as a selectable subdivision in its own
        # right — blank is the only way to indicate "no subdivision" for a
        # country like this.
        if iso not in iso3_country_name:
            c = pycountry.countries.get(alpha_3=iso)
            iso3_country_name[iso] = c.name.strip().lower() if c else None
        real_names = {n for n in names if n != iso and n.lower() != iso3_country_name[iso]}
        if real_names:
            result[iso] = sorted(real_names)

    # UK crown dependencies and overseas territories have their own ISO3 codes
    # in the map, but count as UK subdivisions alongside the four nations.
    # COUNTRY holds the short name (NAME is e.g. "Gibraltar (UK)").
    uk_territories = {
        str(f['properties'].get('COUNTRY', '')).strip()
        for f in gj.get('features', [])
        if f.get('properties', {}).get('ISO3') in UK_TERRITORY_ISOS
    } - {''}
    if 'GBR' in result:
        result['GBR'] = sorted(set(result['GBR']) | uk_territories)
    return result

def country_to_iso3(country_name):
    import pycountry
    if not country_name:
        return None
    name = COUNTRY_ALIASES.get(country_name.strip(), country_name.strip())
    try:
        return pycountry.countries.lookup(name).alpha_3
    except LookupError:
        return None

UNIT_ALIASES = {
    "ft": "ft", "feet": "ft", "foot": "ft",
    "mi": "mi", "mile": "mi", "miles": "mi",
    "m": "m", "meter": "m", "meters": "m", "metre": "m", "metres": "m",
    "km": "km", "kilometer": "km", "kilometers": "km", "kilometre": "km", "kilometres": "km",
}

def parse_distance_input(text, default_unit=None):
    """Parse text like '150 ft' or '0.5 kilometers' into (value, unit).
    unit is one of 'ft'/'mi'/'m'/'km'. If no unit letters were typed at all,
    `default_unit` is used instead (still None — i.e. missing — by default,
    which is what every caller except the Community distance field wants); a
    typo'd/unrecognized unit still comes back as unit=None either way, so it's
    still flagged rather than silently guessed."""
    if not text or not str(text).strip():
        return None, None
    match = re.match(r'^\s*([\d,]*\.?\d+)\s*([a-zA-Z]*)\s*$', str(text).strip())
    if not match:
        return None, None
    num_str, unit_str = match.groups()
    try:
        value = float(num_str.replace(',', ''))
    except ValueError:
        return None, None
    unit_str = unit_str.strip().lower()
    unit = UNIT_ALIASES.get(unit_str) if unit_str else default_unit
    return value, unit

def distance_to_meters(value, unit):
    if unit == "km": return value * 1000
    if unit == "mi": return value * 1609.344
    if unit == "ft": return value * 0.3048
    return value

# --- Daily Snapshot (Score Submission-style day view) ---
GEOGRAPHY_RANGES = {
    "OOO": (5000, 5000), "OO%": (4750, 4999), "OOX": (4500, 4749),
    "O%X": (4250, 4499), "OXX": (3500, 4249), "%XX": (2500, 3499), "XXX": (12, 2499)
}

TIME_RANGES = {
    "OOO": (5000, 5000), "OO%": (4800, 4950), "OOX": (4300, 4600),
    "O%X": (3400, 3900), "OXX": (2000, 2500), "%XX": (1000, 1000), "XXX": (0, 0)
}

# Scoring formulas changed on this date; days on/after it use the new ones.
NEW_SCORING_START = datetime.date(2026, 10, 19)

# Set (per script run) by the sidebar Real/Old/New selector; when "Old" or
# "New", forces that scoring formula (used by the community estimates)
# regardless of the date passed in. None = Real (formula chosen by date).
_SCORING_OVERRIDE = None

def _uses_new_scoring(date):
    if _SCORING_OVERRIDE is not None: return _SCORING_OVERRIDE == "New"
    if date is None or pd.isna(date): return False
    return pd.Timestamp(date).date() >= NEW_SCORING_START

def geography_score(x, date=None):
    """x = distance in metres. `date` selects the old/new formula."""
    if _uses_new_scoring(date):
        d = max(x / 1000 - 0.05, 0)
        return round(5000 * math.exp(-(d / 6000) ** 0.62 - (d / 3000) ** 1.5))
    if x <= 50: return 5000
    elif x <= 1000: return 5000 - (x * 0.02)
    elif x <= 5000: return 4980 - (x * 0.016)
    elif x <= 100000: return 4900 - (x * 0.004)
    elif x <= 1000000: return 4500 - (x * 0.001)
    elif x <= 2000000: return 3500 - (x * 0.0005)
    elif x <= 3000000: return 2500 - (x * 0.0003333)
    elif x <= 6000000: return 1500 - (x * 0.0002)
    else: return 12

def calculate_time_score(year_guessed, actual_year, date=None):
    if actual_year is None: return None
    if _uses_new_scoring(date):
        years_off = abs(float(year_guessed) - actual_year)
        return round(5000 / (1 + (years_off / 12) ** 2))
    years_off = abs(int(year_guessed) - actual_year)
    if years_off == 0: return 5000
    elif years_off == 1: return 4950
    elif years_off == 2: return 4800
    elif years_off == 3: return 4600
    elif years_off == 4: return 4300
    elif years_off == 5: return 3900
    elif years_off in [6, 7]: return 3400
    elif years_off in [8, 9, 10]: return 2500
    elif 10 < years_off < 16: return 2000
    elif 15 < years_off < 21: return 1000
    else: return 0

def half_bar_html(score, pattern=None, range_dict=GEOGRAPHY_RANGES):
    total = 5000
    if score is not None and not pd.isna(score):
        pct = min(max(float(score) / total * 100.0, 0.0), 100.0)
        return f'<div class="tg-bar-bg"><div class="tg-bar-fill" style="width:{pct:.2f}%; background:#db5049;"></div></div>'
    elif pattern and pattern in range_dict:
        min_val, max_val = range_dict[pattern]
        min_pct = min_val / total * 100
        max_pct = max_val / total * 100
        return f'''<div class="tg-bar-bg" style="position:relative;"><div style="position:absolute; left:0; width:{min_pct:.2f}%; height:100%; background:#db5049;"></div><div style="position:absolute; left:{min_pct:.2f}%; width:{max_pct - min_pct:.2f}%; height:100%; background:#d1d647;"></div><div style="position:absolute; left:{max_pct:.2f}%; width:{100 - max_pct:.2f}%; height:100%; background:#b0afaa;"></div></div>'''
    return '<div class="tg-bar-bg"><div class="tg-bar-fill" style="width:0%;"></div></div>'

def generate_player_html(player_name, date_rows, players, highlight=False, pct_data=None):
    if len(date_rows) == 0: return ""
    row_0 = date_rows.iloc[0]
    total_score = row_0.get(f"{player_name} Total Score")
    all_rounds = date_rows[date_rows["Timeguessr Round"].between(1, 5)]

    geo_sum, time_sum = 0, 0
    for _, r in all_rounds.iterrows():
        gs = r.get(f"{player_name} Geography Score")
        gp = r.get(f"{player_name} Geography")
        ts = r.get(f"{player_name} Time Score")
        tp = r.get(f"{player_name} Time")

        if pd.notna(gs): geo_sum += gs
        elif gp in GEOGRAPHY_RANGES: geo_sum += sum(GEOGRAPHY_RANGES[gp])/2

        if pd.notna(ts): time_sum += ts
        elif tp in TIME_RANGES: time_sum += sum(TIME_RANGES[tp])/2

    total_text = "???" if pd.isna(total_score) else f"{int(total_score):,}/50,000"
    is_michael = player_name == "Michael"
    bg = PLAYER_TINTS["Michael"] if is_michael else PLAYER_TINTS["Sarah"]
    header = PLAYER_COLORS["Michael"] if is_michael else PLAYER_COLORS["Sarah"]
    border = "border: 3px solid #db5049; box-shadow: 0 0 15px rgba(219,80,73,0.4);" if highlight else ""

    # Same percentile stat shown in the (now-removed) Total/Geo/Time
    # percentile bars, moved to sit right next to each score line here —
    # a fixed-width bar so it lines up the same in every box.
    pct_data = pct_data or {}
    total_pct = mini_pct_bar_html((pct_data.get("Total Score") or {}).get(player_name), header)
    geo_pct = mini_pct_bar_html((pct_data.get("Geography Score") or {}).get(player_name), header)
    time_pct = mini_pct_bar_html((pct_data.get("Time Score") or {}).get(player_name), header)

    html = [f'<div class="tg-container" style="background-color: {bg}; {border}"><div class="tg-header" style="color: {header};">{player_name}</div><div class="tg-total tg-score-line"><span>{total_text}</span>{total_pct}</div>']

    if geo_sum == 0 and time_sum == 0:
        html.append(f'<div class="tg-sub tg-score-line"><span>🌎 Geo: <b>???</b>/25,000</span>{geo_pct}</div><div class="tg-sub tg-score-line"><span>📅 Time: <b>???</b>/25,000</span>{time_pct}</div>')
    else:
        html.append(f'<div class="tg-sub tg-score-line"><span>🌎 Geo: <b>{int(geo_sum):,}</b>/25,000</span>{geo_pct}</div><div class="tg-sub tg-score-line"><span>📅 Time: <b>{int(time_sum):,}</b>/25,000</span>{time_pct}</div>')

    html.append('<div class="tg-rounds-wrapper">')

    today_ts = pd.Timestamp(datetime.date.today())
    for r_num in range(1, 6):
        r_data = date_rows[date_rows["Timeguessr Round"] == r_num]
        geo_score = time_score = geo_pattern = time_pattern = country_name = None
        if len(r_data) > 0:
            row = r_data.iloc[0]
            geo_score = row.get(f"{player_name} Geography Score")
            time_score = row.get(f"{player_name} Time Score")
            geo_pattern = row.get(f"{player_name} Geography")
            time_pattern = row.get(f"{player_name} Time")
            country_name = row.get("Country")

        round_revealed = True
        if len(r_data) > 0:
            game_date = row_0["Date"]
            if game_date >= today_ts:
                for p in players:
                    if pd.isna(r_data.iloc[0].get(f"{p} Geography Score")):
                        round_revealed = False; break
        else: round_revealed = False

        flag = get_flag_html(country_name) if round_revealed else get_flag_html("United Nations")

        g_txt = f"{int(geo_score):,}/5k" if pd.notna(geo_score) else ("???/5k" if geo_pattern not in GEOGRAPHY_RANGES else f"{GEOGRAPHY_RANGES[geo_pattern][0]:,}-{GEOGRAPHY_RANGES[geo_pattern][1]:,}/5k")
        t_txt = f"{int(time_score):,}/5k" if pd.notna(time_score) else ("???/5k" if time_pattern not in TIME_RANGES else f"{TIME_RANGES[time_pattern][0]:,}-{TIME_RANGES[time_pattern][1]:,}/5k")

        html.append(f'<div class="tg-round"><div class="tg-row"><div class="tg-half"><div class="tg-score-note">{flag} <small>{g_txt}</small></div>{half_bar_html(geo_score, geo_pattern, GEOGRAPHY_RANGES)}</div><div class="tg-half"><div class="tg-score-note">📅 <small>{t_txt}</small></div>{half_bar_html(time_score, time_pattern, TIME_RANGES)}</div></div></div>')

    html.append('</div></div>')
    return "\n".join(html)

def community_geo_time_est(dist_m, time_off, round_score, date=None, recorded=None):
    """Estimated (geo, time) scores for a community round. Uses the values
    recorded in the datasheet (`recorded` = (geo, time), written by
    Score_Update) when present; otherwise computes them: each is first
    scored from the averaged distance / years-off, then both are scaled by the
    same factor so geo + time equals the known round score — keeping the
    geo:time ratio. Either may be None; unscaled if the round score is unknown."""
    if recorded is not None and pd.notna(recorded[0]) and pd.notna(recorded[1]):
        return float(recorded[0]), float(recorded[1])
    geo = geography_score(float(dist_m), date) if pd.notna(dist_m) else None
    time = calculate_time_score(float(time_off), 0, date) if pd.notna(time_off) else None
    if geo is not None and time is not None and pd.notna(round_score) and geo + time > 0:
        k = float(round_score) / (geo + time)
        geo, time = geo * k, time * k
    return geo, time

def generate_community_html(date_rows, pct_data=None):
    if len(date_rows) == 0: return ""
    row_0 = date_rows.iloc[0]
    total_score = row_0.get("Community Average")
    total_text = "???" if pd.isna(total_score) else f"{int(total_score):,}/50,000"

    geo_sum_est, time_sum_est = 0, 0
    have_geo_est, have_time_est = False, False
    day_date = row_0.get("Date")
    round_scores = []

    for r_num in range(1, 6):
        r_data = date_rows[date_rows["Timeguessr Round"] == r_num]
        row_r = r_data.iloc[0] if len(r_data) > 0 else None
        round_scores.append(row_r.get("Community Round Score") if row_r is not None else None)

        if row_r is not None:
            g_est, t_est = community_geo_time_est(row_r.get("Community Geography Distance"),
                                                  row_r.get("Community Time Distance"),
                                                  row_r.get("Community Round Score"), day_date,
                                                  (row_r.get("Community Geography Score"), row_r.get("Community Time Score")))
            if t_est is not None:
                time_sum_est += t_est
                have_time_est = True
            if g_est is not None:
                geo_sum_est += g_est
                have_geo_est = True

    # Final nudge so the day's geo + time matches the known total exactly.
    if have_geo_est and have_time_est and pd.notna(total_score) and geo_sum_est + time_sum_est > 0:
        k = float(total_score) / (geo_sum_est + time_sum_est)
        geo_sum_est, time_sum_est = geo_sum_est * k, time_sum_est * k

    community_color = "#495057"
    pct_data = pct_data or {}
    # Total Score percentile is skipped here — the community average IS the
    # median by definition, so it's always exactly 50% and tells you nothing.
    geo_pct = mini_pct_bar_html((pct_data.get("Geography Score") or {}).get("Community"), community_color)
    time_pct = mini_pct_bar_html((pct_data.get("Time Score") or {}).get("Community"), community_color)

    html = [f'<div class="tg-container" style="background-color: #e9ecef;"><div class="tg-header" style="color: {community_color};">Community</div><div class="tg-total">{total_text}</div>']

    geo_txt = f'"{int(geo_sum_est):,}"' if have_geo_est else '"???"'
    time_txt = f'"{int(time_sum_est):,}"' if have_time_est else '"???"'
    html.append(f'<div class="tg-sub tg-score-line"><span>🌎 Geo: <b>{geo_txt}</b>/25,000</span>{geo_pct}</div><div class="tg-sub tg-score-line"><span>📅 Time: <b>{time_txt}</b>/25,000</span>{time_pct}</div>')

    html.append('<div class="tg-rounds-wrapper">')

    for r_num, round_score in zip(range(1, 6), round_scores):
        r_txt = f"{int(round_score):,}/10k" if pd.notna(round_score) else "???/10k"
        pct = min(max(float(round_score) / 10000 * 100.0, 0.0), 100.0) if pd.notna(round_score) else 0
        bar_html = f'<div class="tg-bar-bg"><div class="tg-bar-fill" style="width:{pct:.2f}%; background:#6c757d;"></div></div>'

        html.append(f'<div class="tg-round"><div class="tg-score-note">🏆 <small>{r_txt}</small></div>{bar_html}</div>')

    html.append('</div></div>')
    return "\n".join(html)

def get_bar_segments(scores, opponent_scores, max_score):
    bar_html = ""
    bright_palette = ["#db5049", "#fd7e14", "#fcc419", "#40c057", "#228be6"]
    pale_palette = ["#eba5a2", "#fecba6", "#ffe7a3", "#a7e0b0", "#9ccbf2"]
    for i, score in enumerate(scores):
        pct = (score / max_score) * 100
        if pct > 0:
            color = bright_palette[i] if score >= opponent_scores[i] else pale_palette[i]
            bar_html += f'<div style="width:{pct}%; height:100%; background-color:{color}; box-sizing: border-box;" title="Round {i+1}: {int(score)}"></div>'
    return bar_html

def get_community_bar_segments(c_scores, m_scores, s_scores, max_score):
    """Same per-round hues as the M/S bars, but shaded by how many opponents
    the community beat that round: neither = lightest, one = regular (the
    normal bright hue), both = darkest."""
    light_palette = ["#eba5a2", "#fecba6", "#ffe7a3", "#a7e0b0", "#9ccbf2"]
    regular_palette = ["#db5049", "#fd7e14", "#fcc419", "#40c057", "#228be6"]
    dark_palette = ["#a13228", "#c25a00", "#b8860b", "#2b8a3e", "#1864ab"]
    bar_html = ""
    for i, score in enumerate(c_scores):
        pct = (score / max_score) * 100
        if pct > 0:
            beat_count = int(score > m_scores[i]) + int(score > s_scores[i])
            palette = dark_palette if beat_count == 2 else (regular_palette if beat_count == 1 else light_palette)
            color = palette[i]
            bar_html += f'<div style="width:{pct}%; height:100%; background-color:{color}; box-sizing: border-box;" title="Round {i+1}: {int(score)}"></div>'
    return bar_html

def render_score_bars(date_rows):
    m_total_scores, s_total_scores, c_total_scores = [], [], []
    m_geo_scores, s_geo_scores, c_geo_scores = [], [], []
    m_time_scores, s_time_scores, c_time_scores = [], [], []
    day_date = date_rows.iloc[0].get("Date") if len(date_rows) > 0 else None

    for r in range(1, 6):
        r_data = date_rows[date_rows["Timeguessr Round"] == r]
        mg, mt, sg, s_time = 0, 0, 0, 0
        c_total, c_geo, c_time = 0, 0, 0
        if len(r_data) > 0:
            row = r_data.iloc[0]
            mg_val = row.get("Michael Geography Score", 0)
            mt_val = row.get("Michael Time Score", 0)
            sg_val = row.get("Sarah Geography Score", 0)
            st_val = row.get("Sarah Time Score", 0)

            if pd.notna(mg_val): mg = mg_val
            if pd.notna(mt_val): mt = mt_val
            if pd.notna(sg_val): sg = sg_val
            if pd.notna(st_val): s_time = st_val

            # Community: total uses the actual recorded round score, but geo/time
            # are only "estimated" (derived from the average distance/years-off),
            # same as the community score box above.
            c_round_val = row.get("Community Round Score")
            if pd.notna(c_round_val): c_total = c_round_val

            g_est, t_est = community_geo_time_est(row.get("Community Geography Distance"),
                                                  row.get("Community Time Distance"),
                                                  c_round_val, day_date,
                                                  (row.get("Community Geography Score"), row.get("Community Time Score")))
            if t_est is not None: c_time = t_est
            if g_est is not None: c_geo = g_est

        m_total_scores.append(mg + mt)
        s_total_scores.append(sg + s_time)
        c_total_scores.append(c_total)
        m_geo_scores.append(mg)
        s_geo_scores.append(sg)
        c_geo_scores.append(c_geo)
        m_time_scores.append(mt)
        s_time_scores.append(s_time)
        c_time_scores.append(c_time)

    m_tot_seg = get_bar_segments(m_total_scores, s_total_scores, 50000)
    s_tot_seg = get_bar_segments(s_total_scores, m_total_scores, 50000)
    c_tot_seg = get_community_bar_segments(c_total_scores, m_total_scores, s_total_scores, 50000)
    m_geo_seg = get_bar_segments(m_geo_scores, s_geo_scores, 25000)
    s_geo_seg = get_bar_segments(s_geo_scores, m_geo_scores, 25000)
    c_geo_seg = get_community_bar_segments(c_geo_scores, m_geo_scores, s_geo_scores, 25000)
    m_time_seg = get_bar_segments(m_time_scores, s_time_scores, 25000)
    s_time_seg = get_bar_segments(s_time_scores, m_time_scores, 25000)
    c_time_seg = get_community_bar_segments(c_time_scores, m_time_scores, s_time_scores, 25000)

    def hbar_row(label, color, seg_html):
        return f'<div class="hbar-row"><span class="hbar-lbl" style="color:{color};">{label}</span><div class="hbar-track">{seg_html}</div></div>'

    def hbar_group(m_seg, s_seg, c_seg):
        return f"""<div class="hbar-group"><div class="bar-section-title">Round Scores</div>
            {hbar_row("M", PLAYER_COLORS["Michael"], m_seg)}
            {hbar_row("S", PLAYER_COLORS["Sarah"], s_seg)}
            {hbar_row("C", "#6c757d", c_seg)}
        </div>"""

    return {
        "Total Score": hbar_group(m_tot_seg, s_tot_seg, c_tot_seg),
        "Geography Score": hbar_group(m_geo_seg, s_geo_seg, c_geo_seg),
        "Time Score": hbar_group(m_time_seg, s_time_seg, c_time_seg),
    }

def compute_snapshot_percentiles(date_rows):
    """Where each player (and the community) ranked that day: Total uses
    TimeGuessr's own Percentile stat (community fixed at the 50th, since the
    community average defines the median); Time/Geo use the Years/Location
    percentile stats instead, with the community's own Years/Location average.
    Raw values (not HTML) — consumed as the small percentile bar shown next
    to each score line in the Michael/Sarah/Community boxes."""
    if len(date_rows) == 0: return {}
    row_0 = date_rows.iloc[0]

    def num(col, mult=1):
        v = row_0.get(col)
        return float(v) * mult if pd.notna(v) else None

    return {
        "Total Score": {"Michael": num("Michael Percentile", 100), "Sarah": num("Sarah Percentile", 100), "Community": 50.0},
        "Time Score": {"Michael": num("Michael Years"), "Sarah": num("Sarah Years"), "Community": num("Community Years Average")},
        "Geography Score": {"Michael": num("Michael Location"), "Sarah": num("Sarah Location"), "Community": num("Community Location Average")},
    }

def mini_pct_bar_html(value, color):
    """A fixed-width percentile bar + value, sized the same everywhere it's
    used (Michael/Sarah/Community, Total/Geo/Time) regardless of each box's
    own round-score bars, which flex to fill their row instead."""
    pct = 0.0 if value is None else max(0.0, min(100.0, value))
    val_txt = "&mdash;" if value is None else f"{pct:.0f}%"
    return (f'<span class="tg-pct-wrap"><span class="tg-pct-bar"><span class="tg-pct-fill" style="width:{pct:.1f}%; background:{color};"></span></span>'
            f'<span class="tg-pct-val" style="color:{color};">{val_txt}</span></span>')

_SYSTEM_SWAP_STEMS = ["Geography Score", "Geography Score (Min)", "Geography Score (Max)",
                      "Time Score", "Time Score (Min)", "Time Score (Max)",
                      "Round Score", "Total Score"]

def _ordinal(n):
    suf = "th" if 11 <= (n % 100) <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"

def _record_rank_context(population, value_col, today_value, prefer_high):
    """Where today's value (the last row of `population`, sorted ascending by
    Date) ranks against every earlier row in it, using `value_col`.
    prefer_high=True ranks bigger values as more extreme (largest/best);
    False ranks smaller values as more extreme (tightest/worst). Returns None
    with fewer than 2 rows to compare against; otherwise {rank, is_alltime,
    gap, ref_date} — gap/ref_date mirror the "Rare" / PB gap convention used
    elsewhere: gap is how many games have been played since the last time a
    value this extreme (or more) occurred, and ref_date is when that
    previous instance happened."""
    if len(population) < 2: return None
    prev = population.iloc[:-1]
    vals = prev[value_col]
    if prefer_high:
        rank = int((vals > today_value).sum()) + 1
        qualifying = prev[vals >= today_value]
    else:
        rank = int((vals < today_value).sum()) + 1
        qualifying = prev[vals <= today_value]
    if qualifying.empty:
        return {"rank": rank, "is_alltime": True, "gap": len(population), "ref_date": None}
    ref_date = qualifying["Date"].max()
    # +1 to count today's own game — if ref_date is yesterday, that's 1 game
    # since (today itself), not 0.
    gap = int((prev["Date"] > ref_date).sum()) + 1
    return {"rank": rank, "is_alltime": False, "gap": gap, "ref_date": ref_date}

def _rank_record_note(ctx, direction_word, noun, color=None):
    if not ctx: return ""
    rank_txt = direction_word.capitalize() if ctx["rank"] == 1 else f'{_ordinal(ctx["rank"])} {direction_word}'
    if ctx["is_alltime"]:
        second = f'{direction_word.capitalize()} {noun} in all {ctx["gap"]} games played'
    else:
        ref_str = ctx["ref_date"].strftime('%b %d, %Y').replace(' 0', ' ')
        second = f'{direction_word.capitalize()} {noun} in {ctx["gap"]} games ({ref_str})'
    note = f'{rank_txt} {noun} &middot; {second}'
    style = f' style="color:{color};"' if color else ""
    return f'<div class="wm-record-note"{style}>{note}</div>'

# direction is implied by which threshold the percentile crossed — a record
# context is only ever computed for the one direction that was crossed
def _pct_bar_row(label, color, pct, record_ctx, high_word, low_word, noun):
    if pct is None:
        return ""
    direction = high_word if pct >= 90 else (low_word if pct <= 10 else None)
    row = (f'<div class="hbar-row"><span class="hbar-lbl" style="color:{color};">{label}</span>'
           f'<div class="pct-bar-track"><div class="pct-bar-fill" style="width:{pct:.1f}%; background-color:{color};"></div></div>'
           f'<span class="hbar-lbl" style="width:44px; font-size:0.72rem; color:{color};">{pct:.1f}%</span></div>')
    if direction:
        row += _rank_record_note(record_ctx, direction, noun)
    return row

def compute_win_margin_stats(df_asof, sel_ts):
    """For the selected date's row in df_asof ("Score Diff" = Michael - Sarah
    for that category), how big was the win, how does that margin stack up
    percentile-wise against (a) every game played up to this date and (b)
    only the games that same winner has won up to this date, and — once a
    percentile clears 90 or drops under 10 — exactly which largest/tightest
    rank it holds, for each of those two populations separately."""
    row = df_asof[df_asof["Date"] == sel_ts]
    if row.empty: return None
    diff = row.iloc[0]["Score Diff"]
    if pd.isna(diff): return None
    margin = abs(float(diff))
    winner = "Michael" if diff > 0 else ("Sarah" if diff < 0 else "Tie")

    pop_all = df_asof.sort_values("Date").assign(_margin=lambda d: d["Score Diff"].abs())
    pct_all = float((pop_all["_margin"] <= margin).mean() * 100) if len(pop_all) else None
    record_all = None
    if pct_all is not None:
        if pct_all >= 90: record_all = _record_rank_context(pop_all, "_margin", margin, True)
        elif pct_all <= 10: record_all = _record_rank_context(pop_all, "_margin", margin, False)

    pct_winner, record_winner = None, None
    if winner != "Tie":
        pop_winner = pop_all[pop_all["Score Diff"] > 0] if winner == "Michael" else pop_all[pop_all["Score Diff"] < 0]
        if len(pop_winner):
            pct_winner = float((pop_winner["_margin"] <= margin).mean() * 100)
            if pct_winner >= 90: record_winner = _record_rank_context(pop_winner, "_margin", margin, True)
            elif pct_winner <= 10: record_winner = _record_rank_context(pop_winner, "_margin", margin, False)

    return {"winner": winner, "margin": margin, "pct_all": pct_all, "pct_winner": pct_winner,
            "record_all": record_all, "record_winner": record_winner}

def render_win_headline(stats):
    """The size of the win, front and center at the top of the Wins card —
    separate from (and above) the Win Percentile block."""
    if not stats:
        return ""
    winner, margin = stats["winner"], stats["margin"]
    if winner == "Tie":
        return '<div class="wm-win-size" style="color:#999;">Tied</div>'
    w_color = PLAYER_COLORS["Michael"] if winner == "Michael" else PLAYER_COLORS["Sarah"]
    return f'<div class="wm-win-size"><span style="color:{w_color};">{winner}</span> wins by <b>{margin:,.0f}</b></div>'

def render_win_margin_block(stats):
    if not stats:
        return ""
    winner = stats["winner"]
    win_lbl = "M" if winner == "Michael" else ("S" if winner == "Sarah" else None)
    win_color = PLAYER_COLORS["Michael"] if winner == "Michael" else (PLAYER_COLORS["Sarah"] if winner == "Sarah" else "#999")

    rows = _pct_bar_row("All", "#6c757d", stats["pct_all"], stats["record_all"], "largest", "tightest", "win")
    if win_lbl:
        rows += _pct_bar_row(win_lbl, win_color, stats["pct_winner"], stats["record_winner"], "largest", "tightest", "win")
    if not rows:
        return ""
    return f'<div class="hbar-group wm-group"><div class="bar-section-title">Win Percentile</div>{rows}</div>'

def compute_score_percentile_stats(df_asof, sel_ts, cat):
    """Each player's percentile against only their OWN historical scores in
    this category, up to this date — self-comparison only, the opponent
    never factors in. cat is e.g. "Total Score", matching the "{player} {cat}"
    column names. Also computes, per player, where today's score lands in
    the COMBINED pool of both players' scores (stored under "_all") — the
    record context there treats a game as "qualifying" if EITHER player's
    score that day was as extreme as today's target, since it's ranking
    against the whole field rather than one player's own history."""
    row = df_asof[df_asof["Date"] == sel_ts]
    if row.empty: return None
    pop = df_asof.sort_values("Date")
    m_col, s_col = f"Michael {cat}", f"Sarah {cat}"
    result = {}
    for p, col in [("Michael", m_col), ("Sarah", s_col)]:
        if col not in pop.columns: continue
        today_score = row.iloc[0].get(col)
        if pd.isna(today_score): continue
        today_score = float(today_score)
        own_pop = pop[pop[col].notna()]
        if own_pop.empty: continue
        pct = float((own_pop[col] <= today_score).mean() * 100)
        record = None
        if pct >= 90: record = _record_rank_context(own_pop, col, today_score, True)
        elif pct <= 10: record = _record_rank_context(own_pop, col, today_score, False)
        result[p] = {"score": today_score, "pct": pct, "record": record}

    if result and m_col in pop.columns and s_col in pop.columns:
        combined_vals = pd.concat([pop[m_col], pop[s_col]]).dropna()
        pop_best = pop.assign(_extreme=pop[[m_col, s_col]].max(axis=1)).dropna(subset=["_extreme"])
        pop_worst = pop.assign(_extreme=pop[[m_col, s_col]].min(axis=1)).dropna(subset=["_extreme"])
        all_info = {}
        for p in ["Michael", "Sarah"]:
            s = result.get(p)
            if not s or combined_vals.empty: continue
            pct_all = float((combined_vals <= s["score"]).mean() * 100)
            record_all = None
            if pct_all >= 90: record_all = _record_rank_context(pop_best, "_extreme", s["score"], True)
            elif pct_all <= 10: record_all = _record_rank_context(pop_worst, "_extreme", s["score"], False)
            all_info[p] = {"pct": pct_all, "record": record_all}
        if all_info:
            result["_all"] = all_info
    return result if result else None

def render_score_headline(stats):
    """Michael's and Sarah's actual scores front and center at the top of the
    Score card — the same treatment (and the same spot, just above the
    percentile block) as the Wins card's win-margin headline, just showing
    both players' raw scores instead of a single margin."""
    if not stats:
        return ""
    parts = []
    for p, color in [("Michael", PLAYER_COLORS["Michael"]), ("Sarah", PLAYER_COLORS["Sarah"])]:
        s = stats.get(p)
        if not s: continue
        parts.append(f'<span style="color:{color};">{p}</span> <b>{s["score"]:,.0f}</b>')
    if not parts:
        return ""
    return f'<div class="wm-win-size">{" &middot; ".join(parts)}</div>'

def render_score_percentile_block(stats, title="Score Percentile", noun="score"):
    if not stats:
        return ""
    rows = ""
    all_info = stats.get("_all", {})
    if all_info:
        markers, notes, vals = "", "", ""
        for p, color in [("Michael", PLAYER_COLORS["Michael"]), ("Sarah", PLAYER_COLORS["Sarah"])]:
            info = all_info.get(p)
            if not info: continue
            pos = max(2.0, min(98.0, info["pct"]))
            markers += (f'<div class="wm-marker" style="left:{pos:.1f}%; background:{color};" '
                        f'title="{p} {info["pct"]:.1f}%"></div>')
            vals += f'<span style="color:{color};">{info["pct"]:.1f}%</span>'
            direction = "best" if info["pct"] >= 90 else ("worst" if info["pct"] <= 10 else None)
            if direction:
                notes += _rank_record_note(info.get("record"), direction, noun, color=color)
        rows += (f'<div class="hbar-row"><span class="hbar-lbl" style="color:#767676;">All</span>'
                 f'<div class="pct-bar-track">{markers}</div>'
                 f'<span class="hbar-lbl wm-all-vals">{vals}</span></div>{notes}')
    for p, color in [("Michael", PLAYER_COLORS["Michael"]), ("Sarah", PLAYER_COLORS["Sarah"])]:
        s = stats.get(p)
        if not s: continue
        rows += _pct_bar_row(p[0], color, s["pct"], s.get("record"), "best", "worst", noun)
    if not rows:
        return ""
    return f'<div class="hbar-group wm-group"><div class="bar-section-title">{title}</div>{rows}</div>'

DAILY_SNAPSHOT_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;600;700;800&display=swap');
body { margin: 0; padding: 0; font-family: 'Poppins', sans-serif; }
.tg-container { position: relative; padding: 10px 12px; box-sizing: border-box; width: 100%; border-radius: 12px; margin-bottom: 0; }
.tg-header { font-weight:700; font-size:30px; margin:0 0 5px 0; line-height:1.1; }
.tg-total { color:#222; font-size:24px; font-weight:600; margin:0 0 7px 0; line-height:1.1; }
.tg-sub { font-size:20px; margin:0 0 7px 0; line-height:1.1; color:#333; }
.tg-rounds-wrapper { margin-top:7px; }
.tg-round { margin:7px 0; }
.tg-row { display:flex; gap:12px; align-items:center; flex-wrap:nowrap; }
.tg-half { width: 50%; flex: 1; }
.tg-bar-bg { background:#b0afaa; border-radius:10px; height:10px; overflow:hidden; width: 100%; position: relative; }
.tg-bar-fill { height:10px; border-radius:10px; background:#db5049; }
.tg-score-note { font-size:18px; margin:0 0 7px 0; white-space: nowrap; }
.tg-score-note small { color:#444; }
.tg-score-line { display:flex; align-items:center; flex-wrap:wrap; gap:4px 8px; }
.tg-pct-wrap { display:inline-flex; align-items:center; gap:5px; flex-shrink:0; margin-left:auto; }
.tg-pct-bar { display:inline-block; width:46px; height:8px; background:rgba(0,0,0,0.15); border-radius:6px; overflow:hidden; }
.tg-pct-fill { display:block; height:100%; border-radius:6px; }
.tg-pct-val { font-size:12px; font-weight:700; width:30px; text-align:right; }
</style>
"""

def prepare_total_margins_data(df):
    d = df.groupby("Date")[["Michael Total Score", "Sarah Total Score"]].first().reset_index()
    d = d.sort_values("Date").reset_index(drop=True)
    d["Score Diff"] = d["Michael Total Score"] - d["Sarah Total Score"]
    return d

def prepare_time_margins_data(df):
    d = df.groupby("Date")[["Michael Time Score", "Sarah Time Score"]].sum().reset_index()
    d = d.sort_values("Date").reset_index(drop=True)
    d["Score Diff"] = d["Michael Time Score"] - d["Sarah Time Score"]
    return d

def prepare_geography_margins_data(df):
    d = df.groupby("Date")[["Michael Geography Score", "Sarah Geography Score"]].sum().reset_index()
    d = d.sort_values("Date").reset_index(drop=True)
    d["Score Diff"] = d["Michael Geography Score"] - d["Sarah Geography Score"]
    return d

# --- Logic ---
def get_leader_state(d): return "Michael" if d > 0 else ("Sarah" if d < 0 else "Tie")

@st.cache_data
def get_flag_html(name):
    # "United Nations" is the sentinel for a round that isn't revealed yet
    # (e.g. only one player has completed it) — show the UN flag, matching the
    # Actuals box, rather than the plain white flag used for genuine unknowns.
    if name and str(name).strip().lower() == "united nations":
        return '<img src="https://cdn.jsdelivr.net/gh/twitter/twemoji@latest/assets/svg/1f1fa-1f1f3.svg" width="24" style="vertical-align:middle; margin-right:4px;"/>'
    if not name or pd.isna(name) or str(name).strip().lower() == "unknown": return "🏳️"
    try:
        iso2 = cc_obj.convert(names=str(name).strip(), to='ISO2', not_found=None)
        if iso2 and isinstance(iso2, str) and len(iso2) == 2:
            cp = "-".join([f"1f1{format(ord(c) - ord('A') + 0xE6, 'x')}" for c in iso2.upper()])
            return f'<img src="https://cdn.jsdelivr.net/gh/twitter/twemoji@latest/assets/svg/{cp}.svg" width="24" style="vertical-align:middle; margin-right:4px;"/>'
    except: pass
    return "🏳️"

def generate_location_events(df):
    if df.empty: return []
    events = []
    perf_data = df.copy()
    
    # Strictly base row "Total Score" on Geography + Time 
    # This prevents using the date-aggregated total for row-specific locations
    for p in ["Michael", "Sarah"]:
        geo_col = f"{p} Geography Score"
        time_col = f"{p} Time Score"
        if geo_col not in perf_data.columns: perf_data[geo_col] = 0
        if time_col not in perf_data.columns: perf_data[time_col] = 0
        perf_data[geo_col] = perf_data[geo_col].fillna(0)
        perf_data[time_col] = perf_data[time_col].fillna(0)
        perf_data[f"{p} Total Score"] = perf_data[geo_col] + perf_data[time_col]
                
    uc = list(df["Country"].dropna().unique())
    iso_res = cc_obj.convert(names=uc, to='ISO3', not_found='Unknown') if uc else []
    if isinstance(iso_res, str): iso_res = [iso_res]
    iso = dict(zip(uc, iso_res))
    
    ui = [i for i in set(iso.values()) if i and i != 'Unknown']
    reg_res = cc_obj.convert(names=ui, to="UNregion", not_found="Unknown") if ui else []
    if isinstance(reg_res, str): reg_res = [reg_res]
    reg = dict(zip(ui, reg_res))
    
    con_res = cc_obj.convert(names=ui, to="continent", not_found="Unknown") if ui else []
    if isinstance(con_res, str): con_res = [con_res]
    con = dict(zip(ui, con_res))

    locations_state = {"continent": {}, "region": {}, "country": {}, "subdivision": {}}
    last_seen_day = {"continent": {}, "region": {}, "country": {}, "subdivision": {}}
    appearances = {"continent": {}, "region": {}, "country": {}, "subdivision": {}}
    
    unique_dates = sorted(perf_data["Date"].unique())
    date_to_day = {d: i for i, d in enumerate(unique_dates, start=1)}

    for dt in unique_dates:
        day_data = perf_data[perf_data["Date"] == dt]
        current_day = date_to_day[dt]
        day_locs = {"continent": {}, "region": {}, "country": {}, "subdivision": {}}
        
        for _, r in day_data.iterrows():
            c, s = r.get("Country"), r.get("Subdivision")
            ccl = str(c).strip() if pd.notna(c) else "Unknown"
            scl = str(s).strip() if pd.notna(s) and str(s).strip() else None
            isoc = iso.get(ccl, "Unknown")
            rg = reg.get(isoc, "Unknown")
            cn = con.get(isoc, "Unknown")
            
            locs_to_update = []
            if cn != "Unknown": locs_to_update.append(("continent", cn, None, "new_continent"))
            if rg != "Unknown": locs_to_update.append(("region", rg, None, "new_un_region"))
            if ccl != "Unknown": locs_to_update.append(("country", ccl, None, "new_country"))
            if scl and ccl != "Unknown": locs_to_update.append(("subdivision", scl, ccl, "new_subdivision"))
            
            for l_type, l_name, parent, sub_str in locs_to_update:
                if l_name not in day_locs[l_type]:
                    day_locs[l_type][l_name] = {
                        "parent": parent, "sub_str": sub_str,
                        "Michael_Geography": 0, "Michael_Time": 0, "Michael_Total": 0,
                        "Sarah_Geography": 0, "Sarah_Time": 0, "Sarah_Total": 0
                    }
                dl = day_locs[l_type][l_name]
                for p in ["Michael", "Sarah"]:
                    dl[f"{p}_Geography"] += r[f"{p} Geography Score"]
                    dl[f"{p}_Time"] += r[f"{p} Time Score"]
                    dl[f"{p}_Total"] += r[f"{p} Total Score"]
                    
        for l_type, loc_dict in day_locs.items():
            for l_name, scores in loc_dict.items():
                parent = scores["parent"]
                sub_str = scores["sub_str"]
                
                prev_day = last_seen_day[l_type].get(l_name, 0)
                gap = current_day - prev_day if prev_day > 0 else 0
                last_seen_day[l_type][l_name] = current_day
                appearances[l_type][l_name] = appearances[l_type].get(l_name, 0) + 1
                app_count = appearances[l_type][l_name]
                
                if l_name not in locations_state[l_type]:
                    state = {
                        "Michael_Geography": 0, "Michael_Time": 0, "Michael_Total": 0,
                        "Sarah_Geography": 0, "Sarah_Time": 0, "Sarah_Total": 0,
                        "Geography": "Tie", "Time": "Tie", "Total": "Tie"
                    }
                    locations_state[l_type][l_name] = state
                    
                    for k in ["Michael_Geography", "Michael_Time", "Michael_Total", "Sarah_Geography", "Sarah_Time", "Sarah_Total"]:
                        state[k] += scores[k]
                        
                    perf = {}
                    for m in ["Geography", "Time", "Total"]:
                        m_score, s_score = state[f"Michael_{m}"], state[f"Sarah_{m}"]
                        w = "Michael" if m_score > s_score else ("Sarah" if s_score > m_score else "Tie")
                        state[m] = w
                        perf[m] = (w, abs(m_score - s_score))
                        
                    events.append({
                        "date": dt, "category": "Discovery", "event_type": "discovery",
                        "subtype": sub_str, "name": l_name, "country": parent if parent else "",
                        "perf": perf, "gap": gap
                    })
                else:
                    state = locations_state[l_type][l_name]
                    overall_perf = {}
                    flipped_metrics = []
                    
                    for m in ["Geography", "Time", "Total"]:
                        m_key, s_key = f"Michael_{m}", f"Sarah_{m}"
                        mb_old, sb_old = state[m_key], state[s_key]
                        old_w = state[m]
                        
                        state[m_key] += scores[m_key]
                        state[s_key] += scores[s_key]
                        ma_new, sa_new = state[m_key], state[s_key]
                        
                        new_w = "Michael" if ma_new > sa_new else ("Sarah" if sa_new > ma_new else "Tie")
                        
                        overall_perf[m] = {
                            "Michael": {"before": mb_old, "after": ma_new, "shift": scores[m_key]},
                            "Sarah": {"before": sb_old, "after": sa_new, "shift": scores[s_key]},
                            "old_leader": old_w, "new_leader": new_w, "did_flip": new_w != old_w
                        }
                        
                        if new_w != old_w:
                            flipped_metrics.append(m)
                            state[m] = new_w
                            
                    if flipped_metrics:
                        events.append({
                            "date": dt, "category": "Discovery", "event_type": "location_flip",
                            "subtype": l_type, "name": l_name, "country": parent if parent else "",
                            "overall_perf": overall_perf, "gap": gap, "is_rare": gap >= 25, "appearances": app_count
                        })
                    elif gap >= 25:
                        events.append({
                            "date": dt, "category": "Discovery", "event_type": "rare_location",
                            "subtype": l_type, "name": l_name, "country": parent if parent else "",
                            "overall_perf": overall_perf, "gap": gap, "appearances": app_count
                        })
                        
    return events

def generate_year_events(df):
    if df.empty: return []
    events = []
    perf_data = df.copy()
    
    # Strictly base row "Total Score" on Geography + Time 
    for p in ["Michael", "Sarah"]:
        geo_col = f"{p} Geography Score"
        time_col = f"{p} Time Score"
        if geo_col not in perf_data.columns: perf_data[geo_col] = 0
        if time_col not in perf_data.columns: perf_data[time_col] = 0
        perf_data[geo_col] = perf_data[geo_col].fillna(0)
        perf_data[time_col] = perf_data[time_col].fillna(0)
        perf_data[f"{p} Total Score"] = perf_data[geo_col] + perf_data[time_col]
            
    years_state = {}
    last_seen_day = {}
    appearances = {}
    
    unique_dates = sorted(perf_data["Date"].unique())
    date_to_day = {d: i for i, d in enumerate(unique_dates, start=1)}
    
    for dt in unique_dates:
        day_data = perf_data[perf_data["Date"] == dt]
        current_day = date_to_day[dt]
        day_years = {}
        
        for _, r in day_data.iterrows():
            y = r.get("Year")
            if pd.isna(y): continue
            ystr = str(int(y))
            
            if ystr not in day_years:
                day_years[ystr] = {
                    "Michael_Geography": 0, "Michael_Time": 0, "Michael_Total": 0,
                    "Sarah_Geography": 0, "Sarah_Time": 0, "Sarah_Total": 0
                }
            dl = day_years[ystr]
            for p in ["Michael", "Sarah"]:
                dl[f"{p}_Geography"] += r[f"{p} Geography Score"]
                dl[f"{p}_Time"] += r[f"{p} Time Score"]
                dl[f"{p}_Total"] += r[f"{p} Total Score"]
        
        for ystr, scores in day_years.items():
            prev_day = last_seen_day.get(ystr, 0)
            gap = current_day - prev_day if prev_day > 0 else 0
            last_seen_day[ystr] = current_day
            appearances[ystr] = appearances.get(ystr, 0) + 1
            app_count = appearances[ystr]
            
            if ystr not in years_state:
                state = {
                    "Michael_Geography": 0, "Michael_Time": 0, "Michael_Total": 0,
                    "Sarah_Geography": 0, "Sarah_Time": 0, "Sarah_Total": 0,
                    "Geography": "Tie", "Time": "Tie", "Total": "Tie"
                }
                years_state[ystr] = state
                
                for k in ["Michael_Geography", "Michael_Time", "Michael_Total", "Sarah_Geography", "Sarah_Time", "Sarah_Total"]:
                    state[k] += scores[k]
                    
                perf = {}
                for m in ["Geography", "Time", "Total"]:
                    m_score, s_score = state[f"Michael_{m}"], state[f"Sarah_{m}"]
                    w = "Michael" if m_score > s_score else ("Sarah" if s_score > m_score else "Tie")
                    state[m] = w
                    perf[m] = (w, abs(m_score - s_score))
                    
                events.append({
                    "date": dt, "category": "Year", "event_type": "year_discovery",
                    "subtype": "new_year", "name": ystr, "perf": perf, "gap": gap
                })
            else:
                state = years_state[ystr]
                overall_perf = {}
                flipped_metrics = []
                
                for m in ["Geography", "Time", "Total"]:
                    m_key, s_key = f"Michael_{m}", f"Sarah_{m}"
                    mb_old, sb_old = state[m_key], state[s_key]
                    old_w = state[m]
                    
                    state[m_key] += scores[m_key]
                    state[s_key] += scores[s_key]
                    ma_new, sa_new = state[m_key], state[s_key]
                    
                    new_w = "Michael" if ma_new > sa_new else ("Sarah" if sa_new > ma_new else "Tie")
                    
                    overall_perf[m] = {
                        "Michael": {"before": mb_old, "after": ma_new, "shift": scores[m_key]},
                        "Sarah": {"before": sb_old, "after": sa_new, "shift": scores[s_key]},
                        "old_leader": old_w, "new_leader": new_w, "did_flip": new_w != old_w
                    }
                    if new_w != old_w:
                        flipped_metrics.append(m)
                        state[m] = new_w
                        
                if flipped_metrics:
                    events.append({
                        "date": dt, "category": "Year", "event_type": "year_flip",
                        "subtype": "year", "name": ystr, "overall_perf": overall_perf, "gap": gap, "is_rare": gap >= 25, "appearances": app_count
                    })
                elif gap >= 25:
                    events.append({
                        "date": dt, "category": "Year", "event_type": "rare_year",
                        "subtype": "year", "name": ystr, "overall_perf": overall_perf, "gap": gap, "appearances": app_count
                    })
    return events

def generate_decade_events(df):
    if df.empty: return []
    events = []
    perf_data = df.copy()
    
    # Strictly base row "Total Score" on Geography + Time 
    for p in ["Michael", "Sarah"]:
        geo_col = f"{p} Geography Score"
        time_col = f"{p} Time Score"
        if geo_col not in perf_data.columns: perf_data[geo_col] = 0
        if time_col not in perf_data.columns: perf_data[time_col] = 0
        perf_data[geo_col] = perf_data[geo_col].fillna(0)
        perf_data[time_col] = perf_data[time_col].fillna(0)
        perf_data[f"{p} Total Score"] = perf_data[geo_col] + perf_data[time_col]
            
    decades_state = {}
    last_seen_day = {}
    appearances = {}
    
    unique_dates = sorted(perf_data["Date"].unique())
    date_to_day = {d: i for i, d in enumerate(unique_dates, start=1)}
    
    for dt in unique_dates:
        day_data = perf_data[perf_data["Date"] == dt]
        current_day = date_to_day[dt]
        day_decades = {}
        
        for _, r in day_data.iterrows():
            y = r.get("Year")
            if pd.isna(y): continue
            dstr = str(int(y // 10) * 10) + "s"
            
            if dstr not in day_decades:
                day_decades[dstr] = {
                    "Michael_Geography": 0, "Michael_Time": 0, "Michael_Total": 0,
                    "Sarah_Geography": 0, "Sarah_Time": 0, "Sarah_Total": 0
                }
            dl = day_decades[dstr]
            for p in ["Michael", "Sarah"]:
                dl[f"{p}_Geography"] += r[f"{p} Geography Score"]
                dl[f"{p}_Time"] += r[f"{p} Time Score"]
                dl[f"{p}_Total"] += r[f"{p} Total Score"]
        
        for dstr, scores in day_decades.items():
            prev_day = last_seen_day.get(dstr, 0)
            gap = current_day - prev_day if prev_day > 0 else 0
            last_seen_day[dstr] = current_day
            appearances[dstr] = appearances.get(dstr, 0) + 1
            app_count = appearances[dstr]
            
            if dstr not in decades_state:
                state = {
                    "Michael_Geography": 0, "Michael_Time": 0, "Michael_Total": 0,
                    "Sarah_Geography": 0, "Sarah_Time": 0, "Sarah_Total": 0,
                    "Geography": "Tie", "Time": "Tie", "Total": "Tie"
                }
                decades_state[dstr] = state
                
                for k in ["Michael_Geography", "Michael_Time", "Michael_Total", "Sarah_Geography", "Sarah_Time", "Sarah_Total"]:
                    state[k] += scores[k]
                    
                perf = {}
                for m in ["Geography", "Time", "Total"]:
                    m_score, s_score = state[f"Michael_{m}"], state[f"Sarah_{m}"]
                    w = "Michael" if m_score > s_score else ("Sarah" if s_score > m_score else "Tie")
                    state[m] = w
                    perf[m] = (w, abs(m_score - s_score))
                    
                events.append({
                    "date": dt, "category": "Decade", "event_type": "decade_discovery",
                    "subtype": "new_decade", "name": dstr, "perf": perf, "gap": gap
                })
            else:
                state = decades_state[dstr]
                overall_perf = {}
                flipped_metrics = []
                
                for m in ["Geography", "Time", "Total"]:
                    m_key, s_key = f"Michael_{m}", f"Sarah_{m}"
                    mb_old, sb_old = state[m_key], state[s_key]
                    old_w = state[m]
                    
                    state[m_key] += scores[m_key]
                    state[s_key] += scores[s_key]
                    ma_new, sa_new = state[m_key], state[s_key]
                    
                    new_w = "Michael" if ma_new > sa_new else ("Sarah" if sa_new > ma_new else "Tie")
                    
                    overall_perf[m] = {
                        "Michael": {"before": mb_old, "after": ma_new, "shift": scores[m_key]},
                        "Sarah": {"before": sb_old, "after": sa_new, "shift": scores[s_key]},
                        "old_leader": old_w, "new_leader": new_w, "did_flip": new_w != old_w
                    }
                    if new_w != old_w:
                        flipped_metrics.append(m)
                        state[m] = new_w
                        
                if flipped_metrics:
                    events.append({
                        "date": dt, "category": "Decade", "event_type": "decade_flip",
                        "subtype": "decade", "name": dstr, "overall_perf": overall_perf, "gap": gap, "is_rare": gap >= 25, "appearances": app_count
                    })
                elif gap >= 25:
                    events.append({
                        "date": dt, "category": "Decade", "event_type": "rare_decade",
                        "subtype": "decade", "name": dstr, "overall_perf": overall_perf, "gap": gap, "appearances": app_count
                    })
    return events

def generate_round_updates(df):
    """Replay every round of every day in play order and record how that single
    round shifted the cumulative Michael-vs-Sarah head-to-head control of its
    continent / UN region / country / subdivision / city / year / decade — separately
    for total, geography and time points.

    Appearance count and the "rounds since last seen" gap (and therefore is_rare)
    are tracked round-by-round: every round a category shows up is its own
    appearance.

    Returns {pd.Timestamp: [round_dict, ...]} with rounds in Timeguessr Round order.
    Each round_dict has round / city / subdivision / country / year / the per-player
    total, geo and time round scores, and metric_rows -> a 3-item list (total, geo,
    time) each with {metric, label, swing, dims}, where dims is a per-dimension list
    of dicts (label, value, tracked, and when tracked: leader, margin, is_new,
    did_flip, is_rare, is_milestone, gap, appearances, prev_leader, prev_margin).
    round_dict also has milestones -> a list of {key, label, value, count, breakdown}
    for every continent/region/country/subdivision/decade milestone hit this round,
    where breakdown (when available) is {label, top_items, other_count} — a 10%
    threshold top/other split of that value's sub-items (e.g. a country's
    subdivisions), shown as the round-by-round table's "Top ___" mini block.
    """
    if df.empty or "Timeguessr Round" not in df.columns:
        return {}

    d = df.copy()
    for p in ["Michael", "Sarah"]:
        for c in ["Geography Score", "Time Score"]:
            for suffix in ["", " (Min)", " (Max)"]:
                col = f"{p} {c}{suffix}"
                if col in d.columns:
                    d[col] = pd.to_numeric(d[col], errors="coerce")
            # fall back to the (Min)+(Max)/2 midpoint when the exact round score
            # isn't known (early days only have the emoji-tier bounds)
            base, lo, hi = f"{p} {c}", f"{p} {c} (Min)", f"{p} {c} (Max)"
            if lo in d.columns and hi in d.columns:
                est = (d[lo] + d[hi]) / 2
                d[f"{base} _est"] = d[base].isna() & est.notna()
                d[base] = d[base].where(d[base].notna(), est)
            else:
                d[f"{base} _est"] = False

    # country -> UN region / continent (batch, once)
    uc = list(d["Country"].dropna().astype(str).str.strip().unique())
    iso_res = cc_obj.convert(names=uc, to="ISO3", not_found="Unknown") if uc else []
    if isinstance(iso_res, str): iso_res = [iso_res]
    iso = dict(zip(uc, iso_res))
    ui = [i for i in set(iso.values()) if i and i != "Unknown"]
    reg_res = cc_obj.convert(names=ui, to="UNregion", not_found="Unknown") if ui else []
    if isinstance(reg_res, str): reg_res = [reg_res]
    reg = dict(zip(ui, reg_res))
    con_res = cc_obj.convert(names=ui, to="continent", not_found="Unknown") if ui else []
    if isinstance(con_res, str): con_res = [con_res]
    con = dict(zip(ui, con_res))

    DIMS = ["continent", "region", "country", "subdivision", "city", "year", "decade"]
    LABELS = {"continent": "Continent", "region": "UN Region", "country": "Country",
              "subdivision": "Subdivision", "city": "City", "year": "Year", "decade": "Decade"}
    METRICS = ["total", "geo", "time"]  # each round splits into these 3 sub-rows, in this order
    METRIC_LABEL = {"total": "Total", "geo": "Geography", "time": "Time"}
    RARE_GAP = 125  # rounds since last appearance (~25 days at 5 rounds/day)
    MAX_SCORE = {"total": 10000.0, "geo": 5000.0, "time": 5000.0}  # best possible round score per metric
    MILESTONE_APPEARANCES = {5, 10, 15, 20, 25, 30, 40, 50, 60, 70, 80, 90, 100,
                              125, 150, 175, 200, 225, 250}  # + every 50 beyond 250

    def is_milestone(n):
        return n in MILESTONE_APPEARANCES or (n > 250 and n % 50 == 0)
    state = {m: {k: {} for k in DIMS} for m in METRICS}  # metric -> dim -> value -> {m, s}
    last_round = {k: {} for k in DIMS}    # dim -> value -> round index last seen
    appearances = {k: {} for k in DIMS}  # dim -> value -> count of rounds it has appeared in

    # sub-item breakdowns for the milestone "Top ___" mini block (continent->region,
    # region->country, country->subdivision/city, subdivision->city, decade->year)
    cont_regions, reg_countries = {}, {}
    country_subdivs, country_cities, subdiv_cities, dec_years = {}, {}, {}, {}
    MILESTONE_BREAKDOWN_DIMS = {"continent", "region", "country", "subdivision", "decade"}

    def bump(nested, key, subitem):
        nested.setdefault(key, {})
        nested[key][subitem] = nested[key].get(subitem, 0) + 1

    def top_breakdown(items_dict, milestone_val, label):
        if not items_dict:
            return None
        threshold = milestone_val * 0.1
        sorted_items = sorted(items_dict.items(), key=lambda x: x[1], reverse=True)
        top_items = [x for x in sorted_items if x[1] >= threshold]
        other_items = [x for x in sorted_items if x[1] < threshold]
        if len(other_items) == 1:
            top_items.append(other_items[0])
            other_count = 0
        else:
            other_count = sum(x[1] for x in other_items)
        return {"label": label, "top_items": top_items, "other_count": other_count}

    def leader(delta):
        return "Michael" if delta > 0 else ("Sarah" if delta < 0 else "Tie")

    out = {}
    round_no = 0
    for dt, day in d.groupby("Date", sort=True):
        rounds = []
        for _, r in day.sort_values("Timeguessr Round").iterrows():
            round_no += 1
            country = str(r["Country"]).strip() if pd.notna(r.get("Country")) else None
            subdiv = str(r["Subdivision"]).strip() if (pd.notna(r.get("Subdivision")) and str(r.get("Subdivision")).strip()) else None
            city = str(r["City"]).strip() if (pd.notna(r.get("City")) and str(r.get("City")).strip()) else None
            yr = r.get("Year")
            year_s = str(int(yr)) if pd.notna(yr) else None
            decade_s = (str(int(yr // 10) * 10) + "s") if pd.notna(yr) else None
            isoc = iso.get(country, "Unknown") if country else "Unknown"
            region = reg.get(isoc, "Unknown")
            continent = con.get(isoc, "Unknown")

            mg, mt = r.get("Michael Geography Score"), r.get("Michael Time Score")
            sg, stm = r.get("Sarah Geography Score"), r.get("Sarah Time Score")
            has = all(pd.notna(x) for x in (mg, mt, sg, stm))
            m_geo, s_geo = (float(mg), float(sg)) if has else (None, None)
            m_time, s_time = (float(mt), float(stm)) if has else (None, None)
            m_dist_raw, s_dist_raw = r.get("Michael Geography Distance"), r.get("Sarah Geography Distance")
            m_dist = float(m_dist_raw) if pd.notna(m_dist_raw) else None
            s_dist = float(s_dist_raw) if pd.notna(s_dist_raw) else None
            m_yr_guess_raw, s_yr_guess_raw = r.get("Michael Time Guessed"), r.get("Sarah Time Guessed")
            m_year_guess = int(m_yr_guess_raw) if pd.notna(m_yr_guess_raw) else None
            s_year_guess = int(s_yr_guess_raw) if pd.notna(s_yr_guess_raw) else None
            actual_year = int(yr) if pd.notna(yr) else None
            c_dist_raw = r.get("Community Geography Distance")
            c_dist = float(c_dist_raw) if pd.notna(c_dist_raw) else None
            c_yrs_off_raw = r.get("Community Time Distance")
            c_yrs_off = float(c_yrs_off_raw) if pd.notna(c_yrs_off_raw) else None
            c_round_raw = r.get("Community Round Score")
            c_round = float(c_round_raw) if pd.notna(c_round_raw) else None
            c_geo_est, c_time_est = community_geo_time_est(c_dist, c_yrs_off, c_round, dt,
                                                                (r.get("Community Geography Score"), r.get("Community Time Score")))
            m_round = m_geo + m_time if has else None
            s_round = s_geo + s_time if has else None
            estimated = has and bool(
                r.get("Michael Geography Score _est") or r.get("Michael Time Score _est")
                or r.get("Sarah Geography Score _est") or r.get("Sarah Time Score _est"))

            dim_value = {
                "continent": continent if continent != "Unknown" else None,
                "region": region if region != "Unknown" else None,
                "country": country if (country and country != "Unknown") else None,
                "subdivision": f"{subdiv} | {country}" if (subdiv and country) else None,
                "city": f"{city} | {subdiv or ''} | {country}" if (city and country) else None,
                "year": year_s,
                "decade": decade_s,
            }
            dim_display = {
                "continent": continent if continent != "Unknown" else "—",
                "region": region if region != "Unknown" else "—",
                "country": country or "—",
                "subdivision": subdiv or "—",
                "city": city or "—",
                "year": year_s or "—",
                "decade": decade_s or "—",
            }

            # sub-item counters feeding the milestone "Top ___" breakdown, updated
            # before the milestone check below so this round's own location
            # counts toward the breakdown that fires on it (only for rounds with
            # scores, matching what actually counts toward appearances/milestones)
            if has:
                if continent != "Unknown" and region != "Unknown":
                    bump(cont_regions, continent, region)
                if region != "Unknown" and country and country != "Unknown":
                    bump(reg_countries, region, country)
                if country and country != "Unknown":
                    if subdiv:
                        bump(country_subdivs, country, subdiv)
                    if city:
                        bump(country_cities, country, city)
                if dim_value["subdivision"] and city:
                    bump(subdiv_cities, dim_value["subdivision"], city)
                if decade_s and year_s:
                    bump(dec_years, decade_s, year_s)

            # per-dimension round-level facts (computed once per round, not per metric)
            dim_meta = {}
            round_milestones = []
            for k in DIMS:
                v = dim_value[k]
                if v is None or not has:
                    dim_meta[k] = {"tracked": False}
                    continue
                prev_round = last_round[k].get(v)
                is_new = prev_round is None
                gap = 0 if is_new else (round_no - prev_round)
                appearances[k][v] = appearances[k].get(v, 0) + 1
                last_round[k][v] = round_no
                ms_count = appearances[k][v]
                dim_meta[k] = {
                    "tracked": True, "is_new": is_new, "gap": gap,
                    "appearances": ms_count,
                    "is_rare": (not is_new) and gap >= RARE_GAP,
                    "is_milestone": is_milestone(ms_count),
                }
                if dim_meta[k]["is_milestone"] and k in MILESTONE_BREAKDOWN_DIMS:
                    breakdown = None
                    if k == "continent":
                        breakdown = top_breakdown(cont_regions.get(continent), ms_count, "Top Regions")
                    elif k == "region":
                        breakdown = top_breakdown(reg_countries.get(region), ms_count, "Top Countries")
                    elif k == "country":
                        breakdown = (top_breakdown(country_subdivs.get(country), ms_count, "Top Subdivisions")
                                     or top_breakdown(country_cities.get(country), ms_count, "Top Cities"))
                    elif k == "subdivision":
                        breakdown = top_breakdown(subdiv_cities.get(v), ms_count, "Top Cities")
                    elif k == "decade":
                        breakdown = top_breakdown(dec_years.get(decade_s), ms_count, "Top Years")
                    round_milestones.append({
                        "key": k, "label": LABELS[k], "value": dim_display[k],
                        "count": ms_count, "breakdown": breakdown,
                    })

            metric_add = {"total": (m_round, s_round), "geo": (m_geo, s_geo), "time": (m_time, s_time)}
            metric_rows = []
            for mtr in METRICS:
                add_m, add_s = metric_add[mtr]
                dim_rows = []
                for k in DIMS:
                    v = dim_value[k]
                    dm = dim_meta[k]
                    row = {"key": k, "label": LABELS[k], "value": dim_display[k], "tracked": False}
                    if dm["tracked"]:
                        st = state[mtr][k]
                        prev = st.get(v)
                        pm, ps = (prev["m"], prev["s"]) if prev else (0.0, 0.0)
                        prev_leader = leader(pm - ps)
                        nm, ns = pm + add_m, ps + add_s
                        st[v] = {"m": nm, "s": ns}
                        new_leader = leader(nm - ns)
                        did_flip = (not dm["is_new"]) and new_leader != prev_leader
                        # "Missed flip": the leader ended this round ahead, but scored
                        # weakly enough that the trailing player, had they posted the
                        # maximum possible score, would have taken the lead — and didn't.
                        missed_flip = False
                        if (not did_flip) and (not dm["is_new"]) and new_leader != "Tie":
                            cap = MAX_SCORE[mtr]
                            if new_leader == "Michael":
                                missed_flip = (ps + cap) > nm
                            else:
                                missed_flip = (pm + cap) > ns
                        row.update({
                            "tracked": True,
                            "is_new": dm["is_new"],
                            "did_flip": did_flip,
                            "missed_flip": missed_flip,
                            "is_rare": dm["is_rare"],
                            "is_milestone": dm["is_milestone"],
                            "gap": dm["gap"],
                            "appearances": dm["appearances"],
                            "leader": new_leader,
                            "margin": abs(nm - ns),
                            "prev_leader": prev_leader,
                            "prev_margin": abs(pm - ps),
                        })
                    dim_rows.append(row)
                metric_rows.append({
                    "metric": mtr,
                    "label": METRIC_LABEL[mtr],
                    "swing": (add_m - add_s) if has else None,
                    "dims": dim_rows,
                })

            rn = r.get("Timeguessr Round")
            rounds.append({
                "round": int(rn) if pd.notna(rn) else len(rounds) + 1,
                "city": str(r["City"]).strip() if pd.notna(r.get("City")) else "—",
                "subdivision": subdiv or "",
                "country": country or "",
                "year": year_s or "",
                "m_round": m_round,
                "s_round": s_round,
                "m_geo": m_geo, "s_geo": s_geo,
                "m_time": m_time, "s_time": s_time,
                "m_dist": m_dist, "s_dist": s_dist,
                "m_year_guess": m_year_guess, "s_year_guess": s_year_guess, "actual_year": actual_year,
                "c_dist": c_dist, "c_yrs_off": c_yrs_off,
                "c_round": c_round, "c_geo_est": c_geo_est, "c_time_est": c_time_est,
                "estimated": estimated,
                "metric_rows": metric_rows,
                "milestones": round_milestones,
            })
        out[pd.Timestamp(dt)] = rounds
    return out

def get_ordinal(n):
    if 11 <= (n % 100) <= 13: suffix = 'th'
    else: suffix = {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')
    return f"{n}{suffix}"

def leader_color(l): return PLAYER_COLORS["Michael"] if l == "Michael" else (PLAYER_COLORS["Sarah"] if l == "Sarah" else "#999")

def render_stop_badge(player, tip):
    """A "streak ended" badge, colored by whose streak it was — an inline SVG
    octagon rather than the 🛑 emoji, since emoji glyphs render in their own
    fixed color and ignore CSS `color` entirely, which an emoji can't do."""
    color = leader_color(player)
    return (f'<span class="fc-section-badge" style="color:{color};" title="{tip}">'
            f'<svg viewBox="0 0 24 24" width="19" height="19">'
            f'<path fill="currentColor" d="M8.5 2h7L21 7.5v9L15.5 22h-7L3 16.5v-9L8.5 2z"/>'
            f'<rect x="11" y="6.5" width="2" height="7" rx="1" fill="white"/>'
            f'<circle cx="12" cy="16.5" r="1.25" fill="white"/></svg></span>')

def new_pb_badge_html(cur, prev_block):
    """The "New Personal Best" badge every streak/run block shows the first
    time a length is ever reached (times_reached == 1) — also says what the
    old record was, when it spanned, and by how much it just got beaten,
    when there was a previous record to beat (prev_block is None for the
    very first streak of its kind, nothing to compare against yet)."""
    if not prev_block:
        sub = ""
    else:
        prev_best = prev_block['len']
        start, end = prev_block.get('start_date'), prev_block.get('date')
        span = ""
        if pd.notna(start) and pd.notna(end):
            s_str = start.strftime('%b %d, %Y').replace(' 0', ' ')
            if start == end:
                span = f" &middot; {s_str}"
            else:
                e_str = end.strftime('%b %d, %Y').replace(' 0', ' ')
                span = f" &middot; {s_str} &ndash; {e_str}"
        sub = f'<div class="ws-badge-sub">Old record was <b>{prev_best}</b>{span} &middot; beaten by <b>+{cur - prev_best}</b></div>'
    return f'<div class="ws-badge-row"><span class="ws-badge ws-badge-record">\U0001f3c5 New Personal Best</span>{sub}</div>'

def render_rolling_headline(df, window=5):
    """The rolling average's lead, front and center at the top of the Rolling
    Avg card (same spot/style as the Wins card's win headline), with a small
    note below it: yesterday -> today and the swing, plus the exact next-game
    margin that would flip it. Returns (headline_html, flip_badge_html) — the
    badge flags a lead change today and sits next to the streak title, like
    the Win Streak's streak-ended badge."""
    if len(df) < window: return "", ""
    roll = df["Score Diff"].rolling(window=window).mean()
    r = roll.iloc[-1]
    if pd.isna(r): return "", ""

    leader = get_leader_state(r)
    color = leader_color(leader)
    prev_r = roll.iloc[-2] if len(roll) >= 2 else float("nan")

    flip_badge_html = ""
    if pd.notna(prev_r):
        prev_leader = get_leader_state(prev_r)
        if prev_leader != leader:
            run_len = 0
            for v in roll.iloc[-2::-1]:
                if pd.isna(v) or get_leader_state(v) != prev_leader: break
                run_len += 1
            unit = "day" if run_len == 1 else "days"
            if prev_leader == "Tie":
                flip_text = f"broke a {run_len}-{unit} tie"
            elif leader == "Tie":
                flip_text = f"ended {prev_leader}&#39;s {run_len}-{unit} run — now tied"
            else:
                flip_text = f"ended {prev_leader}&#39;s {run_len}-{unit} run"
            flip_badge_html = f'<span class="fc-section-badge fc-badge-emoji" title="Flipped · {flip_text}">🔄</span>'

    if leader == "Tie":
        return '<div class="wm-win-size" style="color:#999;">Tied</div>', flip_badge_html

    headline = f'<div class="wm-win-size"><span style="color:{color};">{leader}</span> leads by <b>{abs(r):,.0f}</b></div>'

    notes = []
    if pd.notna(prev_r):
        shift = r - prev_r
        sign = "+" if shift > 0 else ("-" if shift < 0 else "")
        notes.append(f'{abs(prev_r):,.0f} &rarr; {abs(r):,.0f} ({sign}{abs(shift):,.0f} today)')
    # The exact next-single-game margin that would flip the average — usually
    # an outright win by the trailing player, but if the games left in the
    # window are lopsided enough, even a smaller loss for the leader does it.
    b = -df.tail(window - 1)["Score Diff"].sum()
    opponent = "Sarah" if leader == "Michael" else "Michael"
    needs_win = (leader == "Michael" and b < 0) or (leader == "Sarah" and b > 0)
    notes.append(f'{opponent} win of {abs(b):,.0f}+ flips it' if needs_win else f'{opponent} loss of under {abs(b):,.0f} flips it')
    note_html = f'<div class="wm-record-note" style="text-align:center; margin:-8px 12px 8px 12px;">{" &middot; ".join(notes)}</div>'
    return headline + note_html, flip_badge_html

def render_rolling_avg_run_block(df, window, label):
    """The Win Streak block's exact treatment (flame + big count + player,
    then Nth-time/last-hit/PB/extended-vs-ended stats), applied to "how many
    days running has this player held the lead in the N-game rolling
    average" instead of "how many games running has this player won" — the
    same days_controlled figure the momentum box shows as a small stat, but
    with its own history (PB, how many times reached, when last reached)."""
    if len(df) < window: return ""
    roll = df["Score Diff"].rolling(window=window).mean()
    dates = df["Date"]

    ms, sw, cs = {"Michael": 0, "Sarah": 0}, None, 0
    completed_blocks, prev_date = {"Michael": [], "Sarah": []}, None
    start_date = None
    for i in range(len(df)):
        r = roll.iloc[i]
        if pd.isna(r): continue
        date = dates.iloc[i]
        w = get_leader_state(r)
        # A tie breaks an active streak rather than being skipped over —
        # same convention as the Win Streak block.
        if w == sw and w != "Tie": cs += 1
        else:
            if sw and sw != "Tie" and cs > 0:
                completed_blocks[sw].append({'len': cs, 'date': prev_date, 'start_date': start_date})
            sw, cs = w, (1 if w != "Tie" else 0)
            start_date = date if w != "Tie" else None
        if w != "Tie" and cs > ms[w]: ms[w] = cs
        prev_date = date

    if not sw or sw == "Tie" or cs <= 0: return ""

    color = PLAYER_COLORS["Michael"] if sw == "Michael" else PLAYER_COLORS["Sarah"]
    rec = ms[sw]
    past_blocks = [b for b in completed_blocks[sw] if b['len'] >= cs]
    times_reached = len(past_blocks) + 1
    last_block = past_blocks[-1] if past_blocks else None

    head = (f'<div class="ws-main"><span class="ws-flame">\U0001f525</span>'
            f'<span class="ws-count" style="color:{color};">{cs}</span>'
            f'<div class="ws-player-block"><span class="ws-player-name" style="color:{color};">{sw}</span>'
            f'<span class="ws-player-label">{label} Streak</span></div></div>')

    if times_reached == 1:
        # rec (ms[sw]) already equals cs by this point — it's updated live as
        # the current run grows — so the true previous best is the longest
        # completed block, excluding this still-active run.
        prev_block = max(completed_blocks[sw], key=lambda b: b['len'], default=None)
        body = new_pb_badge_html(cs, prev_block)
    else:
        nth_html = f'<div class="ws-stat"><div class="ws-stat-val">{get_ordinal(times_reached)}</div><div class="ws-stat-lbl">Time</div></div>'
        last_html = '<div class="ws-stat"><div class="ws-stat-val">&mdash;</div><div class="ws-stat-lbl">Last Hit</div></div>'
        if last_block is not None and pd.notna(last_block['date']) and prev_date is not None:
            days_ago = (prev_date - last_block['date']).days
            since_val = "1d" if days_ago == 1 else f"{days_ago}d"
            date_str = last_block['date'].strftime('%b %d, %Y').replace(' 0', ' ')
            last_html = (f'<div class="ws-stat"><div class="ws-stat-val">{since_val}</div>'
                         f'<div class="ws-stat-sub">{date_str}</div><div class="ws-stat-lbl">Last Hit</div></div>')
        # Reaching this branch (times_reached > 1) means an earlier run
        # already got this far, so cs can equal rec here but never exceed
        # it — always a tie of the existing record, never a new one.
        if cs >= rec:
            pb_html = '<div class="ws-stat"><div class="ws-stat-val" style="color:#d35400;">Tied!</div><div class="ws-stat-lbl">Record Tied</div></div>'
        else:
            pb_html = f'<div class="ws-stat"><div class="ws-stat-val">+{rec - cs}</div><div class="ws-stat-sub">PB is {rec}</div><div class="ws-stat-lbl">To Tie</div></div>'
        end_count = sum(1 for b in past_blocks if b['len'] == cs)
        ext_count = len(past_blocks) - end_count
        ext_html = (f'<div class="ws-stat"><div class="ws-stat-val">'
                    f'<span style="color:#27ae60;">{ext_count}</span><span class="ws-stat-sep">:</span>'
                    f'<span style="color:#c0392b;">{end_count}</span></div>'
                    f'<div class="ws-stat-lbl">Extended : Ended</div></div>')
        body = f'<div class="ws-stats-grid">{nth_html}{last_html}{pb_html}{ext_html}</div>'

    return f'<div class="fc-run-block"><div class="ws-block">{head}{body}</div></div>'

def compute_rolling_margin_stats(df, window):
    """Win-percentile-style stats for the rolling average's lead: today's
    |rolling avg of Score Diff| ranked against every earlier reading of that
    same window (All), and against only the readings led by the same player.
    Reuses compute_win_margin_stats on a frame whose "Score Diff" is the
    rolling average itself."""
    roll = df.sort_values("Date")["Score Diff"].rolling(window=window).mean()
    pop = pd.DataFrame({"Date": df.sort_values("Date")["Date"].values, "Score Diff": roll.values}).dropna(subset=["Score Diff"])
    if pop.empty: return None
    return compute_win_margin_stats(pop, pop["Date"].iloc[-1])

def render_rolling_margin_block(stats):
    """Rolling Avg Margin Percentile block (All + leader bar), mirroring the
    Wins card's Win Percentile block."""
    if not stats: return ""
    leader = stats["winner"]
    lbl = "M" if leader == "Michael" else ("S" if leader == "Sarah" else None)
    color = PLAYER_COLORS["Michael"] if leader == "Michael" else (PLAYER_COLORS["Sarah"] if leader == "Sarah" else "#999")
    rows = _pct_bar_row("All", "#6c757d", stats["pct_all"], stats["record_all"], "largest", "tightest", "lead")
    if lbl:
        rows += _pct_bar_row(lbl, color, stats["pct_winner"], stats["record_winner"], "largest", "tightest", "lead")
    if not rows: return ""
    return f'<div class="hbar-group wm-group"><div class="bar-section-title">Margin Percentile</div>{rows}</div>'

def compute_rolling_score_stats(df, cat, window=5):
    """Each player's rolling-average score (over `window` games) as of the
    last row of df, with the same percentile treatment as the Score card —
    ranked against every earlier reading of their own rolling average, and
    against both players' readings combined. Returns None until a full
    window exists."""
    d = df.sort_values("Date").reset_index(drop=True)
    cols = [f"Michael {cat}", f"Sarah {cat}"]
    if any(c not in d.columns for c in cols): return None
    rolled = d[["Date"]].copy()
    for c in cols:
        rolled[c] = d[c].rolling(window=window).mean()
    rolled = rolled.dropna(subset=cols, how="all")
    rolled = rolled[rolled[cols].notna().any(axis=1)]
    if rolled.empty: return None
    return compute_score_percentile_stats(rolled, rolled["Date"].iloc[-1], cat)

def get_full_category_forecast(df, cat):
    if len(df) < 5: return None
    rs_stats = compute_rolling_score_stats(df, cat, 5)
    rs_html = render_score_headline(rs_stats) + render_score_percentile_block(rs_stats, "Rolling Score Percentile", "avg") if rs_stats else ""
    mom_headline_html, mom_flip_badge_html = render_rolling_headline(df, 5)
    mom_run_html = render_rolling_avg_run_block(df, 5, "Rolling Win Margin")
    rm_html = render_rolling_margin_block(compute_rolling_margin_stats(df, 5))

    n_rows = len(df)
    ms, sw, cs = {"Michael": 0, "Sarah": 0}, None, 0
    completed_blocks, prev_date = {"Michael": [], "Sarah": []}, None
    broken_today = None
    start_date = None
    for game_num, (_, r) in enumerate(df.iterrows(), start=1):
        d, date = r["Score Diff"], r["Date"]
        w = "Michael" if d > 0 else ("Sarah" if d < 0 else "Tie")
        # A tie is not a win for either side, so it breaks an active streak
        # instead of being skipped over (which let a streak survive across it).
        if w == sw and w != "Tie": cs += 1
        else:
            if sw and sw != "Tie" and cs > 0:
                completed_blocks[sw].append({'len': cs, 'end_game': game_num - 1, 'date': prev_date, 'start_date': start_date})
                # Only flag it if this break happened on the most recent
                # game — i.e. today's result is what ended yesterday's streak.
                if game_num == n_rows: broken_today = {"player": sw, "len": cs}
            sw, cs = w, (1 if w != "Tie" else 0)
            start_date = date if w != "Tie" else None
        if w != "Tie" and cs > ms[w]: ms[w] = cs
        prev_date = date

    # A just-ended streak is flagged as a small badge next to the "Win
    # Streak" section title (tooltip only) rather than a bubble in the body,
    # so it never adds height to the card — keeps the Total/Geo/Time cards
    # in a row lined up regardless of whether one of them happens to have a
    # streak end today.
    vs_broken_badge_html = ""
    if broken_today:
        bp, blen = broken_today["player"], broken_today["len"]
        # completed_blocks[bp] already includes this break (appended above),
        # so a plain count of same-length endings gives the "Nth time" directly.
        times_ended = sum(1 for b in completed_blocks[bp] if b['len'] == blen)
        tip = f"{bp}&#39;s {blen}-game win streak ended · {get_ordinal(times_ended)} time"
        vs_broken_badge_html = render_stop_badge(bp, tip)

    vs_sh = ""
    if sw and sw != "Tie" and cs > 0:
        rec = ms[sw]
        color = PLAYER_COLORS["Michael"] if sw == "Michael" else PLAYER_COLORS["Sarah"]
        # Past blocks at least as long as the current streak — every one of
        # them passed through this same length on the way up, so counting
        # them (plus the current run) gives "how many times has this streak
        # length been reached", matching the daily news feed's wording.
        past_blocks = [b for b in completed_blocks[sw] if b['len'] >= cs]
        times_reached = len(past_blocks) + 1
        last_block = past_blocks[-1] if past_blocks else None
        # Reaching this branch at all (times_reached > 1) means some earlier
        # completed run already got this far, so cs can equal rec here but
        # never exceed it — a genuinely new max always has times_reached == 1
        # and takes the "New Personal Best" branch above instead. So this is
        # always a tie of the existing record, never a new one.
        is_tied_record = cs == rec

        head = (f'<div class="ws-main"><span class="ws-flame">\U0001f525</span>'
                f'<span class="ws-count" style="color:{color};">{cs}</span>'
                f'<div class="ws-player-block"><span class="ws-player-name" style="color:{color};">{sw}</span>'
                f'<span class="ws-player-label">Win Streak</span></div></div>')

        if times_reached == 1:
            # Never reached this length before, so it's a new PB outright.
            prev_block = max(completed_blocks[sw], key=lambda b: b['len'], default=None)
            body = new_pb_badge_html(cs, prev_block)
        else:
            nth_html = f'<div class="ws-stat"><div class="ws-stat-val">{get_ordinal(times_reached)}</div><div class="ws-stat-lbl">Time</div></div>'
            last_html = '<div class="ws-stat"><div class="ws-stat-val">&mdash;</div><div class="ws-stat-lbl">Last Hit</div></div>'
            if last_block is not None and pd.notna(last_block['date']):
                days_ago = (date - last_block['date']).days
                since_val = "1d" if days_ago == 1 else f"{days_ago}d"
                date_str = last_block['date'].strftime('%b %d, %Y').replace(' 0', ' ')
                last_html = (f'<div class="ws-stat"><div class="ws-stat-val">{since_val}</div>'
                             f'<div class="ws-stat-sub">{date_str}</div><div class="ws-stat-lbl">Last Hit</div></div>')
            if is_tied_record:
                pb_html = '<div class="ws-stat"><div class="ws-stat-val" style="color:#d35400;">Tied!</div><div class="ws-stat-lbl">Record Tied</div></div>'
            else:
                pb_html = f'<div class="ws-stat"><div class="ws-stat-val">+{rec - cs}</div><div class="ws-stat-sub">PB is {rec}</div><div class="ws-stat-lbl">To Tie</div></div>'
            # Of the past times this length was reached, how many kept going
            # past it (extended) vs stopped right there (ended) — the
            # historical odds of surviving past the current point.
            end_count = sum(1 for b in past_blocks if b['len'] == cs)
            ext_count = len(past_blocks) - end_count
            ext_html = (f'<div class="ws-stat"><div class="ws-stat-val">'
                        f'<span style="color:#27ae60;">{ext_count}</span><span class="ws-stat-sep">:</span>'
                        f'<span style="color:#c0392b;">{end_count}</span></div>'
                        f'<div class="ws-stat-lbl">Extended : Ended</div></div>')
            body = f'<div class="ws-stats-grid">{nth_html}{last_html}{pb_html}{ext_html}</div>'

        vs_sh += f'<div class="ws-block">{head}{body}</div>'

    cth = {
        "Total Score": [{"id": ">42.5k", "label": ">42.5k", "check": lambda s: s > 42500}, {"id": "<42.5k", "label": "<42.5k", "check": lambda s: s < 42500}],
        "Time Score": [{"id": ">20k", "label": ">20k", "check": lambda s: s > 20000}, {"id": "<20k", "label": "<20k", "check": lambda s: s < 20000}],
        "Geography Score": [{"id": ">22.5k", "label": ">22.5k", "check": lambda s: s > 22500}, {"id": "<22.5k", "label": "<22.5k", "check": lambda s: s < 22500}]
    }
    
    if cat in cth:
        th = cth[cat]
        cmax = {p: {t['id']: 0 for t in th} for p in ["Michael", "Sarah"]}
        crun = {p: {t['id']: 0 for t in th} for p in ["Michael", "Sarah"]}
        # Completed runs per player/threshold, mirroring the Win Streak
        # block's completed_blocks — needed to say "Nth time" and "Last Hit"
        # for whichever run is still active, not just its current length.
        completed = {p: {t['id']: [] for t in th} for p in ["Michael", "Sarah"]}
        run_start = {p: {t['id']: None for t in th} for p in ["Michael", "Sarah"]}
        # A run that ends on the most recent game gets flagged, same as the
        # Win Streak block's broken_today bubble.
        broken_today = {}
        last_date = df["Date"].iloc[-1] if len(df) else None
        prev_date = None
        for _, r in df.iterrows():
            date = r["Date"]
            for p in ["Michael", "Sarah"]:
                col_name = f"{p} {cat}"
                if col_name not in df.columns: continue
                sc = r[col_name]
                for t in th:
                    tid = t['id']
                    if t['check'](sc):
                        if crun[p][tid] == 0: run_start[p][tid] = date
                        crun[p][tid] += 1
                    else:
                        if crun[p][tid] > 0:
                            blen = crun[p][tid]
                            completed[p][tid].append({'len': blen, 'date': prev_date, 'start_date': run_start[p][tid]})
                            if blen > cmax[p][tid]: cmax[p][tid] = blen
                            if last_date is not None and date == last_date:
                                times_ended = sum(1 for b in completed[p][tid] if b['len'] == blen)
                                broken_today[(p, tid)] = {'len': blen, 'times_ended': times_ended}
                        crun[p][tid] = 0
            prev_date = date

        acts = []
        # Same header-badge treatment as the Win Streak block above — a run
        # ending today never adds height to the card.
        self_broken_badges = []
        for p in ["Michael", "Sarah"]:
            color = PLAYER_COLORS["Michael"] if p == "Michael" else PLAYER_COLORS["Sarah"]
            for t in th:
                tid = t['id']
                cur, rec = crun[p][tid], cmax[p][tid]
                broken = broken_today.get((p, tid))
                if broken:
                    blen, times_ended = broken['len'], broken['times_ended']
                    tip = f"{p}&#39;s {blen}-game {t['label']} streak ended · {get_ordinal(times_ended)} time"
                    self_broken_badges.append(render_stop_badge(p, tip))
                if cur <= 0: continue
                tcolor = "#e67e22" if ">" in tid else "#3498db"

                blocks = completed[p][tid]
                past_blocks = [b for b in blocks if b['len'] >= cur]
                times_reached = len(past_blocks) + 1
                last_block = past_blocks[-1] if past_blocks else None

                head = (f'<div class="ws-main"><span class="ws-flame">\U0001f525</span>'
                        f'<span class="ws-count" style="color:{tcolor};">{cur}</span>'
                        f'<div class="ws-player-block"><span class="ws-player-name" style="color:{color};">{p}</span>'
                        f'<span class="ws-player-label">{t["label"]} Streak</span></div></div>')

                if times_reached == 1:
                    # Never run this long at this threshold before — an
                    # outright new best.
                    prev_block = max(blocks, key=lambda b: b['len'], default=None)
                    body = new_pb_badge_html(cur, prev_block)
                else:
                    nth_html = f'<div class="ws-stat"><div class="ws-stat-val">{get_ordinal(times_reached)}</div><div class="ws-stat-lbl">Time</div></div>'
                    last_html = '<div class="ws-stat"><div class="ws-stat-val">&mdash;</div><div class="ws-stat-lbl">Last Hit</div></div>'
                    if last_block is not None and pd.notna(last_block['date']) and last_date is not None:
                        days_ago = (last_date - last_block['date']).days
                        since_val = "1d" if days_ago == 1 else f"{days_ago}d"
                        date_str = last_block['date'].strftime('%b %d, %Y').replace(' 0', ' ')
                        last_html = (f'<div class="ws-stat"><div class="ws-stat-val">{since_val}</div>'
                                     f'<div class="ws-stat-sub">{date_str}</div><div class="ws-stat-lbl">Last Hit</div></div>')
                    # As in the Win Streak block: reaching this branch means
                    # an earlier run already got this far, so cur can equal
                    # rec here but never exceed it — that's always a tie, not
                    # a new record (a genuine new max takes the "New Personal
                    # Best" branch above via times_reached == 1).
                    if cur >= rec:
                        pb_html = '<div class="ws-stat"><div class="ws-stat-val" style="color:#d35400;">Tied!</div><div class="ws-stat-lbl">Record Tied</div></div>'
                    else:
                        pb_html = f'<div class="ws-stat"><div class="ws-stat-val">+{rec - cur}</div><div class="ws-stat-sub">PB is {rec}</div><div class="ws-stat-lbl">To Tie</div></div>'
                    # Of the past times this length was reached, how many kept
                    # going past it (extended) vs stopped right there (ended).
                    end_count = sum(1 for b in past_blocks if b['len'] == cur)
                    ext_count = len(past_blocks) - end_count
                    ext_html = (f'<div class="ws-stat"><div class="ws-stat-val">'
                                f'<span style="color:#27ae60;">{ext_count}</span><span class="ws-stat-sep">:</span>'
                                f'<span style="color:#c0392b;">{end_count}</span></div>'
                                f'<div class="ws-stat-lbl">Extended : Ended</div></div>')
                    body = f'<div class="ws-stats-grid">{nth_html}{last_html}{pb_html}{ext_html}</div>'

                acts.append(f'<div class="fc-run-block"><div class="ws-block">{head}{body}</div></div>')
        self_sh = "".join(acts)
        self_broken_badges_html = "".join(self_broken_badges)
    else:
        self_sh = ""
        self_broken_badges_html = ""
    return {"category": cat, "rm_html": rm_html, "rs_html": rs_html, "mom_headline_html": mom_headline_html,
            "mom_flip_badge_html": mom_flip_badge_html, "mom_run_html": mom_run_html,
            "vs_streak_html": vs_sh, "self_streak_html": self_sh,
            "vs_broken_badge_html": vs_broken_badge_html, "self_broken_badges_html": self_broken_badges_html}

FORECAST_ICONS = {"Total Score": "🏆", "Time Score": "⏱️", "Geography Score": "🌍"}
FORECAST_BORDERS = {"Total Score": "fc-cat-total", "Time Score": "fc-cat-time", "Geography Score": "fc-cat-geo"}
FORECAST_PREFIX = {"Total Score": "Total", "Time Score": "Time", "Geography Score": "Geography"}
FORECAST_ORDER = ["Total Score", "Geography Score", "Time Score"]

def render_forecast_section(fs_list, win_margin_by_cat=None, score_pct_by_cat=None, bars_by_cat=None):
    empty = '<div style="font-size:11px; color:#999; font-style:italic;">{}</div>'
    win_margin_by_cat = win_margin_by_cat or {}
    score_pct_by_cat = score_pct_by_cat or {}
    bars_by_cat = bars_by_cat or {}

    by_cat = {f['category']: f for f in fs_list if f}
    wins_cards, momentum_cards, score_cards, rolling_score_cards = [], [], [], []
    for cat in FORECAST_ORDER:
        f = by_cat.get(cat)
        if not f: continue
        ic, bc, px = FORECAST_ICONS.get(cat, "📊"), FORECAST_BORDERS.get(cat, ""), FORECAST_PREFIX.get(cat, cat)
        # Wins: the size of the win front and center, then the Win Percentile
        # block, then the active win streak — all in one card now.
        # A streak ending today is flagged as a badge sitting right next to
        # the "Win Streak" title — in line with the section it's about,
        # instead of the card header — and never adds height, so it can't
        # knock the Total/Geo/Time cards out of alignment.
        wm_headline_html = render_win_headline(win_margin_by_cat.get(cat))
        wm_html = render_win_margin_block(win_margin_by_cat.get(cat))
        vs_badges = f'<div class="fc-section-badges">{f["vs_broken_badge_html"]}</div>' if f["vs_broken_badge_html"] else ""
        vs_title_row = f'<div class="fc-section-title-row"><span class="fc-streaks-title">Win Streak</span>{vs_badges}</div>'
        wins_cards.append(f"""<div class="forecast-card score-card {bc}"><div class="fc-header score-card-header"><span class="fc-icon">{ic}</span><span class="fc-title">{px} Wins</span></div>{wm_headline_html}{wm_html}<div class="fc-streaks">{vs_title_row}{f['vs_streak_html'] or empty.format('No active streak.')}</div></div>""")
        # Rolling Win Margin (5-game): laid out like the Wins card — the lead
        # front and center, its margin percentile, then the lead's streak
        # with a lead-flip badge next to the streak title.
        mom_badges = f'<div class="fc-section-badges">{f["mom_flip_badge_html"]}</div>' if f["mom_flip_badge_html"] else ""
        mom_title_row = f'<div class="fc-section-title-row"><span class="fc-streaks-title">Rolling Win Margin Streak</span>{mom_badges}</div>'
        rolling_score_cards.append(f"""<div class="forecast-card score-card {bc}"><div class="fc-header score-card-header"><span class="fc-icon">{ic}</span><span class="fc-title">{px} Rolling Score</span></div>{f['rs_html']}</div>""")
        momentum_cards.append(f"""<div class="forecast-card score-card {bc}"><div class="fc-header score-card-header"><span class="fc-icon">{ic}</span><span class="fc-title">{px} Rolling Win Margin</span></div>{f['mom_headline_html']}{f['rm_html']}<div class="fc-streaks">{mom_title_row}{f['mom_run_html'] or empty.format('No active streak.')}</div></div>""")
        # Score: Michael's/Sarah's actual scores front and center (same spot
        # as the Wins card's win headline), then the per-round M/S/C
        # comparison bars, then each player's own score percentile against
        # their own history — all in one card now, no separate "leader"
        # outline on any of it.
        sh_html = render_score_headline(score_pct_by_cat.get(cat))
        rs_html = bars_by_cat.get(cat, "")
        sp_html = render_score_percentile_block(score_pct_by_cat.get(cat))
        score_cards.append(f"""<div class="forecast-card score-card {bc}"><div class="fc-header score-card-header"><span class="fc-icon">{ic}</span><span class="fc-title">{px} Score</span></div>{sh_html}{rs_html}{sp_html}</div>""")

    html = ('<div class="forecast-container">'
            f'<div class="forecast-row">{"".join(score_cards)}</div>'
            f'<div class="forecast-row">{"".join(rolling_score_cards)}</div>'
            f'<div class="forecast-row">{"".join(momentum_cards)}</div>'
            f'<div class="forecast-row">{"".join(wins_cards)}</div>'
            '</div>')
    return html

def render_round_strip(rounds, dom_id=None):
    """Top-of-edition table. Per round: a slim header row (dimension value +
    appearance count + Rare/New marker with rounds-since-last) sitting above 3
    score-type rows (Total, Geography, Time). Rounds ordered by number, then by
    score type. This is the whole "Round Recap" section — a single standalone
    card, not a card nested inside another card."""
    if not rounds or not any(dr.get("tracked")
                             for rd in rounds for mr in rd["metric_rows"] for dr in mr["dims"]):
        return ""
    pc_map = {"Michael": "p-michael", "Sarah": "p-sarah", "Tie": "p-tie"}
    dims0 = rounds[0]["metric_rows"][0]["dims"]

    def ordinal(n):
        suf = "th" if 11 <= (n % 100) <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
        return f"{n}{suf}"

    def dim_header(dr):
        if not dr.get("tracked"):
            return '<td class="rt-cell rt-dimhdr"><span class="rt-dh-val rb-na">&mdash;</span></td>'
        ac = dr.get("appearances", 0)
        box_cls, meta = "", f'<span class="rt-appc">{ordinal(ac)} appearance</span>'
        if dr.get("is_new"):
            box_cls = " rt-cell-new"
            meta += '<span class="rt-mk rt-mk-new">New</span>'
        elif dr.get("is_milestone"):
            box_cls = " rt-cell-milestone"
            meta += f'<span class="rt-mk rt-mk-milestone">Milestone</span>'
        elif dr.get("is_rare"):
            box_cls = " rt-cell-rare"
            meta += ('<span class="rt-mk rt-mk-rare">Rare</span>'
                     f'<span class="rt-gap">first in {dr.get("gap", 0)} rounds</span>')
        return (f'<td class="rt-cell rt-dimhdr{box_cls}">'
                f'<span class="rt-dh-val">{dr["value"]}</span>{meta}</td>')

    def metric_cell(dr):
        if not dr.get("tracked"):
            return '<td class="rt-cell"><span class="rt-state rb-na">&mdash;</span></td>'
        ld = dr["leader"]
        lead_txt = ('<span class="p-tie">Tied</span>' if ld == "Tie"
                    else f'<span class="{pc_map[ld]}">{ld} +{dr["margin"]:,.0f}</span>')
        tag, was, box_cls = "", "", ""
        # a flip on this score type overrules the value-level (New / Milestone / Rare)
        # tint; otherwise the whole column carries the New / Milestone / Rare colour
        if dr["did_flip"]:
            box_cls = " rt-cell-flip"
            pl, nl = dr["prev_leader"], ld
            oc = "TIE" if pl == "Tie" else pl[0]
            nc = "TIE" if nl == "Tie" else nl[0]
            dcls = "m" if nl == "Michael" else ("s" if nl == "Sarah" else "t")
            tag = (f'<span class="rb-tag rb-tag-flip">Flip</span>'
                   f'<span class="rt-dir rt-dir-{dcls}">{oc}&#10132;{nc}</span>')
            was = ('<span class="rb-was">was Tied</span>' if pl == "Tie"
                   else f'<span class="rb-was">was {pl} +{dr["prev_margin"]:,.0f}</span>')
        elif dr.get("is_new"):
            box_cls = " rt-cell-new"
        elif dr.get("is_milestone"):
            box_cls = " rt-cell-milestone"
        elif dr.get("is_rare"):
            box_cls = " rt-cell-rare"
        # "Missed flip": trailing player had a max-score path to the lead this round
        # and didn't take it. Badge-only — composes with any column tint.
        if dr.get("missed_flip") and not dr["did_flip"] and ld != "Tie":
            trailer = "Sarah" if ld == "Michael" else "Michael"
            tag += ('<span class="rb-tag rb-tag-missed">Missed Flip</span>'
                    f'<span class="rt-dir rt-dir-missed">{ld[0]}&#10132;{trailer[0]}</span>')
        return (f'<td class="rt-cell{box_cls}"><span class="rt-state">{lead_txt}{was}</span>{tag}</td>')

    def swing_badge(val):
        if val is None:
            return ""
        if abs(val) < 1:
            return '<span class="rt-type-swing">even</span>'
        w = "Michael" if val > 0 else "Sarah"
        return f'<span class="rt-type-swing rb-swing {pc_map[w]}">{w[0]} +{abs(val):,.0f}</span>'

    def score_row(lbl, m, s, prefix="", c=None, c_is_est=False):
        if m is None:
            return ""
        c_part = ""
        if c is not None:
            c_txt = f'&quot;{c:,.0f}&quot;' if c_is_est else f'{c:,.0f}'
            c_part = f'<span class="rb-dash">&ndash;</span><b class="p-community">{c_txt}</b>'
        return (f'<span class="rt-score-line"><span class="rt-score-lbl">{lbl}</span>{prefix}'
                f'<b class="p-michael">{m:,.0f}</b><span class="rb-dash">&ndash;</span>'
                f'<b class="p-sarah">{s:,.0f}</b>{c_part}</span>')

    def format_km(dist_m):
        if dist_m is None: return "&mdash;"
        return f"{dist_m / 1000.0:.2f} km"

    def dist_row(m_dist, s_dist, c_dist):
        if m_dist is None and s_dist is None:
            return ""
        c_part = f'<span class="rb-dash">&ndash;</span><b class="p-community">{format_km(c_dist)}</b>' if c_dist is not None else ""
        return (f'<span class="rt-score-line"><span class="rt-score-lbl">Dist</span>'
                f'<b class="p-michael">{format_km(m_dist)}</b><span class="rb-dash">&ndash;</span>'
                f'<b class="p-sarah">{format_km(s_dist)}</b>{c_part}</span>')

    def format_year_guess(guess, actual):
        if guess is None or actual is None: return "&mdash;"
        diff = guess - actual
        if diff == 0: return f"{guess} (exact)"
        return f"{guess} (+{diff})" if diff > 0 else f"{guess} (&minus;{abs(diff)})"

    def year_row(m_guess, s_guess, actual, c_yrs_off):
        if m_guess is None and s_guess is None:
            return ""
        c_part = f'<span class="rb-dash">&ndash;</span><b class="p-community">{c_yrs_off:.1f} yrs</b>' if c_yrs_off is not None else ""
        return (f'<span class="rt-score-line"><span class="rt-score-lbl">Year</span>'
                f'<b class="p-michael">{format_year_guess(m_guess, actual)}</b><span class="rb-dash">&ndash;</span>'
                f'<b class="p-sarah">{format_year_guess(s_guess, actual)}</b>{c_part}</span>')

    def milestone_breakdown_chip(bd):
        if not bd or not bd.get("top_items"):
            return ""
        parts = [f"{item} ({count})" for item, count in bd["top_items"]]
        if bd.get("other_count", 0) > 0:
            parts.append(f"Other ({bd['other_count']})")
        return f'<div class="rt-ms-chip"><b>{bd["label"]}:</b> {" &middot; ".join(parts)}</div>'

    def milestone_block(rd):
        mss = rd.get("milestones")
        if not mss:
            return ""
        rows = ""
        for ms in mss:
            rows += (f'<div class="rt-ms-row"><span class="rt-ms-icon">🎉</span>'
                     f'<span class="rt-ms-dim">{ms["label"]}</span>'
                     f'<span class="rt-ms-det">{ms["count"]} Games in {ms["value"]}</span>'
                     f'{milestone_breakdown_chip(ms.get("breakdown"))}</div>')
        return f'<div class="rt-extra rt-ms-block">{rows}</div>'

    body = ""
    for rd in rounds:
        loc = ", ".join([b for b in [rd["subdivision"], rd["country"]] if b]) or rd["city"]
        flag = get_flag_html(rd["country"]) if rd["country"] else ""
        yr = f" &middot; {rd['year']}" if rd["year"] else ""
        approx = '<span class="rb-approx" title="estimated from score tiers">~</span>' if rd.get("estimated") else ''
        if rd["m_round"] is not None:
            score = (score_row("Total", rd["m_round"], rd["s_round"], prefix=approx, c=rd.get("c_round"))
                     + score_row("Geo", rd["m_geo"], rd["s_geo"], c=rd.get("c_geo_est"), c_is_est=True)
                     + score_row("Time", rd["m_time"], rd["s_time"], c=rd.get("c_time_est"), c_is_est=True))
            extra = (dist_row(rd.get("m_dist"), rd.get("s_dist"), rd.get("c_dist"))
                     + year_row(rd.get("m_year_guess"), rd.get("s_year_guess"), rd.get("actual_year"), rd.get("c_yrs_off")))
            if extra:
                score += f'<div class="rt-extra">{extra}</div>'
            score += milestone_block(rd)
        else:
            score = '<span class="rb-score-na">no scores</span>'
        round_cell = (f'<td class="rt-round" rowspan="4">'
                      f'<span class="rt-loc">{flag}{loc}{yr}</span>{score}</td>')
        alt = " alt" if rd["round"] % 2 == 0 else ""

        vdims = rd["metric_rows"][0]["dims"]
        hdr_cells = "".join(dim_header(dr) for dr in vdims)
        body += (f'<tr class="rt-hdrrow{alt}">{round_cell}'
                 f'<td class="rt-type rt-type-hdr">Standing</td>{hdr_cells}</tr>')
        for mr in rd["metric_rows"]:
            cells = "".join(metric_cell(dr) for dr in mr["dims"])
            type_cell = (f'<td class="rt-type rt-type-{mr["metric"]}">'
                         f'<span class="rt-type-lbl">{mr["label"]}</span>{swing_badge(mr["swing"])}</td>')
            body += f'<tr class="rt-mrow{alt}">{type_cell}{cells}</tr>'

    head = "".join(f'<th>{dr["label"]}</th>' for dr in dims0)
    id_attr = f' id="{dom_id}"' if dom_id else ""
    return (f'<div class="round-strip"{id_attr}>'
            f'<div class="round-table-wrap"><table class="round-table">'
            f'<thead><tr><th class="rt-round">Round</th><th class="rt-type">Score</th>{head}</tr></thead>'
            f'<tbody>{body}</tbody></table></div></div>')

def render_daily_news(dt, round_list=None):
    day_id = f"day-{dt.strftime('%Y-%m-%d')}"
    return render_round_strip(round_list or [], dom_id=day_id)

@st.cache_data
def _compute_daily_feed_data(_raw_data: pd.DataFrame, mtime: float, system: str = "Real"):
    """The momentum/streak/record "news" feed is derived entirely
    from Timeguessr_Stats.csv (via `_raw_data`) — it doesn't depend on any
    widget state — but computing it means ~20 full-history passes (one
    iterrows() scan per generate_* call below, several per score type). Left
    uncached, that ran on *every* rerun of this page, i.e. on every keystroke
    or click anywhere on the page, which is what actually made the Daily page
    feel laggy while filling in a submission. Cached here keyed only on the
    stats file's mtime (the leading-underscore `_raw_data` param is passed
    through uncached/unhashed — see Streamlit's cache_data docs) so it's real
    work exactly once per actual data change, a no-op cache hit otherwise.
    `mtime` is only meaningful now that Score_Update.score_update() skips
    rewriting Timeguessr_Stats.csv when nothing upstream actually changed —
    previously it rewrote (and bumped the mtime of) that file on every single
    rerun regardless, which permanently defeated this kind of caching."""
    df_t = prepare_total_margins_data(_raw_data)
    df_tm = prepare_time_margins_data(_raw_data)
    df_g = prepare_geography_margins_data(_raw_data)
    round_updates = generate_round_updates(_raw_data)
    return df_t, df_tm, df_g, round_updates

stats_mtime = os.path.getmtime("./Data/Timeguessr_Stats.csv") if os.path.exists("./Data/Timeguessr_Stats.csv") else 0
# Real / Old / New scoring selector (sidebar). "Real" = scores as the game
# actually awarded them; "Old"/"New" re-score every day under that one system.
score_system = st.session_state.get("score_system", "Real")
_SCORING_OVERRIDE = score_system if score_system in ("Old", "New") else None
raw_data = load_data(mtime=stats_mtime, system=score_system)
# Momentum/streak/record tracking (df_t/df_tm/df_g below) needs both players'
# data to mean anything, so it keeps using the both-required `raw_data`.
# Per-day rendering (score boxes, Actuals, bars) needs to work even when only
# one player has submitted, so it uses this unfiltered version instead.
raw_data_all = load_data(mtime=stats_mtime, require_both=False, system=score_system)
# Always-real copy: Edit mode and "has the community submitted" checks must
# see the recorded data, never a re-scored version.
raw_data_all_real = load_data(mtime=stats_mtime, require_both=False) if score_system != "Real" else raw_data_all
if not raw_data_all.empty:
    df_t, df_tm, df_g, round_updates = _compute_daily_feed_data(raw_data, stats_mtime, score_system)

    with st.sidebar:
        st.markdown("<h2 style='text-align:center;'>Settings</h2>", unsafe_allow_html=True)
        edit_toggle_slot = st.empty()  # filled in below, once the selected date's edit state is known
        st.markdown('<hr style="border:none;border-top:1px solid #d9d7cc;margin:1px 24px 12px 24px;">', unsafe_allow_html=True)

    # An "edition" exists for every day that actually has round data.
    scored_days = {d for d, rl in round_updates.items() if any(rr["m_round"] is not None for rr in rl)}
    sd = sorted(scored_days, reverse=True)
    sd_set = set(sd)

    # --- HEADER: the Edition Date IS the title now, and stays clickable ---
    st.markdown('<div id="top"></div>', unsafe_allow_html=True)

    with st.container(key="edition_date_stack"):
        if just_entered_daily_page:
            # Fresh arrival on the page (not a same-page rerun) — always
            # default back to today regardless of whatever date was last
            # viewed here.
            st.session_state["edition_date_input"] = datetime.date.today()
        selected_date = st.date_input(
            "Edition Date",
            value=sd[0].date() if sd else datetime.date.today(),
            max_value=datetime.date.today(),
            label_visibility="collapsed",
            key="edition_date_input",
        )
        display_str = pd.Timestamp(selected_date).strftime("%A, %B %d, %Y")
        st.markdown(f'<div class="page-title edition-date-overlay">{display_str}</div>', unsafe_allow_html=True)

    sel_ts = pd.Timestamp(selected_date)
    date_rows = raw_data_all[raw_data_all["Date"] == sel_ts]
    date_rows_real = raw_data_all_real[raw_data_all_real["Date"] == sel_ts]

    # Momentum/win-margin stats reflect the state as of the selected date — if
    # that date hasn't been completed (no row for it yet, since df_t/df_tm/df_g
    # only contain days both players have submitted), this naturally falls
    # back to the most recent completed date before it. Computed once here so
    # both the win-margin cards (above) and the forecast cards (below) can
    # share it.
    df_t_asof = df_t[df_t["Date"] <= sel_ts]
    df_tm_asof = df_tm[df_tm["Date"] <= sel_ts]
    df_g_asof = df_g[df_g["Date"] <= sel_ts]

    # Round Scores comparison bars inherently compare Michael vs Sarah — if
    # only one of them played, there is nothing meaningful to show, so this
    # is filled in below only once both are confirmed present.
    bars_by_cat = {}

    # Win-margin stats (size of win + its percentile) per category, shown at
    # the top of each Wins card further down — computed here since df_*_asof
    # is already available and compute_win_margin_stats handles missing data.
    win_margin_by_cat = {
        "Total Score": compute_win_margin_stats(df_t_asof, sel_ts),
        "Geography Score": compute_win_margin_stats(df_g_asof, sel_ts),
        "Time Score": compute_win_margin_stats(df_tm_asof, sel_ts),
    }
    # Each player's own score percentile (self-comparison only), shown at the
    # top of each Score card further down.
    score_pct_by_cat = {
        "Total Score": compute_score_percentile_stats(df_t_asof, sel_ts, "Total Score"),
        "Geography Score": compute_score_percentile_stats(df_g_asof, sel_ts, "Geography Score"),
        "Time Score": compute_score_percentile_stats(df_tm_asof, sel_ts, "Time Score"),
    }

    # --- Score Submission (Actuals + Michael / Sarah / Community, merged from
    #     the old Score Submission page) ---
    both_played = False
    if selected_date:
        # Calculate Day
        reference_date = datetime.date(2025, 10, 28)
        timeguessr_day = 880 + (selected_date - reference_date).days

        is_page_edit = st.session_state.get(f"edit_page_{selected_date}", False)

        # Set by a Save button just before its rerun, so it has to be shown here.
        saved_msg = st.session_state.pop("_saved_msg", None)
        if saved_msg:
            st.toast(saved_msg)

        if "last_viewed_timeguessr_day" not in st.session_state:
            st.session_state["last_viewed_timeguessr_day"] = timeguessr_day
        st.session_state["last_viewed_timeguessr_day"] = timeguessr_day

        # Edit mode always works on the recorded (Real) data.
        if is_page_edit:
            date_rows = date_rows_real
            _SCORING_OVERRIDE = None
        row_for_stats = date_rows.iloc[0] if not date_rows.empty else None
        _real_row = date_rows_real.iloc[0] if not date_rows_real.empty else None
        community_cols = [c for c in ("Community Average", "Community Round Score",
                                      "Community Time Distance", "Community Geography Distance")
                          if c in date_rows_real.columns]
        has_community = bool(date_rows_real[community_cols].notna().any().any())
        if has_community and not is_page_edit:
            for r_idx in range(1, 6):
                for k in [f"cs_{r_idx}_{selected_date}", f"ct_{r_idx}_{selected_date}", f"cd_{r_idx}_{selected_date}", f"cu_{r_idx}_{selected_date}"]:
                    if k in st.session_state: del st.session_state[k]
            for k in [f"cavg_{selected_date}", f"cyrs_{selected_date}", f"cloc_{selected_date}"]:
                if k in st.session_state: del st.session_state[k]

        # --- Pre-load Actuals Data ---
        act_path = "./Data/Timeguessr_Actuals_Parsed.csv"
        act_df = pd.DataFrame()
        if os.path.exists(act_path): act_df = pd.read_csv(act_path)

        map_mtime = os.path.getmtime("./Data/Custom_World_Map_New.json") if os.path.exists("./Data/Custom_World_Map_New.json") else 0
        map_subdivs = load_map_subdivisions(map_mtime)

        curr_act = act_df[(act_df['Timeguessr Day'] == timeguessr_day)] if not act_df.empty else pd.DataFrame()
        act_exists = not curr_act.empty

        if act_exists and not is_page_edit:
            for r_idx in range(1, 6):
                for k in [f"ay_{r_idx}_{selected_date}", f"ac_{r_idx}_{selected_date}", f"as_{r_idx}_{selected_date}", f"acs_{r_idx}_{selected_date}", f"aci_{r_idx}_{selected_date}", f"acity_{r_idx}_{selected_date}"]:
                    if k in st.session_state: del st.session_state[k]

        # Each player's CSV is read once here and reused below (both for the
        # m_has/s_has check and inside the p_state loop) — this used to read
        # every player's CSV up to 3x over on a single rerun (twice just for
        # m_has/s_has, since it re-called pd.read_csv inside its own boolean
        # mask expression, plus again per player in the loop below).
        m_path = "./Data/Timeguessr_Michael_Parsed.csv"
        s_path = "./Data/Timeguessr_Sarah_Parsed.csv"
        df_michael_all = pd.read_csv(m_path) if os.path.exists(m_path) else pd.DataFrame()
        df_sarah_all = pd.read_csv(s_path) if os.path.exists(s_path) else pd.DataFrame()
        m_has = not df_michael_all.empty and not df_michael_all[df_michael_all['Timeguessr Day'] == timeguessr_day].empty
        s_has = not df_sarah_all.empty and not df_sarah_all[df_sarah_all['Timeguessr Day'] == timeguessr_day].empty

        act_hidden = selected_date == datetime.date.today() and act_exists and not (m_has and s_has)

        # --- Pre-load Player State Data ---
        p_state = {}
        _player_dfs = {"Michael": df_michael_all, "Sarah": df_sarah_all}
        for p_name in ("Michael", "Sarah"):
            csv_p = f"./Data/Timeguessr_{p_name}_Parsed.csv"
            df_p = _player_dfs[p_name]
            curr_p = df_p[df_p['Timeguessr Day'] == timeguessr_day] if not df_p.empty else pd.DataFrame()

            has_g = not curr_p.empty

            if has_g and not is_page_edit:
                for r_idx in range(1, 6):
                    for k in [f"d_{p_name}_{r_idx}_{selected_date}", f"y_{p_name}_{r_idx}_{selected_date}"]:
                        if k in st.session_state: del st.session_state[k]
                for k in [f"ts_{p_name}_{selected_date}_real", f"pct_{p_name}_{selected_date}_real", f"yrs_{p_name}_{selected_date}_real", f"loc_{p_name}_{selected_date}_real"]:
                    if k in st.session_state: del st.session_state[k]

            def_total = ""
            if has_g:
                ts = curr_p.iloc[0].get(f'{p_name} Total Score')
                def_total = "" if pd.isna(ts) else f"{ts:g}"

            p_state[p_name] = {
                'df': df_p, 'curr': curr_p, 'has_g': has_g,
                'def_total': def_total, 'csv': csv_p,
                'input': {}, 'comp_tot': 0, 'edit': False,
            }

        is_today = selected_date == datetime.date.today()
        both_played = p_state["Michael"]['has_g'] and p_state["Sarah"]['has_g']

        # Round Scores comparison bars inherently compare Michael vs Sarah —
        # only meaningful once both have actually played. (Percentile now
        # lives in the Michael/Sarah/Community boxes instead, next to each
        # score line.)
        # --- Single shared Edit toggle for the whole page (Actuals + Michael +
        # Sarah + Community), rendered at the top of the sidebar Settings panel
        # as a View/Edit segmented button pair, matching the Comparison page's
        # settings style (Cross/Self, Scores/Win Margins, etc.). ---
        any_submitted = act_exists or p_state["Michael"]['has_g'] or p_state["Sarah"]['has_g'] or has_community
        edit_page = True
        if any_submitted:
            edit_page = st.session_state.get(f"edit_page_{selected_date}", False)
            with edit_toggle_slot.container():
                _ec1, _ec2 = st.columns(2)
                with _ec1:
                    if st.button("View", key=f"edit_btn_view_{selected_date}", use_container_width=True,
                                 type="secondary" if edit_page else "primary"):
                        st.session_state[f"edit_page_{selected_date}"] = False
                        st.rerun()
                with _ec2:
                    if st.button("Edit", key=f"edit_btn_edit_{selected_date}", use_container_width=True,
                                 type="primary" if edit_page else "secondary"):
                        st.session_state[f"edit_page_{selected_date}"] = True
                        st.rerun()
                _sc1, _sc2, _sc3 = st.columns(3)
                for _col, _sys in ((_sc1, "Real"), (_sc2, "Old"), (_sc3, "New")):
                    with _col:
                        if st.button(_sys, key=f"score_sys_btn_{_sys}_{selected_date}", use_container_width=True,
                                     type="primary" if score_system == _sys else "secondary"):
                            st.session_state["score_system"] = _sys
                            st.rerun()
        if not date_rows.empty and both_played:
            bars_by_cat = render_score_bars(date_rows)
        edit_act = True if not act_exists else edit_page
        p_state["Michael"]['edit'] = edit_page
        p_state["Sarah"]['edit'] = edit_page
        # A section shows its inputs in Edit mode, or while it has nothing saved
        # and entry is still under way (today, a day nobody has played, or after
        # a save this session). Saving one section so leaves the others open.
        keep_open = is_today or date_rows.empty or st.session_state.get(f"_entering_{selected_date}", False)
        for p_name in ("Michael", "Sarah"):
            p_state[p_name]['open'] = edit_page or (not p_state[p_name]['has_g'] and keep_open)
        community_open = edit_page or (not has_community and keep_open)
        # Entry and checks use the day's real scoring formula, never Old/New.
        if p_state["Michael"]['open'] or p_state["Sarah"]['open']:
            _SCORING_OVERRIDE = None

        PLAYER_ROW = [0.5, 1.2, 1, 1.5, 1]
        COMMUNITY_ROW = [0.5, 1.2, 1, 1.5]

        # --- Checks shared by the live status lines and the Save buttons ---
        saved_years = {}
        if act_exists:
            for _, a_row in curr_act.iterrows():
                if pd.notna(a_row.get('Year')):
                    saved_years[int(a_row['Timeguessr Round'])] = int(a_row['Year'])

        def _filled(*values):
            return any(str(v or "").strip() for v in values)

        def _number(text):
            try: return float(str(text or "").strip())
            except ValueError: return None

        def _round_problems(missing_by_round, fields):
            """Turn {round: [missing fields]} into short messages."""
            blank = [f"R{r}" for r, m in missing_by_round.items() if len(m) == fields]
            out = [f"R{r} needs {', '.join(m)}" for r, m in missing_by_round.items() if 0 < len(m) < fields]
            if blank: out.append(f"{', '.join(blank)} not started")
            return out

        def actuals_status(rows):
            missing, invalid = {}, []
            for r in range(1, 6):
                rr = rows.get(r, {})
                missing[r] = [label for label, key in (("city", "City"), ("year", "_year"), ("country", "Country"))
                              if not _filled(rr.get(key))]
                if _filled(rr.get("_year")) and not rr.get("Year"):
                    invalid.append(f"R{r} year must be 1900-{selected_date.year}")
            done = sum(1 for r in range(1, 6) if rows.get(r, {}).get("_valid"))
            touched = any(len(m) < 3 for m in missing.values())
            return done, touched, _round_problems(missing, 3) + invalid

        def player_status(p_name):
            st_state = p_state[p_name]
            inputs = st_state['input']
            missing, invalid, done = {}, [], 0
            for r in range(1, 6):
                d = inputs.get(r, {})
                missing[r] = [label for label, key in (("year", "year"), ("distance", "dist_raw")) if not _filled(d.get(key))]
                bad = []
                if _filled(d.get('year')) and not d.get('y_valid'):
                    bad.append(f"R{r} year must be 1900-{selected_date.year}")
                if _filled(d.get('dist_raw')) and (d.get('dist_value') is None or d.get('unit') is None):
                    bad.append(f"R{r} distance needs a unit (ft, mi, m or km)")
                invalid += bad
                done += not missing[r] and not bad
            total = _number(st_state.get('total_input'))
            touched = _filled(*(st_state.get(k) for k in ('total_input', 'pct_in', 'yrs_in', 'loc_in')),
                              *(d.get(k) for d in inputs.values() for k in ('dist_raw', 'year')))
            problems = _round_problems(missing, 2) + invalid
            if total is None:
                problems.append("Total Score is missing")
            elif done == 5 and abs(round(total) - st_state['comp_tot']) > 10:
                problems.append("Total Score differs from computed by more than 10")
            # Time scores are stored with the guess, so they need saved answers.
            typed = {r: actual_rounds_data.get(r, {}).get('year') for r in range(1, 6)}
            if any(typed[r] is None or saved_years.get(r) != int(typed[r]) for r in typed):
                problems.insert(0, "save Actuals first")
            return done, touched, problems

        def community_status(rounds, stats):
            invalid, done = [], 0
            for r in range(1, 6):
                ci = rounds.get(r, {})
                done += all(_filled(ci.get(k)) for k in ('score', 'time', 'dist'))
                for key, label in (('score', 'score'), ('time', 'time')):
                    if _filled(ci.get(key)) and _number(ci.get(key)) is None:
                        invalid.append(f"R{r} {label} is not a number")
                if _filled(ci.get('dist')) and parse_distance_input(ci.get('dist'), default_unit="mi")[1] is None:
                    invalid.append(f"R{r} distance is not recognised")
            for key, label in (('avg', 'Average Score'), ('yrs', 'Years Average'), ('loc', 'Location Average')):
                if _filled(stats.get(key)) and _number(stats.get(key)) is None:
                    invalid.append(f"{label} is not a number")
            scores = [_number(rounds.get(r, {}).get('score')) for r in range(1, 6)]
            avg = _number(stats.get('avg'))
            if avg is not None and None not in scores and abs(sum(scores) - avg) > 10:
                invalid.append("round scores differ from Average Score by more than 10")
            touched = _filled(*stats.values(), *(v for ci in rounds.values() for k, v in ci.items() if k != 'dist_unchanged'))
            return done, touched, invalid

        def show_status(done, touched, problems):
            if not touched: state, text = "idle", f"{done}/5 rounds"
            elif problems: state, text = "bad", f"{done}/5 rounds · " + " · ".join(problems)
            else: state, text = "good", f"{done}/5 rounds · ready to save"
            st.markdown(f'<div class="entry-status {state}">{text}</div>', unsafe_allow_html=True)

        def header_row(name, widths, labels):
            columns = st.container(key=f"round_box_head_{name}").columns(widths, gap="small")
            for column, label in zip(columns, labels):
                column.markdown(f'<div class="row-head">{label}</div>', unsafe_allow_html=True)

        def score_chip(column, text, theme, title=""):
            column.markdown(f'<div class="score-box score-chip sb-{theme}" title="{title}">{text}</div>', unsafe_allow_html=True)

        def total_check(column, typed, computed):
            value = _number(typed)
            if value is None or not computed:
                theme, text = "neutral", f"{computed:,.0f}"
            else:
                diff = round(value) - computed
                theme = "good" if abs(diff) <= 10 else "bad"
                text = f"{computed:,.0f} ({diff:+,.0f})"
            column.markdown(f'<p class="field-label">Computed</p><div class="score-box sb-{theme}">{text}</div>', unsafe_allow_html=True)

        # Clicks are handled once every input has been drawn, so that the rerun
        # after a save cannot discard what is typed in the other sections.
        save_clicks = {}

        # --- ACTUALS (full-width section on top) ---
        # On the current day, if the two haven't both played yet, the actual
        # answers would spoil the round — the consolidated box still shows, but
        # with UN flags and "???" for city / region / year (the same treatment
        # the Michael / Sarah boxes give an unfinished round).
        mask_actuals = act_hidden and not edit_act

        # Once submitted and not editing, the consolidated box below carries its
        # own "Actuals" title, matching the score boxes — this title would be
        # redundant then, so it's only shown while editing/unsubmitted.
        if not (act_exists and not edit_act):
            st.markdown('<div class="section-title" style="color:#db5049;">Actuals</div>', unsafe_allow_html=True)

        # --- ACTUAL ANSWERS ROUNDS ---
        actual_rounds_data = {}
        actuals_box_html = None

        if True:  # the Actuals section always renders now (masked when mask_actuals)
            if act_exists and not edit_act:
                # Submitted & not editing: one consolidated strip of 5 round cards
                # (flag, city, subdivision/country, year) instead of 5 separate
                # input-style boxes — a quick-scan recap of the day's locations.
                round_cards = []
                for r in range(1, 6):
                    row = curr_act[curr_act['Timeguessr Round'] == r].iloc[0] if len(curr_act[curr_act['Timeguessr Round'] == r]) > 0 else {}
                    y_val = str(int(row['Year'])) if 'Year' in row and pd.notna(row['Year']) else ""
                    c_def_raw = row.get('Country', '')
                    s_def = row.get('Subdivision', '')
                    c_val = row.get('City', '')

                    valid_y = y_val.isdigit() and len(y_val) == 4 and 1900 <= int(y_val) <= selected_date.year
                    actual_rounds_data[r] = {'year': y_val if valid_y else None, 'year_valid': valid_y}

                    if mask_actuals:
                        flag_url = get_flag_url("United Nations")
                        city_disp = sub_country = year_disp = "???"
                    else:
                        flag_url = get_flag_url(c_def_raw) if c_def_raw else get_flag_url("United Nations")
                        sub_country = c_def_raw or "—"
                        if pd.notna(s_def) and str(s_def).strip(): sub_country = f"{s_def}, {sub_country}"
                        city_disp = c_val or "—"
                        year_disp = y_val or "—"

                    # The flag sits as a faint, oversized watermark behind the round's
                    # text instead of a small icon of its own — a separate absolutely
                    # positioned <img> rather than a CSS background-image so its
                    # opacity can be lowered without also fading the card's own
                    # background colour.
                    round_cards.append(f'''<div style="position:relative; flex:1; min-width:140px; background:rgba(255,255,255,0.55); border-radius:8px; padding:10px 12px; text-align:center; overflow:hidden;">
        <img src="{flag_url}" style="position:absolute; top:50%; left:50%; width:110px; height:110px; transform:translate(-50%,-50%); opacity:0.16; object-fit:cover; pointer-events:none;"/>
        <div style="position:relative;">
        <div class="bar-section-title" style="margin-bottom:6px;">Round {r}</div>
        <div style="font-family:'Poppins', sans-serif; font-weight:800; color:#222; font-size:15px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">{city_disp}</div>
        <div style="font-family:'Inter', sans-serif; color:#767676; font-size:11px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">{sub_country}</div>
        <div style="font-family:'Poppins', sans-serif; color:#db5049; font-weight:800; font-size:15px; margin-top:5px;">{year_disp}</div>
        </div>
    </div>''')

                # Flat pastel background, no border accent / drop shadow — matches
                # the Michael / Sarah / Community boxes below (plain colour-tinted
                # cards, no gradients or shadows there either).
                actuals_box_html = f'''<div style="background:#f5d9d8; border-radius:12px; padding:14px 16px;">
    <div style="display:flex; gap:10px; flex-wrap:wrap;">{"".join(round_cards)}</div>
    </div>'''
                st.markdown(actuals_box_html, unsafe_allow_html=True)
            else:
                # The whole editable Actuals grid is one fragment: typing in it
                # only reruns/re-renders these 5 columns, not every Michael /
                # Sarah / Community field (and the momentum boxes) below it.
                # Outputs go through session_state; the Save buttons
                # (outside every fragment) triggers a full rerun that rebuilds
                # them from scratch.
                _all_countries = list(config.get('countries', {}).keys())

                def _autofill_location(r):
                    """A city with one country (and subdivision) on record
                    fills those fields in."""
                    c_key, s_key = f"ac_{r}_{selected_date}", f"as_{r}_{selected_date}"
                    auto_key = f"_auto_country_{r}_{selected_date}"
                    # Drop what an earlier city filled in; a hand-picked country stays.
                    if st.session_state.get(auto_key) and st.session_state.get(c_key) == st.session_state.pop(auto_key):
                        st.session_state[c_key] = st.session_state[s_key] = ""
                    city = (st.session_state.get(f"acity_{r}_{selected_date}") or "").strip().casefold()
                    if not city or act_df.empty:
                        return
                    past = act_df[act_df['Timeguessr Day'] != timeguessr_day]
                    hits = past[past['City'].fillna("").astype(str).str.strip().str.casefold() == city]
                    countries = hits['Country'].dropna().unique()
                    if len(countries) != 1 or countries[0] not in _all_countries:
                        return
                    st.session_state[c_key] = st.session_state[auto_key] = countries[0]
                    subs = hits['Subdivision'].fillna("").unique()
                    st.session_state[s_key] = subs[0] if len(subs) == 1 else ""

                @st.fragment
                def _actuals_editor():
                    year_data, rows = {}, {}
                    # Every city previously typed anywhere in the Actuals
                    # history — the City field below suggests these filtered
                    # to whatever's typed so far, but picking one is never
                    # required; typing a brand-new city still works.
                    all_cities = (sorted(act_df['City'].dropna().astype(str).str.strip().unique())
                                  if not act_df.empty and 'City' in act_df.columns else [])
                    all_cities = [c for c in all_cities if c]
                    act_cols = st.columns(5)
                    for r in range(1, 6):
                        with act_cols[r - 1]:
                            st.markdown(f'<p style="text-align:center; font-weight:700;">Round {r}</p>', unsafe_allow_html=True)
                            row = curr_act[curr_act['Timeguessr Round'] == r].iloc[0] if act_exists and len(curr_act[curr_act['Timeguessr Round'] == r]) > 0 else {}

                            y_val = str(int(row['Year'])) if 'Year' in row and pd.notna(row['Year']) else ""
                            c_def_raw = row.get('Country', '')
                            s_def = row.get('Subdivision', '')
                            c_val = row.get('City', '')

                            # The current value might be a city that's never been
                            # recorded anywhere else — always keep it selectable
                            # as the default even if it's not in `all_cities`.
                            city_options = all_cities if (not c_val or c_val in all_cities) else sorted(set(all_cities) | {c_val})
                            c_val_idx = city_options.index(c_val) if c_val in city_options else None
                            cit = st.selectbox(
                                "City", city_options, index=c_val_idx,
                                accept_new_options=True, filter_mode="prefix",
                                key=f"acity_{r}_{selected_date}", disabled=not edit_act,
                                on_change=_autofill_location, args=(r,)
                            ) or ""

                            y = st.text_input("Year", value=y_val, key=f"ay_{r}_{selected_date}", disabled=not edit_act)

                            # Build country list from config; float countries matching typed city to top
                            typed_city_for_country = (cit or "").strip().lower()
                            matching_countries = []
                            if typed_city_for_country and not act_df.empty and 'City' in act_df.columns and 'Country' in act_df.columns:
                                hit_countries = act_df[
                                    act_df['City'].str.lower() == typed_city_for_country
                                ]['Country'].dropna().unique().tolist()
                                matching_countries = [c for c in _all_countries if c in hit_countries]

                            other_countries = [c for c in _all_countries if c not in matching_countries]
                            opts = [""] + matching_countries + other_countries
                            matching_country_set = set(matching_countries)

                            # Seeded through session state (not index=) so that
                            # autofill can set the same key.
                            c_key = f"ac_{r}_{selected_date}"
                            if c_key not in st.session_state:
                                st.session_state[c_key] = c_def_raw if c_def_raw in opts else ""
                            cou = st.selectbox(
                                "Country", opts,
                                format_func=lambda c, ms=matching_country_set: ("★ " + c if c in ms else c),
                                key=f"ac_{r}_{selected_date}", disabled=not edit_act
                            )

                            # Build subdivision list from map data; float subs matching typed city to top
                            iso3 = country_to_iso3(cou) if cou else None
                            subs_raw = map_subdivs.get(iso3, []) if iso3 else []

                            typed_city = (cit or "").strip().lower()
                            matching_subs = []
                            if subs_raw and typed_city and not act_df.empty and 'City' in act_df.columns and 'Subdivision' in act_df.columns:
                                hit_subs = act_df[
                                    (act_df['Country'] == cou) &
                                    (act_df['City'].str.lower() == typed_city)
                                ]['Subdivision'].dropna().unique().tolist()
                                matching_subs = [s for s in subs_raw if s in hit_subs]

                            if subs_raw:
                                other_subs = [s for s in subs_raw if s not in matching_subs]
                                subs_ordered = [""] + matching_subs + other_subs
                                matching_set = set(matching_subs)

                                s_key = f"as_{r}_{selected_date}"
                                if st.session_state.get(s_key) not in subs_ordered:
                                    st.session_state[s_key] = s_def if s_def in subs_ordered else ""

                                sub = st.selectbox(
                                    "Sub", subs_ordered,
                                    format_func=lambda s, ms=matching_set: ("★ " + s if s in ms else s),
                                    key=f"as_{r}_{selected_date}", disabled=not edit_act
                                )
                            else:
                                sub = ""

                            valid_y = y.isdigit() and len(y) == 4 and 1900 <= int(y) <= selected_date.year
                            year_data[r] = {'year': y if valid_y else None, 'year_valid': valid_y}
                            rows[r] = {
                                "Timeguessr Day": timeguessr_day, "Timeguessr Round": r,
                                "City": cit, "Subdivision": sub, "Country": cou,
                                "Year": int(y) if valid_y else 0,
                                "_valid": bool(y and cou and cit and valid_y), "_year": y,
                            }
                    prev_years = st.session_state.get("_act_year_data", {})
                    st.session_state["_act_year_data"] = year_data
                    st.session_state["_act_rows"] = rows
                    show_status(*actuals_status(rows))
                    # On a fragment-only rerun, a changed year needs a full
                    # rerun so the player time scores pick it up. Never during a
                    # full run, which would swallow a Submit click.
                    full_run = st.session_state.pop("_act_full_run", False)
                    if not full_run and year_data != prev_years:
                        st.rerun()

                st.session_state["_act_full_run"] = True
                _actuals_editor()

                actual_rounds_data = st.session_state.get("_act_year_data", {})
                if edit_act:
                    _, _mid, _ = st.columns([2, 1, 2])
                    with _mid:
                        clicked = st.button("Save Actuals", key=f"save_act_{selected_date}", use_container_width=True)
                    message_slot = st.container()
                    if clicked:
                        save_clicks["Actuals"] = message_slot

            st.divider()

        # --- MICHAEL / SARAH / COMMUNITY (3 columns, kept in lock-step via min-height slots
        #     that grow instead of scrolling if content needs more room) ---
        # The whole editable Michael / Sarah / Community block is one
        # fragment: editing any score/year/distance field here only reruns
        # and re-renders these three columns — not the Actuals grid, the
        # momentum boxes, or the data pipeline. Cross-fragment outputs go
        # through session_state; the Save buttons (outside every
        # fragment) does a full rerun that rebuilds them from scratch.
        @st.fragment
        def _msc_editor():
            michael_col, sarah_col, community_col = st.container(key="entry_grid").columns([1, 1, 1], gap="medium")

            # Once submitted and not editing, the consolidated score box below already
            # names the player/community right at its top — a section title above it
            # would just be redundant, so skip it in that state. View mode always
            # shows the consolidated box (generate_community_html falls back to
            # "???" placeholders on its own if Community hasn't submitted yet),
            # matching the player boxes — this keeps a submit button available
            # whenever these fields are actually shown as editable.
            community_fields_disabled = not community_open and not date_rows.empty

            for col, p_name in [(michael_col, "Michael"), (sarah_col, "Sarah")]:
                st_state = p_state[p_name]
                # View mode always shows the consolidated box — generate_player_html
                # falls back to "???" placeholders on its own for whatever this
                # player hasn't submitted (a few rounds, the whole day, or a day
                # where only the opponent has played so far), and keeps the round
                # flags as UN flags until both players have completed the round.
                # The header would be redundant then (the box already names itself
                # at its own top), so skip the reserved header slot entirely rather
                # than leaving it empty.
                show_consolidated_box = not st_state['open'] and not date_rows.empty
                if show_consolidated_box: continue
                with col, st.container(key=f"hdr_box_{p_name}_{selected_date}", border=False):
                    st.markdown(f'<div class="section-title p-{p_name.lower()}">{p_name}</div>', unsafe_allow_html=True)

            if not community_fields_disabled:
                with community_col, st.container(key=f"hdr_box_community_{selected_date}", border=False):
                    st.markdown('<div class="section-title p-community">Community</div>', unsafe_allow_html=True)

            def _fmt_c_dist(meters, unit):
                if unit == "km": return f"{meters/1000:.3f} km"
                if unit == "mi": return f"{meters/1609.344:.3f} mi"
                if unit == "ft": return f"{meters/0.3048:.0f} ft"
                return f"{meters:.0f} m"

            # --- PLAYER ROUNDS (one line per round) ---
            community_round_input = {}

            for col, p_name in [(michael_col, "Michael"), (sarah_col, "Sarah")]:
                with col:
                    st_state = p_state[p_name]
                    # Reset per fragment run — this loop re-accumulates comp_tot
                    # and rebuilds input from the current widget values, and a
                    # fragment-only rerun would otherwise stack on the last run.
                    st_state['comp_tot'] = 0
                    st_state['input'] = {}
                    show_consolidated_box = not st_state['open'] and not date_rows.empty
                    if show_consolidated_box:
                        other = "Sarah" if p_name == "Michael" else "Michael"
                        my_total = row_for_stats.get(f"{p_name} Total Score") if row_for_stats is not None else None
                        other_total = row_for_stats.get(f"{other} Total Score") if row_for_stats is not None else None
                        highlight = pd.notna(my_total) and pd.notna(other_total) and my_total > other_total
                        box_html = generate_player_html(p_name, date_rows, ["Michael", "Sarah"], highlight=highlight, pct_data=compute_snapshot_percentiles(date_rows))
                        components_html(f'{DAILY_SNAPSHOT_CSS}{box_html}', height=450, scrolling=True)
                        continue
                    header_row(p_name, PLAYER_ROW, ("", "Year", "Score", "Distance", "Score"))
                    for r in range(1, 6):
                      with st.container(key=f"round_box_{p_name}_{r}_{selected_date}"):
                        d_dist, d_year = "", ""
                        stored_dist_m = None

                        if st_state['has_g']:
                            r_row = st_state['curr'][st_state['curr']['Timeguessr Round'] == r]
                            if not r_row.empty:
                                rw = r_row.iloc[0]
                                dist_raw = rw.get(f'{p_name} Geography Distance')
                                if pd.notna(dist_raw):
                                    stored_dist_m = float(dist_raw)
                                    d_dist = f"{float(dist_raw)/0.3048:.0f} ft"
                                time_raw = rw.get(f'{p_name} Time Guessed')
                                if pd.notna(time_raw): d_year = str(int(time_raw))

                        d_key = f"d_{p_name}_{r}_{selected_date}"
                        y_key = f"y_{p_name}_{r}_{selected_date}"

                        # Pre-calculate scores from session state before rendering widgets
                        g_score_disp = None
                        d_meters_calc = 0
                        current_dist_val = st.session_state.get(d_key, d_dist)
                        current_dist_num, current_unit = parse_distance_input(current_dist_val)
                        has_dist_val = current_dist_num is not None
                        # The prefill is rounded to whole feet, so converting it
                        # back would drift from the recorded distance.
                        dist_unchanged = stored_dist_m is not None and current_dist_val == d_dist
                        if has_dist_val and current_unit is not None:
                            if current_dist_num >= 0:
                                d_meters_calc = stored_dist_m if dist_unchanged else distance_to_meters(current_dist_num, current_unit)
                                g_score_disp = geography_score(d_meters_calc, selected_date)
                                st_state['comp_tot'] += g_score_disp

                        t_score_disp = None
                        year_int = None
                        y_valid = False
                        act_y = None
                        current_year_val = st.session_state.get(y_key, d_year)
                        has_year_val = bool(current_year_val and str(current_year_val).strip())
                        if has_year_val:
                            if current_year_val.isdigit() and len(current_year_val) == 4:
                                y_val = int(current_year_val)
                                if 1900 <= y_val <= selected_date.year:
                                    y_valid = True
                                    year_int = y_val
                                    if r in actual_rounds_data and actual_rounds_data.get(r, {}).get('year_valid'):
                                        act_y = int(actual_rounds_data[r]['year'])
                                    if act_y:
                                        t_score_disp = calculate_time_score(y_val, act_y, selected_date)
                                        st_state['comp_tot'] += t_score_disp

                        no_col, yr_col, ts_col, dist_col, gs_col = st.columns(PLAYER_ROW, gap="small", vertical_alignment="center")
                        no_col.markdown(f'<div class="round-no">R{r}</div>', unsafe_allow_html=True)
                        year_val_in = yr_col.text_input("Year", value=d_year, key=y_key, label_visibility="collapsed")
                        dist_val = dist_col.text_input("Distance", value=d_dist, key=d_key, label_visibility="collapsed")

                        if t_score_disp is not None:
                            score_chip(ts_col, f"{t_score_disp:.0f}", p_name.lower())
                        elif y_valid:
                            score_chip(ts_col, "?", "pending", "Save actuals to see score")
                        else:
                            score_chip(ts_col, "—", "neutral")
                        if g_score_disp is not None:
                            score_chip(gs_col, f"{g_score_disp:.0f}", p_name.lower())
                        else:
                            score_chip(gs_col, "—", "neutral")

                        st_state['input'][r] = {
                            'dist_raw': dist_val, 'dist_value': current_dist_num, 'unit': current_unit,
                            'dist_m': d_meters_calc, 'dist_unchanged': dist_unchanged,
                            'year': year_val_in, 'year_int': year_int, 'y_valid': y_valid,
                            'g_score': g_score_disp
                        }

            # --- COMMUNITY ROUNDS ---
            with community_col:
              if community_fields_disabled:
                box_html = generate_community_html(date_rows, pct_data=compute_snapshot_percentiles(date_rows))
                components_html(f'{DAILY_SNAPSHOT_CSS}{box_html}', height=450, scrolling=True)
              else:
                header_row("Community", COMMUNITY_ROW, ("", "Score", "Time", "Distance"))
                for r in range(1, 6):
                  with st.container(key=f"round_box_community_{r}_{selected_date}"):
                    row_r_df = date_rows[date_rows["Timeguessr Round"] == r]
                    row_r = row_r_df.iloc[0] if not row_r_df.empty else None

                    def_c_score = "" if row_r is None or pd.isna(row_r.get("Community Round Score")) else f"{row_r.get('Community Round Score'):g}"
                    def_c_time = "" if row_r is None or pd.isna(row_r.get("Community Time Distance")) else f"{row_r.get('Community Time Distance'):g}"

                    c_unit_key = f"cu_{r}_{selected_date}"
                    last_c_unit = st.session_state.get(c_unit_key, "mi")
                    if last_c_unit not in ["ft", "mi", "m", "km"]:
                        last_c_unit = "mi"
                    def_c_dist = ""
                    if row_r is not None and pd.notna(row_r.get("Community Geography Distance")):
                        cval = float(row_r.get("Community Geography Distance"))
                        def_c_dist = _fmt_c_dist(cval, last_c_unit)

                    no_col, sc_col, tm_col, ds_col = st.columns(COMMUNITY_ROW, gap="small", vertical_alignment="center")
                    no_col.markdown(f'<div class="round-no">R{r}</div>', unsafe_allow_html=True)
                    c_score_in = sc_col.text_input("Score", value=def_c_score, key=f"cs_{r}_{selected_date}", label_visibility="collapsed")
                    c_time_in = tm_col.text_input("Time", value=def_c_time, key=f"ct_{r}_{selected_date}", label_visibility="collapsed")
                    c_dist_in = ds_col.text_input("Distance", value=def_c_dist, key=f"cd_{r}_{selected_date}", label_visibility="collapsed")
                    # A bare number (no unit typed) is assumed to be miles —
                    # TimeGuessr's own community-average display is in miles,
                    # so that's what's almost always being copied in here.
                    _, c_dist_unit = parse_distance_input(c_dist_in, default_unit="mi")
                    if c_dist_unit is not None:
                        st.session_state[c_unit_key] = c_dist_unit

                    stored_c_dist = None if row_r is None else row_r.get("Community Geography Distance")
                    community_round_input[r] = {
                        'score': c_score_in, 'time': c_time_in, 'dist': c_dist_in,
                        'dist_unchanged': pd.notna(stored_c_dist) and c_dist_in in
                            [_fmt_c_dist(float(stored_c_dist), u) for u in ("ft", "mi", "m", "km")],
                    }
            st.session_state['_comm_rounds'] = community_round_input

            # --- FOOTER (within each column) ---
            for col, p_name in [(michael_col, "Michael"), (sarah_col, "Sarah")]:
                with col:
                    st_state = p_state[p_name]
                    # Once the consolidated score box above is shown (view mode), it
                    # already covers everything — the Computed Total / Total Score /
                    # Percentile boxes here would just be redundant (and, for a player
                    # who never played, would otherwise show up as stray editable
                    # inputs), so skip them entirely in that case.
                    show_consolidated_box = not st_state['open'] and not date_rows.empty
                    hide_footer_boxes = show_consolidated_box
                    if not hide_footer_boxes:
                        st.markdown("---")
                    with st.container():
                        pct_key = f"pct_{p_name}_{selected_date}_real"
                        yrs_key = f"yrs_{p_name}_{selected_date}_real"
                        loc_key = f"loc_{p_name}_{selected_date}_real"
                        ts_key = f"ts_{p_name}_{selected_date}_real"

                        def _stat_default(col, mult=1):
                            if row_for_stats is None: return ""
                            v = row_for_stats.get(col)
                            return "" if pd.isna(v) else f"{v * mult:g}"

                        if hide_footer_boxes:
                            total_input = st_state['def_total']
                        else:
                            tot_col, check_col = st.columns(2)
                            total_input = tot_col.text_input("Total Score", value=st_state['def_total'], key=ts_key)
                            total_check(check_col, total_input, st_state['comp_tot'])

                        if hide_footer_boxes:
                            pct_in = _stat_default(f"{p_name} Percentile", 100)
                            yrs_in = _stat_default(f"{p_name} Years")
                            loc_in = _stat_default(f"{p_name} Location")
                        else:
                            pc1, pc2, pc3 = st.columns(3)
                            pct_in = pc1.text_input("Percentile", value=_stat_default(f"{p_name} Percentile", 100), key=pct_key)
                            yrs_in = pc2.text_input("Years", value=_stat_default(f"{p_name} Years"), key=yrs_key)
                            loc_in = pc3.text_input("Location", value=_stat_default(f"{p_name} Location"), key=loc_key)

                        # Stashed for the Save buttons below (each player's own
                        # widget values, looked up by name rather than captured by closure).
                        st_state['total_input'] = total_input
                        st_state['pct_in'] = pct_in
                        st_state['yrs_in'] = yrs_in
                        st_state['loc_in'] = loc_in
                        if not hide_footer_boxes:
                            show_status(*player_status(p_name))

            with community_col:
                # Once fully submitted and not editing, the consolidated score box above
                # already shows everything — these boxes would just be redundant.
                if not community_fields_disabled:
                    st.markdown("---")

                def _to_float_c(s):
                    s = (s or "").strip()
                    if not s: return None
                    try: return float(s)
                    except ValueError: return None

                community_comp_tot = sum(
                    v for v in (_to_float_c(community_round_input.get(r, {}).get('score')) for r in range(1, 6))
                    if v is not None
                )

                def_c_avg = "" if row_for_stats is None or pd.isna(row_for_stats.get("Community Average")) else f"{row_for_stats.get('Community Average'):g}"
                def_c_yrs = "" if row_for_stats is None or pd.isna(row_for_stats.get("Community Years Average")) else f"{row_for_stats.get('Community Years Average'):g}"
                def_c_loc = "" if row_for_stats is None or pd.isna(row_for_stats.get("Community Location Average")) else f"{row_for_stats.get('Community Location Average'):g}"

                if community_fields_disabled:
                    c_avg_in, c_yrs_in, c_loc_in = def_c_avg, def_c_yrs, def_c_loc
                else:
                    avg_col, check_col = st.columns(2)
                    c_avg_in = avg_col.text_input("Average Score", value=def_c_avg, key=f"cavg_{selected_date}")
                    total_check(check_col, c_avg_in, community_comp_tot)
                    cf1, cf2 = st.columns(2)
                    c_yrs_in = cf1.text_input("Years Average", value=def_c_yrs, key=f"cyrs_{selected_date}")
                    c_loc_in = cf2.text_input("Location Average", value=def_c_loc, key=f"cloc_{selected_date}")

                # Stashed for the Save buttons below.
                st.session_state['_comm_stats'] = {'avg': c_avg_in, 'yrs': c_yrs_in, 'loc': c_loc_in}
                if not community_fields_disabled:
                    show_status(*community_status(community_round_input, st.session_state['_comm_stats']))

        _msc_editor()
        community_round_input = st.session_state.get('_comm_rounds', {})
        community_stats_input = st.session_state.get('_comm_stats', {'avg': '', 'yrs': '', 'loc': ''})

        # --- Save buttons, one under each editable column ---
        btn_cols = st.container(key="entry_buttons").columns(3, gap="medium")
        for col, name, editable in zip(btn_cols, ("Michael", "Sarah", "Community"),
                                       (p_state["Michael"]['open'], p_state["Sarah"]['open'],
                                        community_open or date_rows.empty)):
            if not editable:
                continue
            with col:
                # Community values only reach the stats file alongside a player.
                blocked = name == "Community" and not (m_has or s_has)
                clicked = st.button(f"Save {name}", key=f"save_{name}_{selected_date}", use_container_width=True,
                                    disabled=blocked, help="Save a player's scores first" if blocked else None)
                message_slot = st.container()
                if clicked:
                    save_clicks[name] = message_slot

        def write_actuals():
            rows = st.session_state["_act_rows"]
            new_rows = [{k: v for k, v in rows[r].items() if not k.startswith("_")} for r in range(1, 6)]
            f_df = act_df[act_df['Timeguessr Day'] != timeguessr_day] if not act_df.empty else act_df
            f_df = pd.concat([f_df, pd.DataFrame(new_rows)], ignore_index=True)
            f_df.sort_values(['Timeguessr Day', 'Timeguessr Round']).to_csv(act_path, index=False)

            # A corrected year changes the time scores already saved for players.
            changed = [r for r in range(1, 6) if r in saved_years and saved_years[r] != rows[r]["Year"]]
            for p_name in ("Michael", "Sarah"):
                if not (changed and p_state[p_name]['has_g']):
                    continue
                df_p = p_state[p_name]['df'].copy()
                for r in changed:
                    mask = (df_p['Timeguessr Day'] == timeguessr_day) & (df_p['Timeguessr Round'] == r)
                    guess = df_p.loc[mask, f"{p_name} Time Guessed"].dropna()
                    if guess.empty:
                        continue
                    year = rows[r]["Year"]
                    score = calculate_time_score(int(guess.iloc[0]), year, selected_date)
                    df_p.loc[mask, f"{p_name} Time Distance"] = abs(int(guess.iloc[0]) - year)
                    for suffix in ("", " (Min)", " (Max)"):
                        df_p.loc[mask, f"{p_name} Time Score{suffix}"] = score
                    df_p.loc[mask, f"{p_name} Round Score"] = df_p.loc[mask, f"{p_name} Geography Score"] + score
                df_p.to_csv(p_state[p_name]['csv'], index=False)

        def write_player(p_name):
            st_state = p_state[p_name]
            ts_val = int(round(_number(st_state['total_input'])))

            new_rows = []
            for r in range(1, 6):
                d = st_state['input'][r]
                act_y = actual_rounds_data.get(r, {}).get('year')

                t_dist = np.nan
                t_score = np.nan
                r_score = np.nan

                if act_y:
                    t_dist = abs(d['year_int'] - int(act_y))
                    t_score = calculate_time_score(d['year_int'], int(act_y), selected_date)

                if pd.notna(t_score) and pd.notna(d['g_score']):
                    r_score = t_score + d['g_score']

                new_rows.append({
                    "Timeguessr Day": int(timeguessr_day),
                    "Timeguessr Round": int(r),
                    f"{p_name} Total Score": ts_val,
                    f"{p_name} Round Score": r_score,
                    f"{p_name} Geography Distance": d['dist_m'] if d['dist_unchanged'] else int(d['dist_m']),
                    f"{p_name} Time Guessed": int(d['year_int']),
                    f"{p_name} Time Distance": t_dist,
                    f"{p_name} Geography Score": d['g_score'],
                    f"{p_name} Geography Score (Min)": d['g_score'],
                    f"{p_name} Geography Score (Max)": d['g_score'],
                    f"{p_name} Time Score": t_score,
                    f"{p_name} Time Score (Min)": t_score,
                    f"{p_name} Time Score (Max)": t_score,
                })

            df_out = st_state['df'][st_state['df']['Timeguessr Day'] != timeguessr_day] if not st_state['df'].empty else st_state['df']
            df_out = pd.concat([df_out, pd.DataFrame(new_rows)], ignore_index=True)
            df_out.sort_values(['Timeguessr Day', 'Timeguessr Round']).to_csv(st_state['csv'], index=False)

            update_averages_csv_entry(
                timeguessr_day, p_name,
                percentile=_number(st_state['pct_in']),
                years=_number(st_state['yrs_in']),
                location=_number(st_state['loc_in']),
            )

        def write_community():
            rounds_payload = {}
            for r in range(1, 6):
                ci = community_round_input.get(r, {})
                # None leaves the stored distance as it is.
                dist_text = '' if ci.get('dist_unchanged') else ci.get('dist', '')
                dval, dunit = parse_distance_input(dist_text, default_unit="mi")
                rounds_payload[r] = {
                    'score': _number(ci.get('score')),
                    'time': _number(ci.get('time')),
                    'geo_m': distance_to_meters(dval, dunit) if (dval is not None and dunit is not None) else None,
                }
            update_community_averages_csv_entry(
                timeguessr_day,
                average=_number(community_stats_input['avg']),
                years_average=_number(community_stats_input['yrs']),
                location_average=_number(community_stats_input['loc']),
                rounds=rounds_payload,
            )

        for name, message_slot in save_clicks.items():
            if name == "Actuals":
                status, write = actuals_status(st.session_state.get("_act_rows", {})), write_actuals
            elif name == "Community":
                status, write = community_status(community_round_input, community_stats_input), write_community
            else:
                status, write = player_status(name), (lambda n=name: write_player(n))
            _, touched, problems = status
            with message_slot:
                if not touched:
                    st.warning("Nothing to save: no fields are filled in.")
                    continue
                if problems:
                    st.error(f"{name} not saved: " + "; ".join(problems))
                    continue
                _SCORING_OVERRIDE = None
                try:
                    with data_sync.lock:
                        write()
                        if data_sync.enabled():
                            score_update()  # fill derived columns before uploading
                        synced, sync_note = data_sync.push(f"{name}: day {timeguessr_day}")
                except Exception as e:
                    st.error(f"{name}: Save failed: {e}")
                    continue
                if not synced:
                    st.error(f"{name} not saved. {sync_note}")
                    continue
            st.session_state[f"_entering_{selected_date}"] = True
            st.session_state["_saved_msg"] = f"Saved: {name}{sync_note}"
            st.rerun()

    # Momentum/forecast cards and the round-by-round recap all compare Michael
    # vs Sarah, so they stay hidden until both have actually played that day —
    # only the Actuals bar and the Michael/Sarah/Community boxes above are
    # shown for a day with just one player's submission.
    if both_played:
        st.markdown('<a href="#top" class="back-to-top">↑</a>', unsafe_allow_html=True)

        # --- MIDDLE: Total / Time / Geo momentum boxes, each with its M/S/C bars ---
        # df_t_asof/df_tm_asof/df_g_asof were already computed above, alongside sel_ts.
        st.markdown(render_forecast_section([get_full_category_forecast(df_t_asof, "Total Score"), get_full_category_forecast(df_tm_asof, "Time Score"), get_full_category_forecast(df_g_asof, "Geography Score")], win_margin_by_cat, score_pct_by_cat, bars_by_cat), unsafe_allow_html=True)

        # --- BOTTOM: Round-by-round recap for the selected date ---
        if sel_ts in sd_set:
            round_card = render_daily_news(sel_ts, round_updates.get(sel_ts, []))
            feed_html = f'<div class="news-container">\n{round_card}\n</div>'
            st.markdown(feed_html, unsafe_allow_html=True)
        else:
            st.markdown('<div class="news-container"><div style="text-align:center; padding:50px; color:#666; font-size: 18px;">No round data for this date.</div></div>', unsafe_allow_html=True)

else: st.warning("Please ensure 'Timeguessr_Stats.csv' is in the 'Data' folder.")