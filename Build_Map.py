import geopandas as gpd
import pandas as pd
import os
import country_converter as coco

# --- Configuration ---
INPUT_FILE = "./Data/World_Administrative_Divisions.geojson"
OUTPUT_FILE = "./Data/Custom_World_Map.geojson"
SIMPLIFIED_OUTPUT_FILE = "./Data/Custom_World_Map_New.json"

# List of Countries to KEEP subdivisions for (ISO Alpha-3 Codes)
# FIN stays listed here only to keep Aland distinct from the mainland — see
# FIN_REGION_MAP below, which collapses every mainland region into one entry.
COUNTRIES_TO_KEEP_SPLIT = [
    'USA', # United States
    'GBR', # United Kingdom
    'FRA', # France
    'NLD', # Netherlands
    'ITA', # Italy
    'CAN', # Canada
    'DEU', # Germany
    'POL', # Poland
    'SWE', # Sweden
    'JPN', # Japan
    'AUS', # Australia
    'CHN', # China
    'CHE', # Switzerland
    'HUN', # Hungary
    'GRC', # Greece
    'NOR', # Norway
    'ESP', # Spain
    'FIN', # Finland (mainland merged; Aland kept separate)
    'IRL', # Ireland
    'RUS', # Russia
    'BRA', # Brazil
    'BEL', # Belgium
    'NZL', # New Zealand
    'IND', # India
    'MEX', # Mexico
    'TUR', # Turkey
    'AUT', # Austria
    'ZAF', # South Africa
    'VNM', # Vietnam
    'ROU', # Romania
    'CMR', # Cameroon
    'IRQ', # Iraq
    'BIH', # Bosnia and Herzegovina
]

FRA_NAME_MAP = {
    'Bretagne':                   'Brittany',
    'Bourgogne-Franche-Comté':    'Burgundy-Franche-Comte',
    'Corse':                      'Corsica',
    'Normandie':                  'Normandy',
    'Nouvelle-Aquitaine':         'New Aquitaine',
    'Occitanie':                  'Occitania',
    'Île-de-France':              'Ile-de-France',
    'Auvergne-Rhône-Alpes':       'Auvergne-Rhone-Alpes',
    "Provence-Alpes-Côte d'Azur": "Provence-Alpes-Cote d'Azur",
    'Réunion':                    'Reunion',
}

CHN_NAME_MAP = {
    # Provinces — strip "Sheng"
    'Anhui Sheng':        'Anhui',
    'Fujian Sheng':       'Fujian',
    'Gansu Sheng':        'Gansu',
    'Guangdong Sheng':    'Guangdong',
    'Guizhou Sheng':      'Guizhou',
    'Hainan Sheng':       'Hainan',
    'Hebei Sheng':        'Hebei',
    'Heilongjiang Sheng': 'Heilongjiang',
    'Henan Sheng':        'Henan',
    'Hubei Sheng':        'Hubei',
    'Hunan Sheng':        'Hunan',
    'Jiangsu Sheng':      'Jiangsu',
    'Jiangxi Sheng':      'Jiangxi',
    'Jilin Sheng':        'Jilin',
    'Liaoning Sheng':     'Liaoning',
    'Qinghai Sheng':      'Qinghai',
    'Shaanxi Sheng':      'Shaanxi',
    'Shandong Sheng':     'Shandong',
    'Shanxi Sheng':       'Shanxi',
    'Sichuan Sheng':      'Sichuan',
    'Yunnan Sheng':       'Yunnan',
    'Zhejiang Sheng':     'Zhejiang',
    # Municipalities — strip "Shi"
    'Beijing Shi':   'Beijing',
    'Chongqing Shi': 'Chongqing',
    'Shanghai Shi':  'Shanghai',
    'Tianjin Shi':   'Tianjin',
    # Autonomous Regions — translate to English
    'Guangxi Zhuangzu Zizhiqu': 'Guangxi',
    'Nei Mongol Zizhiqu':       'Inner Mongolia',
    'Ningxia Zizhiiqu':         'Ningxia',
    'Xinjiang Uygur Zizhiqu':   'Xinjiang',
    'Xizang Zizhiqu':           'Tibet',
    # Special Administrative Regions
    'Macao': 'Macau',
}

NLD_NAME_MAP = {
    'Fryslân':    'Friesland',
    'Noord-Brabant': 'North Brabant',
    'Noord-Holland': 'North Holland',
    'Zuid-Holland':  'South Holland',
}

ITA_NAME_MAP = {
    'Lombardia': 'Lombardy',
    'Piemonte':  'Piedmont',
    'Sardegna':  'Sardinia',
    'Sicilia':   'Sicily',
    'Toscana':   'Tuscany',
}

DEU_NAME_MAP = {
    'Bayern':                  'Bavaria',
    'Hessen':                  'Hesse',
    'Mecklenburg-Vorpommern':  'Mecklenburg-Western Pomerania',
    'Niedersachsen':           'Lower Saxony',
    'Nordrhein-Westfalen':     'North Rhine-Westphalia',
    'Rheinland-Pfalz':         'Rhineland-Palatinate',
    'Sachsen':                 'Saxony',
    'Sachsen-Anhalt':          'Saxony-Anhalt',
    'Thüringen':               'Thuringia',
    'Baden-Württemberg':       'Baden-Wurttemberg',
}

SWE_REGION_MAP = {
    # Norrland
    'Norrbottens län':     'Norrland',
    'Västerbottens län':   'Norrland',
    'Västernorrlands län': 'Norrland',
    'Jämtlands län':       'Norrland',
    'Gävleborgs län':      'Norrland',
    # Svealand
    'Dalarnas län':        'Svealand',
    'Stockholms län':      'Svealand',
    'Uppsala län':         'Svealand',
    'Södermanlands län':   'Svealand',
    'Värmlands län':       'Svealand',
    'Västmanlands län':    'Svealand',
    'Örebro län':          'Svealand',
    # Götaland
    'Östergötlands län':   'Gotaland',
    'Jönköpings län':      'Gotaland',
    'Kronobergs län':      'Gotaland',
    'Kalmar län':          'Gotaland',
    'Gotlands län':        'Gotaland',
    'Blekinge län':        'Gotaland',
    'Skåne län':           'Gotaland',
    'Hallands län':        'Gotaland',
    'Västra Götalands län':'Gotaland',
}

JPN_REGION_MAP = {
    # Hokkaido
    'Hokkaidô':  'Hokkaido',
    # Tohoku
    'Aomori':    'Tohoku',
    'Iwate':     'Tohoku',
    'Miyagi':    'Tohoku',
    'Akita':     'Tohoku',
    'Yamagata':  'Tohoku',
    'Hukusima':  'Tohoku',
    # Kanto
    'Ibaraki':   'Kanto',
    'Totigi':    'Kanto',
    'Gunma':     'Kanto',
    'Saitama':   'Kanto',
    'Tiba':      'Kanto',
    'Tôkyô':     'Kanto',
    'Kanagawa':  'Kanto',
    # Chubu
    'Niigata':   'Chubu',
    'Toyama':    'Chubu',
    'Isikawa':   'Chubu',
    'Hukui':     'Chubu',
    'Yamanasi':  'Chubu',
    'Nagano':    'Chubu',
    'Gihu':      'Chubu',
    'Sizuoka':   'Chubu',
    'Aiti':      'Chubu',
    # Kansai
    'Mie':       'Kansai',
    'Siga':      'Kansai',
    'Kyôto':     'Kansai',
    'Ôsaka':     'Kansai',
    'Hyôgo':     'Kansai',
    'Nara':      'Kansai',
    'Wakayama':  'Kansai',
    # Chugoku
    'Tottori':   'Chugoku',
    'Simane':    'Chugoku',
    'Okayama':   'Chugoku',
    'Hirosima':  'Chugoku',
    'Yamaguti':  'Chugoku',
    # Shikoku
    'Tokusima':  'Shikoku',
    'Kagawa':    'Shikoku',
    'Ehime':     'Shikoku',
    'Kôti':      'Shikoku',
    # Kyushu
    'Hukuoka':   'Kyushu',
    'Saga':      'Kyushu',
    'Nagasaki':  'Kyushu',
    'Kumamoto':  'Kyushu',
    'Ôita':      'Kyushu',
    'Miyazaki':  'Kyushu',
    'Kagosima':  'Kyushu',
    # Okinawa
    'Okinawa':   'Okinawa',
}

GRC_REGION_MAP = {
    'Ágion Óros':                    'Mount Athos',
    'Aitoloakarnanía':               'Western Greece',
    'Anatolikí Makedonía kai Thráki':'Eastern Macedonia and Thrace',
    'Attikí':                        'Attica',
    'Dytikí Makedonía':              'Western Macedonia',
    'Ileía':                         'Western Greece',
    'Ionía Nísia':                   'Ionian Islands',
    'Ípeiros':                       'Epirus',
    'Kentrikí Makedonía':            'Central Macedonia',
    'Kríti':                         'Crete',
    'Nótio Aigaío':                  'South Aegean',
    'Pelopónnisos':                  'Peloponnese',
    'Stereá Elláda':                 'Central Greece',
    'Thessalía':                     'Thessaly',
    'Vóreio Aigaío':                 'North Aegean',
}

HUN_REGION_MAP = {
    # Central Hungary
    'Budapest': 'Central Hungary',
    'Pest':     'Central Hungary',
    # Central Transdanubia
    'Fejér':              'Central Transdanubia',
    'Komárom-Esztergom':  'Central Transdanubia',
    'Veszprém':           'Central Transdanubia',
    # Western Transdanubia
    'Gyór-Moson-Sopron': 'Western Transdanubia',
    'Vas':               'Western Transdanubia',
    'Zala':              'Western Transdanubia',
    # Southern Transdanubia
    'Baranya': 'Southern Transdanubia',
    'Somogy':  'Southern Transdanubia',
    'Tolna':   'Southern Transdanubia',
    # Northern Hungary
    'Borsod-Abaúj-Zemplén': 'Northern Hungary',
    'Heves':                 'Northern Hungary',
    'Nógrád':                'Northern Hungary',
    # Northern Great Plain
    'Hajdú-Bihar':            'Northern Great Plain',
    'Jász-Nagykun-Szolnok':   'Northern Great Plain',
    'Szabolcs-Szatmár-Bereg': 'Northern Great Plain',
    # Southern Great Plain
    'Bács-Kiskun': 'Southern Great Plain',
    'Békés':       'Southern Great Plain',
    'Csongrád':    'Southern Great Plain',
}

# Swiss cantons, under their English names
CHE_NAME_MAP = {
    'Aargau': 'Aargau',
    'Appenzell Ausserrhoden': 'Appenzell Ausserrhoden',
    'Appenzell Innerrhoden': 'Appenzell Innerrhoden',
    'Basel-Landschaft': 'Basel-Landschaft',
    'Basel-Stadt': 'Basel-Stadt',
    'Bern': 'Bern',
    'Freiburg': 'Fribourg',
    'Genève': 'Geneva',
    'Glarus': 'Glarus',
    'Graubünden': 'Graubunden',
    'Jura': 'Jura',
    'Luzern': 'Lucerne',
    'Neuchâtel': 'Neuchatel',
    'Nidwalden': 'Nidwalden',
    'Obwalden': 'Obwalden',
    'Sankt Gallen': 'St. Gallen',
    'Schaffhausen': 'Schaffhausen',
    'Schwyz': 'Schwyz',
    'Solothurn': 'Solothurn',
    'Thurgau': 'Thurgau',
    'Ticino': 'Ticino',
    'Uri': 'Uri',
    'Vaud': 'Vaud',
    'Wallis': 'Valais',
    'Zug': 'Zug',
    'Zürich': 'Zurich',
}

AUT_NAME_MAP = {
    'Kärnten':          'Carinthia',
    'Niederösterreich': 'Lower Austria',
    'Oberösterreich':   'Upper Austria',
    'Steiermark':       'Styria',
    'Tirol':            'Tyrol',
    'Wien':             'Vienna',
}

TUR_REGION_MAP = {
    # Marmara
    'İstanbul':   'Marmara',
    'Tekirdağ':   'Marmara',
    'Edirne':     'Marmara',
    'Kırklareli': 'Marmara',
    'Balıkesir':  'Marmara',
    'Çanakkale':  'Marmara',
    'Bursa':      'Marmara',
    'Kocaeli':    'Marmara',
    'Sakarya':    'Marmara',
    'Yalova':     'Marmara',
    'Bilecik':    'Marmara',
    'Düzce':      'Marmara',
    'Bolu':       'Marmara',
    # Aegean
    'İzmir':          'Aegean',
    'Manisa':         'Aegean',
    'Afyonkarahisar': 'Aegean',
    'Kütahya':        'Aegean',
    'Aydin':          'Aegean',
    'Denizli':        'Aegean',
    'Muğla':          'Aegean',
    'Uşak':           'Aegean',
    # Mediterranean
    'Antalya':        'Mediterranean',
    'Isparta':        'Mediterranean',
    'Burdur':         'Mediterranean',
    'Adana':          'Mediterranean',
    'Mersin':         'Mediterranean',
    'Hatay':          'Mediterranean',
    'Kahramanmaraş':  'Mediterranean',
    'Osmaniye':       'Mediterranean',
    # Central Anatolia
    'Ankara':    'Central Anatolia',
    'Konya':     'Central Anatolia',
    'Eskişehir': 'Central Anatolia',
    'Karaman':   'Central Anatolia',
    'Aksaray':   'Central Anatolia',
    'Nevşehir':  'Central Anatolia',
    'Kırıkkale': 'Central Anatolia',
    'Kırşehir':  'Central Anatolia',
    'Niğde':     'Central Anatolia',
    'Yozgat':    'Central Anatolia',
    'Sivas':     'Central Anatolia',
    'Kayseri':   'Central Anatolia',
    'Çankırı':   'Central Anatolia',
    # Black Sea
    'Zonguldak':  'Black Sea',
    'Bartın':     'Black Sea',
    'Karabük':    'Black Sea',
    'Kastamonu':  'Black Sea',
    'Sinop':      'Black Sea',
    'Samsun':     'Black Sea',
    'Ordu':       'Black Sea',
    'Giresun':    'Black Sea',
    'Trabzon':    'Black Sea',
    'Rize':       'Black Sea',
    'Artvin':     'Black Sea',
    'Gümüşhane':  'Black Sea',
    'Bayburt':    'Black Sea',
    'Tokat':      'Black Sea',
    'Amasya':     'Black Sea',
    'Çorum':      'Black Sea',
    # Eastern Anatolia
    'Erzurum':  'Eastern Anatolia',
    'Erzincan': 'Eastern Anatolia',
    'Ağrı':     'Eastern Anatolia',
    'Kars':     'Eastern Anatolia',
    'Iğdır':    'Eastern Anatolia',
    'Ardahan':  'Eastern Anatolia',
    'Malatya':  'Eastern Anatolia',
    'Elazığ':   'Eastern Anatolia',
    'Bingöl':   'Eastern Anatolia',
    'Tunceli':  'Eastern Anatolia',
    'Van':      'Eastern Anatolia',
    'Muş':      'Eastern Anatolia',
    'Bitlis':   'Eastern Anatolia',
    'Hakkâri':  'Eastern Anatolia',
    # Southeastern Anatolia
    'Gaziantep':  'Southeastern Anatolia',
    'Kilis':      'Southeastern Anatolia',
    'Şanlıurfa':  'Southeastern Anatolia',
    'Diyarbakır': 'Southeastern Anatolia',
    'Mardin':     'Southeastern Anatolia',
    'Batman':     'Southeastern Anatolia',
    'Şırnak':     'Southeastern Anatolia',
    'Siirt':      'Southeastern Anatolia',
    'Adıyaman':   'Southeastern Anatolia',
}

MEX_NAME_MAP = {
    'Ciudad de México':             'Mexico City',
    'Coahuila de Zaragoza':         'Coahuila',
    'México':                       'Mexico State',
    'Michoacán de Ocampo':          'Michoacan',
    'Nuevo León':                   'Nuevo Leon',
    'Querétaro':                    'Queretaro',
    'San Luis Potosí':              'San Luis Potosi',
    'Veracruz de Ignacio de la Llave': 'Veracruz',
    'Yucatán':                      'Yucatan',
}

NZL_NAME_MAP = {
    'Gisborne District':        'Gisborne',
    'Marlborough District':     'Marlborough',
    'Nelson City':              'Nelson',
    'Tasman District':          'Tasman',
    'Chatham Islands Territory':'Chatham Islands',
    # Small outlying island groups join their nearest region
    'Three Kings Islands':      'Northland',
    'Kermadec Islands':         'Northland',
    'The Snares':               'Southland',
    'Auckland Islands':         'Southland',
    'Campbell Islands':         'Southland',
    'Antipodes Islands':        'Otago',
    'Bounty Islands':           'Otago',
}

IND_NAME_MAP = {
    # Diacritics stripped
    "Arunāchal Pradesh":  'Arunachal Pradesh',
    'Bihār':              'Bihar',
    'Chhattīsgarh':       'Chhattisgarh',
    'Gujarāt':            'Gujarat',
    'Haryāna':            'Haryana',
    'Himāchal Pradesh':   'Himachal Pradesh',
    'Jammu and Kashmīr':  'Jammu and Kashmir',
    'Jhārkhand':          'Jharkhand',
    'Karnātaka':          'Karnataka',
    'Ladākh':             'Ladakh',
    'Mahārāshtra':        'Maharashtra',
    'Meghālaya':          'Meghalaya',
    'Nāgāland':           'Nagaland',
    'Rājasthān':          'Rajasthan',
    'Tamil Nādu':         'Tamil Nadu',
    'Telangāna':          'Telangana',
    'Uttarākhand':        'Uttarakhand',
    # Merge old Daman and Diu (DD) into the 2020-unified territory (DH)
    'Dādra and Nagar Haveli and Damān and Diu': 'Dadra and Nagar Haveli and Daman and Diu',
    'Daman and Diu':                            'Dadra and Nagar Haveli and Daman and Diu',
}

BEL_NAME_MAP = {
    'Bruxelles-Capitale: Région de': 'Brussels Capital Region',
    'Vlaamse Gewest':                'Flanders',
    'wallonne, Région':              'Wallonia',
}

# Russia's federal subjects: oblasts, republics, krais, okrugs and the two
# federal cities. The source's own misspellings are corrected here.
RUS_NAME_MAP = {
    "Amurskaya oblast'": 'Amur Oblast',
    "Arkhangel'skaya oblast'": 'Arkhangelsk Oblast',
    "Astrakhanskaya oblast'": 'Astrakhan Oblast',
    "Belgorodskaya oblast'": 'Belgorod Oblast',
    "Bryanskaya oblast'": 'Bryansk Oblast',
    "Chelyabinskaya oblast'": 'Chelyabinsk Oblast',
    "Irkutskaya oblast'": 'Irkutsk Oblast',
    "Ivanovskaya oblast'": 'Ivanovo Oblast',
    "Kaliningradskaya oblast'": 'Kaliningrad Oblast',
    "Kaluzhskaya oblast'": 'Kaluga Oblast',
    "Kemerovskaya oblast'": 'Kemerovo Oblast',
    "Kirovskaya oblast'": 'Kirov Oblast',
    "Kostromskaya oblast'": 'Kostroma Oblast',
    "Kurganskaya oblast'": 'Kurgan Oblast',
    "Kurskaya oblast'": 'Kursk Oblast',
    "Leningradskaya oblast'": 'Leningrad Oblast',
    "Lipetskaya oblast'": 'Lipetsk Oblast',
    "Magadanskaya oblast'": 'Magadan Oblast',
    "Murmanskaya oblast'": 'Murmansk Oblast',
    "Nizhegorodskaya oblast'": 'Nizhny Novgorod Oblast',
    "Novgorodskaya oblast'": 'Novgorod Oblast',
    "Novosibirskaya oblast'": 'Novosibirsk Oblast',
    "Omskaya oblast'": 'Omsk Oblast',
    "Orenburgskaya oblast'": 'Orenburg Oblast',
    "Orlovskaya oblast'": 'Oryol Oblast',
    "Penzenskaya oblast'": 'Penza Oblast',
    "Rostovskaya oblast'": 'Rostov Oblast',
    "Ryazanskaya oblast'": 'Ryazan Oblast',
    "Sakhalinskaya oblast'": 'Sakhalin Oblast',
    "Samarskaya oblast'": 'Samara Oblast',
    "Saratovskaya oblast'": 'Saratov Oblast',
    "Smolenskaya oblast'": 'Smolensk Oblast',
    "Sverdlovskaya oblast'": 'Sverdlovsk Oblast',
    "Tambovskaya oblast'": 'Tambov Oblast',
    "Tomskaya oblast'": 'Tomsk Oblast',
    "Tul'skaya oblast'": 'Tula Oblast',
    "Tverskaya oblast'": 'Tver Oblast',
    "Tyumenskaya oblast'": 'Tyumen Oblast',
    "Ul'yanovskaya oblast'": 'Ulyanovsk Oblast',
    "Vladimirskaya oblast'": 'Vladimir Oblast',
    "Volgogradskaya oblast'": 'Volgograd Oblast',
    "Vologodskaya oblast'": 'Vologda Oblast',
    "Voronezhskaya oblast'": 'Voronezh Oblast',
    "Yaroslavskaya oblast'": 'Yaroslavl Oblast',
    "Moskovskaya oblast'": 'Moscow Oblast',
    "Pskovskaya oblast'": 'Pskov Oblast',
    'Moskva': 'Moscow',
    'Sankt-Peterburg': 'Saint Petersburg',
    'Adygeya, Respublika': 'Adygea',
    'Altay, Respublika': 'Altai Republic',
    'Bashkortostan, Respublika': 'Bashkortostan',
    'Buryatiya, Respublika': 'Buryatia',
    'Chechenskaya Respublika': 'Chechnya',
    'Chuvashskaya Respublika': 'Chuvashia',
    'Dagestan, Respublika': 'Dagestan',
    'Ingushskaya, Respublika': 'Ingushetia',
    'Kabardino-Balkarskaya Respublika': 'Kabardino-Balkaria',
    'Kalmykiya, Respublika': 'Kalmykia',
    'Karachayevo-Cherkesskaya Respublika': 'Karachay-Cherkessia',
    'Kareliya, Respublika': 'Karelia',
    'Khakasiya, Respublika': 'Khakassia',
    'Komi, Respublika': 'Komi',
    'Mariy El, Respublika': 'Mari El',
    'Mordoviya, Respublika': 'Mordovia',
    'Sakha, Respublika': 'Sakha',
    'Severnaya Osetiya-Alaniya, Respublika': 'North Ossetia',
    'Tatarstan, Respublika': 'Tatarstan',
    'Tyva, Respublika': 'Tuva',
    'Udmurtskaya Respublika': 'Udmurtia',
    'Altayskiy kray': 'Altai Krai',
    'Kamchatskiy kray': 'Kamchatka Krai',
    'Khabarovskiy kray': 'Khabarovsk Krai',
    'Krasnodyarskiy kray': 'Krasnodar Krai',
    'Krasnoyarskiy kray': 'Krasnoyarsk Krai',
    'Permskiy kray': 'Perm Krai',
    'Primorskiy kray': 'Primorsky Krai',
    "Stavropol'skiy kray": 'Stavropol Krai',
    "Zabaykal'skiy kray": 'Zabaykalsky Krai',
    'Chukotskiy avtonomnyy okrug': 'Chukotka',
    'Khanty-Mansiyskiy avtonomnyy okrug': 'Khanty-Mansi',
    'Nenetskiy avtonomnyy okrug': 'Nenets',
    'Yamalo-Nenentskiy avtonomnyy okrug': 'Yamalo-Nenets',
    "Yeveryskaya avtonomnaya oblast'": 'Jewish Autonomous Oblast',
}

# Mainland counties group into Norway's five standard regions. Svalbard/Jan
# Mayen and Peter I Island are left unmapped, so .fillna() keeps them distinct.
NOR_REGION_MAP = {
    'Oslo':                 'Eastern Norway',
    'Viken':                'Eastern Norway',
    'Innlandet':            'Eastern Norway',
    'Vestfold og Telemark': 'Eastern Norway',
    'Agder':                'Southern Norway',
    'Aust-Agder':           'Southern Norway',  # old county absorbed into Agder
    'Rogaland':             'Western Norway',
    'Vestland':             'Western Norway',
    'Sogn og Fjordane':     'Western Norway',   # old county absorbed into Vestland
    'Møre og Romsdal':      'Western Norway',
    'Trøndelag':            'Trondelag',
    'Nordland':             'Northern Norway',
    'Troms og Finnmark':    'Northern Norway',
}

# Every mainland region maps to a single 'FIN' entry so the mainland doesn't
# split into regions — only Åland (its own autonomous region) stays distinct.
# Named after the ISO3 code, not "Finland", so it lines up with the Join_Key a
# subdivision-less Finland round gets in the app's own stats calculation.
FIN_REGION_MAP = {
    'Uusimaa':          'FIN',
    'Varsinais-Suomi':  'FIN',
    'Satakunta':        'FIN',
    'Kanta-Häme':       'FIN',
    'Päijät-Häme':      'FIN',
    'Kymenlaakso':      'FIN',
    'Etelä-Karjala':    'FIN',
    'Pirkanmaa':        'FIN',
    'Keski-Suomi':      'FIN',
    'Etelä-Pohjanmaa':  'FIN',
    'Pohjanmaa':        'FIN',
    'Keski-Pohjanmaa':  'FIN',
    'Etelä-Savo':       'FIN',
    'Pohjois-Savo':     'FIN',
    'Pohjois-Karjala':  'FIN',
    'Kainuu':           'FIN',
    'Pohjois-Pohjanmaa':'FIN',
    'Lappi':            'FIN',
    # Åland stays as its own autonomous region
    'Ahvenanmaan maakunta': 'Aland',
}

ESP_REGION_MAP = {
    # Autonomous Communities — translations and simplifications
    'Andalucía':                   'Andalusia',
    'Aragón':                      'Aragon',
    'Asturias, Principado de':     'Asturias',
    'Canarias':                    'Canary Islands',
    'Castilla y León':             'Castile and Leon',
    'Castilla-La Mancha':          'Castile-La Mancha',
    'Catalunya':                   'Catalonia',
    'Illes Balears':               'Balearic Islands',
    'Madrid, Comunidad de':        'Madrid',
    'Murcia, Región de':           'Murcia',
    'Navarra, Comunidad Foral de': 'Navarre',
    'País Vasco':                  'Basque Country',
    'Valenciana, Comunidad':       'Valencia',
    # Minor North African territories — merge into nearest city
    'Peñón de Vélez de la Gomera': 'Ceuta',
    'Peñón de Alhucemas':          'Ceuta',
    'Isla del Rey':                'Ceuta',
    'Isla Congreso':               'Melilla',
    'Isla de Mar':                 'Melilla',
    'Isla de Tierra':              'Melilla',
    'Isla Isabel II':              'Melilla',
}

POL_NAME_MAP = {
    'Dolnośląskie':       'Lower Silesia',
    'Kujawsko-pomorskie': 'Kuyavian-Pomeranian',
    'Łódzkie':            'Lodz',
    'Lubelskie':          'Lublin',
    'Lubuskie':           'Lubusz',
    'Małopolskie':        'Lesser Poland',
    'Mazowieckie':        'Masovia',
    'Opolskie':           'Opole',
    'Podkarpackie':       'Subcarpathian',
    'Podlaskie':          'Podlachia',
    'Pomorskie':          'Pomerania',
    'Śląskie':            'Silesia',
    'Świętokrzyskie':     'Holy Cross',
    'Warmińsko-mazurskie':'Warmia-Masuria',
    'Wielkopolskie':      'Greater Poland',
    'Zachodniopomorskie': 'West Pomerania',
}

ZAF_NAME_MAP = {
    'Kwazulu-Natal': 'KwaZulu-Natal',
    'North-West':    'North West',
}

# Vietnam's six socio-economic regions. The source spells some names with Ð
# (eth) in place of Đ, so that is normalised before the lookup.
VNM_REGION_MAP = {
    # Red River Delta
    'Hà Nội': 'Red River Delta',
    'Hải Phòng': 'Red River Delta',
    'Bắc Ninh': 'Red River Delta',
    'Hà Nam': 'Red River Delta',
    'Hải Dương': 'Red River Delta',
    'Hưng Yên': 'Red River Delta',
    'Nam Định': 'Red River Delta',
    'Ninh Bình': 'Red River Delta',
    'Thái Bình': 'Red River Delta',
    'Vĩnh Phúc': 'Red River Delta',
    'Quảng Ninh': 'Red River Delta',
    # Northern Midlands and Mountains
    'Hà Giang': 'Northern Midlands and Mountains',
    'Cao Bằng': 'Northern Midlands and Mountains',
    'Bắc Kạn': 'Northern Midlands and Mountains',
    'Tuyên Quang': 'Northern Midlands and Mountains',
    'Lào Cai': 'Northern Midlands and Mountains',
    'Yên Bái': 'Northern Midlands and Mountains',
    'Thái Nguyên': 'Northern Midlands and Mountains',
    'Lạng Sơn': 'Northern Midlands and Mountains',
    'Bắc Giang': 'Northern Midlands and Mountains',
    'Phú Thọ': 'Northern Midlands and Mountains',
    'Điện Biên': 'Northern Midlands and Mountains',
    'Lai Châu': 'Northern Midlands and Mountains',
    'Sơn La': 'Northern Midlands and Mountains',
    'Hòa Bình': 'Northern Midlands and Mountains',
    # North Central and Central Coast
    'Thanh Hóa': 'North Central and Central Coast',
    'Nghệ An': 'North Central and Central Coast',
    'Hà Tĩnh': 'North Central and Central Coast',
    'Quảng Bình': 'North Central and Central Coast',
    'Quảng Trị': 'North Central and Central Coast',
    'Thừa Thiên-Huế': 'North Central and Central Coast',
    'Đà Nẵng': 'North Central and Central Coast',
    'Quảng Nam': 'North Central and Central Coast',
    'Quảng Ngãi': 'North Central and Central Coast',
    'Bình Định': 'North Central and Central Coast',
    'Phú Yên': 'North Central and Central Coast',
    'Khánh Hòa': 'North Central and Central Coast',
    'Ninh Thuận': 'North Central and Central Coast',
    'Bình Thuận': 'North Central and Central Coast',
    'Namyit Island': 'North Central and Central Coast',
    'Sand Cay': 'North Central and Central Coast',
    'Sin Cowe Island': 'North Central and Central Coast',
    'Southwest Cay': 'North Central and Central Coast',
    'Spratly Island': 'North Central and Central Coast',
    # Central Highlands
    'Kon Tum': 'Central Highlands',
    'Gia Lai': 'Central Highlands',
    'Đắk Lắk': 'Central Highlands',
    'Đắk Nông': 'Central Highlands',
    'Lâm Đồng': 'Central Highlands',
    # Southeast
    'Bình Phước': 'Southeast',
    'Tây Ninh': 'Southeast',
    'Bình Dương': 'Southeast',
    'Đồng Nai': 'Southeast',
    'Bà Rịa - Vũng Tàu': 'Southeast',
    'Hồ Chí Minh': 'Southeast',
    # Mekong Delta
    'Long An': 'Mekong Delta',
    'Tiền Giang': 'Mekong Delta',
    'Bến Tre': 'Mekong Delta',
    'Trà Vinh': 'Mekong Delta',
    'Vĩnh Long': 'Mekong Delta',
    'Đồng Tháp': 'Mekong Delta',
    'An Giang': 'Mekong Delta',
    'Kiến Giang': 'Mekong Delta',  # source misspelling of Kiên Giang
    'Kiên Giang': 'Mekong Delta',
    'Cần Thơ': 'Mekong Delta',
    'Hậu Giang': 'Mekong Delta',
    'Sóc Trăng': 'Mekong Delta',
    'Bạc Liêu': 'Mekong Delta',
    'Cà Mau': 'Mekong Delta',
}

# Linguistic splits. Szekely Land (Hungarian) and Kurdistan are kept apart.
# Cameroon keeps its source regions, so it needs no map here.
ROU_REGION_MAP = {
    'Alba': 'Transylvania',
    'Arad': 'Transylvania',
    'Argeş': 'Wallachia',
    'Bacău': 'Moldavia',
    'Bihor': 'Transylvania',
    'Bistriţa-Năsăud': 'Transylvania',
    'Botoşani': 'Moldavia',
    'Braşov': 'Transylvania',
    'Brăila': 'Wallachia',
    'Bucureşti': 'Wallachia',
    'Buzău': 'Wallachia',
    'Caraş-Severin': 'Banat',
    'Cluj': 'Transylvania',
    'Constanţa': 'Dobruja',
    'Covasna': 'Szekely Land',
    'Călăraşi': 'Wallachia',
    'Dolj': 'Wallachia',
    'Dâmboviţa': 'Wallachia',
    'Galaţi': 'Moldavia',
    'Giurgiu': 'Wallachia',
    'Gorj': 'Wallachia',
    'Harghita': 'Szekely Land',
    'Hunedoara': 'Transylvania',
    'Ialomiţa': 'Wallachia',
    'Iaşi': 'Moldavia',
    'Ilfov': 'Wallachia',
    'Maramureş': 'Transylvania',
    'Mehedinţi': 'Wallachia',
    'Mureş': 'Transylvania',
    'Neamţ': 'Moldavia',
    'Olt': 'Wallachia',
    'Prahova': 'Wallachia',
    'Satu Mare': 'Transylvania',
    'Sibiu': 'Transylvania',
    'Suceava': 'Moldavia',
    'Sălaj': 'Transylvania',
    'Teleorman': 'Wallachia',
    'Timiş': 'Banat',
    'Tulcea': 'Dobruja',
    'Vaslui': 'Moldavia',
    'Vrancea': 'Moldavia',
    'Vâlcea': 'Wallachia',
}

IRQ_REGION_MAP = {
    'Al Anbār': 'Central and Southern Iraq',
    'Al Başrah': 'Central and Southern Iraq',
    'Al Muthanná': 'Central and Southern Iraq',
    'Al Qādisīyah': 'Central and Southern Iraq',
    'An Najaf': 'Central and Southern Iraq',
    'Arbīl': 'Kurdistan',
    'As Sulaymānīyah': 'Kurdistan',
    'Baghdād': 'Central and Southern Iraq',
    'Bābil': 'Central and Southern Iraq',
    'Dahūk': 'Kurdistan',
    'Dhī Qār': 'Central and Southern Iraq',
    'Diyālá': 'Central and Southern Iraq',
    'Karbalā’': 'Central and Southern Iraq',
    'Kirkūk': 'Central and Southern Iraq',
    'Maysān': 'Central and Southern Iraq',
    'Nīnawá': 'Central and Southern Iraq',
    'Wāsiţ': 'Central and Southern Iraq',
    'Şalāḩ ad Dīn': 'Central and Southern Iraq',
}

BIH_REGION_MAP = {
    'Brčko Distrikt': 'Brcko District',
    'Federacija Bosne i Hercegovine': 'Federation of Bosnia and Herzegovina',
    'Republika Srpska': 'Republika Srpska',
}

def process_map():
    if not os.path.exists(INPUT_FILE):
        print(f"❌ Error: Input file not found at {INPUT_FILE}")
        return

    print(f"READING: {INPUT_FILE}...")
    try:
        gdf = gpd.read_file(INPUT_FILE)
    except Exception as e:
        print(f"❌ Error reading file: {e}")
        return

    print(f"✅ Loaded {len(gdf)} rows.")

    if 'ISO3' not in gdf.columns:
        print("PROCESSING: Generating standard ISO3 codes...")
        source_col = 'ISO_CC' if 'ISO_CC' in gdf.columns else 'COUNTRY'
        if source_col not in gdf.columns:
            print(f"❌ Error: Could not find 'ISO_CC' or 'COUNTRY' to generate ISO3 codes.")
            print(f"Columns found: {list(gdf.columns)}")
            return
        names = gdf[source_col].fillna('Unknown').tolist()
        gdf['ISO3'] = coco.convert(names=names, to='ISO3', not_found=None)

    country_col = 'ISO3'
    print("✅ ISO3 column ready.")

    print("SPLITTING: Carving Kosovo out of Serbia as its own country...")
    if 'NAME' in gdf.columns:
        kos_mask = gdf['NAME'] == 'Kosovo-Metohija'
        if kos_mask.any():
            gdf.loc[kos_mask, 'ISO3'] = 'XKX'
            gdf.loc[kos_mask, 'NAME'] = 'Kosovo'
        else:
            print("   - ⚠️ 'Kosovo-Metohija' row not found in source data; skipping split.")

    print(f"PROCESSING: Keeping subdivisions for {COUNTRIES_TO_KEEP_SPLIT}...")
    gdf_split = gdf[gdf[country_col].isin(COUNTRIES_TO_KEEP_SPLIT)].copy()
    gdf_dissolve_source = gdf[~gdf[country_col].isin(COUNTRIES_TO_KEEP_SPLIT)].copy()

    print(f"   - Rows to keep split: {len(gdf_split)}")
    print(f"   - Rows to dissolve:   {len(gdf_dissolve_source)}")

    if not gdf_dissolve_source.empty:
        print("DISSOLVING: Merging borders for the rest of the world...")
        gdf_dissolved = gdf_dissolve_source.dissolve(by=country_col, as_index=False)
    else:
        gdf_dissolved = gpd.GeoDataFrame()

    print("COMBINING: merging layers...")
    gdf_final = pd.concat([gdf_split, gdf_dissolved], ignore_index=True)

    print("MERGING: Merging Indian Daman/Dadra duplicate and translating names...")
    if 'NAME' in gdf_final.columns:
        ind_mask = gdf_final['ISO3'] == 'IND'
        gdf_ind = gdf_final[ind_mask].copy()
        gdf_rest = gdf_final[~ind_mask].copy()
        gdf_ind['NAME'] = gdf_ind['NAME'].map(IND_NAME_MAP).fillna(gdf_ind['NAME'])
        gdf_ind = gdf_ind.dissolve(by='NAME', as_index=False)
        gdf_final = pd.concat([gdf_rest, gdf_ind], ignore_index=True)

    print("MERGING: Naming the Russian federal subjects...")
    if 'NAME' in gdf_final.columns:
        rus_mask = gdf_final['ISO3'] == 'RUS'
        gdf_rus = gdf_final[rus_mask].copy()
        gdf_rest = gdf_final[~rus_mask].copy()
        gdf_rus['NAME'] = gdf_rus['NAME'].map(RUS_NAME_MAP).fillna(gdf_rus['NAME'])
        gdf_rus = gdf_rus.dissolve(by='NAME', as_index=False)
        gdf_final = pd.concat([gdf_rest, gdf_rus], ignore_index=True)

    print("MERGING: Dissolving Norwegian counties into 5 regions (Svalbard/Jan Mayen, Peter I Island stay separate)...")
    if 'NAME' in gdf_final.columns:
        nor_mask = gdf_final['ISO3'] == 'NOR'
        gdf_nor = gdf_final[nor_mask].copy()
        gdf_rest = gdf_final[~nor_mask].copy()
        gdf_nor['NAME'] = gdf_nor['NAME'].map(NOR_REGION_MAP).fillna(gdf_nor['NAME'])
        gdf_nor = gdf_nor.dissolve(by='NAME', as_index=False)
        gdf_final = pd.concat([gdf_rest, gdf_nor], ignore_index=True)

    print("MERGING: Dissolving Finnish mainland regions into one shape (Aland stays separate)...")
    if 'NAME' in gdf_final.columns:
        fin_mask = gdf_final['ISO3'] == 'FIN'
        gdf_fin = gdf_final[fin_mask].copy()
        gdf_rest = gdf_final[~fin_mask].copy()
        gdf_fin['NAME'] = gdf_fin['NAME'].map(FIN_REGION_MAP).fillna(gdf_fin['NAME'])
        gdf_fin = gdf_fin.dissolve(by='NAME', as_index=False)
        gdf_final = pd.concat([gdf_rest, gdf_fin], ignore_index=True)

    print("MERGING: Dissolving Spanish regions and North African territories...")
    if 'NAME' in gdf_final.columns:
        esp_mask = gdf_final['ISO3'] == 'ESP'
        gdf_esp = gdf_final[esp_mask].copy()
        gdf_rest = gdf_final[~esp_mask].copy()
        gdf_esp['NAME'] = gdf_esp['NAME'].map(ESP_REGION_MAP).fillna(gdf_esp['NAME'])
        gdf_esp = gdf_esp.dissolve(by='NAME', as_index=False)
        gdf_final = pd.concat([gdf_rest, gdf_esp], ignore_index=True)

    print("MERGING: Dissolving Greek regions into English-named regions...")
    if 'NAME' in gdf_final.columns:
        grc_mask = gdf_final['ISO3'] == 'GRC'
        gdf_grc = gdf_final[grc_mask].copy()
        gdf_rest = gdf_final[~grc_mask].copy()
        gdf_grc['NAME'] = gdf_grc['NAME'].map(GRC_REGION_MAP).fillna(gdf_grc['NAME'])
        gdf_grc = gdf_grc.dissolve(by='NAME', as_index=False)
        gdf_final = pd.concat([gdf_rest, gdf_grc], ignore_index=True)

    print("MERGING: Dissolving Hungarian counties into 7 regions...")
    if 'NAME' in gdf_final.columns:
        hun_mask = gdf_final['ISO3'] == 'HUN'
        gdf_hun = gdf_final[hun_mask].copy()
        gdf_rest = gdf_final[~hun_mask].copy()
        gdf_hun['NAME'] = gdf_hun['NAME'].map(HUN_REGION_MAP).fillna(gdf_hun['NAME'])
        gdf_hun = gdf_hun.dissolve(by='NAME', as_index=False)
        gdf_final = pd.concat([gdf_rest, gdf_hun], ignore_index=True)

    print("MERGING: Naming the Swiss cantons...")
    if 'NAME' in gdf_final.columns:
        che_mask = gdf_final['ISO3'] == 'CHE'
        gdf_che = gdf_final[che_mask].copy()
        gdf_rest = gdf_final[~che_mask].copy()
        gdf_che['NAME'] = gdf_che['NAME'].map(CHE_NAME_MAP).fillna(gdf_che['NAME'])
        gdf_che = gdf_che.dissolve(by='NAME', as_index=False)
        gdf_final = pd.concat([gdf_rest, gdf_che], ignore_index=True)

    print("MERGING: Dissolving Japanese prefectures into regions...")
    if 'NAME' in gdf_final.columns:
        jpn_mask = gdf_final['ISO3'] == 'JPN'
        gdf_jpn = gdf_final[jpn_mask].copy()
        gdf_rest = gdf_final[~jpn_mask].copy()
        gdf_jpn['NAME'] = gdf_jpn['NAME'].map(JPN_REGION_MAP).fillna(gdf_jpn['NAME'])
        gdf_jpn = gdf_jpn.dissolve(by='NAME', as_index=False)
        gdf_final = pd.concat([gdf_rest, gdf_jpn], ignore_index=True)

    print("MERGING: Dissolving Swedish counties into Norrland, Svealand, Götaland...")
    if 'NAME' in gdf_final.columns:
        swe_mask = gdf_final['ISO3'] == 'SWE'
        gdf_swe = gdf_final[swe_mask].copy()
        gdf_rest = gdf_final[~swe_mask].copy()
        gdf_swe['NAME'] = gdf_swe['NAME'].map(SWE_REGION_MAP).fillna(gdf_swe['NAME'])
        gdf_swe = gdf_swe.dissolve(by='NAME', as_index=False)
        gdf_final = pd.concat([gdf_rest, gdf_swe], ignore_index=True)

    print("RENAMING: Cleaning up Chinese subdivision names...")
    if 'NAME' in gdf_final.columns:
        chn_mask = gdf_final['ISO3'] == 'CHN'
        gdf_final.loc[chn_mask, 'NAME'] = gdf_final.loc[chn_mask, 'NAME'].replace(CHN_NAME_MAP)

    print("RENAMING: Translating French region names to English...")
    if 'NAME' in gdf_final.columns:
        fra_mask = gdf_final['ISO3'] == 'FRA'
        gdf_final.loc[fra_mask, 'NAME'] = gdf_final.loc[fra_mask, 'NAME'].replace(FRA_NAME_MAP)

    print("MERGING: Dissolving Canadian province/territory duplicates...")
    if 'NAME' in gdf_final.columns:
        can_mask = gdf_final['ISO3'] == 'CAN'
        gdf_can = gdf_final[can_mask].copy()
        gdf_rest = gdf_final[~can_mask].copy()
        gdf_can = gdf_can.dissolve(by='NAME', as_index=False)
        gdf_final = pd.concat([gdf_rest, gdf_can], ignore_index=True)

    print("MERGING: Dissolving Turkish provinces into 7 geographical regions...")
    if 'NAME' in gdf_final.columns:
        tur_mask = gdf_final['ISO3'] == 'TUR'
        gdf_tur = gdf_final[tur_mask].copy()
        gdf_rest = gdf_final[~tur_mask].copy()
        gdf_tur['NAME'] = gdf_tur['NAME'].map(TUR_REGION_MAP).fillna(gdf_tur['NAME'])
        gdf_tur = gdf_tur.dissolve(by='NAME', as_index=False)
        gdf_final = pd.concat([gdf_rest, gdf_tur], ignore_index=True)

    print("RENAMING: Translating Austrian state names to English...")
    if 'NAME' in gdf_final.columns:
        aut_mask = gdf_final['ISO3'] == 'AUT'
        gdf_final.loc[aut_mask, 'NAME'] = gdf_final.loc[aut_mask, 'NAME'].replace(AUT_NAME_MAP)

    print("RENAMING: Cleaning up Mexican state names...")
    if 'NAME' in gdf_final.columns:
        mex_mask = gdf_final['ISO3'] == 'MEX'
        gdf_final.loc[mex_mask, 'NAME'] = gdf_final.loc[mex_mask, 'NAME'].replace(MEX_NAME_MAP)

    print("MERGING: Cleaning up New Zealand region names and folding in outlying islands...")
    if 'NAME' in gdf_final.columns:
        nzl_mask = gdf_final['ISO3'] == 'NZL'
        gdf_nzl = gdf_final[nzl_mask].copy()
        gdf_rest = gdf_final[~nzl_mask].copy()
        gdf_nzl['NAME'] = gdf_nzl['NAME'].replace(NZL_NAME_MAP)
        gdf_nzl = gdf_nzl.dissolve(by='NAME', as_index=False)
        gdf_final = pd.concat([gdf_rest, gdf_nzl], ignore_index=True)

    print("RENAMING: Translating Belgian region names to English...")
    if 'NAME' in gdf_final.columns:
        bel_mask = gdf_final['ISO3'] == 'BEL'
        gdf_final.loc[bel_mask, 'NAME'] = gdf_final.loc[bel_mask, 'NAME'].replace(BEL_NAME_MAP)

    print("RENAMING: Naming the merged Danish mainland shape 'DNK'...")
    # DNK is no longer in COUNTRIES_TO_KEEP_SPLIT, so its regions were already
    # dissolved into one row above; Greenland and the Faroe Islands are separate
    # ISO3 entities (GRL/FRO) untouched by this and stay distinct on their own.
    # Named after the ISO3 code (not "Denmark") so it lines up with the Join_Key
    # a subdivision-less Denmark round gets in the app's own stats calculation —
    # a plain ISO3 code, resolved to a nice display name at the labeling stage,
    # same as every other split country's own played-but-unassigned rounds.
    if 'NAME' in gdf_final.columns:
        dnk_mask = gdf_final['ISO3'] == 'DNK'
        gdf_final.loc[dnk_mask, 'NAME'] = 'DNK'

    print("RENAMING: Translating Dutch province names to English...")
    if 'NAME' in gdf_final.columns:
        nld_mask = gdf_final['ISO3'] == 'NLD'
        gdf_final.loc[nld_mask, 'NAME'] = gdf_final.loc[nld_mask, 'NAME'].replace(NLD_NAME_MAP)

    print("RENAMING: Translating Italian region names to English...")
    if 'NAME' in gdf_final.columns:
        ita_mask = gdf_final['ISO3'] == 'ITA'
        gdf_final.loc[ita_mask, 'NAME'] = gdf_final.loc[ita_mask, 'NAME'].replace(ITA_NAME_MAP)

    print("RENAMING: Translating German state names to English...")
    if 'NAME' in gdf_final.columns:
        deu_mask = gdf_final['ISO3'] == 'DEU'
        gdf_final.loc[deu_mask, 'NAME'] = gdf_final.loc[deu_mask, 'NAME'].replace(DEU_NAME_MAP)

    print("RENAMING: Translating Polish voivodeship names to English...")
    if 'NAME' in gdf_final.columns:
        pol_mask = gdf_final['ISO3'] == 'POL'
        gdf_final.loc[pol_mask, 'NAME'] = gdf_final.loc[pol_mask, 'NAME'].replace(POL_NAME_MAP)

    print("MERGING: Dissolving regions for South Africa, Vietnam, Romania, Iraq and Bosnia...")
    if 'NAME' in gdf_final.columns:
        for iso, names in (('ZAF', ZAF_NAME_MAP), ('VNM', VNM_REGION_MAP), ('ROU', ROU_REGION_MAP),
                           ('IRQ', IRQ_REGION_MAP), ('BIH', BIH_REGION_MAP), ('CMR', {})):
            mask = gdf_final['ISO3'] == iso
            gdf_iso = gdf_final[mask].copy()
            gdf_rest = gdf_final[~mask].copy()
            gdf_iso['NAME'] = gdf_iso['NAME'].str.replace('Ð', 'Đ').replace(names)
            gdf_iso = gdf_iso.dissolve(by='NAME', as_index=False)
            gdf_final = pd.concat([gdf_rest, gdf_iso], ignore_index=True)

    print("RENAMING: Normalizing non-ASCII country name columns...")
    COUNTRY_NAME_MAP = {
        "Côte d'Ivoire":           "Cote d'Ivoire",
        'Réunion':                  'Reunion',
        'São Tomé and Príncipe':    'Sao Tome and Principe',
    }
    for col in ['COUNTRY', 'COUNTRYAFF']:
        if col in gdf_final.columns:
            gdf_final[col] = gdf_final[col].replace(COUNTRY_NAME_MAP)

    print(f"WRITING: Saving to {OUTPUT_FILE}...")
    try:
        gdf_final.to_file(OUTPUT_FILE, driver='GeoJSON')
        print("✅ GeoJSON saved.")
    except Exception as e:
        print(f"❌ Error writing file: {e}")
        return

    print(f"SIMPLIFYING: Applying mapshaper Visvalingam 1.5% (keep-shapes, topological)...")
    import subprocess, shutil
    mapshaper_cmd = shutil.which("mapshaper") or "mapshaper"
    result = subprocess.run(
        [mapshaper_cmd, OUTPUT_FILE,
         "-simplify", "1.5%", "visvalingam", "keep-shapes",
         "-o", SIMPLIFIED_OUTPUT_FILE, "format=geojson"],
        capture_output=True, text=True
    )
    if result.returncode == 0:
        print(f"✅ Done! Simplified file saved to {SIMPLIFIED_OUTPUT_FILE}")
    else:
        print(f"❌ mapshaper error: {result.stderr or result.stdout}")

if __name__ == "__main__":
    process_map()
