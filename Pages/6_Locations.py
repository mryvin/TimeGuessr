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
from shapely.ops import unary_union
from background import set_random_sarah_background

# --- Configuration & Constants ---
st.set_page_config(layout="wide", page_title="Map Stats")

set_random_sarah_background(__file__, lightness_level=0.7)

COLORS = {'michael': '#221e8f', 'sarah': '#8a005c', 'neutral': '#696761'}

LANGUAGE_EMOJIS = {
    'English':           '🇬🇧',
    'Spanish':           '🇪🇸',
    'French':            '🇫🇷',
    'Portuguese':        '🇵🇹',
    'Germanic':          '🇩🇪',
    'Other Romance':     '🇮🇹',
    'Slavic (Latin)':    '🇵🇱',
    'Slavic (Cyrillic)': '🇷🇺',
    'Slavic (Mixed)':    '🇧🇦',
    'East Asian Scripts':'🇨🇳',
    'Arabic Script':     '🇸🇦',
    'Brahmic Script':    '🇮🇳',
    'Hebrew Script':     '🇮🇱',
    'Greek Script':      '🇬🇷',
    'Georgian Script':   '🇬🇪',
    'Armenian Script':   '🇦🇲',
    'Turkic':            '🇹🇷',
    'Other European':    '🇫🇮',
    'Asian Latin Script':'🇮🇩',
}

# ISO3 to Primary Language/Script Mapping
ISO_LANGUAGE_MAP = {
    # English
    'USA': 'English', 'GBR': 'English', 'AUS': 'English', 'CAN': 'English', 'NZL': 'English', 
    'IRL': 'English', 'JAM': 'English', 'BHS': 'English', 
    'BRB': 'English', 'GUY': 'English', 'TTO': 'English', 'ATG': 'English', 'DMA': 'English', 
    'GRD': 'English', 'KNA': 'English', 'LCA': 'English', 'VCT': 'English', 'BLZ': 'English',
    'NGA': 'English', 'GHA': 'English', 'SLE': 'English', 'LBR': 'English', 'GMB': 'English',
    'UGA': 'English', 'ZMB': 'English', 'ZWE': 'English', 'BWA': 'English', 'NAM': 'English',
    'SGP': 'English', 'PNG': 'English', 'KEN': 'English',
    
    # Spanish
    'ESP': 'Spanish', 'MEX': 'Spanish', 'COL': 'Spanish', 'ARG': 'Spanish', 'PER': 'Spanish', 
    'VEN': 'Spanish', 'CHL': 'Spanish', 'ECU': 'Spanish', 'GTM': 'Spanish', 'CUB': 'Spanish', 
    'BOL': 'Spanish', 'DOM': 'Spanish', 'HND': 'Spanish', 'PRY': 'Spanish', 'SLV': 'Spanish', 
    'NIC': 'Spanish', 'CRI': 'Spanish', 'PAN': 'Spanish', 'URY': 'Spanish', 'GNQ': 'Spanish',
    'PRI': 'Spanish', # Puerto Rico
    
    # Portuguese
    'BRA': 'Portuguese', 'PRT': 'Portuguese', 'MOZ': 'Portuguese', 'AGO': 'Portuguese', 
    'GNB': 'Portuguese', 'TLS': 'Portuguese', 'CPV': 'Portuguese', 'STP': 'Portuguese',
    
    # French
    'FRA': 'French', 'COD': 'French', 'MAD': 'French', 'CIV': 'French', 
    'BFA': 'French', 'NER': 'French', 'SEN': 'French', 'MLI': 'French', 'RWA': 'French', 
    'GIN': 'French', 'TCD': 'French', 'HTI': 'French', 'MDG': 'French', 
    'BEN': 'French', 'TGO': 'French', 'CAF': 'French', 'COG': 'French', 'GAB': 'French', 
    'DJI': 'French', 'MCO': 'French', 'VUT': 'French', 'SYC': 'French', 'BDI': 'French',
    'CMR': 'French',
    
    # Other Romance
    'ITA': 'Other Romance', 'SMR': 'Other Romance', 'VAT': 'Other Romance', 
    'AND': 'Other Romance', 'ROU': 'Other Romance', 'MDA': 'Other Romance',

    # Germanic (Excluding English)
    'DEU': 'Germanic', 'AUT': 'Germanic', 'LIE': 'Germanic', # German
    'NLD': 'Germanic', 'SUR': 'Germanic', # Dutch
    'SWE': 'Germanic', 'NOR': 'Germanic', 'DNK': 'Germanic', 'ISL': 'Germanic', # Nordic
    'LUX': 'Germanic',
    
    # Other European (Unique/Isolates/Uralic/Baltic)
    'ALB': 'Other European', # Albanian
    'HUN': 'Other European', # Hungarian
    'MLT': 'Other European', # Maltese
    'FIN': 'Other European', 'EST': 'Other European', # Finnic
    'LVA': 'Other European', 'LTU': 'Other European', # Baltic

    # Turkic
    'TUR': 'Turkic', 'AZE': 'Turkic', 'KAZ': 'Turkic',

    # Slavic (Latin Script)
    'POL': 'Slavic (Latin)', 'CZE': 'Slavic (Latin)', 'SVK': 'Slavic (Latin)',
    'SVN': 'Slavic (Latin)', 'HRV': 'Slavic (Latin)',
    'BIH': 'Slavic (Latin)', 'SRB': 'Slavic (Latin)', 'MNE': 'Slavic (Latin)',
    'MKD': 'Slavic (Latin)', 
    
    # Slavic (Cyrillic Script)
    'RUS': 'Slavic (Cyrillic)', 'BLR': 'Slavic (Cyrillic)', 'UKR': 'Slavic (Cyrillic)', 
    'BGR': 'Slavic (Cyrillic)', 'MKD': 'Slavic (Cyrillic)', 
    
    # East Asian Scripts
    'CHN': 'East Asian Scripts', 'TWN': 'East Asian Scripts', 
    'JPN': 'East Asian Scripts', 'KOR': 'East Asian Scripts', 'PRK': 'East Asian Scripts',

    # Asian Latin Script
    'VNM': 'Asian Latin Script', 'IDN': 'Asian Latin Script', 'PHL': 'Asian Latin Script',
    'MYS': 'Asian Latin Script', 'BRN': 'Asian Latin Script',

    # Brahmic Script (Indic family)
    'IND': 'Brahmic Script', 'BGD': 'Brahmic Script', 'NPL': 'Brahmic Script',
    'LKA': 'Brahmic Script', 'BTN': 'Brahmic Script', 'THA': 'Brahmic Script',
    'LAO': 'Brahmic Script', 'KHM': 'Brahmic Script', 'MMR': 'Brahmic Script',
    
    # Arabic Script
    'EGY': 'Arabic Script', 'DZA': 'Arabic Script', 'SDN': 'Arabic Script', 'IRQ': 'Arabic Script', 
    'MAR': 'Arabic Script', 'SAU': 'Arabic Script', 'YEM': 'Arabic Script', 'SYR': 'Arabic Script', 
    'TUN': 'Arabic Script', 'SOM': 'Arabic Script', 'JOR': 'Arabic Script', 'LBY': 'Arabic Script', 
    'PSE': 'Arabic Script', 'LBN': 'Arabic Script', 'OMN': 'Arabic Script', 'KWT': 'Arabic Script', 
    'MRT': 'Arabic Script', 'QAT': 'Arabic Script', 'BHR': 'Arabic Script', 'ARE': 'Arabic Script',
    'IRN': 'Arabic Script', 'AFG': 'Arabic Script', 'PAK': 'Arabic Script',

    # Greek Script
    'GRC': 'Greek Script', 

    # Hebrew Script
    'ISR': 'Hebrew Script',

    # Georgian Script
    'GEO': 'Georgian Script',

    # Armenian Script
    'ARM': 'Armenian Script',

    # --- Overseas Territories & Dependencies ---
    # UK
    'GIB': 'English', 'BMU': 'English', 'CYM': 'English', 'VGB': 'English', 'TCA': 'English', 'AIA': 'English', 'MSR': 'English', 'FLK': 'English', 'SHN': 'English', 'IOT': 'English', 'SGS': 'English', 'PCN': 'English', 'IMN': 'English', 'JEY': 'English', 'GGY': 'English',
    # USA
    'GUM': 'English', 'VIR': 'English', 'ASM': 'English', 'MNP': 'English',
    # France
    'GLP': 'French', 'MTQ': 'French', 'GUF': 'French', 'REU': 'French', 'MYT': 'French', 'PYF': 'French', 'NCL': 'French', 'MAF': 'French', 'BLM': 'French', 'SPM': 'French', 'WLF': 'French',
    # Netherlands
    'ABW': 'Germanic', 'CUW': 'Germanic', 'SXM': 'Germanic', 'BES': 'Germanic',
    # Denmark
    'GRL': 'Germanic', 'FRO': 'Germanic',
    # Australia
    'CXR': 'English', 'CCK': 'English', 'NFK': 'English',
    # Norway
    'SJM': 'Germanic',
    # China
    'HKG': 'East Asian Scripts', 'MAC': 'East Asian Scripts',
    # New Zealand
    'COK': 'English', 'NIU': 'English', 'TKL': 'English'
}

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
# boundary for (e.g. UK's Isle of Man, Anguilla, Bermuda, ...).
EXTRA_TERRITORIES_NOT_IN_MAP = {
    'GBR': ['JEY', 'GGY', 'IMN', 'GIB', 'AIA', 'BMU', 'CYM', 'FLK', 'IOT', 'MSR', 'PCN', 'SGS', 'SHN', 'TCA', 'VGB'],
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
    "New Caledonia": (-20.9043, 165.6180), "Falkland Islands": (-51.7963, -59.5236)
}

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
        
        # Language Map
        df["Language"] = df["ISO3"].map(ISO_LANGUAGE_MAP).fillna("Other")
        
        # Special Language Logic for Quebec
        df.loc[(df['ISO3'] == 'CAN') & (df['Subdivision'].isin(['Québec', 'Quebec'])), 'Language'] = 'French'
        
        # Special Language Logic for Puerto Rico
        df.loc[(df['ISO3'] == 'USA') & (df['Subdivision'] == 'Puerto Rico'), 'Language'] = 'Spanish'

        # Special Language Logic for Belgium
        df.loc[(df['ISO3'] == 'BEL') & (df['Subdivision'] == 'Flanders'), 'Language'] = 'Germanic'
        df.loc[(df['ISO3'] == 'BEL') & (df['Subdivision'] == 'Wallonia'), 'Language'] = 'French'
        df.loc[(df['ISO3'] == 'BEL') & (df['Subdivision'] == 'Brussels Capital Region'), 'Language'] = 'French'

        # Special Language Logic for Switzerland (cantons dissolved into 7 macroregions in Build_Map.py)
        _che_french   = ['Lake Geneva Region']
        _che_italian_romansch  = ['Ticino']
        _che_germanic = [
            'Espace Mittelland', 'Northwestern Switzerland', 'Zurich',
            'Eastern Switzerland', 'Central Switzerland'
        ]
        df.loc[(df['ISO3'] == 'CHE') & (df['Subdivision'].isin(_che_french)),   'Language'] = 'French'
        df.loc[(df['ISO3'] == 'CHE') & (df['Subdivision'].isin(_che_italian_romansch)),  'Language'] = 'Other Romance'
        df.loc[(df['ISO3'] == 'CHE') & (df['Subdivision'].isin(_che_germanic)), 'Language'] = 'Germanic'
        
        # Special Logic for China Subdivisions (Overlapping Languages) -> Set to "Other"
        chn_subdivs_other = ['Hong Kong', 'Macau', 'Macao', 'Tibet', 'Xizang Zizhiqu', 'Xinjiang', 'Xinjiang Uygur Zizhiqu']
        df.loc[(df['ISO3'] == 'CHN') & (df['Subdivision'].isin(chn_subdivs_other)), 'Language'] = 'Other'
        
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
        
        # Enrich Map Data
        clean_isos = [x for x in gdf['ISO3'].unique() if x != 'UNK']
        gdf['Continent'] = gdf['ISO3'].map(dict(zip(clean_isos, cc.convert(names=clean_isos, to="continent")))).fillna("Unknown")
        gdf['UN_Region'] = gdf['ISO3'].map(dict(zip(clean_isos, cc.convert(names=clean_isos, to="UNregion")))).fillna("Unknown")
        gdf['Language'] = gdf['ISO3'].map(ISO_LANGUAGE_MAP).fillna("Other")
        
        # Special Map Logic for Quebec
        gdf.loc[(gdf['ISO3'] == 'CAN') & (gdf['NAME'] == 'Quebec'), 'Language'] = 'French'
        
        # Special Map Logic for Puerto Rico
        gdf.loc[(gdf['ISO3'] == 'USA') & (gdf['NAME'] == 'Puerto Rico'), 'Language'] = 'Spanish'
        
        # Special Map Logic for China Subdivisions -> "Other"
        chn_map_names = ['Hong Kong', 'Macau', 'Tibet', 'Xinjiang']
        gdf.loc[(gdf['ISO3'] == 'CHN') & (gdf['NAME'].isin(chn_map_names)), 'Language'] = 'Other'

        # Special Map Logic for Belgium
        gdf.loc[(gdf['ISO3'] == 'BEL') & (gdf['NAME'] == 'Flanders'), 'Language'] = 'Germanic'
        gdf.loc[(gdf['ISO3'] == 'BEL') & (gdf['NAME'] == 'Wallonia'), 'Language'] = 'French'
        gdf.loc[(gdf['ISO3'] == 'BEL') & (gdf['NAME'] == 'Brussels Capital Region'), 'Language'] = 'French'

        # Special Map Logic for Switzerland (cantons dissolved into 7 macroregions in Build_Map.py)
        _che_map_french   = ['Lake Geneva Region']
        _che_map_italian_romansch  = ['Ticino']
        _che_map_germanic = [
            'Espace Mittelland', 'Northwestern Switzerland', 'Zurich',
            'Eastern Switzerland', 'Central Switzerland'
        ]
        gdf.loc[(gdf['ISO3'] == 'CHE') & (gdf['NAME'].isin(_che_map_french)),   'Language'] = 'French'
        gdf.loc[(gdf['ISO3'] == 'CHE') & (gdf['NAME'].isin(_che_map_italian_romansch)),  'Language'] = 'Other Romance'
        gdf.loc[(gdf['ISO3'] == 'CHE') & (gdf['NAME'].isin(_che_map_germanic)), 'Language'] = 'Germanic'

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
    cols = [c for c in ['ISO3', 'Continent', 'UN_Region', 'Language', 'geometry'] if c in _gdf.columns]
    sub = _gdf[cols].copy()
    attrs = sub.drop(columns='geometry').groupby('ISO3', as_index=False).first()
    geoms = sub.groupby('ISO3')['geometry'].agg(_safe_union).reset_index()
    iso_gdf = gpd.GeoDataFrame(attrs.merge(geoms, on='ISO3'), geometry='geometry', crs=_gdf.crs)
    iso_gdf['NAME'] = iso_gdf['ISO3']
    return iso_gdf

_stats_mtime = os.path.getmtime("./Data/Timeguessr_Stats.csv") if os.path.exists("./Data/Timeguessr_Stats.csv") else 0
data = load_data(_stats_mtime)
base_gdf, valid_map_names = load_map()
iso_gdf = precompute_iso_merged(base_gdf)

# Countries whose map supports subdivision splits (mirrors COUNTRIES_TO_KEEP_SPLIT in
# Build_Map.py). NOR and FIN only split off their detached territories (Svalbard/Jan
# Mayen, Peter I Island, Aland) now — their mainlands are a single merged shape.
_splittable_isos = {
    'USA', 'GBR', 'FRA', 'NLD', 'ITA', 'CAN', 'DEU', 'POL',
    'SWE', 'JPN', 'AUS', 'CHN', 'CHE', 'HUN', 'GRC', 'DNK',
    'NOR', 'ESP', 'FIN', 'IRL', 'RUS', 'BRA', 'BEL',
    'NZL', 'IND', 'MEX', 'TUR', 'AUT',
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

    # 3. Set ISO3_Effective; reassign Continent/UN_Region/Language for territories (vectorized)
    work_gdf['ISO3_Effective'] = work_gdf['ISO3']
    for dep_iso, parent_iso in TERRITORY_PARENT_MAP.items():
        if parent_iso not in active_iso_set: continue
        dep_mask = (work_gdf['ISO3'] == dep_iso) & ~work_gdf['ISO3'].isin(active_iso_set)
        if not dep_mask.any(): continue
        work_gdf.loc[dep_mask, 'ISO3_Effective'] = parent_iso
        parent_rows = _gdf[_gdf['ISO3'] == parent_iso]
        if not parent_rows.empty:
            p = parent_rows.iloc[0]
            for col in ('Continent', 'UN_Region', 'Language'):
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
    attr_col = {'Continents': 'Continent', 'UN Regions': 'UN_Region', 'Languages': 'Language'}.get(view_mode)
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

# --- Stats Calculation ---

@st.cache_data
def calculate_stats(df, active_splits, view_mode, metric, score_mode):
    df_work = df.copy()
    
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

    # 3. Check Participation using Round Score Columns
    if 'Michael Round Score' in df_work.columns:
        m_played = df_work['Michael Round Score'].notna()
    else:
        m_played = df_work['Michael Geography Score'].notna() 

    if 'Sarah Round Score' in df_work.columns:
        s_played = df_work['Sarah Round Score'].notna()
    else:
        s_played = df_work['Sarah Geography Score'].notna()

    # 4. Filter Data based on Metric
    if metric == "Comparison":
        df_work = df_work[m_played & s_played]
        m_played = m_played[df_work.index]
        s_played = s_played[df_work.index]
    elif metric == "Michael": 
        df_work = df_work[m_played]
        m_played = m_played[df_work.index]
        s_played = s_played[df_work.index]
    elif metric == "Sarah": 
        df_work = df_work[s_played]
        m_played = m_played[df_work.index]
        s_played = s_played[df_work.index]

    # 5. Calculate Scores
    max_p = 10000 if score_mode == "Total Score" else 5000
    
    df_work['Michael Selected'] = 0
    df_work['Sarah Selected'] = 0
    df_work['Michael Win'] = 0
    df_work['Sarah Win'] = 0

    if score_mode == "Total Score":
        df_work['Michael Selected'] = df_work["Michael Geography Score"].fillna(0) + df_work["Michael Time Score"].fillna(0)
        df_work['Sarah Selected'] = df_work["Sarah Geography Score"].fillna(0) + df_work["Sarah Time Score"].fillna(0)
    elif score_mode == "Geography Score":
        df_work['Michael Selected'] = df_work["Michael Geography Score"].fillna(0)
        df_work['Sarah Selected'] = df_work["Sarah Geography Score"].fillna(0)
    else: # Time
        df_work['Michael Selected'] = df_work["Michael Time Score"].fillna(0)
        df_work['Sarah Selected'] = df_work["Sarah Time Score"].fillna(0)

    # Zero out scores if they didn't "play"
    df_work.loc[~m_played, 'Michael Selected'] = 0
    df_work.loc[~s_played, 'Sarah Selected'] = 0

    # Win Logic
    df_work['Michael Win'] = ((df_work['Michael Selected'] > df_work['Sarah Selected']) & m_played & s_played).astype(int)
    df_work['Sarah Win'] = ((df_work['Sarah Selected'] > df_work['Michael Selected']) & m_played & s_played).astype(int)

    # 6. Row-Level Exclusivity
    df_work['Row_Michael_Only'] = (m_played & ~s_played).astype(int)
    df_work['Row_Sarah_Only'] = (s_played & ~m_played).astype(int)
    df_work['Row_Shared'] = (m_played & s_played).astype(int)

    # 7. Aggregate
    agg_cols = {
        'Row_Shared': 'sum', 
        'Michael Selected': 'sum', 
        'Sarah Selected': 'sum',
        'Michael Win': 'sum',
        'Sarah Win': 'sum',
        'Row_Michael_Only': 'sum',
        'Row_Sarah_Only': 'sum',
        'Country': 'first',
        'Continent': 'first',
        'UN_Region': 'first',
        'ISO3': 'first',
        'Language': 'first'
    }
    
    grouped = df_work.groupby('Join_Key').agg(agg_cols).rename(columns={
        "Row_Shared": "Shared_Count",
        "Row_Michael_Only": "Michael_Only_Count",
        "Row_Sarah_Only": "Sarah_Only_Count",
        "Country": "Country_Name",
        "Continent": "Continent_Name",
        "UN_Region": "Region_Name",
        "ISO3": "ISO_Code",
        "Language": "Language_Name"
    }).reset_index()

    # 8. Post-Aggregation Calcs
    grouped['Total_Active'] = grouped['Shared_Count'] + grouped['Michael_Only_Count'] + grouped['Sarah_Only_Count']
    
    if metric == "Count":
        grouped['Count'] = grouped['Shared_Count']
    else:
        grouped['Count'] = grouped['Total_Active'] 

    grouped['Total Possible'] = grouped['Total_Active'] * max_p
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
        tbd_mask = filtered_data['Language'] == "Other"
        if tbd_mask.any():
            tbd_df = filtered_data[tbd_mask]
            for _, r in tbd_df[['Country', 'Subdivision']].drop_duplicates().iterrows():
                name = r['Country']
                if pd.notna(r['Subdivision']) and str(r['Subdivision']).strip():
                    name += f" ({r['Subdivision']})"
                tbd_display_list.append(name)
            
            filtered_data = filtered_data[~tbd_mask]

    active_splits_frozen = frozenset(active_splits)

    # Main Calculation
    stats = calculate_stats(filtered_data, active_splits_frozen, view_mode, map_metric, score_mode)

    st.markdown(_HR, unsafe_allow_html=True)
    # The slider's bound must not depend on map_metric/active_splits/view_mode:
    # Streamlit silently drops a keyed slider's stored value whenever its
    # min/max bounds change on a rerun, even when that value still fits the
    # new range (this is what caused Min Games to keep resetting to 0 when
    # switching metrics). Continent-level row counts in the current date range
    # are the largest grouping this page ever shows, so they make a bound
    # that's both stable across those settings and comfortably covers them.
    if 'Continent' in filtered_data.columns and not filtered_data.empty:
        slider_max = max(int(filtered_data.groupby('Continent').size().max()), 1)
    else:
        slider_max = 1
    min_count = st.slider("Min Games:", 0, slider_max, key="loc_min_games")

    stats = stats[stats['Total_Active'] >= min_count]
    stats = stats[stats['Total_Active'] > 0]

st.markdown("## Locations")

if tbd_display_list:
    st.info(f"**TBD Languages:** The following locations are excluded from the map/stats because their language is not yet categorized: {', '.join(sorted(list(set(tbd_display_list))))}")

# --- Map Generation ---

if not filtered_data.empty:
    map_data = filtered_data.copy()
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

    if 'Michael Round Score' in map_data.columns:
        m_played = map_data['Michael Round Score'].notna()
    else:
        m_played = map_data['Michael Geography Score'].notna() 

    if 'Sarah Round Score' in map_data.columns:
        s_played = map_data['Sarah Round Score'].notna()
    else:
        s_played = map_data['Sarah Geography Score'].notna()

    if map_metric == "Michael":
        map_data = map_data[m_played]
    elif map_metric == "Sarah":
        map_data = map_data[s_played]
    elif map_metric == "Comparison":
        map_data = map_data[m_played & s_played]
    elif map_metric == "Count":
        map_data = map_data[m_played | s_played]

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
        # (see NOR_REGION_MAP/FIN_REGION_MAP/the Denmark rename in Build_Map.py)
        # through the split-country filter below so it isn't dropped for lack
        # of a matching subdivision name.
        if iso_rows['Subdivision'].isna().any():
            subs.add(iso)
        active_subdivs[iso] = tuple(subs)

active_subdivs_tuple = tuple(active_subdivs.items())

map_geojson = generate_dynamic_map_layer(base_gdf, iso_gdf, active_iso_tuple, active_splits_frozen, active_subdivs_tuple, view_mode)

fig = go.Figure()

if map_geojson and not stats.empty:
    max_val = stats['Count'].max() if map_metric != "Comparison" else 0.6
    if max_val == 0: max_val = 1
    
    scales = {
        "Count": ([[0, "#fee6e6"], [1, "#db5049"]], 0, max_val),
        "Comparison": ([[0, "#8a005c"], [0.5, "#f2f2f2"], [1, "#221e8f"]], 0.4, 0.6),
        "Michael": ([[0, "#e6e6ff"], [1, "#221e8f"]], 0.5, 1.0),
        "Sarah": ([[0, "#ffe6f2"], [1, "#8a005c"]], 0.5, 1.0)
    }
    scale, zmin, zmax = scales.get(map_metric, scales["Count"])
    z_col = "Michael Share Ratio" if map_metric == "Comparison" else (f"{map_metric} Accuracy" if map_metric in ["Michael", "Sarah"] else "Count")
    
    stats_shared = stats.copy()
    stats_exclusive = pd.DataFrame()
    stats['BorderColor'] = "black"
    stats['BorderWidth'] = 0.5
    
    if map_metric == "Count":
        mask_excl = stats['Count'] == 0
        stats_exclusive = stats[mask_excl].copy()
        stats_shared = stats[~mask_excl].copy()
        stats_exclusive['BorderColor'] = "#221e8f" 
    elif map_metric == "Comparison":
        stats['BorderColor'] = np.where(stats[z_col] > 0.5, "#221e8f", np.where(stats[z_col] < 0.5, "#8a005c", "#666666"))
        stats_shared = stats 
    else:
        stats_shared = stats 

    stats_shared['Score_Str'] = stats_shared.apply(lambda r: f"{int(r['Michael Selected'])}/{int(r['Total Possible'])}" if map_metric=="Michael" else (f"{int(r['Sarah Selected'])}/{int(r['Total Possible'])}" if map_metric=="Sarah" else ""), axis=1)
    if not stats_exclusive.empty: stats_exclusive['Score_Str'] = ""

    hover_base = "<b>%{text}</b><br>"
    if map_metric == "Count":
        hover_t = hover_base + "Count: %{customdata[2]}<br>Michael Only: %{customdata[0]}<br>Sarah Only: %{customdata[1]}<extra></extra>"
        custom_cols = ['Michael_Only_Count', 'Sarah_Only_Count', 'Count']
    elif map_metric == "Comparison": 
        hover_t = hover_base + "Michael Percent: %{customdata[2]:.1%}<br>Sarah Percent: %{customdata[3]:.1%}<br>Michael Points: %{customdata[0]:,.0f}<br>Sarah Points: %{customdata[1]:,.0f}<extra></extra>"
        custom_cols = ['Michael Selected', 'Sarah Selected', 'Michael Share Ratio', 'Sarah Share Ratio']
    else: 
        hover_t = hover_base + "Accuracy: %{z:.1%}<br>Score: %{customdata[0]}<extra></extra>"
        custom_cols = ['Score_Str']

    def features_for(keys):
        keys = set(keys)
        return {"type": "FeatureCollection",
                "features": [f for f in map_geojson["features"] if f["properties"]["Dissolve_Key"] in keys]}

    if not stats_shared.empty:
        fig.add_trace(go.Choropleth(
            geojson=features_for(stats_shared['Join_Key']), locations=stats_shared['Join_Key'], z=stats_shared[z_col],
            featureidkey="properties.Dissolve_Key", colorscale=scale, zmin=zmin, zmax=zmax,
            marker_line_color=stats_shared['BorderColor'], marker_line_width=stats_shared['BorderWidth'],
            text=stats_shared['Hover_Name'], customdata=stats_shared[custom_cols],
            hovertemplate=hover_t, showscale=False
        ))

    if not stats_exclusive.empty and map_metric == "Count":
        fig.add_trace(go.Choropleth(
            geojson=features_for(stats_exclusive['Join_Key']), locations=stats_exclusive['Join_Key'],
            featureidkey="properties.Dissolve_Key", 
            colorscale=[[0, 'rgba(0,0,0,0)'], [1, 'rgba(0,0,0,0)']], 
            marker_line_color=stats_exclusive['BorderColor'], marker_line_width=stats_exclusive['BorderWidth'],
            text=stats_exclusive['Hover_Name'], customdata=stats_exclusive[custom_cols],
            hovertemplate=hover_t, showscale=False,
            z=[1]*len(stats_exclusive)
        ))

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
            text=ms_df['Hover_Name'], customdata=ms_custom, hovertemplate=hover_t_ms
        ))

    if view_mode == "Languages" and map_geojson and not stats.empty:
        key_to_lang = dict(zip(stats['Join_Key'], stats['Language_Name']))
        MIN_AREA_DEG2 = 0.05 
        BUFFER_DEG = 0.5

        emoji_lats, emoji_lons, emoji_texts = [], [], []
        polys_by_lang = {}

        for feature in map_geojson.get('features', []):
            dissolve_key = feature['properties'].get('Dissolve_Key', '')
            lang = key_to_lang.get(dissolve_key)
            emoji = LANGUAGE_EMOJIS.get(lang) if lang else None
            if not emoji: continue

            geom = shp_shape(feature['geometry'])
            polys = list(geom.geoms) if geom.geom_type == 'MultiPolygon' else ([geom] if geom.geom_type == 'Polygon' else [])

            for poly in polys:
                if poly.area >= MIN_AREA_DEG2:
                    if lang not in polys_by_lang:
                        polys_by_lang[lang] = {'emoji': emoji, 'polygons': []}
                    polys_by_lang[lang]['polygons'].append(poly)

        for lang, data_dict in polys_by_lang.items():
            emoji = data_dict['emoji']
            original_polys = data_dict['polygons']
            
            buffers = [p.buffer(BUFFER_DEG) for p in original_polys]
            merged_buffers = unary_union(buffers)
            clusters = list(merged_buffers.geoms) if merged_buffers.geom_type == 'MultiPolygon' else [merged_buffers]
            
            for cluster in clusters:
                cluster_polys = [p for p in original_polys if p.intersects(cluster)]
                if not cluster_polys: continue
                    
                largest_poly = max(cluster_polys, key=lambda p: p.area)
                pt = largest_poly.representative_point()
                
                emoji_lons.append(pt.x)
                emoji_lats.append(pt.y)
                emoji_texts.append(emoji)

        if emoji_lats:
            fig.add_trace(go.Scattergeo(
                lat=emoji_lats,
                lon=emoji_lons,
                mode='text',
                text=emoji_texts,
                textfont=dict(
                    size=11,
                    color='rgba(0,0,0,0.7)',
                    family='"Noto Color Emoji", "Apple Color Emoji", "Twemoji Mozilla", sans-serif'
                ),
                hoverinfo='skip',
                showlegend=False,
            ))

fig.update_layout(
    geo=dict(showframe=False, showcoastlines=False, projection_type="robinson", 
             bgcolor='rgba(0,0,0,0)', showocean=True, oceancolor="white", showland=True, landcolor="#eeeeee",
             resolution=50, showcountries=False),
    paper_bgcolor='rgba(0,0,0,0)',
    plot_bgcolor='rgba(0,0,0,0)',
    margin=dict(t=0, b=0, l=0, r=0), 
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
st.subheader(f"Statistics by {view_mode}")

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
        if missing_regions:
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
                    sub_name_sets[iso] = set(names)

        for parent, territory_isos in EXTRA_TERRITORIES_NOT_IN_MAP.items():
            tnames = cc.convert(names=territory_isos, to='name_short', not_found=None)
            if isinstance(tnames, str): tnames = [tnames]
            sub_name_sets.setdefault(parent, set()).update(tnames)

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
        
    final_df = disp[cols].rename(columns={'Hover_Name': 'Location'})
    
    render_table(final_df, disp, coverage_col_name, def_sort_col, def_sort_idx)
