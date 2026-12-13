"""What each place's signs look like, arranged as one tree.

Every place is tagged with the written languages you would plausibly see on its
signs, its main one first. The map draws each place in its main language only,
unless a node is picked, when it shows every place that uses that node.

The tree groups languages the way a native English speaker would tell them
apart on a sign, not by how they are related. Familiar ones (French, German,
Greek) stand on their own; ones that look alike (Thai and Lao, Polish and
Czech), or that are unfamiliar enough to blur together (Georgian, Armenian and
Ethiopic), share a group. A language seen in two scripts is two entries, like
Uzbek in Latin and in Cyrillic.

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
    French & Creole
      French
      Haitian Creole
    Italian & Regional
      Italian
      Corsican
      Sardinian
      Friulian
      Romansh
    Romanian
  Germanic
    German & Luxembourgish
      German
      Luxembourgish
    Dutch & Afrikaans
      Dutch
      Afrikaans
      Frisian
    Nordic
      Swedish
      Norwegian
      Danish
      Icelandic
      Faroese
  Slavic in Latin
    Polish
    Czech & Slovak
      Czech
      Slovak
    Serbo-Croatian & Slovene
      Serbo-Croatian
      Slovene
  Finnic, Hungarian & Baltic
    Finnish & Estonian
      Finnish
      Estonian
    Hungarian
    Baltic
      Latvian
      Lithuanian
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
    Albanian
    Maltese
    Basque
    Sami
    Greenlandic
  Vietnamese
  Austronesian
    Malay
    Filipino
    Tetum
    Malagasy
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
Cyrillic
  East Slavic
    Russian
    Ukrainian
    Belarusian
  Balkan Cyrillic
    Serbo-Croatian (Cyrillic)
    Bulgarian
    Macedonian
  Non-Slavic Cyrillic
    Central Asia & Mongolia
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
Arabic & Lookalikes
  Arabic
  Persian, Urdu & Others
    Persian
    Pashto
    Urdu
    Kurdish
    Uyghur
    Malay (Jawi)
  Dhivehi
Hebrew Script
  Hebrew
  Yiddish
South Asian Scripts
  North Indian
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
  Rounded Southern
    Odia
    Tamil
    Malayalam
    Kannada
    Telugu
    Sinhala
  Himalayan
    Tibetan
    Dzongkha
Southeast Asian Scripts
  Thai & Lao
    Thai
    Lao
  Khmer
  Burmese
East Asian
  Chinese
    Chinese (Simplified)
    Chinese (Traditional)
  Japanese
  Korean
Other Scripts
  Caucasian
    Georgian
    Armenian
  Ethiopic
    Amharic
    Tigrinya
  Mongolian (traditional)
  Berber
  Inuktitut
"""

# --- Places ------------------------------------------------------------------
# (written languages, ISO3 codes), the main one on signs first. The first is the
# one the map draws a place in, so it is what dominates signs there today.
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
    ('English, Filipino', 'PHL'),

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
    ('French, German, Luxembourgish', 'LUX'),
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
    ('Russian, Belarusian', 'BLR'),
    ('Ukrainian', 'UKR'),
    ('Bulgarian', 'BGR'),
    ('Macedonian', 'MKD'),
    ('Greek', 'GRC'),
    ('Greek, English, Turkish', 'CYP'),

    ('Turkish', 'TUR'),
    ('Azerbaijani', 'AZE'),
    ('Turkmen', 'TKM'),
    ('Kazakh, Russian', 'KAZ'),
    ('Kyrgyz, Russian', 'KGZ'),
    ('Uzbek, Uzbek (Cyrillic), Russian', 'UZB'),
    ('Tajik, Russian', 'TJK'),
    ('Mongolian', 'MNG'),

    ('Arabic', 'SDN IRQ YEM SYR LBY PSE'),
    ('Arabic, English', 'EGY JOR SAU OMN KWT BHR ARE QAT'),
    ('Arabic, French', 'MRT'),
    ('Arabic, French', 'TUN LBN'),
    ('Arabic, French, Berber', 'DZA MAR'),
    ('Somali, Arabic', 'SOM'),
    ('Hebrew, Arabic, English', 'ISR'),
    ('Amharic, English', 'ETH'),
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
    ('Khmer, English', 'KHM'),
    ('Burmese', 'MMR'),
    ('Vietnamese', 'VNM'),
    ('Malay', 'IDN'),
    ('Malay, English, Chinese (Simplified)', 'MYS'),
    ('Malay, Malay (Jawi)', 'BRN'),
    ('Chinese (Simplified)', 'CHN'),
    ('Chinese (Traditional)', 'TWN'),
    ('Chinese (Traditional), English', 'HKG'),
    ('Chinese (Traditional), Portuguese', 'MAC'),
    ('English, Chinese (Simplified), Malay, Tamil', 'SGP'),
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
    ('CAN', 'Nunavut'): 'Inuktitut, English, French',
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
    ('CHN', 'Hong Kong'): 'Chinese (Traditional), English',
    ('CHN', 'Macau'): 'Chinese (Traditional), Portuguese',
    ('CHN', 'Macao'): 'Chinese (Traditional), Portuguese',
    ('CHN', 'Tibet'): 'Chinese (Simplified), Tibetan',
    ('CHN', 'Xizang Zizhiqu'): 'Chinese (Simplified), Tibetan',
    ('CHN', 'Xinjiang'): 'Chinese (Simplified), Uyghur',
    ('CHN', 'Xinjiang Uygur Zizhiqu'): 'Chinese (Simplified), Uyghur',
    ('CHN', 'Inner Mongolia'): 'Chinese (Simplified), Mongolian (traditional)',
    ('ESP', 'Catalonia'): 'Catalan, Spanish',
    ('ESP', 'Valencia'): 'Spanish, Catalan',
    ('ESP', 'Balearic Islands'): 'Catalan, Spanish',
    ('ESP', 'Basque Country'): 'Basque, Spanish',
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

    def __init__(self, text, sealed=()):
        # Groups that can't be opened, because a branch would show too few rounds
        self.sealed = frozenset(sealed)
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

    def can_open(self, node):
        return self.is_group(node) and node not in self.sealed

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

    def area_of(self, leaves_text, expanded, within=None):
        """The one node a place is drawn as at this depth: its main language,
        or with `within` (a set of leaves) its first language among them.
        None when it uses none of them."""
        for leaf in leaves_text.split(SEP):
            if within is None or leaf in within:
                return self.shown_as(leaf, expanded)
        return None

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
            if node in self.parent and self.can_open(node):
                out.add(node)
                out.update(self.ancestors(node))
        # Nothing at or under a sealed group opens
        return frozenset(n for n in out
                         if not self.sealed.intersection([n, *self.ancestors(n)]))

    def limited(self, rounds, minimum):
        """This tree, rearranged so no node shown has fewer than `minimum` rounds.
        `rounds(leaves)` gives how many rounds use any of a set of leaves.

        Within each group, the branches with too few rounds go together into
        "Other <group>", like Welsh and Scottish Gaelic in Other Celtic. If those
        still come to too few, the smallest other branch joins them. And a group
        that would show fewer than two branches, like Finnish & Estonian with
        only Finnish big enough, is sealed: it can't be opened at all. Branches with
        no rounds stay where they are, as they are never shown."""
        lines, sealed = [], set()

        def size(nodes):
            return rounds(frozenset().union(*(self.leaves(n) for n in nodes)))

        def emit(node, depth):
            # Below a sealed group the structure is kept as it is
            lines.append("  " * depth + node)
            for kid in self.children[node]:
                emit(kid, depth + 1)

        def arrange(kids, depth, other_name):
            played = [k for k in kids if size([k])]
            small = [k for k in played if size([k]) < minimum]
            big = sorted((k for k in played if k not in small), key=lambda k: size([k]))
            if small and size(small) < minimum and big:
                small.append(big.pop(0))
            # Opening is only worth it if it shows at least two branches
            if not big or len(big) + bool(small) < 2:
                return False
            for kid in kids:
                if kid not in small:
                    visit(kid, depth)
            if small:
                visit(other_name, depth, [k for k in kids if k in small])
            return True

        def visit(node, depth, kids=None):
            kids = self.children[node] if kids is None else kids
            lines.append("  " * depth + node)
            if kids and not arrange(kids, depth + 1, f"Other {node}"):
                sealed.add(node)
                del lines[-1]
                lines.append("  " * depth + node)
                for kid in kids:
                    emit(kid, depth + 1)

        if not arrange(self.roots, 0, "Other Writing Systems"):
            return self
        return Tree("\n".join(lines), sealed)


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
