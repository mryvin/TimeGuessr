import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import country_converter as coco
import numpy as np
import json
import os
import shapely
import geopandas as gpd
from shapely.geometry import shape as shp_shape
import math
from shapely.ops import unary_union, polylabel
from background import set_random_sarah_background
from languages import SEP, WRITTEN, leaves_for

# --- Configuration & Constants ---
st.set_page_config(layout="wide", page_title="Map Stats")

set_random_sarah_background(__file__, lightness_level=0.7)

COLORS = {'michael': '#221e8f', 'sarah': '#8a005c', 'neutral': '#696761'}

# --- Languages and writing systems ---
# Every place is tagged with the written languages on its signs (see languages.py).
# The page shows them at whatever depth of the tree has been opened,
# and a round counts in full for every category it lands in.
LANG_SEP = SEP
# One tree of written languages, grouped by how they look on signs
TREES = {'Languages': WRITTEN}
LEAF_COLS = {'Languages': 'Lang_Leaves'}
# A group is opened at first when at least two of its branches have this many
# rounds, so the default depth follows where the games actually are
DEFAULT_SPLIT_MIN = 10


def count_nodes(tree, leaves):
    """Rounds per tree node, from a series of each round's leaves joined with
    LANG_SEP. A round counts once for every node above its leaves."""
    counts = {}
    for leaves_text, n in leaves.value_counts().items():
        if leaves_text == 'Other':
            continue
        nodes = set()
        for leaf in leaves_text.split(LANG_SEP):
            nodes.add(leaf)
            nodes.update(tree.ancestors(leaf))
        for node in nodes:
            counts[node] = counts.get(node, 0) + n
    return counts


def default_open(tree, leaves):
    counts = count_nodes(tree, leaves)
    opened = set()
    def walk(nodes):
        for node in nodes:
            kids = tree.children[node]
            if sum(counts.get(k, 0) >= DEFAULT_SPLIT_MIN for k in kids) >= 2:
                opened.add(node)
                walk(kids)
    walk(tree.roots)
    return frozenset(opened)


def explode_languages(df):
    """One row per category, so a place with several counts in full for each."""
    return (df.assign(Language=df['Language'].str.split(LANG_SEP, regex=False))
              .explode('Language')
              .reset_index(drop=True))


# --- Universal Territory to Parent Map ---
TERRITORY_PARENT_MAP = {
    # United Kingdom
    'JEY': 'GBR', 'GGY': 'GBR', 'IMN': 'GBR', 'GIB': 'GBR', 'AIA': 'GBR', 'BMU': 'GBR',
    'CYM': 'GBR', 'FLK': 'GBR', 'IOT': 'GBR', 'MSR': 'GBR', 'PCN': 'GBR', 'SGS': 'GBR',
    'SHN': 'GBR', 'TCA': 'GBR', 'VGB': 'GBR',
    # France
    'GLP': 'FRA', 'MTQ': 'FRA', 'GUF': 'FRA', 'REU': 'FRA', 'MYT': 'FRA', 'PYF': 'FRA',
    'NCL': 'FRA', 'MAF': 'FRA', 'BLM': 'FRA', 'SPM': 'FRA', 'WLF': 'FRA',
    # United States
    'PRI': 'USA', 'GUM': 'USA', 'VIR': 'USA', 'ASM': 'USA', 'MNP': 'USA',
    # Netherlands
    'ABW': 'NLD', 'CUW': 'NLD', 'SXM': 'NLD', 'BES': 'NLD',
    # Denmark
    'GRL': 'DNK', 'FRO': 'DNK',
    # Australia
    'CXR': 'AUS', 'CCK': 'AUS', 'NFK': 'AUS',
    # Norway
    'SJM': 'NOR',
    # China
    'HKG': 'CHN', 'MAC': 'CHN',
    # New Zealand
    'COK': 'NZL', 'NIU': 'NZL', 'TKL': 'NZL',
}

# --- Territories missing from the map's own subdivision NAME list ---
# TERRITORY_PARENT_MAP's dependents are mostly already represented in the map's
# per-country subdivision list (e.g. FRA's "Guadeloupe", USA's "Puerto Rico") —
# just occasionally under a differently-spelled name (e.g. "Reunion" vs "Réunion",
# "US Virgin Islands" vs "United States Virgin Islands"), so those aren't listed
# again here. This is only the subset that has NO representation at all in the
# map's subdivision list for that parent ISO3 (verified by hand against the
# actual Custom_World_Map_New.json contents) — used so the "Subdivisions" coverage
# column's total doesn't undercount real territories the map simply has no
# boundary for.
EXTRA_TERRITORIES_NOT_IN_MAP = {
    'AUS': ['CXR', 'CCK', 'NFK'],
    'DNK': ['GRL', 'FRO'],
    'NZL': ['COK', 'NIU', 'TKL'],
    'NLD': ['ABW'],
}

# Split Configuration
SPLIT_CONFIG = {
    "ESP": {"name": "Spain", "map": {}},
    "NLD": {"name": "Netherlands", "map": {}},
    "AUS": {"name": "Australia", "map": {}},
    "CAN": {"name": "Canada", "map": {"Québec": "Quebec", "Newfoundland": "Newfoundland and Labrador"}},
    "CHN": {"name": "China", "map": {}},
    "FRA": {"name": "France", "map": {}},
    "DEU": {"name": "Germany", "map": {}},
    "IND": {"name": "India", "map": {"Orissa": "Odisha", "Uttaranchal": "Uttarakhand", "Pondicherry": "Puducherry"}},
    "ITA": {"name": "Italy", "map": {}},
    "POL": {"name": "Poland", "map": {}},
    "RUS": {"name": "Russia", "map": {}},
    "GBR": {"name": "United Kingdom", "map": {}},
    "USA": {"name": "United States", "map": {"Washington DC": "District of Columbia", "Puerto Rico": "Puerto Rico"}},
    "BEL": {"name": "Belgium", "map": {}},
    "CHE": {"name": "Switzerland", "map": {}},
}

# Microstates
MICROSTATES = {
    "Vatican City": (41.9029, 12.4534), "Holy See": (41.9029, 12.4534), "Monaco": (43.7384, 7.4167), "San Marino": (43.9424, 12.4578), "Liechtenstein": (47.1410, 9.5215),
    "Malta": (35.8989, 14.5146), "Andorra": (42.5063, 1.5218), "Luxembourg": (49.816667, 6.133333), "Singapore": (1.3521, 103.8198),
    "Bahrain": (26.0667, 50.5577), "Maldives": (3.2028, 73.2207), "Seychelles": (-4.6796, 55.4920), "Mauritius": (-20.3484, 57.5522),
    "Barbados": (13.1939, -59.5432), "Grenada": (12.1165, -61.6790), "Saint Lucia": (13.9094, -60.9789), "Dominica": (15.4150, -61.3710),
    "Saint Kitts and Nevis": (17.3578, -62.7830), "Saint Vincent and the Grenadines": (13.2528, -61.2872), "Antigua and Barbuda": (17.0608, -61.7965),
    "Tonga": (-21.1790, -175.2018), "Kiribati": (1.8709, -168.7340), "Palau": (7.5150, 134.5825), "Nauru": (-0.5228, 166.9315),
    "Tuvalu": (-7.1095, 179.1942), "Marshall Islands": (7.1315, 171.1845), "Micronesia": (6.9248, 158.1625), "Samoa": (-13.7590, -172.1046),
    "Comoros": (-11.699, 43.3333), "Sao Tome and Principe": (0.1864, 6.6131), "Cape Verde": (16.5388, -24.0130),
    "British Virgin Islands": (18.4207, -64.6399), "Anguilla": (18.2206, -63.0686), "Bermuda": (32.3078, -64.7505),
    "Cayman Islands": (19.3133, -81.2546), "Turks and Caicos Islands": (21.6940, -71.7979), "Montserrat": (16.7425, -62.1874),
    "Gibraltar": (36.1408, -5.3536), "Saint Helena": (-15.9650, -5.7089), "Isle of Man": (54.2361, -4.5481),
    "Jersey": (49.2144, -2.1358), "Guernsey": (49.4657, -2.5857), "American Samoa": (-14.2710, -170.1322),
    "Guam": (13.4443, 144.7937), "Northern Mariana Islands": (15.0979, 145.6739), "US Virgin Islands": (18.3358, -64.8963),
    "Saint Pierre and Miquelon": (46.8852, -56.2711), "Wallis and Futuna": (-13.7687, -176.1761), "Saint Martin": (18.0708, -63.0501),
    "Saint Barthelemy": (17.9000, -62.8334), "French Polynesia": (-17.6797, -149.4068), "Mayotte": (-12.8275, 45.1662),
    "Reunion": (-21.1151, 55.5364), "Réunion": (-21.1151, 55.5364), "Martinique": (14.6415, -61.0242), "Guadeloupe": (16.2650, -61.5510),
    "Aruba": (12.5211, -69.9683), "Curacao": (12.1696, -68.9335), "Sint Maarten": (18.0425, -63.0548), "Bonaire": (12.2019, -68.2624),
    "Saba": (17.6353, -63.2324), "Sint Eustatius": (17.4890, -62.9738), "Cook Islands": (-21.2367, -159.7777),
    "Niue": (-19.0544, -169.8672), "Tokelau": (-9.2002, -171.8554), "Cocos Islands": (-12.186944, 96.828333),
    "Christmas Island": (-10.49, 105.6275), "Hong Kong": (22.3964, 114.1095), "Macao": (22.1987, 113.5439),
    "Faroe Islands": (61.8926, -6.9118), "Trinidad and Tobago": (10.6918, -61.2225), "Norfolk Island": (-29.033333, 167.95),
    "Easter Island": (-27.12, -109.35), "Aland": (60.25, 20.366667), "Puerto Rico": (18.2208, -66.5901),
    "New Caledonia": (-20.9043, 165.6180), "Falkland Islands": (-51.7963, -59.5236),
    "British Indian Ocean Territory": (-7.3195, 72.4229), "Pitcairn": (-25.0663, -130.1005),
    "South Georgia": (-54.4296, -36.5879)
}

# Hover names come from country_converter's short names, which spell some
# microstates differently from the keys above.
for _alias, _name in {
    "Vatican": "Vatican City", "St. Lucia": "Saint Lucia",
    "St. Kitts and Nevis": "Saint Kitts and Nevis",
    "St. Vincent and the Grenadines": "Saint Vincent and the Grenadines",
    "Micronesia, Fed. Sts.": "Micronesia", "Cabo Verde": "Cape Verde",
    "St. Helena": "Saint Helena", "United States Virgin Islands": "US Virgin Islands",
    "St. Pierre and Miquelon": "Saint Pierre and Miquelon",
    "Wallis and Futuna Islands": "Wallis and Futuna", "Saint-Martin": "Saint Martin",
    "St. Barths": "Saint Barthelemy", "Curaçao": "Curacao",
    "Bonaire, Saint Eustatius and Saba": "Bonaire",
    "Cocos (Keeling) Islands": "Cocos Islands", "Macau": "Macao",
    "Åland Islands": "Aland",
}.items():
    MICROSTATES[_alias] = MICROSTATES[_name]

@st.cache_resource
def get_country_converter():
    return coco.CountryConverter()

cc = get_country_converter()

@st.cache_resource
def get_world_country_region_counts():
    """Total real-world country counts per Continent and per UN_Region, based on
    this app's own config.json country list (the authoritative set of selectable
    countries). Uses each country's own base classification, independent of any
    subdivision-level exclave overrides."""
    try:
        with open("config.json", encoding="utf-8") as f:
            cfg = json.load(f)
    except FileNotFoundError:
        return {}, {}
    countries = list(cfg.get('countries', {}).keys())
    if not countries:
        return {}, {}
    cont_vals = cc.convert(names=countries, to="continent", not_found=None)
    reg_vals = cc.convert(names=countries, to="UNregion", not_found=None)
    if isinstance(cont_vals, str): cont_vals = [cont_vals]
    if isinstance(reg_vals, str): reg_vals = [reg_vals]
    cont_counts = pd.Series(cont_vals).value_counts().to_dict()
    reg_counts = pd.Series(reg_vals).value_counts().to_dict()
    return cont_counts, reg_counts

# --- CSS & Styles ---
from utils import load_css
load_css()

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Noto+Color+Emoji&display=swap');

    div[data-testid="stMetric"] { background-color: #f0f2f6; padding: 10px; border-radius: 5px; }
    .main .block-container { max-width: 98%; padding-left: 1rem; padding-right: 1rem; }

    /* Sidebar controls (pill segmented style, matches Comparison page) */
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
    /* The sidebar's blanket `* { color: white }` rule (styles.css) targets
       these buttons' inner label text directly, which beats the color set
       on the <button> itself via inheritance — so it has to be re-asserted
       on the descendants too, or secondary (light pill) labels render
       invisible white-on-light. */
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
    /* Group switch: pill chips */
    .st-key-loc_group_bar button {
        border-radius: 20px !important;
        min-height: 0 !important;
        padding: 2px 14px !important;
    }
    .st-key-loc_group_bar button[kind="primary"],
    .st-key-loc_tree button[kind="primary"] {
        background-color: #3a3935 !important;
        border-color: #3a3935 !important;
    }
    .st-key-loc_group_bar button[kind="primary"] *,
    .st-key-loc_tree button[kind="primary"] * { color: #eae8dc !important; }
    .st-key-loc_group_bar button[kind="secondary"] {
        background-color: #d9d7cc !important;
        border-color: #d9d7cc !important;
    }
    .st-key-loc_group_bar button[kind="secondary"] * { color: #3a3935 !important; }

    /* The language tree: an outline on a solid panel, rows touching so the
       branch lines run on from one row to the next */
    .st-key-loc_tree {
        background-color: rgba(234, 232, 220, 0.94);
        border-radius: 14px;
        padding: 12px 16px;
    }
    .st-key-loc_tree [class*="st-key-loc_tree_fam_"] { margin-bottom: -4px; }
    .st-key-loc_tree [class*="st-key-loc_tree_row_"] {
        height: 28px;
        min-height: 28px;
        flex-wrap: nowrap;
    }
    .st-key-loc_tree [class*="st-key-loc_tree_row_"] > div { margin: 0 !important; }
    .ltree { display: flex; height: 28px; }
    .ltree span { position: relative; width: 22px; height: 28px; flex: none; }
    .ltree .v::before, .ltree .t::before, .ltree .l::before {
        content: ""; position: absolute; left: 10px; top: 0; bottom: 0;
        border-left: 1.5px solid #8f8d85;
    }
    .ltree .l::before { bottom: 50%; }
    .ltree .t::after, .ltree .l::after, .ltree .h::after {
        content: ""; position: absolute; left: 10px; right: 0; top: 50%;
        border-top: 1.5px solid #8f8d85;
    }
    .ltree .h::after { left: 0; right: 4px; }
    /* Names: small pills, groups in bold */
    .st-key-loc_tree [class*="st-key-loc_tree_p"] button {
        border-radius: 20px !important;
        min-height: 0 !important;
        height: 24px !important;
        padding: 0 10px !important;
        white-space: nowrap;
    }
    .st-key-loc_tree [class*="st-key-loc_tree_p"] button p { font-size: 0.85rem !important; }
    .st-key-loc_tree [class*="st-key-loc_tree_pg_"] button p { font-weight: 700 !important; }
    .st-key-loc_tree button[kind="secondary"] {
        background-color: #d9d7cc !important;
        border-color: #d9d7cc !important;
    }
    .st-key-loc_tree button[kind="secondary"] * { color: #3a3935 !important; }
    .st-key-loc_tree button[kind="secondary"]:hover { border-color: #8f8d85 !important; }
    /* Open / close arrows: a small round knob where the branches meet */
    .st-key-loc_tree [class*="st-key-loc_tree_x"] button {
        width: 22px !important;
        min-width: 22px !important;
        height: 22px !important;
        min-height: 0 !important;
        padding: 0 !important;
        border-radius: 50% !important;
        background-color: #c8c6bb !important;
        justify-content: center;
    }
    .st-key-loc_tree [class*="st-key-loc_tree_x"] button p {
        font-size: 0.8rem !important;
        line-height: 1 !important;
        color: #3a3935 !important;
    }
    .st-key-loc_tree [class*="st-key-loc_tree_x"] button:hover { background-color: #b3b1a6 !important; }
</style>
""", unsafe_allow_html=True)

# --- Data Loading (Cached & Optimized) ---
@st.cache_data
def load_data(mtime):
    try:
        df = pd.read_csv("./Data/Timeguessr_Stats.csv")
        df["Date"] = pd.to_datetime(df["Date"], errors='coerce')
        
        # --- SCORE IMPUTATION LOGIC (UPDATED) ---
        def fill_missing_scores(prefix, round_col_name):
            geo_col = f"{prefix} Geography Score"
            time_col = f"{prefix} Time Score"
            geo_min, geo_max = f"{geo_col} (Min)", f"{geo_col} (Max)"
            time_min, time_max = f"{time_col} (Min)", f"{time_col} (Max)"
            
            if not {geo_min, geo_max, time_min, time_max}.issubset(df.columns):
                return

            # 1. Impute Geo
            mask_geo_missing = df[geo_col].isna() & df[geo_min].notna() & df[geo_max].notna()
            if mask_geo_missing.any():
                df.loc[mask_geo_missing, geo_col] = (df.loc[mask_geo_missing, geo_min] + df.loc[mask_geo_missing, geo_max]) / 2

            # 2. Impute Time
            mask_time_missing = df[time_col].isna() & df[time_min].notna() & df[time_max].notna()
            if mask_time_missing.any():
                df.loc[mask_time_missing, time_col] = (df.loc[mask_time_missing, time_min] + df.loc[mask_time_missing, time_max]) / 2
            
            # 3. Recalculate Round Score if missing (Round Score = Geo + Time)
            if round_col_name and round_col_name in df.columns:
                mask_round_missing = df[round_col_name].isna() & df[geo_col].notna() & df[time_col].notna()
                if mask_round_missing.any():
                    df.loc[mask_round_missing, round_col_name] = df.loc[mask_round_missing, geo_col] + df.loc[mask_round_missing, time_col]

        m_col = 'Michael Round Score' if 'Michael Round Score' in df.columns else ('Michael Total Score' if 'Michael Total Score' in df.columns else None)
        s_col = 'Sarah Round Score' if 'Sarah Round Score' in df.columns else ('Sarah Total Score' if 'Sarah Total Score' in df.columns else None)

        fill_missing_scores('Michael', m_col)
        fill_missing_scores('Sarah', s_col)

        # Only rounds that both players played count anywhere on this page
        df = df[df[m_col or 'Michael Geography Score'].notna()
                & df[s_col or 'Sarah Geography Score'].notna()].copy()

        # --- TAIWAN DATA FIX ---
        mask_tw_data = (df['Country'] == 'China') & (df['Subdivision'] == 'Taiwan')
        df.loc[mask_tw_data, 'Country'] = 'Taiwan'
        df.loc[mask_tw_data, 'Subdivision'] = np.nan # Clear subdivision as it is now the country

        # Pre-calculate ISO, Continent, Region ONCE
        unique_c = df["Country"].dropna().unique()
        iso_map = dict(zip(unique_c, cc.convert(names=unique_c, to='ISO3', not_found=None)))
        cont_map = dict(zip(unique_c, cc.convert(names=unique_c, to="continent")))
        reg_map = dict(zip(unique_c, cc.convert(names=unique_c, to="UNregion")))
        
        # Palestine fix
        for k in unique_c:
            if "Palestine" in str(k): cont_map[k], reg_map[k] = "Asia", "Western Asia"

        df["ISO3"] = df["Country"].map(iso_map)
        df["Continent"] = df["Country"].map(cont_map)
        df["UN_Region"] = df["Country"].map(reg_map)
        
        # Written languages on signs (each place may have several, joined with LANG_SEP).
        # Recorded names are matched under the map's spelling of the region.
        subs = [SPLIT_CONFIG.get(i, {}).get('map', {}).get(s, s)
                for i, s in zip(df["ISO3"], df["Subdivision"])]
        df["Lang_Leaves"] = [leaves_for(i, s) for i, s in zip(df["ISO3"], subs)]
        # Replaced by the categories at the chosen depth in the Languages view
        df["Language"] = df["Lang_Leaves"]
        
        return df
    except FileNotFoundError:
        st.error("Stats file not found."); st.stop()

@st.cache_resource
def load_map():
    target_file = "./Data/Custom_World_Map_New.json"
    if not os.path.exists(target_file): return None, set()
    try:
        # Parsed with json rather than gpd.read_file, which needs pyogrio's GDAL
        # DLLs (blocked by Windows Smart App Control on some machines).
        with open(target_file, encoding="utf-8") as f:
            gdf = gpd.GeoDataFrame.from_features(json.load(f)["features"], crs="EPSG:4326")
        # make_valid(structure) preserves coordinates of already-valid geometries unlike
        # buffer(0) which rebuilds and perturbs shared edge coordinates even for valid polygons.
        # The structure method also always returns Polygon/MultiPolygon (no GeometryCollections).
        try:
            gdf['geometry'] = gpd.GeoSeries(
                shapely.make_valid(gdf['geometry'].values, method='structure'), crs=gdf.crs)
        except TypeError:
            # GEOS < 3.10: fall back to selective buffer(0) on invalid geometries only
            invalid_mask = ~gdf['geometry'].is_valid
            if invalid_mask.any():
                gdf.loc[invalid_mask, 'geometry'] = gdf.loc[invalid_mask, 'geometry'].buffer(0)
        
        # --- TAIWAN MAP FIX ---
        mask_tw = gdf['NAME'] == 'Taiwan'
        if 'ISO_SUB' in gdf.columns:
            mask_tw = mask_tw | (gdf['ISO_SUB'] == 'TW')
            
        iso_cols = [c for c in ['ISO3', 'iso3', 'adm0_a3'] if c in gdf.columns]
        if iso_cols:
            for col in iso_cols:
                gdf.loc[mask_tw, col] = 'TWN'
        else:
            gdf.loc[mask_tw, 'ISO3'] = 'TWN'
        
        gdf.loc[mask_tw, 'NAME'] = 'Taiwan'

        # Standardize
        iso_col = next((c for c in ['ISO3', 'iso3', 'adm0_a3'] if c in gdf.columns), None)
        if iso_col:
            gdf['ISO3'] = cc.convert(names=gdf[iso_col].tolist(), to='ISO3', not_found='UNK')
        else: gdf['ISO3'] = 'UNK'
        
        name_col = next((c for c in ['NAME', 'name', 'NAME_1', 'COUNTRY'] if c in gdf.columns), 'NAME')
        gdf['NAME'] = gdf[name_col].astype(str).str.strip()
        
        # Clean up territory suffixes to ensure they match standard subdivision/country names
        suffixes_to_remove = [' (UK)', ' (France)', ' (US)', ' (Netherlands)', ' (Denmark)', ' (Australia)', ' (New Zealand)', ' (China)']
        for suffix in suffixes_to_remove:
            gdf['NAME'] = gdf['NAME'].str.replace(suffix, '', regex=False)

        # UK territories use their short names, matching the Daily page's
        # Subdivision options (e.g. "Falkland Islands", not "... (Malvinas)")
        if 'COUNTRY' in gdf.columns:
            uk_dep = gdf['ISO3'].map(TERRITORY_PARENT_MAP) == 'GBR'
            gdf.loc[uk_dep, 'NAME'] = gdf.loc[uk_dep, 'COUNTRY']

        # Enrich Map Data
        clean_isos = [x for x in gdf['ISO3'].unique() if x != 'UNK']
        gdf['Continent'] = gdf['ISO3'].map(dict(zip(clean_isos, cc.convert(names=clean_isos, to="continent")))).fillna("Unknown")
        gdf['UN_Region'] = gdf['ISO3'].map(dict(zip(clean_isos, cc.convert(names=clean_isos, to="UNregion")))).fillna("Unknown")
        gdf['Lang_Leaves'] = [leaves_for(i, n) for i, n in zip(gdf['ISO3'], gdf['NAME'])]
        gdf['Language'] = gdf['Lang_Leaves']
        
        # Brussels is geographically enclosed by Flanders — subtract it so Brussels remains visible
        bru_rows = gdf[(gdf['ISO3'] == 'BEL') & (gdf['NAME'] == 'Brussels Capital Region')]
        fla_rows = gdf[(gdf['ISO3'] == 'BEL') & (gdf['NAME'] == 'Flanders')]
        if not bru_rows.empty and not fla_rows.empty:
            bru_geom = unary_union(bru_rows['geometry'].tolist())
            gdf.loc[fla_rows.index, 'geometry'] = gdf.loc[fla_rows.index, 'geometry'].apply(
                lambda g: g.difference(bru_geom).buffer(0)
            )

        return gdf, set(gdf['NAME'].unique())
    except Exception as e:
        st.error(f"Map error: {e}"); return None, set()

def _safe_union(geoms):
    """Merge geometries, using the much faster coverage_union_all where the inputs
    share edges cleanly and falling back to unary_union where they don't."""
    arr = geoms.values if hasattr(geoms, 'values') else np.asarray(list(geoms))
    if len(arr) == 0:
        return None
    if len(arr) == 1:
        return arr[0]
    try:
        result = shapely.coverage_union_all(arr)
        if result.is_valid:
            return result
    except Exception:
        pass
    try:
        result = unary_union(arr.tolist())
        return result if result.is_valid else result.buffer(0)
    except Exception:
        # Last resort: fix each geometry individually then retry
        return unary_union([g.buffer(0) for g in arr])

@st.cache_resource
def precompute_iso_merged(_gdf):
    """Pre-merge each country's subdivision polygons into one shape per ISO3 (runs once at startup).
    Merging is crack-free for topologically-consistent mapshaper output (see _safe_union)."""
    if _gdf is None: return None
    cols = [c for c in ['ISO3', 'Continent', 'UN_Region', 'Language', 'Lang_Leaves', 'geometry'] if c in _gdf.columns]
    sub = _gdf[cols].copy()
    attrs = sub.drop(columns='geometry').groupby('ISO3', as_index=False).first()
    geoms = sub.groupby('ISO3')['geometry'].agg(_safe_union).reset_index()
    iso_gdf = gpd.GeoDataFrame(attrs.merge(geoms, on='ISO3'), geometry='geometry', crs=_gdf.crs)
    iso_gdf['NAME'] = iso_gdf['ISO3']
    return iso_gdf

_stats_mtime = os.path.getmtime("./Data/Timeguessr_Stats.csv") if os.path.exists("./Data/Timeguessr_Stats.csv") else 0
data = load_data(_stats_mtime)
# Taken from every round played, so it does not move with the date range
DEFAULT_OPEN = {group: default_open(TREES[group], data[col]) for group, col in LEAF_COLS.items()}
# Every node with rounds ever, which decides the colours (stable over date ranges)
ALL_COUNTS = {group: count_nodes(TREES[group], data[col]) for group, col in LEAF_COLS.items()}
base_gdf, valid_map_names = load_map()
iso_gdf = precompute_iso_merged(base_gdf)

# Countries whose map supports subdivision splits (mirrors COUNTRIES_TO_KEEP_SPLIT in
# Build_Map.py). FIN only splits off Aland — its mainland is a single merged shape.
_splittable_isos = {
    'USA', 'GBR', 'FRA', 'NLD', 'ITA', 'CAN', 'DEU', 'POL',
    'SWE', 'JPN', 'AUS', 'CHN', 'CHE', 'HUN', 'GRC', 'DNK',
    'NOR', 'ESP', 'FIN', 'IRL', 'RUS', 'BRA', 'BEL',
    'NZL', 'IND', 'MEX', 'TUR', 'AUT', 'ZAF', 'VNM',
    'ROU', 'CMR', 'IRQ', 'BIH',
}

def _has_split_cases(iso):
    """Whether splitting this ISO would actually separate out more than one piece,
    given what's been played so far. True if a played round for this country has
    its own recorded Subdivision (e.g. a US state), or one of its dependent
    territories (e.g. Greenland/Faroe Islands for Denmark) has been played as its
    own location. A country lacking any such case (like Denmark, Norway, and
    Finland today — their mainlands have no recorded subdivisions and no
    Greenland/Svalbard/Aland round has appeared yet) is hidden from the Split
    Countries picker until one actually shows up; a lack of Subdivision is always
    the country's own main/mainland part, never a reason to treat it as split.
    """
    rows = data[data['ISO3'] == iso]
    if rows['Subdivision'].notna().any():
        return True
    return any(dep_iso for dep_iso, parent_iso in TERRITORY_PARENT_MAP.items()
               if parent_iso == iso and (data['ISO3'] == dep_iso).any())

_splittable_isos = {iso for iso in _splittable_isos if _has_split_cases(iso)}

# Build display-name → ISO3 dict (SPLIT_CONFIG names take priority for configured countries)
split_options = {}
for _iso, _cfg in SPLIT_CONFIG.items():
    if _iso in _splittable_isos:
        split_options[_cfg['name']] = _iso
_EXTRA_NAMES = {
    'JPN': 'Japan', 'GRC': 'Greece',
    'NOR': 'Norway', 'IRL': 'Ireland',
    'BRA': 'Brazil', 'MEX': 'Mexico',
    'SWE': 'Sweden', 'HUN': 'Hungary', 'DNK': 'Denmark',
    'FIN': 'Finland', 'NZL': 'New Zealand',
    'TUR': 'Turkiye', 'AUT': 'Austria',
    'ZAF': 'South Africa', 'VNM': 'Vietnam',
    'ROU': 'Romania', 'CMR': 'Cameroon', 'IRQ': 'Iraq', 'BIH': 'Bosnia and Herzegovina',
}
for _iso in sorted(_splittable_isos - set(SPLIT_CONFIG.keys())):
    split_options[_EXTRA_NAMES.get(_iso, _iso)] = _iso

# --- Geometry Functions ---

@st.cache_data
def generate_dynamic_map_layer(_gdf, _iso_gdf, active_iso_tuple, active_splits, active_subdivs_tuple, view_mode):
    """
    Generates map geometry only for active locations.
    Non-split countries use pre-merged ISO-level geometries (seam-free).
    Split countries and overseas territories use individual subdivision rows.
    All row operations are vectorized to preserve GeoDataFrame type throughout.
    The Languages view draws its own map (see place_shapes).
    """
    if _gdf is None: return None

    active_subdivs = {k: set(v) for k, v in active_subdivs_tuple}
    active_iso_set = set(active_iso_tuple)

    # 1. Expand active ISOs to include territory dependencies
    isos_to_fetch = set(active_iso_set)
    for dep_iso, parent_iso in TERRITORY_PARENT_MAP.items():
        if parent_iso in isos_to_fetch:
            isos_to_fetch.add(dep_iso)

    # 2. Route ISOs to their source:
    #    territories → _gdf (need real geometry + parent attribute reassignment)
    #    split countries → _gdf (individual subdivisions)
    #    everything else → _iso_gdf (pre-merged, seam-free)
    territory_isos = {iso for iso in isos_to_fetch
                      if iso in TERRITORY_PARENT_MAP and iso not in active_iso_set}
    split_isos_active = set(active_splits) & isos_to_fetch
    non_split_non_territory = isos_to_fetch - split_isos_active - territory_isos

    parts = []
    if non_split_non_territory and _iso_gdf is not None:
        parts.append(_iso_gdf[_iso_gdf['ISO3'].isin(non_split_non_territory)].copy())
    if split_isos_active or territory_isos:
        parts.append(_gdf[_gdf['ISO3'].isin(split_isos_active | territory_isos)].copy())

    if not parts: return None
    work_gdf = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), geometry='geometry')
    if work_gdf.empty: return None

    # 3. Set ISO3_Effective; reassign Continent/UN_Region for territories (vectorized)
    work_gdf['ISO3_Effective'] = work_gdf['ISO3']
    for dep_iso, parent_iso in TERRITORY_PARENT_MAP.items():
        if parent_iso not in active_iso_set: continue
        dep_mask = (work_gdf['ISO3'] == dep_iso) & ~work_gdf['ISO3'].isin(active_iso_set)
        if not dep_mask.any(): continue
        work_gdf.loc[dep_mask, 'ISO3_Effective'] = parent_iso
        parent_rows = _gdf[_gdf['ISO3'] == parent_iso]
        if not parent_rows.empty:
            p = parent_rows.iloc[0]
            for col in ('Continent', 'UN_Region'):
                if col in work_gdf.columns and col in parent_rows.columns:
                    work_gdf.loc[dep_mask, col] = p[col]

    # 4. Filter subdivisions for split countries (vectorized)
    if active_splits:
        is_territory = work_gdf['ISO3'] != work_gdf['ISO3_Effective']
        not_in_split  = ~work_gdf['ISO3_Effective'].isin(active_splits)
        split_allowed = pd.Series(False, index=work_gdf.index)
        for iso, allowed_set in active_subdivs.items():
            if iso not in active_splits: continue
            row_mask = ((work_gdf['ISO3_Effective'] == iso) &
                        (work_gdf['ISO3'] == work_gdf['ISO3_Effective']))
            split_allowed |= row_mask & work_gdf['NAME'].isin(allowed_set)
        work_gdf = work_gdf[is_territory | not_in_split | split_allowed]

    if work_gdf.empty: return None

    # 5. Assign dissolve key (vectorized)
    attr_col = {'Continents': 'Continent', 'UN Regions': 'UN_Region'}.get(view_mode)
    if attr_col and attr_col in work_gdf.columns:
        key_series = work_gdf[attr_col].astype(str)
    else:
        key_series = work_gdf['ISO3_Effective']

    if active_splits:
        split_mask = work_gdf['ISO3_Effective'].isin(active_splits)
        if view_mode == "Countries":
            key_series = key_series.copy()
            key_series[split_mask] = work_gdf.loc[split_mask, 'NAME']
        elif attr_col and attr_col in work_gdf.columns:
            key_series = key_series.copy()
            key_series[split_mask] = (work_gdf.loc[split_mask, 'ISO3_Effective'] + '___' +
                                      work_gdf.loc[split_mask, attr_col].fillna('').astype(str))

    work_gdf['Dissolve_Key'] = key_series
    geom_groups = work_gdf.groupby('Dissolve_Key')['geometry'].agg(_safe_union).reset_index()
    dissolved = gpd.GeoDataFrame(geom_groups, geometry='geometry', crs=work_gdf.crs)
    dissolved['geometry'] = dissolved['geometry'].simplify(tolerance=0.005, preserve_topology=True)
    # 3 decimals is ~100 m: invisible at world zoom, and much less to send to the browser
    dissolved['geometry'] = shapely.transform(dissolved['geometry'].values, lambda c: np.round(c, 3))
    return json.loads(dissolved.to_json())

@st.cache_resource
def place_shapes(_gdf, _iso_gdf, language_group):
    """Every place on the map as one shape, for the Languages view: a whole
    country, or each of its regions where they differ in language.

    Returns (places, regional ISO3s, aliases). `places` maps a place id
    ("ISO3|region") to (iso, region, leaves with the main one first, geometry).
    Aliases map (parent ISO3, name) to the id of a territory that rounds record
    as a region of its parent, like Gibraltar under the United Kingdom."""
    leaf_col = LEAF_COLS[language_group]
    gdf = _gdf[_gdf['ISO3'] != 'UNK']
    per_iso = gdf.groupby('ISO3')[leaf_col].nunique()
    regional = set(per_iso[per_iso > 1].index)

    places = {}
    for iso, leaves, geom in zip(_iso_gdf['ISO3'], _iso_gdf[leaf_col], _iso_gdf['geometry']):
        if iso != 'UNK' and iso not in regional:
            places[f"{iso}|"] = (iso, "", leaves, geom)
    for (iso, name), group in gdf[gdf['ISO3'].isin(regional)].groupby(['ISO3', 'NAME']):
        places[f"{iso}|{name}"] = (iso, name, group[leaf_col].iloc[0], _safe_union(group['geometry']))

    aliases = {}
    for iso, name in gdf[gdf['ISO3'].isin(TERRITORY_PARENT_MAP.keys())][['ISO3', 'NAME']].drop_duplicates().values:
        if iso not in regional:
            aliases[(TERRITORY_PARENT_MAP[iso], name)] = f"{iso}|"
    return places, frozenset(regional), aliases


@st.cache_data(max_entries=64)
def merged_areas(_places, language_group, groups):
    """Dissolves places into one shape per area. `groups` is a tuple of
    (area key, place ids). Returns {key: (geojson geometry, label points)}:
    a label point (lon, lat, area, width) for each piece big enough to carry a name."""
    out = {}
    for key, pids in groups:
        geom = _safe_union([_places[p][3] for p in pids])
        geom = shapely.make_valid(geom.simplify(0.005, preserve_topology=True))
        polys = [g for g in getattr(geom, 'geoms', [geom]) if g.geom_type == 'Polygon']
        # The biggest piece, and up to three more that are sizeable on their own
        labels = []
        for i, poly in enumerate(sorted(polys, key=lambda g: -g.area)):
            if poly.area < (2.5 if i == 0 else 20) or i > 3:   # square degrees
                break
            pt = polylabel(poly, tolerance=0.3)
            x0, y0, x1, y1 = poly.bounds
            # Kept off the top edge, where names would be cut off
            labels.append((pt.x, min(pt.y, 70), poly.area, x1 - x0))
        geom = shapely.transform(geom, lambda c: np.round(c, 3))
        out[key] = (shapely.geometry.mapping(geom), labels)
    return out


NEUTRAL = "#8f8d85"          # English: the familiar one
NO_ROUNDS = "#c8c6bb"
_LIGHTNESS = (0.44, 0.62, 0.34, 0.54)


def _hsl(h, s, l):
    import colorsys
    r, g, b = colorsys.hls_to_rgb(h % 1.0, l, s)
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def node_colours(tree, open_nodes, counts):
    """A colour for every node, given which groups are open. The categories
    shown run round the colour wheel in tree order, each taking a slice sized by
    its rounds (square-rooted), with a gap between families. So related languages
    get related colours and the busiest ones end up furthest apart; neighbours
    also alternate light and dark. An open group takes the middle of its
    branches' colours. `counts` decides which nodes have rounds to show."""
    neutral = {'English'}
    stops = []                              # (node, centre of its slice)
    pos = 0.0
    family_gap, branch_gap = 3.0, 1.0
    def walk(node, depth):
        nonlocal pos
        if node in neutral:
            return
        kids = [k for k in tree.children[node] if counts.get(k) and k not in neutral]
        if node in open_nodes and kids:
            for i, kid in enumerate(kids):
                if i and depth == 1:
                    pos += branch_gap
                walk(kid, depth + 1)
        else:
            width = math.sqrt(counts.get(node, 1))
            stops.append((node, pos + width / 2))
            pos += width
    for i, root in enumerate(r for r in tree.roots if counts.get(r) and r not in neutral):
        if i:
            pos += family_gap
        walk(root, 1)

    colours = {n: NEUTRAL for n in neutral}
    span = max(pos + family_gap, 1)
    hue = {}
    for k, (node, p) in enumerate(stops):
        hue[node] = 0.6 + p / span           # start at blue
        colours[node] = _hsl(hue[node], 0.58, _LIGHTNESS[k % len(_LIGHTNESS)])
    for node in tree.parent:
        if node not in colours:
            inside = [hue[n] for n in hue if node in tree.ancestors(n)]
            colours[node] = _hsl(sum(inside) / len(inside), 0.5, 0.44) if inside else NEUTRAL
    return colours

# --- Stats Calculation ---

@st.cache_data
def calculate_stats(df, active_splits, view_mode, metric, score_mode):
    df_work = df.copy()
    if df_work.empty:
        return pd.DataFrame(columns=['Join_Key', 'Count'])
    if view_mode == "Languages":
        df_work = explode_languages(df_work)
    
    # 1. Determine Join Key
    def get_key(row):
        iso = row['ISO3']
        sub = row.get('Subdivision')
        if iso in active_splits and pd.notna(sub):
            return sub
        return iso
        
    df_work['Join_Key'] = df_work.apply(get_key, axis=1)

    # 2. Handle View Mode Aggregation Mapping (Region/Continent/Language)
    if view_mode != "Countries":
        def get_agg_key(row):
            iso = row['ISO3']
            attr_val = None
            if view_mode == "Continents": attr_val = row['Continent']
            elif view_mode == "UN Regions": attr_val = row['UN_Region']
            elif view_mode == "Languages": attr_val = row['Language']

            if iso in active_splits: 
                return f"{iso}___{attr_val}"
            return attr_val
        
        df_work['Join_Key'] = df_work.apply(get_agg_key, axis=1)

    # 3. Calculate Scores
    max_p = 10000 if score_mode == "Total Score" else 5000

    if score_mode == "Total Score":
        df_work['Michael Selected'] = df_work["Michael Geography Score"].fillna(0) + df_work["Michael Time Score"].fillna(0)
        df_work['Sarah Selected'] = df_work["Sarah Geography Score"].fillna(0) + df_work["Sarah Time Score"].fillna(0)
    elif score_mode == "Geography Score":
        df_work['Michael Selected'] = df_work["Michael Geography Score"].fillna(0)
        df_work['Sarah Selected'] = df_work["Sarah Geography Score"].fillna(0)
    else: # Time
        df_work['Michael Selected'] = df_work["Michael Time Score"].fillna(0)
        df_work['Sarah Selected'] = df_work["Sarah Time Score"].fillna(0)

    # Win Logic
    df_work['Michael Win'] = (df_work['Michael Selected'] > df_work['Sarah Selected']).astype(int)
    df_work['Sarah Win'] = (df_work['Sarah Selected'] > df_work['Michael Selected']).astype(int)
    df_work['Games'] = 1

    # 4. Aggregate
    agg_cols = {
        'Games': 'sum',
        'Michael Selected': 'sum', 
        'Sarah Selected': 'sum',
        'Michael Win': 'sum',
        'Sarah Win': 'sum',
        'Country': 'first',
        'Continent': 'first',
        'UN_Region': 'first',
        'ISO3': 'first',
        'Language': 'first'
    }
    
    grouped = df_work.groupby('Join_Key').agg(agg_cols).rename(columns={
        "Games": "Count",
        "Country": "Country_Name",
        "Continent": "Continent_Name",
        "UN_Region": "Region_Name",
        "ISO3": "ISO_Code",
        "Language": "Language_Name"
    }).reset_index()

    # 5. Post-Aggregation Calcs
    grouped['Total Possible'] = grouped['Count'] * max_p
    grouped['Michael Accuracy'] = grouped['Michael Selected'] / grouped['Total Possible']
    grouped['Sarah Accuracy'] = grouped['Sarah Selected'] / grouped['Total Possible']
    grouped['Combined'] = grouped['Michael Selected'] + grouped['Sarah Selected']
    grouped['Michael Share Ratio'] = grouped.apply(lambda x: x['Michael Selected'] / x['Combined'] if x['Combined'] > 0 else 0.5, axis=1)
    grouped['Sarah Share Ratio'] = 1 - grouped['Michael Share Ratio']

    # Max/Min Scores
    mm = df_work.groupby('Join_Key')[['Michael Selected', 'Sarah Selected']].agg(['max', 'min'])
    mm.columns = [f"{c[0]}_{c[1]}" for c in mm.columns]
    grouped = grouped.merge(mm, on='Join_Key', how='left')

    # 9. Hover Names
    unique_keys = grouped['Join_Key'].unique()
    iso_keys = [k for k in unique_keys if isinstance(k, str) and len(k) == 3 and k.isupper()]
    simple_names = {}
    if iso_keys:
        converted = coco.convert(names=iso_keys, to='name_short', not_found=None)
        if isinstance(converted, str): converted = [converted]
        simple_names = dict(zip(iso_keys, converted))

    def get_label(row):
        key = row['Join_Key']
        iso = row['ISO_Code']

        if view_mode == "Countries" and iso == "VAT": return "Vatican City"
        
        if view_mode != "Countries" and iso in active_splits:
            base_name = SPLIT_CONFIG.get(iso, {}).get('name', simple_names.get(iso, str(iso)))
            suffix = ""
            if view_mode == "UN Regions": suffix = row['Region_Name']
            elif view_mode == "Continents": suffix = row['Continent_Name']
            elif view_mode == "Languages": suffix = row['Language_Name']
            return f"{base_name}, {suffix}"
            
        if view_mode == "Countries" and iso in active_splits:
            if key != iso:
                country_nice = SPLIT_CONFIG.get(iso, {}).get('name', row['Country_Name'])
                return f"{key}, {country_nice}"
        
        if key in SPLIT_CONFIG: return SPLIT_CONFIG[key]['name']
        if key in simple_names: return simple_names[key]
        return str(key)

    grouped['Hover_Name'] = grouped.apply(get_label, axis=1)

    # 10. Recent Location Logic
    if 'Date' in df_work.columns:
        latest = df_work.sort_values('Date', ascending=False).drop_duplicates('Join_Key')
        grouped = grouped.merge(latest[['Join_Key', 'Date', 'City', 'Subdivision', 'Country']], on='Join_Key', how='left')
        grouped['Last_Date'] = grouped['Date']
        
        def fmt_loc(r):
            parts = [str(x).strip() for x in [r['City'], r['Subdivision'], r['Country']] if pd.notna(x) and str(x).strip()]
            return ", ".join(dict.fromkeys(parts))
        grouped['Most Recent Location'] = grouped.apply(fmt_loc, axis=1)

    # 11. Unique Locations Count — dedupe on City+Subdivision+Country (not City alone) so
    # same-named cities in different subdivisions/countries (e.g. Paris, France vs Paris, TX)
    # count as distinct locations instead of collapsing into one.
    if {'City', 'Subdivision', 'Country'}.issubset(df_work.columns):
        city_valid = df_work[df_work['City'].notna() & (df_work['City'].astype(str).str.strip() != '')].copy()
        city_valid['_Loc_Key'] = (
            city_valid['City'].astype(str).str.strip() + '||' +
            city_valid['Subdivision'].fillna('').astype(str).str.strip() + '||' +
            city_valid['Country'].fillna('').astype(str).str.strip()
        )
        uniq_locs = city_valid.groupby('Join_Key')['_Loc_Key'].nunique().rename('Unique Locations')
        grouped = grouped.merge(uniq_locs, on='Join_Key', how='left')
        grouped['Unique Locations'] = grouped['Unique Locations'].fillna(0).astype(int)
    else:
        grouped['Unique Locations'] = 0

    return grouped

def create_styled_table(df):
    header_style = "background-color: #d9d7cc; border-bottom: 2px solid #8f8d85; padding: 10px; text-align: left; color: #696761; font-weight: 600;"
    header_center = "background-color: #d9d7cc; border-bottom: 2px solid #8f8d85; padding: 10px; text-align: center; color: #696761; font-weight: 600;"
    
    row_style = "border-bottom: 1px solid #d9d7cc;"
    cell_style = "padding: 8px; color: #696761;"
    cell_center = "padding: 8px; text-align: center; color: #696761;"
    
    html = '<table style="width:100%; border-collapse: collapse; font-family: Poppins, Arial, sans-serif; font-size: 13px;">'
    
    html += "<thead><tr>"
    for col in df.columns:
        s = header_style if col == "Location" else header_center
        html += f"<th style='{s}'>{col}</th>"
    html += "</tr></thead><tbody>"
    
    for _, row in df.iterrows():
        html += f"<tr style='{row_style}'>"
        for col in df.columns:
            val = row[col]
            style = cell_style if col == "Location" else cell_center
            content = str(val)
            
            if col == "Count" or col == "Unique Locations" or "Rank" in col or "Highest Score" in col or "Lowest Score" in col:
                content = f"{int(val):,}"
            elif col == "Games per Location":
                content = f"{val:.1f}"
            elif col == "Score Advantage":
                if pd.isna(val):
                    content = "-"
                else:
                    if val > 0:
                        style = style.replace("#696761", COLORS['michael'])
                        content = f"+{val:.1%}"
                    elif val < 0:
                        style = style.replace("#696761", COLORS['sarah'])
                        content = f"+{abs(val):.1%}"
                    else:
                        content = "0.0%"
            elif "Win Rate" in col:
                if pd.isna(val):
                    content = "-"
                else:
                    content = f"{val:.1%}"
                    m_rate = row.get("Michael Win Rate", 0)
                    s_rate = row.get("Sarah Win Rate", 0)
                    
                    if "Michael" in col:
                         style = style.replace("#696761", COLORS['michael'])
                         if m_rate > s_rate: style += " font-weight: bold;"
                    elif "Sarah" in col:
                         style = style.replace("#696761", COLORS['sarah'])
                         if s_rate > m_rate: style += " font-weight: bold;"
                        
            elif "Ratio" in col or "Accuracy" in col:
                if pd.isna(val):
                    content = "-"
                else:
                    content = f"{val:.1%}"
                    if "Michael" in col:
                        style = style.replace("#696761", COLORS['michael'])
                    elif "Sarah" in col:
                        style = style.replace("#696761", COLORS['sarah'])
            
            html += f"<td style='{style}'>{content}</td>"
        html += "</tr>"
    
    html += "</tbody></table>"
    return html

@st.fragment
def render_table(final_df, disp, coverage_col_name, def_sort_col, def_sort_idx):
    """Sort controls plus table. As a fragment, changing the sort reruns only this,
    not the whole page and map."""
    col_opts = list(final_df.columns)
    try: idx_col = col_opts.index(def_sort_col)
    except: idx_col = 0

    sort_c1, sort_c2 = st.columns([3, 1])
    with sort_c1:
        sort_col = st.selectbox("Sort By", options=col_opts, index=idx_col)
    with sort_c2:
        sort_dir = st.selectbox("Order", options=["Descending", "Ascending"], index=def_sort_idx)
    
    ascending = sort_dir == "Ascending"
    if coverage_col_name and sort_col == coverage_col_name and '_coverage_pct' in disp.columns:
        final_df = (
            final_df.assign(_sort_pct=disp['_coverage_pct'])
            .sort_values(by='_sort_pct', ascending=ascending)
            .drop(columns='_sort_pct')
        )
    else:
        final_df = final_df.sort_values(by=sort_col, ascending=ascending)

    st.markdown(create_styled_table(final_df), unsafe_allow_html=True)

# --- Sidebar ---
tbd_display_list = []

_HR = '<hr style="border:none;border-top:1px solid #d9d7cc;margin:1px 24px 12px 24px;">'


def _pill_group(state_key, default, options, key_prefix, per_row=2):
    """Segmented pill-button control (matches Comparison / Electoral College).
    `options` is a list of (button_label, stored_value). Returns the selected value.

    Uses an on_click callback rather than an inline `st.rerun()`. Streamlit runs
    on_click callbacks (and applies their session_state writes) before the script
    reruns, so this button's own value is correctly reflected on the very next
    render with only the one rerun the click already triggers. A manual
    `st.rerun()` here previously forced a *second*, immediate rerun stacked on
    top of that natural one, which could race an just-submitted, not-yet-applied
    value from another widget (e.g. the Split Countries multiselect) and cause
    it to be silently dropped — this pattern avoids that entirely.
    """
    cur = st.session_state.get(state_key, default)
    cols = []
    for _ in range(0, len(options), per_row):
        cols.extend(st.columns(per_row))
    for col, (label, value) in zip(cols, options):
        with col:
            st.button(label, key=f"{key_prefix}_{value}", use_container_width=True,
                      type="primary" if cur == value else "secondary",
                      on_click=lambda v=value: st.session_state.__setitem__(state_key, v))
    return cur


with st.sidebar:
    st.markdown("<h2 style='text-align:center;'>Settings</h2>", unsafe_allow_html=True)

    map_metric = _pill_group(
        'loc_map_metric', 'Count',
        [("Count", "Count"), ("Compare", "Comparison"), ("Michael", "Michael"), ("Sarah", "Sarah")],
        'loc_mm')

    # Hidden in "Count" mode since the score mode (Total/Geo/Time) has no effect
    # on a games-played count. All other widgets below use explicit `key=`
    # values, so conditionally skipping this block doesn't disturb their state.
    if map_metric == "Count":
        score_mode = st.session_state.get('loc_score_mode', 'Total Score')
    else:
        st.markdown(_HR, unsafe_allow_html=True)
        score_mode = _pill_group(
            'loc_score_mode', 'Total Score',
            [("Total", "Total Score"), ("Geo", "Geography Score"), ("Time", "Time Score")],
            'loc_sm', per_row=3)

    st.markdown(_HR, unsafe_allow_html=True)
    view_mode = _pill_group(
        'loc_view_mode', 'Countries',
        [("Countries", "Countries"), ("Regions", "UN Regions"),
         ("Continents", "Continents"), ("Languages", "Languages")],
        'loc_vm')

    language_group = 'Languages'
    tree = TREES[language_group]
    leaf_col = LEAF_COLS[language_group]
    # The groups opened in the tree above the map
    open_nodes = tree.close(st.session_state.get(f'loc_open_{language_group}',
                                                 DEFAULT_OPEN[language_group]))
    # Set by the chips above the map: one node whose every place is shown
    picked_language = "All"
    if view_mode == "Languages":
        picked_language = st.session_state.get('loc_language_pick', 'All')
        # A pick hidden inside a group that was closed again is dropped
        if picked_language not in tree.parent or not open_nodes.issuperset(tree.ancestors(picked_language)):
            picked_language = "All"

    st.markdown(_HR, unsafe_allow_html=True)
    sel_splits = st.multiselect("Split Countries:", sorted(split_options.keys()), default=[],
                                 key="loc_split_countries")

    if "Date" in data.columns:
        min_d = data[data['Country'].notna()]["Date"].min().date()
        max_d = data["Date"].max().date()
        sel_dates = st.slider("Select Date Range:", min_d, max_d, (min_d, max_d), format="MM/DD/YY",
                               key="loc_date_range")
        filtered_data = data[(data["Date"].dt.date >= sel_dates[0]) & (data["Date"].dt.date <= sel_dates[1])].copy()
    else: filtered_data = data.copy()

    active_splits = set()
    for display_name in sel_splits:
        iso = split_options[display_name]
        active_splits.add(iso)
        mask = filtered_data['ISO3'] == iso
        if mask.any():
            cfg = SPLIT_CONFIG.get(iso, {})
            name_map = cfg.get('map', {})
            if name_map:
                filtered_data.loc[mask, 'Subdivision'] = filtered_data.loc[mask, 'Subdivision'].replace(name_map)
                if valid_map_names:
                    bad = filtered_data[mask & filtered_data['Subdivision'].notna() & ~filtered_data['Subdivision'].isin(valid_map_names)]
                    if not bad.empty:
                        st.error(f"Unknown subdivision in {display_name}: {bad['Subdivision'].unique()}")
                        st.stop()
    
    # Filter TBD Languages for Display
    if view_mode == "Languages":
        tbd_mask = filtered_data['Lang_Leaves'] == "Other"
        if tbd_mask.any():
            tbd_df = filtered_data[tbd_mask]
            for _, r in tbd_df[['Country', 'Subdivision']].drop_duplicates().iterrows():
                name = r['Country']
                if pd.notna(r['Subdivision']) and str(r['Subdivision']).strip():
                    name += f" ({r['Subdivision']})"
                tbd_display_list.append(name)
            
            filtered_data = filtered_data[~tbd_mask]

        # Each round's languages as shown at the opened depth
        shown = {x: tree.categories(x, open_nodes) for x in filtered_data[leaf_col].unique()}
        filtered_data = filtered_data.assign(Language=filtered_data[leaf_col].map(shown))

    active_splits_frozen = frozenset(active_splits)

    # Main Calculation
    stats = calculate_stats(filtered_data, active_splits_frozen, view_mode, map_metric, score_mode)

    st.markdown(_HR, unsafe_allow_html=True)
    # The slider tops out just above the second-largest group, so the largest
    # one is always left to show. Streamlit forgets a slider's value when its
    # bounds change, so the choice is remembered separately and restored.
    counts = sorted(stats['Count'].unique(), reverse=True)
    if len(counts) > 1:
        slider_max = int(counts[1]) + 1
    else:
        slider_max = int(counts[0]) if counts else 1

    st.session_state.setdefault('loc_min_games_choice', 0)
    st.session_state['loc_min_games'] = min(st.session_state['loc_min_games_choice'], slider_max)
    min_count = st.slider(
        "Min Games:", 0, slider_max, key="loc_min_games",
        on_change=lambda: st.session_state.__setitem__(
            'loc_min_games_choice', st.session_state['loc_min_games']))

    stats = stats[stats['Count'] >= min_count]

st.markdown("## Locations")

if tbd_display_list:
    st.info(f"**TBD Languages:** The following locations are excluded from the map/stats because their language is not yet categorized: {', '.join(sorted(list(set(tbd_display_list))))}")

# --- Language tree ---
# Drawn before the empty check so there is always a way to switch back.
# The tree shows every node with rounds, at the depth the user has opened, as
# an outline with branch lines. ▸ opens a group, ▾ closes it again, and a name
# picks that node for the map. Opening a node opens everything above it, so its
# relatives show at their own level.
def _set_open(nodes):
    st.session_state[f'loc_open_{language_group}'] = tuple(tree.close(nodes))


def _open(node):
    _set_open(open_nodes | {node})


def _close(node):
    _set_open({n for n in open_nodes if n != node and node not in tree.ancestors(n)})


def _pick(node):
    current = st.session_state.get('loc_language_pick', 'All')
    st.session_state['loc_language_pick'] = 'All' if node == current else node


def _jump():
    """Open the tree down to the chosen node, so it shows on its own."""
    node = st.session_state.get('loc_tree_jump')
    if node:
        _set_open(open_nodes | set(tree.ancestors(node)))
    st.session_state['loc_tree_jump'] = None


def _path(node):
    return " › ".join(reversed(tree.ancestors(node)))


if view_mode == "Languages":
    node_counts = count_nodes(tree, filtered_data[leaf_col])
    # The map's colours: each shown pill carries its own as a dot, so the tree
    # is the map's key
    colours = node_colours(tree, open_nodes, ALL_COUNTS[language_group])
    st.html("<style>" + "".join(
        f'.st-key-loc_tree_p{"g" if tree.is_group(n) else "l"}_{tree.order[n]} button::before'
        f'{{content:"";display:inline-block;flex:none;width:10px;height:10px;'
        f'border-radius:50%;margin-right:6px;background:{colours[n]};}}'
        for n in node_counts if n not in open_nodes) + "</style>")

    def _rank(node):
        return (-node_counts.get(node, 0), tree.order[node])

    def _shown(nodes):
        keep = set()
        if picked_language != "All":
            keep = {picked_language, *tree.ancestors(picked_language)}
        return sorted((x for x in nodes if node_counts.get(x) or x in keep), key=_rank)

    # Branch line pieces, one per level: │ carries on past, ├ branches off,
    # └ is the last branch, ─ reaches over to a leaf's name, blank is a gap
    _PIECES = {'│': 'v', '├': 't', '└': 'l', '─': 'h', ' ': 'b'}

    def _row(node, lines):
        i = tree.order[node]
        group = tree.is_group(node)
        if not group:
            lines += '─' if lines else ' '
        with st.container(key=f"loc_tree_row_{i}", horizontal=True, gap=None,
                          vertical_alignment="center"):
            if lines:
                st.html('<div class="ltree">' + ''.join(
                    f'<span class="{_PIECES[c]}"></span>' for c in lines) + '</div>',
                        width=22 * len(lines))
            if group:
                is_open = node in open_nodes
                st.button("▾" if is_open else "▸", key=f"loc_tree_x{'o' if is_open else 'c'}_{i}",
                          type="tertiary",
                          help=f"Merge {node} back together" if is_open else f"Split {node} up",
                          on_click=_close if is_open else _open, args=(node,))
            st.button(f"{node} · {node_counts.get(node, 0)}",
                      key=f"loc_tree_p{'g' if group else 'l'}_{i}",
                      help=_path(node) or None,
                      type="primary" if node == picked_language else "secondary",
                      on_click=_pick, args=(node,))

    def _subtree(node, lines=''):
        _row(node, lines)
        if node in open_nodes:
            # Below this node its own branch line carries on only if it has later siblings
            carry = lines[:-1] + ('│' if lines.endswith('├') else ' ') if lines else ''
            kids = _shown(tree.children[node])
            for k, kid in enumerate(kids):
                _subtree(kid, carry + ('└' if k == len(kids) - 1 else '├'))

    def _height(node):
        if node not in open_nodes:
            return 1
        return 1 + sum(_height(k) for k in _shown(tree.children[node]))

    with st.container(key="loc_group_bar", horizontal=True, vertical_alignment="center"):
        st.button("Default", key="loc_tree_default", on_click=_set_open,
                  args=(DEFAULT_OPEN[language_group],),
                  help=f"Open each group with at least two branches of {DEFAULT_SPLIT_MIN}+ rounds")
        st.button("Top groups only", key="loc_tree_none", on_click=_set_open, args=(set(),),
                  help="Merge everything back into its writing system")
        st.button("Every language",
                  key="loc_tree_all", help="Open every group",
                  on_click=_set_open, args=({n for n in tree.parent if tree.is_group(n)},))
        st.selectbox("Jump to", options=[n for n in tree.parent if node_counts.get(n)],
                     index=None, key="loc_tree_jump", on_change=_jump,
                     placeholder="Jump to…", label_visibility="collapsed", width=230,
                     format_func=lambda n: f"{n}  ({_path(n)})" if tree.ancestors(n) else n)
        if picked_language != "All":
            st.button("Show all", key="loc_tree_all_pick", type="secondary",
                      on_click=_pick, args=(picked_language,))

    # Each family's tree goes whole into one column, the columns kept about even
    roots = _shown(tree.roots)
    heights = [_height(r) for r in roots]
    n_cols = min(4, len(roots)) or 1
    columns = [[] for _ in range(n_cols)]
    col, filled, left = 0, 0, sum(heights)
    for root, h in zip(roots, heights):
        # Move on once this column holds its share of what is left
        if columns[col] and col < n_cols - 1 and filled + h > (left + filled) / (n_cols - col):
            col, filled = col + 1, 0
        columns[col].append(root)
        filled += h
        left -= h
    with st.container(key="loc_tree"):
        for col, col_roots in zip(st.columns(n_cols, gap="small"), columns):
            with col:
                for root in col_roots:
                    with st.container(key=f"loc_tree_fam_{tree.order[root]}", gap=None):
                        _subtree(root)

if stats.empty:
    st.info("No rounds that you both played match these settings.")
    st.stop()

# --- Map Generation ---

if not filtered_data.empty:
    map_data = explode_languages(filtered_data) if view_mode == "Languages" else filtered_data.copy()
    map_data['Join_Key'] = map_data['ISO3'] 
    
    if active_splits:
         if view_mode == "Countries":
            mask_split = map_data['ISO3'].isin(active_splits) & map_data['Subdivision'].notna()
            map_data.loc[mask_split, 'Join_Key'] = map_data.loc[mask_split, 'Subdivision']
    
    if view_mode != "Countries":
        mask_not_split = ~map_data['ISO3'].isin(active_splits)
        
        attr_col = None
        if view_mode == "Continents": attr_col = "Continent"
        elif view_mode == "UN Regions": attr_col = "UN_Region"
        elif view_mode == "Languages": attr_col = "Language"
        
        if attr_col:
            map_data.loc[mask_not_split, 'Join_Key'] = map_data.loc[mask_not_split, attr_col]
            
            if active_splits:
                mask_split = map_data['ISO3'].isin(active_splits)
                if mask_split.any():
                    map_data.loc[mask_split, 'Join_Key'] = map_data.loc[mask_split, 'ISO3'] + "___" + map_data.loc[mask_split, attr_col].astype(str)

active_keys = set(stats['Join_Key'].unique())
active_iso_tuple = tuple(map_data[map_data['Join_Key'].isin(active_keys)]['ISO3'].unique()) if not stats.empty else ()

active_subdivs = {}
if active_splits:
    for iso in active_splits:
        iso_rows = map_data[map_data['ISO3'] == iso]
        subs = set(iso_rows.loc[iso_rows['Subdivision'].notna(), 'Subdivision'].astype(str).str.strip().unique())
        # A played round with no recorded Subdivision is the country's own
        # main/mainland part (e.g. a Denmark round that isn't Greenland or the
        # Faroe Islands) — allow the map's own ISO3-named mainland shape
        # (see FIN_REGION_MAP/the Denmark rename in Build_Map.py)
        # through the split-country filter below so it isn't dropped for lack
        # of a matching subdivision name.
        if iso_rows['Subdivision'].isna().any():
            subs.add(iso)
        active_subdivs[iso] = tuple(subs)

active_subdivs_tuple = tuple(active_subdivs.items())

# --- Language map ---
# Places that use the same languages, at the depth opened in the
# tree, are merged into one area with no borders inside it and named on the map.
# A mixed place, like bilingual Bern, belongs to an area of its own: "German &
# French". So every round falls in exactly one area, which is filled by the
# sidebar's measure like the other views and outlined in its language colour
# (a blend for a mixed area). Picking a node in the tree keeps only the areas
# that use it; places where it has no rounds yet are outlined only.
@st.cache_data
def country_short_names(isos):
    short = cc.convert(names=list(isos), to='name_short', not_found=None)
    return dict(zip(isos, [short] if isinstance(short, str) else short))


WORD = "language"


def mix(hexes):
    """The average of some colours, a little softened so a mixed area reads as
    a blend rather than as another language."""
    rgb = [[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in hexes]
    avg = [sum(c[i] for c in rgb) / len(rgb) for i in range(3)]
    if len(hexes) > 1:
        grey = sum(avg) / 3
        avg = [c + (grey - c) * 0.15 for c in avg]
    return "#%02x%02x%02x" % tuple(round(c) for c in avg)


def area_name(cats):
    if len(cats) == 1:
        return cats[0]
    return " & ".join(cats) if len(cats) == 2 else ", ".join(cats[:-1]) + " & " + cats[-1]


def list_places(names, limit=10):
    if len(names) <= limit:
        return ", ".join(names)
    return ", ".join(names[:limit]) + f" and {len(names) - limit} more"


MAX_POINTS = 10000 if score_mode == "Total Score" else 5000


def selected_scores(df):
    """Each round's points for Michael and Sarah, in the sidebar's score mode."""
    parts = {"Total Score": ["Geography", "Time"], "Geography Score": ["Geography"]}.get(score_mode, ["Time"])
    return tuple(sum(df[f"{who} {p} Score"].fillna(0) for p in parts) for who in ("Michael", "Sarah"))


def draw_language_map(fig):
    """Adds the language map to `fig`."""
    places, regional, aliases = place_shapes(base_gdf, iso_gdf, language_group)

    def place_of(iso, sub):
        sub = (SPLIT_CONFIG.get(iso, {}).get('map', {}).get(sub, sub)
               if isinstance(sub, str) and sub.strip() else None)
        if iso in regional:
            pid = f"{iso}|{sub or iso}"      # some mainlands are named after their ISO3
        elif sub and (iso, sub) in aliases:
            pid = aliases[(iso, sub)]
        else:
            pid = f"{iso}|"
        return pid if pid in places else None

    # Games and each player's points, per place
    m, s_ = selected_scores(filtered_data)
    per = (filtered_data[['ISO3', 'Subdivision']].assign(_m=m, _s=s_)
           .groupby(['ISO3', 'Subdivision'], dropna=False)
           .agg(n=('_m', 'size'), m=('_m', 'sum'), s=('_s', 'sum')))
    place_rounds, place_points = {}, {}
    for (iso, sub), row in per.iterrows():
        pid = place_of(iso, sub)
        if pid:
            place_rounds[pid] = place_rounds.get(pid, 0) + int(row['n'])
            pm, ps = place_points.get(pid, (0, 0))
            place_points[pid] = (pm + row['m'], ps + row['s'])
    played_isos = set(filtered_data['ISO3'].dropna())

    picked = picked_language != "All"
    wanted = tree.leaves(picked_language) if picked else None

    # Each place drawn goes into the area for its set of categories
    area_places, area_info = {}, {}
    for pid, (iso, region, leaves_text, _) in places.items():
        leaves = leaves_text.split(LANG_SEP)
        if leaves == ["Other"]:
            continue
        shown = bool(place_rounds.get(pid)) or (iso in regional and iso in played_isos)
        if picked:
            if wanted.isdisjoint(leaves):
                continue
        elif not shown:
            continue
        cats = [tree.shown_as(l, open_nodes) for l in leaves]
        key = (frozenset(cats), shown)
        area_places.setdefault(key, []).append(pid)
        info = area_info.setdefault(key, {"leaves": set(), "games": 0, "m": 0, "s": 0, "main": {}})
        info["leaves"].update(leaves)
        info["games"] += place_rounds.get(pid, 0)
        pm, ps = place_points.get(pid, (0, 0))
        info["m"] += pm
        info["s"] += ps
        # How much each category leads, to name the area's main one first
        info["main"][cats[0]] = info["main"].get(cats[0], 0) + 1 + place_rounds.get(pid, 0)
    if not area_places:
        return

    groups = tuple(sorted(((tuple(sorted(k[0])), k[1]), tuple(sorted(v)))
                          for k, v in area_places.items()))
    shapes = merged_areas(places, language_group, groups)
    names = country_short_names(tuple(sorted({p[0] for p in places.values()})))

    def place_names(pids):
        """Whole countries by name; a country's regions after its name, or
        just how many when there are several."""
        by_country = {}
        for pid in pids:
            iso, region = places[pid][0], places[pid][1]
            by_country.setdefault(names.get(iso) or iso, []).append(
                region if region and region != iso else None)
        out = []
        for country, regions in sorted(by_country.items()):
            regions = sorted(r for r in regions if r)
            if not regions:
                out.append(country)
            elif len(regions) <= 3:
                out.append(f"{country} ({', '.join(regions)})")
            else:
                out.append(f"{country} ({len(regions)} regions)")
        return out

    items = []
    for key, pids in area_places.items():
        info = area_info[key]
        cats = sorted(key[0], key=lambda c: (c == 'English', -info["main"].get(c, 0),
                                             tree.order.get(c, 0)))
        n = info["games"]
        possible = n * MAX_POINTS
        values = {
            "Count": n,
            "Comparison": info["m"] / (info["m"] + info["s"]) if info["m"] + info["s"] else 0.5,
            "Michael": info["m"] / possible if possible else 0,
            "Sarah": info["s"] / possible if possible else 0,
        }
        title = area_name(cats)
        inner = sorted(info["leaves"] - set(cats), key=lambda l: tree.order.get(l, 0))
        lines = [f"<b>{title}</b>"]
        if inner:
            lines.append(f"{WORD.capitalize()}s: " + ", ".join(inner))
        lines.append(list_places(place_names(pids)))
        if not n:
            lines.append("No rounds yet")
        elif map_metric == "Count":
            lines.append(f"Games: {n}")
        elif map_metric == "Comparison":
            share = values["Comparison"]
            lines.append(f"Michael Percent: {share:.1%}<br>Sarah Percent: {1 - share:.1%}<br>"
                         f"Michael Points: {info['m']:,.0f}<br>Sarah Points: {info['s']:,.0f}")
        else:
            got = info["m"] if map_metric == "Michael" else info["s"]
            lines.append(f"Accuracy: {values[map_metric]:.1%}<br>Score: {got:,.0f}/{possible:,.0f}")
        items.append({"key": (tuple(sorted(key[0])), key[1]), "games": n,
                      "z": values.get(map_metric, n),
                      "border": mix([colours.get(c, NEUTRAL) for c in cats]),
                      "title": title, "text": "<br>".join(lines), "pids": pids})

    # Filled by the measure picked in the sidebar, like the other views; the
    # outline keeps each area's language colour. Places without rounds are
    # outlined only.
    played = [x for x in items if x["games"]]
    scale, zmin, zmax, colorbar = metric_style(max([x["games"] for x in played], default=1))
    for group, filled in ((played, True), ([x for x in items if not x["games"]], False)):
        if not group:
            continue
        ids = [str(i) for i in range(len(group))]
        common = dict(
            geojson={"type": "FeatureCollection", "features": [
                {"type": "Feature", "id": i, "properties": {}, "geometry": shapes[x["key"]][0]}
                for i, x in zip(ids, group)]},
            locations=ids, marker_line_color=[x["border"] for x in group], marker_line_width=2,
            text=[x["text"] for x in group], hovertemplate="%{text}<extra></extra>")
        if filled:
            fig.add_trace(go.Choropleth(z=[x["z"] for x in group], colorscale=scale,
                                        zmin=zmin, zmax=zmax, showscale=True, colorbar=colorbar,
                                        **common))
        else:
            fig.add_trace(go.Choropleth(z=[0] * len(group), showscale=False,
                                        colorscale=[[0, "#f7f6f1"], [1, "#f7f6f1"]], **common))

    # Microstates are too small to see, so each gets a dot, unless it borders
    # another place in its area (Liechtenstein inside the German area)
    dots = []
    for x in items:
        for pid in x["pids"]:
            iso, region = places[pid][0], places[pid][1]
            spot = MICROSTATES.get(region) or MICROSTATES.get(names.get(iso) or iso)
            if spot and not any(shapely.dwithin(places[pid][3], places[other][3], 0.05)
                                for other in x["pids"] if other != pid):
                dots.append((spot, x))
    if dots:
        fig.add_trace(go.Scattergeo(
            lat=[s[0] for s, _ in dots], lon=[s[1] for s, _ in dots],
            mode='markers', showlegend=False,
            marker=dict(size=8, color=[x["z"] if x["games"] else zmin for _, x in dots],
                        colorscale=scale, cmin=zmin, cmax=zmax,
                        line=dict(width=2, color=[x["border"] for _, x in dots])),
            text=[x["text"] for _, x in dots], hovertemplate="%{text}<extra></extra>"))

    # Names on every piece big enough to hold one, biggest first, skipping any
    # that would run into a name already placed
    labels = []
    for x in items:
        if x["title"]:
            for lon, lat, area, width in shapes[x["key"]][1]:
                labels.append((area, width, lon, lat, x))
    deg = 0.55 / 3.2       # degrees of longitude per point of font size, per letter
    placed = []
    lat_l, lon_l, text_l, size_l = [], [], [], []
    for area, width, lon, lat, x in sorted(labels, key=lambda t: -t[0]):
        text = x["title"].replace(" & ", " &<br>") if len(x["title"]) > 14 else x["title"]
        rows = text.split("<br>")
        letters = max(len(r) for r in rows)
        # As big as the area suggests, but no wider than the piece itself
        size = min(17, 9 + 2 * math.log2(area / 2.5), 1.25 * width / (letters * deg))
        if size < 8:
            continue
        half_w = letters * size * deg / 2
        half_h = len(rows) * size * 0.7 / 3.2
        if any(abs(lon - p[0]) < half_w + p[2] and abs(lat - p[1]) < half_h + p[3] for p in placed):
            continue
        placed.append((lon, lat, half_w, half_h))
        lat_l.append(lat); lon_l.append(lon); text_l.append(text); size_l.append(size)
    if text_l:
        halo = ", ".join(f"{dx}px {dy}px 2px #fff" for dx in (-1, 1) for dy in (-1, 1))
        fig.add_trace(go.Scattergeo(
            lat=lat_l, lon=lon_l, mode='text', text=text_l, showlegend=False,
            textfont=dict(size=size_l, color="#22211e", shadow=halo,
                          family="Poppins, Arial, sans-serif", weight=600),
            hoverinfo='skip'))


map_geojson = None
if view_mode != "Languages":
    map_geojson = generate_dynamic_map_layer(base_gdf, iso_gdf, active_iso_tuple, active_splits_frozen, active_subdivs_tuple, view_mode)

def metric_style(max_count):
    """The colour scale, its range and its legend for the sidebar's measure."""
    scales = {
        "Count": ([[0, "#fee6e6"], [1, "#db5049"]], 0, max_count or 1),
        "Comparison": ([[0, "#8a005c"], [0.5, "#f2f2f2"], [1, "#221e8f"]], 0.4, 0.6),
        "Michael": ([[0, "#e6e6ff"], [1, "#221e8f"]], 0.5, 1.0),
        "Sarah": ([[0, "#ffe6f2"], [1, "#8a005c"]], 0.5, 1.0)
    }
    scale, zmin, zmax = scales.get(map_metric, scales["Count"])
    legend_font = dict(color="#3a3935", family="Poppins, Arial, sans-serif")
    colorbar = dict(orientation="h", x=0.5, xanchor="center", y=0, yanchor="top",
                    len=0.45, thickness=14, tickfont=legend_font,
                    bgcolor="rgba(234,232,220,0.9)")
    if map_metric == "Comparison":
        legend_title = "Share of combined points"
        colorbar.update(tickvals=[0.4, 0.45, 0.5, 0.55, 0.6],
                        ticktext=["Sarah 60%+", "Sarah 55%", "Even", "Michael 55%", "Michael 60%+"])
    elif map_metric in ["Michael", "Sarah"]:
        legend_title = f"{map_metric} accuracy"
        colorbar.update(tickvals=[0.5, 0.6, 0.7, 0.8, 0.9, 1.0],
                        ticktext=["50% or less", "60%", "70%", "80%", "90%", "100%"])
    else:
        legend_title = "Games played"
    colorbar["title"] = dict(text=legend_title, side="top", font=legend_font)
    return scale, zmin, zmax, colorbar


fig = go.Figure()

if view_mode == "Languages" and base_gdf is not None:
    draw_language_map(fig)
elif map_geojson and not stats.empty:
    scale, zmin, zmax, colorbar = metric_style(stats['Count'].max())
    z_col = "Michael Share Ratio" if map_metric == "Comparison" else (f"{map_metric} Accuracy" if map_metric in ["Michael", "Sarah"] else "Count")
    
    if map_metric == "Comparison":
        stats['BorderColor'] = np.where(stats[z_col] > 0.5, "#221e8f", np.where(stats[z_col] < 0.5, "#8a005c", "#666666"))
    else:
        stats['BorderColor'] = "black"

    stats['Score_Str'] = stats.apply(lambda r: f"{int(r['Michael Selected'])}/{int(r['Total Possible'])}" if map_metric=="Michael" else (f"{int(r['Sarah Selected'])}/{int(r['Total Possible'])}" if map_metric=="Sarah" else ""), axis=1)

    hover_base = "<b>%{text}</b><br>"
    if map_metric == "Count":
        hover_t = hover_base + "Games: %{customdata[0]}<extra></extra>"
        custom_cols = ['Count']
    elif map_metric == "Comparison": 
        hover_t = hover_base + "Michael Percent: %{customdata[2]:.1%}<br>Sarah Percent: %{customdata[3]:.1%}<br>Michael Points: %{customdata[0]:,.0f}<br>Sarah Points: %{customdata[1]:,.0f}<extra></extra>"
        custom_cols = ['Michael Selected', 'Sarah Selected', 'Michael Share Ratio', 'Sarah Share Ratio']
    else: 
        hover_t = hover_base + "Accuracy: %{z:.1%}<br>Score: %{customdata[0]}<extra></extra>"
        custom_cols = ['Score_Str']

    by_key = stats.set_index('Join_Key')
    features = [f for f in map_geojson["features"] if f["properties"]["Dissolve_Key"] in by_key.index]
    if features:
        keys = [f["properties"]["Dissolve_Key"] for f in features]
        rows = by_key.loc[keys]
        fig.add_trace(go.Choropleth(
            geojson={"type": "FeatureCollection", "features": features},
            locations=keys, featureidkey="properties.Dissolve_Key",
            z=rows[z_col], colorscale=scale, zmin=zmin, zmax=zmax,
            showscale=True, colorbar=colorbar,
            marker_line_color=rows['BorderColor'], marker_line_width=0.5,
            text=rows['Hover_Name'], customdata=rows[custom_cols], hovertemplate=hover_t))

    # Fix: Check both Hover_Name (standard) and Join_Key (for split subdivisions with appended parent names)
    ms_mask = stats['Hover_Name'].isin(MICROSTATES) | stats['Join_Key'].isin(MICROSTATES)
    ms_df = stats[ms_mask].copy()
    if not ms_df.empty:
        def get_ms_coord(r):
            if r['Hover_Name'] in MICROSTATES: return MICROSTATES[r['Hover_Name']]
            if r['Join_Key'] in MICROSTATES: return MICROSTATES[r['Join_Key']]
            return None

        coords = ms_df.apply(get_ms_coord, axis=1).tolist()
        ms_custom = ms_df[custom_cols].copy()
        ms_custom['z_val'] = ms_df[z_col]
        z_idx = len(custom_cols)
        hover_t_ms = hover_t.replace("%{z", f"%{{customdata[{z_idx}]")

        fig.add_trace(go.Scattergeo(
            lat=[x[0] for x in coords], lon=[x[1] for x in coords], mode='markers',
            marker=dict(size=8, color=ms_df[z_col], colorscale=scale, cmin=zmin, cmax=zmax,
                        line=dict(width=1, color=ms_df['BorderColor'])),
            text=ms_df['Hover_Name'], customdata=ms_custom, hovertemplate=hover_t_ms,
            showlegend=False
        ))

fig.update_layout(
    geo=dict(showframe=False, showcoastlines=False, projection_type="robinson", 
             bgcolor='rgba(0,0,0,0)', showocean=True, oceancolor="white", showland=True, landcolor="#eeeeee",
             resolution=50, showcountries=False),
    paper_bgcolor='rgba(0,0,0,0)',
    plot_bgcolor='rgba(0,0,0,0)',
    margin=dict(t=0, b=80, l=0, r=0), 
    height=850
)
st.plotly_chart(fig, use_container_width=True)

# --- Rolling appearance count (Count mode, region/continent views) ---
if map_metric == "Count" and view_mode in ("UN Regions", "Continents") and not filtered_data.empty:
    _roll_col = "Continent" if view_mode == "Continents" else "UN_Region"
    _roll_df = map_data.dropna(subset=["Date", _roll_col, "UN_Region"])
    if len(_roll_df) >= 100:
        # Rolling window is over the last 100 rounds played (rows), sampled at the
        # end of each game date; x is the sequential game index so unplayed days
        # don't leave gaps (same approach as the Comparison scores chart).
        _roll_df = _roll_df.sort_values("Date", kind="stable")
        _onehot = pd.get_dummies(_roll_df[_roll_col]).astype(float)
        _roll_rows = _onehot.rolling(window=100, min_periods=100).sum()
        _reg_cont = _roll_df.drop_duplicates("UN_Region").set_index("UN_Region")["Continent"]
        _date_key = _roll_df["Date"].dt.normalize().values
        _roll_rows["Date"] = _date_key
        # Start the plot only once a full 100-round window exists
        _rolling = _roll_rows.groupby("Date").tail(1).set_index("Date").dropna()
        _dates = _rolling.index
        _x = list(range(len(_dates)))
        _totals = _onehot.sum().sort_values(ascending=False)
        if _roll_col == "UN_Region":
            # Group regions by continent (biggest continent first), biggest region first within each
            _cont_of = {c: _reg_cont.get(c, "Other") for c in _totals.index}
            _cont_tot = pd.Series(_totals.values, index=[_cont_of[c] for c in _totals.index]).groupby(level=0).sum()
            _cont_rank = {c: i for i, c in enumerate(_cont_tot.sort_values(ascending=False).index)}
            _order = sorted(_totals.index, key=lambda c: (_cont_rank[_cont_of[c]], -_totals[c]))
        else:
            _cont_of = {c: c for c in _totals.index}
            _order = list(_totals.index)
        _ym = pd.Series(_dates.to_period("M"))
        _tickvals = _ym.drop_duplicates().index.tolist()
        _ticktext = [_dates[i].strftime('%b %Y') for i in _tickvals]
        _vlines = []
        for _vd, _vlabel in ((pd.Timestamp('2026-07-27'), "Summary Start"),):
            if len(_dates) and _dates.min() < _vd <= _dates.max():
                _pos = int(np.argmax(_dates >= _vd))
                _vlines.append(_pos)
                if _pos in _tickvals:
                    _ticktext[_tickvals.index(_pos)] += "<br>" + _vlabel
                else:
                    _tickvals.append(_pos); _ticktext.append(_vlabel)
        _tv = sorted(zip(_tickvals, _ticktext))
        _tickvals, _ticktext = [t[0] for t in _tv], [t[1] for t in _tv]
        # One hue per continent; regions within it are shades of that hue
        import colorsys
        _CONT_HUE = {"Africa": "#9e5400", "Asia": "#b3261e", "Europe": "#221e8f",
                     "America": "#007006", "Oceania": "#0a7a8f", "Antarctica": "#4d4d4d"}
        _FALLBACK = ["#8a005c", "#6b6b00", "#4d4d4d", "#0a7a8f", "#9e5400", "#221e8f"]
        def _shade(hex_c, k, n):
            r, g, b_ = (int(hex_c[i:i + 2], 16) / 255 for i in (1, 3, 5))
            h, l, sat = colorsys.rgb_to_hls(r, g, b_)
            l = 0.30 + 0.45 * (k / max(n - 1, 1)) if n > 1 else l
            return "#%02x%02x%02x" % tuple(int(round(v * 255)) for v in colorsys.hls_to_rgb(h, l, sat))
        _txt, _grid, _line = '#696761', '#bdbbb1', '#8f8d85'
        roll_fig = go.Figure()
        _members = {}
        for _n in _order:
            _members.setdefault(_cont_of[_n], []).append(_n)
        for _name in _order:
            _cont = _cont_of[_name]
            _base = _CONT_HUE.get(_cont, _FALLBACK[list(_members).index(_cont) % len(_FALLBACK)])
            _col = _shade(_base, _members[_cont].index(_name), len(_members[_cont]))
            roll_fig.add_trace(go.Scatter(
                x=_x, y=_rolling[_name], mode="lines", name=str(_name),
                stackgroup="one", line=dict(color=_col, width=0.5), fillcolor=_col,
                legendgroup=_cont if _roll_col == "UN_Region" else str(_name),
                customdata=_dates,
                hovertemplate='<b>%{fullData.name}</b><br>Date: %{customdata|%b %d, %Y}<br>Appearances: %{y:.0f}<extra></extra>',
            ))
        for _pos in _vlines:
            roll_fig.add_vline(x=_pos, line=dict(color="#696761", width=1.5, dash="dash"))
        _axis = dict(showgrid=True, gridcolor=_grid, zeroline=False, linecolor=_line,
                     tickcolor=_line, tickfont=dict(color=_txt), title_font=dict(color=_txt))
        roll_fig.update_layout(
            xaxis_title="Date", yaxis_title="Appearances (last 100 rounds)",
            height=600, hovermode="closest",
            font=dict(family='Poppins, Arial, sans-serif', size=14, color='#000000'),
            paper_bgcolor='#eae8dc', plot_bgcolor='#d9d7cc',
            margin=dict(l=60, r=20, t=60, b=60),
            legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1,
                        bgcolor='rgba(0,0,0,0)', bordercolor='rgba(0,0,0,0)',
                        font=dict(color=_txt)),
        )
        roll_fig.update_xaxes(**_axis, tickmode='array', tickvals=_tickvals, ticktext=_ticktext,
                              tickangle=-45, range=[-0.5, len(_x) - 0.5])
        roll_fig.update_yaxes(**_axis)
        st.plotly_chart(roll_fig, use_container_width=True)

# --- Table ---
st.divider()
st.subheader(f"Statistics by {'Language' if view_mode == 'Languages' else view_mode}")
if view_mode == "Languages":
    st.caption("A round in a place with more than one entry counts in full for each, "
               "so the games column adds up to more than the rounds played.")

if not stats.empty:
    disp = stats.sort_values("Count", ascending=False).copy()
    
    if 'Last_Date' in disp.columns:
        disp['Most Recent Date'] = disp['Last_Date'].dt.strftime('%Y-%m-%d')
    else:
        disp['Most Recent Date'] = ""

    cols = ['Hover_Name', 'Count', 'Unique Locations', 'Games per Location', 'Most Recent Location', 'Most Recent Date']
    def_sort_col = "Count"
    def_sort_idx = 0

    coverage_col_name = None

    if map_metric == "Count" and view_mode in ("UN Regions", "Continents"):
        coverage_col_name = "Countries"
        world_cont_counts, world_reg_counts = get_world_country_region_counts()
        total_counts = world_cont_counts if view_mode == "Continents" else world_reg_counts

        appeared_iso = filtered_data['ISO3'].dropna().unique().tolist()
        if appeared_iso:
            appeared_cont_vals = cc.convert(names=appeared_iso, to='continent', not_found=None)
            appeared_reg_vals = cc.convert(names=appeared_iso, to='UNregion', not_found=None)
            if isinstance(appeared_cont_vals, str): appeared_cont_vals = [appeared_cont_vals]
            if isinstance(appeared_reg_vals, str): appeared_reg_vals = [appeared_reg_vals]
            appeared_counts = pd.Series(
                appeared_cont_vals if view_mode == "Continents" else appeared_reg_vals
            ).value_counts().to_dict()
        else:
            appeared_counts = {}

        disp['_coverage_x'] = disp['Join_Key'].map(appeared_counts).fillna(0).astype(int)
        disp['_coverage_y'] = disp['Join_Key'].map(total_counts).fillna(0).astype(int)

        missing_regions = [r for r in total_counts.keys() if r not in set(disp['Join_Key'])]
        # A Min Games filter hides groups; they must not come back as zeros
        if missing_regions and min_count == 0:
            missing_rows = pd.DataFrame({
                'Join_Key': missing_regions,
                'Hover_Name': missing_regions,
                'Count': 0,
                'Most Recent Location': "",
                'Unique Locations': 0,
                'Most Recent Date': "",
                '_coverage_x': [appeared_counts.get(r, 0) for r in missing_regions],
                '_coverage_y': [total_counts.get(r, 0) for r in missing_regions],
            })
            disp = pd.concat([disp, missing_rows], ignore_index=True)

    elif map_metric == "Count" and view_mode == "Countries":
        coverage_col_name = "Subdivisions"

        # Build, per ISO3, the union of every subdivision NAME we know about from
        # three sources (as name strings, so equivalent spellings from different
        # sources correctly de-duplicate into one entry rather than double-counting):
        #   1. the map's own subdivision list (only for countries with >1 named part)
        #   2. known dependent territories that have NO map representation at all
        #      (EXTRA_TERRITORIES_NOT_IN_MAP, e.g. UK's Isle of Man, Anguilla, ...)
        #   3. subdivisions that have genuinely appeared in the recorded data, even
        #      if neither of the above accounts for them
        sub_name_sets = {}
        if base_gdf is not None and 'ISO3' in base_gdf.columns and 'NAME' in base_gdf.columns:
            for iso, names in base_gdf.groupby('ISO3')['NAME'].apply(lambda s: set(s.unique())).items():
                if len(names) > 1:
                    # A shape named after its own ISO3 is the mainland placeholder
                    sub_name_sets[iso] = set(names) - {iso}

        for parent, territory_isos in EXTRA_TERRITORIES_NOT_IN_MAP.items():
            tnames = cc.convert(names=territory_isos, to='name_short', not_found=None)
            if isinstance(tnames, str): tnames = [tnames]
            sub_name_sets.setdefault(parent, set()).update(tnames)

        # UK territories are counted by their map names, so a recorded round
        # matches its entry instead of being counted twice
        if base_gdf is not None:
            uk_dep = base_gdf['ISO3'].map(TERRITORY_PARENT_MAP) == 'GBR'
            sub_name_sets.setdefault('GBR', set()).update(base_gdf.loc[uk_dep, 'NAME'])

        # SPLIT_CONFIG's per-country 'map' dict is the same alias table used elsewhere
        # in this file to normalize raw recorded names (e.g. "Washington DC") to the
        # map's own spelling ("District of Columbia") — apply it here too, so an alias
        # doesn't get miscounted as a brand-new, never-seen-before subdivision.
        sub_src_full = data.dropna(subset=['Subdivision'])
        if not sub_src_full.empty:
            for iso, sub_group in sub_src_full.groupby('ISO3')['Subdivision']:
                name_map = SPLIT_CONFIG.get(iso, {}).get('map', {})
                names = {name_map.get(n, n) for n in sub_group.dropna().unique()}
                sub_name_sets.setdefault(iso, set()).update(names)

        sub_totals = {iso: len(names) for iso, names in sub_name_sets.items()}

        sub_appeared = {}
        sub_src = filtered_data.dropna(subset=['Subdivision'])
        if not sub_src.empty:
            sub_appeared = sub_src.groupby('ISO3')['Subdivision'].nunique().to_dict()

        disp['_coverage_x'] = disp['ISO_Code'].map(sub_appeared).fillna(0).astype(int)
        disp['_coverage_y'] = disp['ISO_Code'].map(sub_totals).fillna(0).astype(int)

    if coverage_col_name:
        disp[coverage_col_name] = disp['_coverage_x'].astype(str) + " / " + disp['_coverage_y'].astype(str)
        disp['_coverage_pct'] = np.where(disp['_coverage_y'] > 0, disp['_coverage_x'] / disp['_coverage_y'], 0.0)
        cols = ['Hover_Name', 'Count', 'Unique Locations', 'Games per Location', coverage_col_name, 'Most Recent Location', 'Most Recent Date']

    disp['Games per Location'] = np.where(disp['Unique Locations'] > 0, disp['Count'] / disp['Unique Locations'], 0.0)

    if map_metric == "Comparison":
        def get_win_rates(row):
            total = row['Count']
            if total == 0: return 0.0, 0.0
            return row['Michael Win'] / total, row['Sarah Win'] / total

        rates = disp.apply(get_win_rates, axis=1, result_type='expand')
        disp['Michael Win Rate'] = rates[0]
        disp['Sarah Win Rate'] = rates[1]
        
        disp['Score Advantage'] = disp['Michael Accuracy'] - disp['Sarah Accuracy']
        
        v = disp['Total Possible']
        R = disp['Score Advantage'].abs() 
        m_total = disp['Michael Selected'].sum()
        s_total = disp['Sarah Selected'].sum()
        p_total = disp['Total Possible'].sum()
        C = abs(m_total - s_total) / p_total if p_total > 0 else 0
        m = v.mean()
        
        if m > 0:
            bayesian_val = (v * R + m * C) / (v + m)
        else:
            bayesian_val = 0
            
        disp['abs_bayesian'] = bayesian_val
        disp = disp.sort_values('abs_bayesian', ascending=False)
        disp['Discrepancy Rank'] = range(1, len(disp) + 1)
        
        cols = ['Discrepancy Rank', 'Hover_Name', 'Count', 'Score Advantage', 'Michael Win Rate', 'Sarah Win Rate']
        def_sort_col = "Discrepancy Rank"
        def_sort_idx = 1 
        
    elif map_metric in ["Michael", "Sarah"]:
        cols = ['Hover_Name', 'Count']
        prefix = "Michael" if map_metric == "Michael" else "Sarah"
        disp['Score'] = disp.apply(lambda x: f"{int(x[f'{prefix} Selected']):,}/{int(x['Total Possible']):,}", axis=1)
        acc_col = f'{map_metric} Accuracy'
        
        disp['Highest Score'] = disp[f'{prefix} Selected_max']
        disp['Lowest Score'] = disp[f'{prefix} Selected_min']

        v = disp['Total Possible']
        R = disp[acc_col]
        total_sel = disp[f'{prefix} Selected'].sum()
        total_pos = disp['Total Possible'].sum()
        C = total_sel / total_pos if total_pos > 0 else 0
        m = v.mean()
        
        if m > 0:
            disp['bayesian_val'] = (v * R + m * C) / (v + m)
        else:
            disp['bayesian_val'] = 0
            
        disp = disp.sort_values('bayesian_val', ascending=False)
        disp['Rank'] = range(1, len(disp) + 1)
        cols = ['Rank'] + cols + ['Score', 'Highest Score', 'Lowest Score', acc_col]
        
        def_sort_col = "Rank"
        def_sort_idx = 1 
        
    if view_mode == "Languages":
        # Where each row sits in its family tree
        disp['Group'] = disp['Language_Name'].map(lambda n: _path(n) or "—")
        cols.insert(cols.index('Hover_Name') + 1, 'Group')

    final_df = disp[cols].rename(columns={'Hover_Name': 'Location'})
    
    render_table(final_df, disp, coverage_col_name, def_sort_col, def_sort_idx)
