"""What she has actually done, written down so a vacancy can be scored against it.

Everything here comes from her CV. Nothing is inferred, inflated or invented:
each responsibility carries the line of the CV that supports it, and that line
is what the site shows as the reason a vacancy matched.

Deliberately free of personal details. This file is published with the site, so
it holds no name, address, telephone number, date of birth or employer contact.
It holds the work and nothing else.
"""

# --------------------------------------------------------------- role taxonomy
#
# Three tiers, by how close a title sits to the work she has done. A title is
# only a hint: a vacancy's responsibilities decide its score, and these tiers
# set the starting point. Dutch titles sit beside the English ones because an
# employer advertising in Dutch is describing the same job.

TIER_1 = [  # the work itself
    "international transport planner", "transport planner", "transportplanner",
    "transport coordinator", "transportcoordinator", "transportcoordinator",
    "road freight coordinator", "rail freight coordinator", "railcoordinator",
    "planner wegtransport", "wegtransport planner", "transportplanning",
    "ground operations specialist", "logistics operations specialist",
    "freight forwarder", "forwarder", "expediteur", "expeditie medewerker",
    "intermodal", "intermodaal", "combined transport",
    "ftl", "ltl", "groupage", "traffic planner", "traffic coordinator",
    "transport execution", "carrier operations", "control tower",
    "dispatcher", "dispatch", "disponent", "planner transport",
    "logistiek planner", "operationeel planner", "vervoersplanner",
]

TIER_2 = [  # the same work under another name
    "customer operations", "international customer operations",
    "logistics customer service", "customer service coordinator",
    "account operations", "logistics account", "account coordinator",
    "import operations", "export operations", "import coordinator",
    "export coordinator", "import specialist", "export specialist",
    "automotive logistics", "project logistics", "projectlogistiek",
    "supply chain operations", "supply chain coordinator",
    "shipping coordinator", "shipping operations", "scheepvaart",
    "container logistics", "container planner", "barge", "terminal planner",
    "emea operations", "operations coordinator", "operations specialist",
    "logistiek coordinator", "logistiek medewerker", "logistiek specialist",
    "order management", "ordermanagement", "binnendienst",
    "customer care logistics", "klantcoordinator",
]

TIER_3 = [  # possible, and worth seeing
    "supply chain specialist", "supply chain analyst", "logistics analyst",
    "operations analyst", "logistics specialist", "customer success",
    "carrier procurement", "transport sourcing", "procurement transport",
    "inkoop transport", "transport buyer", "capacity planner",
    "operations executive", "operations agent", "coordinator",
]

TIERS = {1: TIER_1, 2: TIER_2, 3: TIER_3}

# ------------------------------------------------------------ responsibilities
#
# Each entry: what the work is, how an advertisement says it (English and
# Dutch), and the line of her CV that proves she has done it. "weight" is how
# central the work is to her experience, used when scoring overlap.
#
# "core" marks the duties that are transport operations and nothing else.
# Customer contact, reporting, systems and international work appear in half
# the office jobs in the country: on their own they say nothing. Action's
# Commercial Planner, which forecasts how much merchandise to buy, scored 69
# on exactly those four until this distinction existed.

RESPONSIBILITIES = [
    {
        "id": "transport_planning",
        "core": True,
        "label": "Planning and executing road transport orders",
        "weight": 3,
        "patterns": [r"transport plan", r"plan(ning|nen)?\s+(of\s+)?(transport|loads|shipments|ritten)",
                     r"ritplanning", r"planning\s+van\s+transporten", r"schedule\s+shipments",
                     r"order\s+(planning|handling|management)", r"orderverwerking", r"dagplanning", r"disponier", r"\bdisposition\b", r"tourenplanung", r"transportplanung", r"einsatzplanung", r"verkehrsplanung", r"planung\s+(von\s+)?transport", r"fahrzeugeinsatz"],
        "cv": "Daily transport order planning and follow-up",
    },
    {
        "id": "ftl_ltl",
        "core": True,
        "label": "FTL, LTL and groupage road freight",
        "weight": 3,
        "patterns": [r"\bftl\b", r"\bltl\b", r"full\s+truck", r"part\s+load", r"deelladingen",
                     r"groupage", r"complete\s+ladingen", r"road\s+freight", r"wegtransport",
                     r"wegvervoer", r"trucking", r"komplettladung", r"teilladung", r"st[uü]ckgut", r"ladungsverkehr", r"sammelgut", r"\blkw.ladung"],
        "cv": "Weekly FTL shipments for contracted Dutch accounts",
    },
    {
        "id": "rail_intermodal",
        "core": True,
        "label": "Rail and intermodal transport",
        "weight": 3,
        "patterns": [r"\brail\b", r"spoor", r"intermodal", r"intermodaal", r"combined\s+transport",
                     r"barge", r"binnenvaart", r"multimodal", r"treinvervoer", r"schienenverkehr", r"kombinierter\s+verkehr", r"bahnverkehr", r"schienengebundene"],
        "cv": "European rail and road operations",
    },
    {
        "id": "carrier_management",
        "core": True,
        "label": "Sourcing carriers and negotiating rates",
        "weight": 3,
        "patterns": [r"\bcarriers?\b", r"vervoerder", r"charter", r"subcontractor", r"onderaannemer",
                     r"capacity", r"capaciteit", r"rate\s+negotiat", r"tarief", r"inkoop",
                     r"procurement\s+of\s+transport", r"buy\s+rate", r"spot\s+market",
                     r"transporteurs", r"frachtf[uü]hrer", r"subunternehmer", r"transportunternehmer", r"frachteinkauf", r"frachtraten", r"nachunternehmer", r"spediteur\w*\s+(auswahl|steuerung)"],
        "cv": "Carrier sourcing and buy-rate negotiation",
    },
    {
        "id": "shipment_monitoring",
        "core": True,
        "label": "Monitoring shipments and managing delays",
        "weight": 3,
        "patterns": [r"monitor", r"track\s+and\s+trace", r"bewaken", r"volgen\s+van\s+zendingen",
                     r"\beta\b", r"delay", r"vertraging", r"exception", r"escalat", r"afwijking",
                     r"status\s+updates", r"sendungsverfolgung", r"laufzeit[uü]berwachung", r"[uü]berwachung\s+der\s+(transporte|sendungen)", r"transport[uü]berwachung", r"st[oö]rungsmanagement"],
        "cv": "Shipment tracking and exception handling",
    },
    {
        "id": "customer_operations",
        "core": False,
        "label": "Operational contact for business customers",
        "weight": 3,
        "patterns": [r"customer\s+(contact|operations|service|experience|care)", r"klantcontact",
                     r"point\s+of\s+contact", r"aanspreekpunt", r"b2b", r"account",
                     r"klantenservice", r"customer\s+facing", r"relatiebeheer", r"kundenbetreuung", r"kundenkommunikation", r"ansprechpartner\w*\s+f[uü]r\s+kunden", r"kundenauftr[aä]ge"],
        "cv": "European account coordination",
    },
    {
        "id": "account_recovery",
        "core": False,
        "label": "Recovering accounts and resolving service issues",
        "weight": 2,
        "patterns": [r"complaint", r"klacht", r"issue\s+resolution", r"problemen\s+oplossen",
                     r"root\s+cause", r"corrective", r"claim", r"schade", r"improvement\s+plan",
                     r"at.risk\s+account", r"service\s+recovery"],
        "cv": "Recovering and growing account volumes",
    },
    {
        "id": "kpi_reporting",
        "core": False,
        "label": "KPI reviews and operational reporting",
        "weight": 2,
        "patterns": [r"\bkpi\b", r"reporting", r"rapportage", r"performance\s+review",
                     r"dashboard", r"analys", r"excel", r"service\s+level", r"\bsla\b", r"kennzahlen", r"auswertungen"],
        "cv": "Operational reporting and KPIs",
    },
    {
        "id": "documents_customs",
        "core": True,
        "label": "Checking transport documents and working with customs brokers",
        "weight": 2,
        # Verification and coordination only. She checks documents and works with
        # brokers; she does not prepare customs or transit declarations, and this
        # must never be scored or described as if she did.
        "patterns": [r"customs\s+broker", r"douane", r"clearance", r"inklaring", r"\bcmr\b",
                     r"documentation", r"documenten", r"shipping\s+documents", r"\bpoa\b",
                     r"release\s+documents", r"vrachtbrief", r"frachtpapiere", r"versandpapiere", r"transportdokumente", r"zolldokumente\s+(pr[uü]f|kontroll)"],
        "cv": "Checking transport and transit documents, with brokers",
    },
    {
        "id": "systems",
        "core": False,
        "label": "Transport management and ERP systems",
        "weight": 2,
        "patterns": [r"\btms\b", r"transport\s+management\s+system", r"\berp\b", r"alpega",
                     r"transwide", r"\bwms\b", r"\bsap\b", r"klantportaal",
                     r"logistiek\w*\s+systeem", r"transportsysteem", r"excel", r"transportmanagementsystem", r"speditionssoftware", r"\btms\b.{0,20}system"],
        "cv": "Transport management systems and reporting tools",
    },
    {
        "id": "invoicing",
        "core": False,
        "label": "Invoice checks and billing corrections",
        "weight": 1,
        "patterns": [r"invoic", r"facturatie", r"billing", r"factuur", r"charges",
                     r"rate\s+discrepanc", r"kostencontrole"],
        "cv": "Rate checks and invoice resolution",
    },
    {
        "id": "international",
        "core": False,
        "label": "Cross-border and international operations",
        "weight": 2,
        "patterns": [r"international", r"internationaal", r"cross.border", r"europe",
                     r"\bemea\b", r"export", r"import", r"\buk\b", r"grensoverschrijdend", r"internationale\s+verkehre", r"grenz[uü]berschreitend", r"europaweite?\s+transporte"],
        "cv": "Cross-border Turkey to Europe corridor work",
    },
    {
        "id": "time_critical",
        "core": True,
        "label": "Time-critical and spot freight",
        "weight": 2,
        "patterns": [r"time.critical", r"urgent", r"spoed", r"express", r"\bspot\b",
                     r"same.day", r"ad.hoc", r"emergency\s+logistics", r"terminverkehre", r"sonderfahrten", r"expresssendungen", r"zeitkritisch"],
        "cv": "Time-critical and ad-hoc shipments",
    },
    {
        "id": "automotive",
        "core": False,
        "label": "Automotive and manufacturing accounts",
        "weight": 1,
        "patterns": [r"automotive", r"automobiel", r"manufactur", r"production\s+logistics",
                     r"\boem\b", r"just.in.time", r"\bjit\b"],
        "cv": "Automotive and industrial customer flows",
    },
]

# ------------------------------------------------------------- employer trades
#
# Her experience is worth more at some employers than others, and the company
# list already records which trade each one is in. A forwarder or a road and
# rail operator is her own world. A retailer's distribution arm is not a
# forwarder, but a planning job there can be exactly her work, so it starts
# high rather than being pushed aside. A software company selling to logistics
# is the furthest from it, and its vacancies have to earn their score from the
# duties alone.

SECTOR_BY_GROUP = {
    "road_rail": 1.0,     # road and rail transport operators
    "forwarders": 1.0,    # freight forwarders
    "contract": 0.9,      # contract logistics and 3PL
    "parcel": 0.85,       # parcel and express networks
    "shipping": 0.8,      # shipping lines and maritime
    "ports": 0.8,         # ports and terminals
    "in_house": 0.75,     # a shipper's own distribution operation
    "software": 0.4,      # logistics technology vendors
    "check": 0.8,         # trade not yet confirmed
}
# Every company on this list came from the IND register's logistics entries,
# so an unrecorded trade is still a logistics employer.
DEFAULT_SECTOR = 0.9

# ------------------------------------------------------------------- the sector
#
# A logistics employer, or a logistics department of another company, is where
# this experience counts.

SECTOR_WORDS = [
    r"logistic", r"logistiek", r"transport", r"freight", r"vracht", r"forwarding",
    r"expeditie", r"shipping", r"supply\s+chain", r"warehous", r"distributie",
    r"distribution", r"haven", r"terminal", r"carrier", r"vervoer", r"3pl", r"4pl",
    r"cargo", r"douane", r"customs", r"intermodal", r"rail", r"barge",
]

# Work that merely borrows the word "logistics". These pull a score down, because
# they are the warehouse floor, the shop or the building site, not an office desk.
OFF_TARGET_WORDS = [
    r"heftruck", r"forklift", r"reachtruck", r"orderpick", r"warehouse\s+(operative|associate|worker)",
    r"magazijnmedewerker", r"productiemedewerker", r"schoonmaak", r"monteur", r"mechanic",
    r"\bdriver\b", r"chauffeur", r"bezorger", r"courier\s+driver", r"retail\s+assistant",
    r"shop\s+assistant", r"verkoopmedewerker", r"software\s+engineer", r"developer",
    r"data\s+engineer", r"accountant", r"werkvoorbereider",
    # Titles that are plainly another job, however logistics-flavoured the
    # advertisement around them is.
    r"warehouse\s+(manager|teamleider|supervisor)", r"magazijn\s?(manager|chef)",
    r"telesales", r"business\s+development\s+(director|manager)", r"\bai\s+engineer\b",
    r"applied\s+ai", r"office\s+manager", r"management\s+assistent",
    # Planning people is a different job from planning freight, and the word
    # "planner" alone does not tell them apart. DSV's Personeelsplanner, who
    # rosters warehouse staff, outscored its own transport planners.
    r"personeel\w*planner", r"personeelsplanning", r"workforce\s+plann",
    r"\bintercedent\b", r"blue\s+collars?", r"uitzendkracht",
    r"recruitment\s+consultant", r"\bplanner\s+uitzend",

]

# Sentences that describe the employer rather than the job. DSV's blurb, "we
# move goods by air, sea, rail, courier or road", was matching rail and carrier
# work on every one of its vacancies, warehouse jobs included.
# "What we offer you" and "about us" prose. Treated as a class of text rather
# than a list of one company's phrasings: a benefits sentence mentioning career
# growth, or a group blurb listing every transport mode the company sells, is
# not work the advertised job involves.
WHAT_THEY_OFFER = [
    r"\bwe offer\b", r"\bwij bieden\b", r"\bwe bieden\b", r"\bwat wij bieden\b",
    r"arbeidsvoorwaarden", r"vakantiedagen", r"\bpensioen\b", r"\bsalaris\b",
    r"\bbenefits\b", r"\bacademy\b", r"opleidingsbudget",
    r"carri[e\u00e8]re\w*\s+(pad|kansen|mogelijkheden)", r"groeien", r"doorgroei",
    r"uitdagende baan", r"dynamic environment", r"world.?class",
    r"op zoek naar mensen", r"wilt uitbouwen", r"impact wilt maken",
    r"network of partners", r"no place in the world",
]

# German company and group prose. The evidence trail showed a Lagerhelfer
# credited with international operations on the strength of "die
# Noerpel-Gruppe bietet starke Netzwerke in den nationalen...", and an
# intermodal planner's rail duty evidenced by "die L.I.T. Gruppe ist ein
# weltweit...". Both are the employer describing itself.
ABOUT_THE_GERMAN_EMPLOYER = [
    r"\b(die|wir sind ein|als)\s+[\w.\- ]{2,40}(gruppe|group)\s+(ist|sind|bietet|biete)",
    r"\bgruppe\s+(ist|bietet|verf[uü]gt|besch[aä]ftigt)",
    r"weltweit\s+(agierend|f[uü]hrend|t[aä]tig)", r"international\s+agierend",
    r"\bunsere\s+kunden\s+aus\s+den\b", r"starke\s+netzwerke",
    r"mit\s+(rund|[uü]ber|ca\.?)\s+[\d.]+\s*(mitarbeiter|besch[aä]ftigte|standorte)",
    r"\d{2,3}[.,]?\d{3}\s*(mitarbeiter|besch[aä]ftigte)",
    r"an\s+[\d]+\s+standorten", r"seit\s+[\u00fc]?ber\s+\d+\s+jahren",
    r"familienunternehmen", r"traditionsunternehmen",
    r"\bwir\s+(bieten|sind|suchen|verstehen|bewegen|transportieren)\b",
    r"logistikdienstleister", r"full.service.dienstleister",
    r"zu\s+unserem\s+portfolio", r"unser\s+leistungsspektrum",
]

EMPLOYER_BLURB = WHAT_THEY_OFFER + ABOUT_THE_GERMAN_EMPLOYER + [
    r"\bwe are\b", r"\bwij zijn\b", r"\bwe zijn\b", r"our (company|organi|network|people)",
    r"onze (organisatie|mensen|collega)", r"wereldwijd", r"world ?wide", r"over de hele wereld",
    r"every corner of the world", r"plek ter wereld", r"\bfounded\b", r"opgericht",
    r"market leader", r"marktleider", r"leading (provider|global)", r"global leader",
    r"\d{2,3}[.,]?\d{3}\s+(employees|collega|medewerkers|people)",
    r"what moves you", r"brengen carri", r"offices in \d", r"countries and territories",
    r"\bat dsv\b", r"\bbij dsv\b", r"about us", r"over ons",
]

# A job that runs other people is a step up from hers. It stays visible, but it
# cannot present itself as a close match.
MANAGEMENT_TITLE = [r"\bmanager\b", r"\bdirector\b", r"head of", r"teamleider",
                    r"\bteamlead\b", r"\bteam\s+lead\b", r"\bteamleiter\b", r"supervisor",
                    r"\blead\b", r"afdelingshoofd", r"chef\b"]

# ------------------------------------------------------------------- seniority
#
# Counted from the CV in whole months, not estimated. Continuous employment
# from October 2022 to October 2026: Flash, then OCI, then CEVA. A vacancy
# wanting a graduate is a step back; one wanting ten years or a manager of
# managers is a step too far. Neither is disqualifying on its own.

EMPLOYMENT = [
    ("2022-10", "2023-08"),   # Flash Global Logistics, road dispatcher
    ("2023-08", "2024-04"),   # OCI International Logistics, import operations
    ("2024-04", "2026-10"),   # CEVA Logistics, ground and rail operations
]


def _months(start, end):
    (year, month), (to_year, to_month) = (
        tuple(int(part) for part in value.split("-")) for value in (start, end))
    return (to_year - year) * 12 + (to_month - month)


def months_of_experience(spans=EMPLOYMENT):
    """Whole months worked, counted once where two jobs meet in the same month."""
    covered = set()
    for start, end in spans:
        first = _months("2000-01", start)
        covered.update(range(first, first + _months(start, end)))
    return len(covered)


MONTHS_OF_EXPERIENCE = months_of_experience()
YEARS_OF_EXPERIENCE = round(MONTHS_OF_EXPERIENCE / 12, 2)

TOO_JUNIOR = [r"\bintern(ship)?\b", r"stagiair", r"\bstage\b", r"werkstudent", r"working\s+student",
              r"apprentice", r"leerling", r"traineeship", r"school\s?leaver", r"bijbaan",
              r"vakantiewerk", r"starter\s+zonder\s+ervaring"]
TOO_SENIOR = [r"\bhead\s+of\b", r"\bdirector\b", r"\bvp\b", r"vice\s+president", r"\bchief\b",
              r"branch\s+manager", r"general\s+manager", r"site\s+manager", r"afdelingshoofd",
              r"\b(8|9|10|12|15)(?!\d)\+?\s*(\+|or\s+more\s+)?years", r"minimaal\s+(8|10|12)(?!\d)\s+jaar"]
# What an advertisement asks for in years; anything up to five is comfortably hers.
YEARS_WANTED = r"\b(\d{1,2})(?!\d)\s*(?:\+|or\s+more)?\s*(?:years|jaar|jr)"

# ------------------------------------------------------------------- languages
#
# Her actual levels. Never write these higher than they are.
LANGUAGES = {"english": "C2", "dutch": "A2-B1", "german": "A2", "turkish": "native"}

# ------------------------------------------------------------------- location
#
# She is relocating, so anywhere in the Netherlands works. These are the places
# her experience points at most directly, and they earn the small location
# weight; everywhere else in the country still scores most of it.
STRONGEST_PLACES = [r"rotterdam", r"venlo", r"tilburg", r"oosterhout", r"breda", r"eindhoven",
                    r"moerdijk", r"bergen\s+op\s+zoom", r"roosendaal", r"maasvlakte", r"waalwijk",
                    r"'s-hertogenbosch", r"den\s+bosch", r"nijmegen", r"born", r"maastricht"]

# Office and engineering functions a logistics company also recruits for.
# These are judged on the TITLE alone, never counted from the body: a Finance
# Business Reporter at a logistics employer scored 96 of 100, while a customer
# service vacancy at an e-commerce logistics provider says "e-commerce" in
# every other sentence and is exactly the work she has done. A job function is
# named in the title; a customer's industry is named in the text.
OFF_TARGET_TITLES = [
    r"\bfinance\b", r"financial\s+(analyst|controller|report)", r"\bcontroller\b",
    r"\bpayroll\b", r"accounts\s+(payable|receivable)", r"\bbookkeep",
    r"\bhr\b", r"human\s+resources", r"talent\s+acquisition", r"\brecruiter\b",
    r"\bmarketing\b", r"\be-?commerce\s+(manager|specialist)\b",
    r"\blegal\s+counsel\b", r"\btax\b", r"\baudit\b", r"recruitment\s+partner",
    r"communicatie\s?medewerker",
    r"(system|design|mechanical|automation|hardware|test|quality)\s+engineer",
    r"\bengineer\s*[-\u2013]", r"\bscientist\b", r"\blab\b",
]
