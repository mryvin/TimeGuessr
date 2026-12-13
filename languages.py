"""What each place's signs look like, arranged as one tree.

Every place is tagged with the written languages you would plausibly see on its
signs. The tree groups them the way an English speaker playing TimeGuessr
would tell them apart: first by writing system, then by languages that look
alike on a sign. Relatedness only matters where it shows, so Polish sits with
Czech under the Latin script, and Russian with Bulgarian under Cyrillic. A
language seen in two scripts is two entries, like Mongolian in Cyrillic and in
its traditional script.

English is its own top-level entry, as the language the players know best.
The tree lets a page show any mix of levels: a set of "expanded" groups
decides, for every leaf, which node it is shown as.
"""

SEP = ' + '

# --- Tree --------------------------------------------------------------------
# Two spaces of indent per level. Group names must differ from every leaf.

WRITTEN_TREE = """
English
Latin Script
  Romance
    Iberian
      Spanish
      Portuguese
      Catalan
      Galician
      Papiamento
    French
    Haitian Creole
    Italian
    Italian Regional
      Corsican
      Sardinian
      Friulian
      Romansh
    Romanian
  Germanic
    German
    Luxembourgish
    Dutch
    Afrikaans
    Frisian
    Nordic
      Swedish
      Norwegian
      Danish
      Icelandic
      Faroese
  Central & Eastern Europe
    Polish
    Czech & Slovak
      Czech
      Slovak
    Serbo-Croatian & Slovene
      Serbo-Croatian
      Slovene
    Baltic
      Latvian
      Lithuanian
    Finnish & Estonian
      Finnish
      Estonian
    Hungarian
    Albanian
  Celtic
    Irish
    Scottish Gaelic
    Welsh
    Breton
  Turkic in Latin
    Turkish
    Azerbaijani
    Turkmen
    Uzbek
    Kurdish (Latin)
  Other European
    Maltese
    Basque
    Sami
    Greenlandic
  Southeast Asia & Pacific
    Vietnamese
    Malay
    Filipino
    Tetum
    Polynesian
      Māori
      Samoan
      Tongan
  African
    Swahili
    Kinyarwanda
    Kirundi
    Sotho
    Swati
    Somali
    Malagasy
Cyrillic
  Russian
  Ukrainian
  Belarusian
  Balkan Cyrillic
    Serbo-Croatian (Cyrillic)
    Bulgarian
    Macedonian
  Central Asian Cyrillic
    Kazakh
    Kyrgyz
    Uzbek (Cyrillic)
    Tajik
  Mongolian
  Russia's Republics
    Volga
      Tatar
      Bashkir
      Chuvash
      Mari
      Mordvin
      Udmurt
      Komi
      Kalmyk
    North Caucasus
      Chechen
      Ingush
      Adyghe
      Kabardian
      Karachay-Balkar
      Ossetian
    Siberia
      Yakut
      Tuvan
      Khakas
      Altai
      Buryat
Greek
Arabic Script
  Arabic
  Persian & Urdu
    Persian
    Pashto
    Urdu
    Kurdish
  Uyghur
  Malay (Jawi)
Hebrew Script
  Hebrew
  Yiddish
South Asian Scripts
  Devanagari
    Hindi
    Marathi
    Nepali
    Konkani
  Bengali Script
    Bengali
    Assamese
  Punjabi
  Gujarati
  Odia
  South Indian
    Tamil
    Malayalam
    Kannada
    Telugu
  Sinhala
  Dhivehi
Southeast Asian Scripts
  Thai
  Lao
  Khmer
  Burmese
East Asian
  Chinese
  Japanese
  Korean
Georgian
Armenian
Ethiopic
  Amharic
  Tigrinya
Tibetan Script
  Tibetan
  Dzongkha
Mongolian (traditional)
Berber
Inuktitut
"""

# --- Places ------------------------------------------------------------------
# (written languages, ISO3 codes), the main one on signs first.
_PLACES = [
    ('English',
     'USA GBR AUS CAN JAM BHS BRB GUY TTO ATG DMA GRD KNA LCA VCT BLZ NGA GHA SLE '
     'LBR GMB UGA ZMB ZWE BWA NAM PNG MWI SSD ZAF '
     'FJI FSM KIR MHL NRU PLW SLB TUV '
     'GIB BMU CYM VGB TCA AIA MSR FLK SHN IOT SGS PCN IMN JEY GGY '
     'GUM VIR MNP UMI CXR CCK NFK HMD COK NIU TKL ATA'),
    ('English, Māori', 'NZL'),
    ('English, Samoan', 'ASM'),
    ('Samoan, English', 'WSM'),
    ('Tongan, English', 'TON'),
    ('English, Swahili', 'KEN'),
    ('Swahili, English', 'TZA'),
    ('English, Sotho', 'LSO'),
    ('English, Swati', 'SWZ'),
    ('English, Irish', 'IRL'),
    ('Maltese, English', 'MLT'),
    ('English, French', 'MUS VUT SYC'),
    ('English, Dutch', 'SXM'),
    ('Filipino, English', 'PHL'),

    ('Spanish',
     'ESP MEX COL ARG PER VEN CHL ECU GTM CUB BOL DOM HND PRY SLV NIC CRI PAN URY GNQ X1'),
    ('Spanish, English', 'PRI'),
    ('Portuguese', 'BRA PRT MOZ AGO GNB CPV STP'),
    ('Tetum, Portuguese', 'TLS'),
    ('French',
     'FRA COD CIV BFA NER SEN MLI GIN TCD BEN TGO CAF COG GAB MCO CMR '
     'GLP MTQ GUF REU MYT PYF NCL MAF BLM SPM WLF'),
    ('French, Arabic', 'DJI COM'),
    ('French, Haitian Creole', 'HTI'),
    ('Malagasy, French', 'MDG'),
    ('Kirundi, French', 'BDI'),
    ('Kinyarwanda, English', 'RWA'),
    ('Italian', 'ITA SMR VAT'),
    ('Romanian', 'ROU MDA'),
    ('Catalan', 'AND'),

    ('German', 'DEU AUT LIE'),
    ('Dutch', 'NLD SUR BEL'),
    ('Dutch, Papiamento', 'ABW CUW BES'),
    ('Luxembourgish, French, German', 'LUX'),
    ('German, French, Italian', 'CHE'),
    ('Swedish', 'SWE'),
    ('Norwegian', 'NOR SJM BVT'),
    ('Danish', 'DNK'),
    ('Icelandic', 'ISL'),
    ('Faroese', 'FRO'),
    ('Greenlandic, Danish', 'GRL'),

    ('Finnish, Swedish', 'FIN'),
    ('Estonian', 'EST'),
    ('Hungarian', 'HUN'),
    ('Latvian', 'LVA'),
    ('Lithuanian', 'LTU'),
    ('Albanian', 'ALB'),
    ('Polish', 'POL'),
    ('Czech', 'CZE'),
    ('Slovak', 'SVK'),
    ('Slovene', 'SVN'),
    ('Serbo-Croatian', 'HRV'),
    ('Serbo-Croatian, Serbo-Croatian (Cyrillic)', 'BIH MNE'),
    ('Serbo-Croatian (Cyrillic), Serbo-Croatian', 'SRB'),
    ('Albanian, Serbo-Croatian', 'XKX'),
    ('Russian', 'RUS'),
    ('Belarusian, Russian', 'BLR'),
    ('Ukrainian', 'UKR'),
    ('Bulgarian', 'BGR'),
    ('Macedonian', 'MKD'),
    ('Greek', 'GRC'),
    ('Greek, Turkish', 'CYP'),

    ('Turkish', 'TUR'),
    ('Azerbaijani', 'AZE'),
    ('Turkmen', 'TKM'),
    ('Kazakh, Russian', 'KAZ'),
    ('Kyrgyz, Russian', 'KGZ'),
    ('Uzbek, Uzbek (Cyrillic)', 'UZB'),
    ('Tajik', 'TJK'),
    ('Mongolian, Mongolian (traditional)', 'MNG'),

    ('Arabic', 'EGY SDN IRQ SAU YEM SYR JOR LBY PSE OMN KWT MRT BHR'),
    ('Arabic, English', 'ARE QAT'),
    ('Arabic, French', 'TUN LBN'),
    ('Arabic, Berber, French', 'DZA MAR'),
    ('Somali, Arabic', 'SOM'),
    ('Hebrew, Arabic, English', 'ISR'),
    ('Amharic', 'ETH'),
    ('Tigrinya, Arabic', 'ERI'),
    ('Persian', 'IRN'),
    ('Persian, Pashto', 'AFG'),

    ('Urdu, English', 'PAK'),
    ('Hindi, English', 'IND'),
    ('Bengali', 'BGD'),
    ('Nepali', 'NPL'),
    ('Dzongkha, English', 'BTN'),
    ('Sinhala, Tamil, English', 'LKA'),
    ('Dhivehi, English', 'MDV'),
    ('Thai', 'THA'),
    ('Lao', 'LAO'),
    ('Khmer', 'KHM'),
    ('Burmese', 'MMR'),
    ('Vietnamese', 'VNM'),
    ('Malay', 'IDN MYS'),
    ('Malay, Malay (Jawi)', 'BRN'),
    ('Chinese', 'CHN TWN'),
    ('Chinese, English', 'HKG'),
    ('Chinese, Portuguese', 'MAC'),
    ('English, Chinese, Malay, Tamil', 'SGP'),
    ('Japanese', 'JPN'),
    ('Korean', 'KOR PRK'),
    ('Georgian', 'GEO'),
    ('Armenian', 'ARM'),
]

# Regions that differ from the rest of their country
_REGIONS = {
    ('BEL', 'Flanders'): 'Dutch',
    ('BEL', 'Wallonia'): 'French',
    ('BEL', 'Brussels Capital Region'): 'French, Dutch',
    ('CAN', 'Quebec'): 'French',
    ('CAN', 'New Brunswick'): 'English, French',
    ('CAN', 'Nunavut'): 'English, Inuktitut',
    # Swiss cantons, by official language
    **{('CHE', canton): 'German' for canton in (
        'Aargau', 'Appenzell Ausserrhoden', 'Appenzell Innerrhoden', 'Basel-Landschaft',
        'Basel-Stadt', 'Glarus', 'Lucerne', 'Nidwalden', 'Obwalden', 'St. Gallen',
        'Schaffhausen', 'Schwyz', 'Solothurn', 'Thurgau', 'Uri', 'Zug', 'Zurich')},
    **{('CHE', canton): 'French' for canton in ('Geneva', 'Jura', 'Neuchatel', 'Vaud')},
    ('CHE', 'Bern'): 'German, French',
    ('CHE', 'Fribourg'): 'French, German',
    ('CHE', 'Valais'): 'French, German',
    ('CHE', 'Graubunden'): 'German, Romansh, Italian',
    ('CHE', 'Ticino'): 'Italian',
    # Russian regions whose own language appears on signs beside Russian
    ('RUS', 'Adygea'): 'Russian, Adyghe',
    ('RUS', 'Altai Republic'): 'Russian, Altai',
    ('RUS', 'Bashkortostan'): 'Russian, Bashkir',
    ('RUS', 'Buryatia'): 'Russian, Buryat',
    ('RUS', 'Chechnya'): 'Russian, Chechen',
    ('RUS', 'Chuvashia'): 'Russian, Chuvash',
    ('RUS', 'Ingushetia'): 'Russian, Ingush',
    ('RUS', 'Jewish Autonomous Oblast'): 'Russian, Yiddish',
    ('RUS', 'Kabardino-Balkaria'): 'Russian, Kabardian, Karachay-Balkar',
    ('RUS', 'Kalmykia'): 'Russian, Kalmyk',
    ('RUS', 'Karachay-Cherkessia'): 'Russian, Karachay-Balkar, Kabardian',
    ('RUS', 'Khakassia'): 'Russian, Khakas',
    ('RUS', 'Komi'): 'Russian, Komi',
    ('RUS', 'Mari El'): 'Russian, Mari',
    ('RUS', 'Mordovia'): 'Russian, Mordvin',
    ('RUS', 'North Ossetia'): 'Russian, Ossetian',
    ('RUS', 'Sakha'): 'Russian, Yakut',
    ('RUS', 'Tatarstan'): 'Russian, Tatar',
    ('RUS', 'Tuva'): 'Russian, Tuvan',
    ('RUS', 'Udmurtia'): 'Russian, Udmurt',
    ('CHN', 'Hong Kong'): 'Chinese, English',
    ('CHN', 'Macau'): 'Chinese, Portuguese',
    ('CHN', 'Macao'): 'Chinese, Portuguese',
    ('CHN', 'Tibet'): 'Chinese, Tibetan',
    ('CHN', 'Xizang Zizhiqu'): 'Chinese, Tibetan',
    ('CHN', 'Xinjiang'): 'Chinese, Uyghur',
    ('CHN', 'Xinjiang Uygur Zizhiqu'): 'Chinese, Uyghur',
    ('CHN', 'Inner Mongolia'): 'Chinese, Mongolian (traditional)',
    ('ESP', 'Catalonia'): 'Catalan, Spanish',
    ('ESP', 'Valencia'): 'Spanish, Catalan',
    ('ESP', 'Balearic Islands'): 'Catalan, Spanish',
    ('ESP', 'Basque Country'): 'Spanish, Basque',
    ('ESP', 'Navarre'): 'Spanish, Basque',
    ('ESP', 'Galicia'): 'Galician, Spanish',
    ('FRA', 'Brittany'): 'French, Breton',
    ('FRA', 'Corsica'): 'French, Corsican',
    ('ITA', 'Sardinia'): 'Italian, Sardinian',
    ('ITA', 'Friuli Venezia Giulia'): 'Italian, Friulian',
    # The map has no separate South Tyrol outline, so the whole region is shared
    ('ITA', 'Trentino-Alto Adige'): 'Italian, German',
    ('ITA', "Valle d'Aosta"): 'Italian, French',
    ('GBR', 'Wales'): 'English, Welsh',
    ('GBR', 'Scotland'): 'English, Scottish Gaelic',
    ('NLD', 'Friesland'): 'Dutch, Frisian',
    # The Caribbean islands are recorded as regions of the Netherlands
    ('NLD', 'Curacao'): 'Dutch, Papiamento',
    ('NLD', 'Bonaire'): 'Dutch, Papiamento',
    ('NLD', 'Aruba'): 'Dutch, Papiamento',
    ('NLD', 'Sint Maarten'): 'English, Dutch',
    ('NLD', 'Saba'): 'English, Dutch',
    ('NLD', 'Saint Eustatius'): 'English, Dutch',
    ('NOR', 'Northern Norway'): 'Norwegian, Sami',
    ('FIN', 'Aland'): 'Swedish',
    ('USA', 'Puerto Rico'): 'Spanish, English',
    ('USA', 'American Samoa'): 'English, Samoan',
    ('ZAF', 'Western Cape'): 'English, Afrikaans',
    ('ZAF', 'Northern Cape'): 'English, Afrikaans',
    ('ROU', 'Szekely Land'): 'Romanian, Hungarian',
    ('CMR', 'North-West'): 'English',
    ('CMR', 'South-West'): 'English',
    ('IRQ', 'Kurdistan'): 'Kurdish, Arabic',
    ('BIH', 'Federation of Bosnia and Herzegovina'): 'Serbo-Croatian',
    ('BIH', 'Republika Srpska'): 'Serbo-Croatian (Cyrillic), Serbo-Croatian',
    ('TUR', 'Southeastern Anatolia'): 'Turkish, Kurdish (Latin)',
    # India: each state's own language alongside English
    ('IND', 'Tamil Nadu'): 'Tamil, English',
    ('IND', 'Puducherry'): 'Tamil, English',
    ('IND', 'Pondicherry'): 'Tamil, English',
    ('IND', 'Kerala'): 'Malayalam, English',
    ('IND', 'Lakshadweep'): 'Malayalam, English',
    ('IND', 'Karnataka'): 'Kannada, English',
    ('IND', 'Andhra Pradesh'): 'Telugu, English',
    ('IND', 'Telangana'): 'Telugu, English',
    ('IND', 'West Bengal'): 'Bengali, English',
    ('IND', 'Tripura'): 'Bengali, English',
    ('IND', 'Assam'): 'Assamese, English',
    ('IND', 'Odisha'): 'Odia, English',
    ('IND', 'Orissa'): 'Odia, English',
    ('IND', 'Maharashtra'): 'Marathi, English',
    ('IND', 'Goa'): 'Konkani, English',
    ('IND', 'Gujarat'): 'Gujarati, English',
    ('IND', 'Dadra and Nagar Haveli and Daman and Diu'): 'Gujarati, Hindi, English',
    ('IND', 'Punjab'): 'Punjabi, English',
    ('IND', 'Chandigarh'): 'Hindi, Punjabi, English',
    ('IND', 'Delhi'): 'Hindi, English, Punjabi, Urdu',
    ('IND', 'Jammu and Kashmir'): 'Urdu, Hindi, English',
    ('IND', 'Sikkim'): 'Nepali, English',
    ('IND', 'Arunachal Pradesh'): 'English',
    ('IND', 'Meghalaya'): 'English',
    ('IND', 'Nagaland'): 'English',
    ('IND', 'Mizoram'): 'English',
    ('IND', 'Manipur'): 'English',
}


# --- Tree helpers ------------------------------------------------------------
class Tree:
    """One family tree: parent links and children in order."""

    def __init__(self, text):
        self.parent, self.children, self.roots = {}, {}, []
        stack = []                                    # (depth, name)
        for line in text.strip('\n').splitlines():
            depth = (len(line) - len(line.lstrip(' '))) // 2
            name = line.strip()
            if name in self.parent:
                raise ValueError(f"'{name}' is in the tree twice")
            while stack and stack[-1][0] >= depth:
                stack.pop()
            parent = stack[-1][1] if stack else None
            self.parent[name] = parent
            self.children[name] = []
            (self.children[parent] if parent else self.roots).append(name)
            stack.append((depth, name))
        self.order = {n: i for i, n in enumerate(self.parent)}
        self._leaves = {}

    def is_group(self, node):
        return bool(self.children.get(node))

    def ancestors(self, node):
        """Parents of a node, nearest first."""
        out = []
        while (node := self.parent.get(node)) is not None:
            out.append(node)
        return out

    def leaves(self, node):
        """Every leaf at or under a node."""
        if node not in self._leaves:
            kids = self.children.get(node)
            self._leaves[node] = (frozenset().union(*(self.leaves(c) for c in kids))
                                  if kids else frozenset([node]))
        return self._leaves[node]

    def shown_as(self, leaf, expanded):
        """The node a leaf is shown as: its highest ancestor that is not opened."""
        for node in reversed([leaf] + self.ancestors(leaf)):
            if node not in expanded:
                return node
        return leaf

    def categories(self, leaves_text, expanded):
        """A place's leaves (joined with SEP) as shown at this depth, in order."""
        if leaves_text == 'Other':
            return 'Other'
        out = []
        for leaf in leaves_text.split(SEP):
            node = self.shown_as(leaf, expanded)
            if node not in out:
                out.append(node)
        return SEP.join(out)

    def close(self, expanded):
        """Opening a node needs every node above it open too."""
        out = set()
        for node in expanded:
            if node in self.parent and self.is_group(node):
                out.add(node)
                out.update(self.ancestors(node))
        return frozenset(out)


WRITTEN = Tree(WRITTEN_TREE)


def _leaves(text):
    return SEP.join(x.strip() for x in text.split(','))


_COUNTRIES = {iso: _leaves(langs) for langs, isos in _PLACES for iso in isos.split()}
_REGION_ENTRIES = {key: _leaves(value) for key, value in _REGIONS.items()}

# Every name used above must be a leaf of the tree
for _text in list(_COUNTRIES.values()) + list(_REGION_ENTRIES.values()):
    for _leaf in _text.split(SEP):
        if _leaf not in WRITTEN.parent or WRITTEN.is_group(_leaf):
            raise ValueError(f"'{_leaf}' is not a leaf of the tree")


def leaves_for(iso, subdivision=None):
    """A place's written languages, joined with SEP, or 'Other' for a place
    not yet categorised."""
    return _REGION_ENTRIES.get((iso, subdivision)) or _COUNTRIES.get(iso) or 'Other'
