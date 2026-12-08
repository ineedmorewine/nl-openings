"""What kind of job this is, and whether it belongs on her radar at all.

Three separate questions used to be answered by one number.

The first is whether a sentence is evidence of transport work. Stryker's "HR
Operations Specialist (French and English)" was published with
shipment_monitoring as a core duty, because the pattern for it is the bare word
`exception` and the advertisement's benefits section offers recognition for
"exceptional achievements". The patterns are bare words throughout: `monitor`,
`delay`, `account`, `reporting`, `excel`, `europe`. Any office advertisement
satisfies several. So a duty now counts only when something that moves is named
near the words that matched.

The second is what profession the vacancy is. The employer's industry was
standing in for it, which is how a freight company's HR vacancy arrived looking
like freight work. A role is read from its own title and duties, it may belong
to more than one category, and when the evidence is thin it says so instead of
guessing.

The third is whether it belongs in her feeds, which is not the same as how well
it scores. A score of 32 kept the Stryker vacancies on the list because nothing
excluded them; the ceiling lowered the number and left them visible. Relevance
is now its own verdict: relevant, adjacent, needs_review or excluded.
"""
import re

from .text import fold

# Things that move, the systems that move them, and the paperwork that follows
# them. A duty pattern counts as transport evidence only when one of these is
# named close by, so "monitoring employee workload" cannot become shipment
# monitoring while "monitoring shipment status" still can.
TRANSPORT_OBJECTS = re.compile(
    r"shipment|zending|sendung|consignment|transport|freight|fracht|vracht|cargo|"
    r"\bload(s|ing)?\b|lading|ladung|truck|trailer|vrachtwagen|lkw|container|"
    r"\bpallet|\bftl\b|\bltl\b|\bfcl\b|\blcl\b|groupage|stukgoed|"
    r"carrier|vervoerder|charter|frachtf[uü]hrer|spediteur|forwarder|expediteur|"
    r"delivery|deliveries|levering|lieferung|ablieferung|collection\s+and\s+delivery|"
    r"\beta\b|\betd\b|transit|doorlooptijd|laufzeit|"
    r"\broute|\brit(ten)?\b|tour(en)?planung|dispatch|disposition|"
    r"warehouse|warehousing|opslag|lager|terminal|\bquay|\bdepot|crossdock|cross.dock|"
    r"customs|douane|\bzoll|\bcmr\b|\bcim\b|\bt1\b|\bt2\b|ncts|\bawb\b|bill\s+of\s+lading|"
    r"booking|boeking|order\s+(entry|management|processing|fulfil)|orderverwerking|"
    r"supply\s+chain|logistiek|logistics|logistik|intermodal|multimodal|"
    r"\brail\b|spoor|schiene|barge|binnenvaart|\bocean\b|\bsea\s?freight|zeevracht|"
    r"air\s?freight|luchtvracht|luftfracht|\bvessel|\bport\b|haven\b", re.I)

# How far from the matched words a transport object may sit and still count as
# the same thought. A sentence, roughly.
CONTEXT = 110


def names_transport(text):
    return bool(TRANSPORT_OBJECTS.search(text or ""))


def in_transport_context(haystack, start, end):
    """Whether the words that matched are talking about moving goods."""
    if names_transport(haystack[start:end]):
        return True
    return names_transport(haystack[max(0, start - CONTEXT):end + CONTEXT])


# The professions, as the vacancy's own work rather than the employer's trade.
# Each needs its own evidence, and the transport-context rule applies on top,
# so a generic word cannot place a vacancy in a category by itself.
CATEGORIES = [
    ("road_transport", "Road freight & transport operations", [
        r"transport\s?planner|transportplanner|wegtransport|road\s+(freight|transport)",
        r"\bdisponent|disposition|dispatch(er|ing)?\b|ritplanning|tourenplan",
        r"\bftl\b|\bltl\b|groupage|stukgoed|charter(planning|inkoop)?",
        r"planner\s+(transport|wegvervoer|distributie)|transport\s+coordinator",
        r"vervoersplanning|transportplanung|nahverkehr|fernverkehr"]),
    ("rail_intermodal", "Rail & intermodal operations", [
        r"intermodal|multimodal|combined\s+transport|gecombineerd\s+vervoer",
        r"\brail\s+(freight|operations|planner|transport)|spoorvervoer|schienenverkehr",
        r"barge|binnenvaart|shortsea|short\s+sea|terminal\s+planner",
        r"\bcim\b|wagonladung|ganzzug|block\s?train"]),
    ("forwarding", "Freight forwarding", [
        r"forwarder|forwarding|expediteur|expeditie|spedition|speditionskaufmann",
        r"operational\s+agent|freight\s+agent|\bagent\s+(export|import)",
        r"overseas|\bfcl\b|\blcl\b|house\s+bill|master\s+bill"]),
    ("import_export", "Import, export & customs coordination", [
        r"import\s+(operations|coordinator|specialist|agent|planner)",
        r"export\s+(operations|coordinator|specialist|agent|planner|documentation)",
        r"customs\s+(coordinator|broker|declarant|compliance|clearance)",
        r"douane|declarant|zollabwicklung|customs\s+documentation|ncts",
        r"in.?\s?and\s?outbound|inbound\s+and\s+outbound\s+(shipments|transport)"]),
    ("control_tower", "Control tower & shipment monitoring", [
        r"control\s?tower|control\s+room|\bvisibility\b|track\s+and\s+trace|tracking\s+and\s+tracing",
        r"exception\s+(management|handling)|st[oö]rungsmanagement|afwijkingen\s+in\s+(het\s+)?transport",
        r"monitoring\s+(of\s+)?(shipments|transports|deliveries|zendingen|sendungen)",
        r"sendungsverfolgung|transport[uü]berwachung|laufzeit[uü]berwachung",
        r"shipment\s+(status|monitoring)|zendingen\s+bewaken"]),
    ("customer_operations", "Logistics customer & account operations", [
        r"customer\s+(service|operations|care|support)"
        r"(\s+(representative|medewerker|specialist|agent|coordinator|advisor|officer|"
        r"manager|executive|administrator))?",
        r"klantenservice|klantcontact|customer\s+experience|kundenbetreuung|kundenservice",
        r"order\s+(management|entry|processing|desk|fulfilment|fulfillment)|orderverwerking|auftragsabwicklung",
        r"account\s+(operations|coordinator|support)|operational\s+account",
        r"\bservice\s+coordinator|binnendienst"]),
    ("carrier_procurement", "Carrier procurement & capacity planning", [
        r"carrier\s+(manager|management|procurement|sourcing|coordinator|relations|development)",
        r"fleet\s+(manager|management|coordinator|planner)\s*(trailer|truck|transport)?",
        r"capacity\s+(planning|planner|management)\s*(transport|freight|carrier|fleet)?",
        r"spot\s+(freight|buying|market|rates)|inkoop\s+(transport|vervoer|charters)",
        r"charter\s?inkoop|frachteinkauf|transporteinkauf|procurement\s+of\s+transport",
        r"rate\s+(negotiation|management)|tariefonderhandel"]),
    ("automotive_project", "Automotive & project logistics", [
        r"automotive\s+(logistics|operations|planner|coordinator)",
        r"project\s?(logistics|cargo|ladung)|projektlogistik|special\s+(transport|cargo)",
        r"abnormal\s+load|uitzonderlijk\s+vervoer|schwertransport|out.of.gauge",
        r"inbound\s+logistics\s+(automotive|oem)|\boem\s+logistics"]),
    ("supply_chain_planning", "Supply chain & logistics planning", [
        r"supply\s+chain\s+(planner|coordinator|specialist|analyst|operations)",
        r"logistics\s+(planner|planning|coordinator|specialist|analyst)",
        r"logistiek\s+(planner|co[oö]rdinator|medewerker\s+planning)",
        r"demand\s+(and\s+supply\s+)?planning|s&op|materials\s+planner",
        r"logistikplaner|logistikkoordinator"]),
    # Title-only. This is the catch-all, so the bar is that the vacancy calls
    # itself the thing: read from the body it collected a healthcare processes
    # supervisor and a warehouse inbound process expert.
    ("other_logistics!title", "Other logistics operations", [
        # Named logistics work that none of the professions above describes.
        # It needs its own evidence like any other category, and the
        # transport-context rule applies on top.
        r"logistics\s+(operations|process|specialist|officer|administrator)",
        r"logistiek\s+(co[oö]rdinator|specialist|administratie)",
        r"transport\s+(administration|administrator|support|desk)",
        r"transportadministratie|vervoersadministratie|expeditie\s?medewerker",
        r"shipping\s+(coordinator|specialist|officer|clerk)|verzendadministratie",
        r"operational\s+(excellence|support)\s+(logistics|transport|supply\s+chain)"]),
    ("air_ocean", "Air & ocean freight", [
        r"air\s?freight|luchtvracht|luftfracht|\bair\s+(export|import|operations)",
        r"\bocean\s?freight|sea\s?freight|zeevracht|seefracht|\bocean\s+(export|import)",
        r"\bawb\b|airway\s?bill|vessel\s+(planning|operations)|port\s+operations"]),
]

# Professions that are not hers, judged on the title. The employer does not
# change what the job is: a freight company's HR vacancy is an HR vacancy, and
# two of them were published with a transport core duty.
NOT_HER_PROFESSION = [
    (r"\bhr\b|human\s+resources|people\s+(operations|partner)|talent\s+acquisition|"
     r"\brecruit(er|ment)|personeelszaken|personalreferent|payroll|salaris",
     "a human resources role"),
    (r"\bfinance\b|financial\s+(analyst|controller|accountant|specialist)|\bcontroller\b|"
     r"accounting|accountant|boekhoud|administratie\s+medewerker\s+financ|"
     r"accounts\s+(payable|receivable)|credit\s+(control|manager)|\btax\b|\baudit",
     "a finance or accounting role"),
    (r"\blegal\b|legal\s+counsel|jurist|compliance\s+officer\b(?!.*customs)",
     "a legal role"),
    (r"\bmarketing\b|communicatie|content\s+(manager|specialist)|brand\s+manager|"
     r"social\s+media",
     "a marketing or communications role"),
    (r"software|developer|\bdevops\b|data\s+(engineer|scientist)|\bit\s+(support|manager|"
     r"specialist|analyst)|system\s+engineer|cloud|cyber|security\s+operations|"
     r"\bsoc\s+analyst|network\s+engineer|application\s+(analyst|manager)",
     "a software, IT or security role"),
    (r"(design|mechanical|electrical|automation|hardware|test|quality|process)\s+engineer|"
     r"\bscientist\b|laborant|\blab\s+technician|r\s?&\s?d\s+engineer|"
     # An employer that builds autonomous supply chains advertises engineering
     # roles too. "Staff Applied AI Engineer, Autonomous Supply Chains" was
     # admitted as relevant because every word around it is freight.
     r"applied\s+ai|\bai\s+engineer|machine\s+learning|\bml\s+engineer|"
     r"data\s+analyst|staff\s+engineer|research\s+engineer|robotics|"
     r"autonomous\s+(supply|vehicle|driving)|\balgorithm",
     "an engineering or laboratory role"),
    (r"\bsales\s+(manager|representative|executive|engineer)|business\s+development|"
     r"acquisitie|new\s+business|commercieel\s+manager|key\s+account\s+manager\b",
     "a sales or business development role"),
    (r"heftruck|forklift|reach\s?truck|orderpicker|order\s?picker|\bpicker\b|"
     r"warehouse\s+(operative|worker|employee|medewerker|associate)|"
     r"logistiek\s+medewerker\s+(warehouse|magazijn)|magazijnmedewerker|lagerhelfer|"
     r"lagerarbeiter|produktionsmitarbeiter|production\s+(operator|worker|associate)|"
     r"kommissionierer|fachlagerist|\blagerist|packer|inpakker|sorteerder|"
     r"produktionshelfer|hallenmitarbeiter|"
     r"monteur|mechanic|cnc|schlosser|elektriker|\bcleaner\b|schoonmaak",
     "a warehouse floor, production or trades role"),
    (r"\bdriver\b|chauffeur|berufskraftfahrer|bestuurder|bezorger|courier|koerier|"
     r"deliverer|\w*fahrer(in)?\b|\bfahrer\b|rangierer",
     "a driving role"),
    # Warehouse management and supervision is warehouse work, not transport
    # operations. Her experience is planning and moving freight, and 11 of the
    # 54 category-less records admitted to the feeds were warehouse team leads.
    (r"warehouse\s+(manager|supervisor|teamlead|team\s+lead|teamleider|support|"
     r"operator|operative|handler|coordinator\s+inbound)|"
     r"teamleider\s+logistiek|assistent\s+teamleider|logistiek\s+teamleider|"
     r"lagerleiter|lagerleitung|schichtleiter\s+lager|"
     r"operator\s+logistiek|logistiek\s+medewerker\b|handler\b|"
     r"machinist|kraanmachinist|shunter|rangeerder|terminal\s+operator",
     "a warehouse or terminal floor role"),
    # Administrative and financial-administrative work at a logistics employer.
    (r"administratief\s+medewerker|administratie\s?medewerker|financieel\s+administratief|"
     r"financial\s+administrator|logistics\s+financial|duty\s+billing|"
     r"sachbearbeiter\s+buchhaltung|office\s+administrator|data\s+entry",
     "an administrative or financial-administration role"),
    # Business analysis, process and outsourcing roles.
    (r"\bbpo\b|business\s+(analyst|analysis|process\s+specialist|systems\s+specialist|"
     r"support\s+manager)|product\s+specialist|solution\s+delivery|"
     r"proserve|professional\s+services|inventory\s+analyst",
     "a business analysis or professional services role"),
    (r"security\s+(manager|specialist|advisor)|quality\s+(specialist|manager|engineer)|"
     r"laborator|analytisch\s+laboratorium|\blab\s+team",
     "a security, quality or laboratory role"),
    (r"\bretail\b|\bstore\s+(manager|associate|employee)|verkoopmedewerker|winkel|"
     r"filiaal|kassamedewerker|shop\s+assistant",
     "a retail role"),
    # Not a vacancy at all: a careers page's own furniture, collected as one.
    (r"^job\s+alert$|^vacatures?$|^alle\s+jobs|^open\s+(positions|vacancies)$|"
     r"^speculative|^open\s+application|^initiativbewerbung|^sollicitatie",
     "a careers page link rather than a vacancy"),
    (r"\bnurse\b|\bteacher\b|\bchef\b|kok\b|horeca|receptionist|beveiliger|"
     r"security\s+(guard|officer)|facilit(y|air)\s+(manager|medewerker)",
     "another profession entirely"),
]

# Capacity planning for vehicles is her work. Capacity planning for people is
# not, and the two are a word apart.
PEOPLE_PLANNING = re.compile(
    r"personeels?plann|workforce\s+(planning|planner|management)|capaciteitsplanning\s+"
    r"van\s+(medewerkers|personeel)|shift\s+(planning|scheduling)\s+of\s+(staff|employees)|"
    r"personalplanung|dienstplan|intercedent|uitzendkracht|flexpool|"
    r"scheduling\s+of\s+(nurses|drivers\s+rosters|staff)", re.I)

RELEVANT = "relevant"
ADJACENT = "adjacent"
NEEDS_REVIEW = "needs_review"
EXCLUDED = "excluded"

STATUS_TEXT = {
    RELEVANT: "Relevant to her experience",
    ADJACENT: "Adjacent logistics work",
    NEEDS_REVIEW: "Not enough evidence to judge",
    EXCLUDED: "Not logistics work",
}


def wrong_profession(title):
    """Why this title is not hers, or None."""
    folded = fold(title or "")
    for pattern, why in NOT_HER_PROFESSION:
        if re.search(pattern, folded, re.I):
            return why
    if PEOPLE_PLANNING.search(folded):
        return "planning of people rather than of transport"
    return None


def categories(title, duties, responsibilities=None):
    """Every profession this vacancy's own words support, with its evidence.

    Multi-label on purpose: a rail planner at a forwarder is both. A category
    needs its own pattern and the transport-context rule on top, so a vacancy
    that merely says "coordinator" lands in none of them and is left for
    review rather than filed under a guess.
    """
    haystack = fold(f"{title}\n{duties or ''}")
    folded_title = fold(title or "")
    found = []
    for cid, label, patterns in CATEGORIES:
        title_only = cid.endswith("!title")
        cid = cid.removesuffix("!title")
        for pattern in patterns:
            hit = re.search(pattern, folded_title if title_only else haystack, re.I)
            if not hit:
                continue
            where = folded_title if title_only else haystack
            if not in_transport_context(where, hit.start(), hit.end()):
                continue
            found.append({
                "id": cid,
                "label": label,
                "from_title": bool(re.search(pattern, folded_title, re.I)),
                "ad": " ".join(where[max(0, hit.start() - 60):hit.end() + 60].split()),
            })
            break
    return found


def classify(title, duties, core_duties, categories_found, read, score):
    """Whether this vacancy belongs on her radar, and why.

    Deliberately not the score. A score of 32 left Stryker's HR vacancies on
    the list, because lowering a number is not the same as excluding a job.
    """
    wrong = wrong_profession(title)
    if wrong:
        return EXCLUDED, wrong
    if not read:
        return NEEDS_REVIEW, "the advertisement could not be read, so the work is unknown"
    if core_duties and categories_found:
        return RELEVANT, ("transport duties and a logistics profession, both stated in "
                          "the advertisement")
    # The title naming the profession is evidence in its own right. A thin
    # advertisement for a Transportplanner is still a Transportplanner, and
    # waiting for it to spell out a duty filed it as merely adjacent.
    named_in_title = [c for c in categories_found if c["from_title"]]
    if named_in_title:
        return RELEVANT, (f"the title names a logistics profession "
                          f"({named_in_title[0]['label'].lower()})")
    if categories_found:
        return ADJACENT, (f"logistics work ({categories_found[0]['label'].lower()}) "
                          "without a transport duty of hers stated outright")
    # A transport duty with no profession named is not enough to put a vacancy
    # in the feeds. Fifty-four records were admitted on a single matched duty
    # and included warehouse team leads, financial administrators, a security
    # manager and a laboratory team lead. Every vacancy in the feeds has to
    # have a defensible profession; the rest goes to review, where it can be
    # looked at rather than deleted.
    if core_duties:
        return NEEDS_REVIEW, ("a transport duty is stated but the advertisement names "
                              "no logistics profession, so the work is unclear")
    return EXCLUDED, "no transport duty and no logistics profession in the advertisement"
