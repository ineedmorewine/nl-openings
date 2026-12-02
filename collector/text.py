"""Text helpers: HTML stripping, Dutch location checks, language labels, dates."""
import html
import re
import unicodedata
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser


# ---------------------------------------------------------------- HTML text

class _TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "template"}
    BREAKS = {"br", "p", "li", "div", "tr", "h1", "h2", "h3", "h4", "ul", "ol"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip_depth += 1
        elif tag in self.BREAKS:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip_depth:
            self._skip_depth -= 1
        elif tag in self.BREAKS:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self._skip_depth:
            self.parts.append(data)


def strip_html(markup):
    if not markup:
        return ""
    # Some APIs (Greenhouse) return HTML that is itself entity-escaped.
    if "&lt;" in markup and "<" not in markup:
        markup = html.unescape(markup)
    parser = _TextExtractor()
    parser.feed(markup)
    return re.sub(r"\s+", " ", "".join(parser.parts)).strip()


def fold(text):
    """Lowercase and remove accents so 'Coördinator' matches 'coordinator'."""
    decomposed = unicodedata.normalize("NFD", text or "")
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower()


# ---------------------------------------------------------------- locations

NL_TERMS = [
    "netherlands", "nederland", "holland", "the hague", "den haag", "'s-hertogenbosch",
    "s-hertogenbosch", "den bosch",
]
NL_CITIES = [
    "amsterdam", "rotterdam", "schiphol", "venlo", "venray", "tilburg", "eindhoven", "utrecht",
    "oosterhout", "breda", "moerdijk", "roosendaal", "nijmegen", "waalwijk", "zwolle", "almere",
    "hoofddorp", "amersfoort", "arnhem", "apeldoorn", "groningen", "maastricht", "heerlen",
    "sittard", "roermond", "weert", "helmond", "veghel", "uden", "oss", "duiven", "nieuwegein",
    "zaandam", "barendrecht", "ridderkerk", "botlek", "maasvlakte", "europoort", "vlissingen",
    "terneuzen", "emmen", "hengelo", "enschede", "almelo", "zeewolde", "lelystad", "bleiswijk",
    "zoetermeer", "delft", "leiden", "haarlem", "rozenburg", "spijkenisse", "dordrecht",
    "gorinchem", "tiel", "culemborg", "wageningen", "doetinchem", "winterswijk",
    "coevorden", "heerenveen", "leeuwarden", "harderwijk", "nieuw-vennep", "hazeldonk",
    "etten-leur", "raamsdonksveer", "waddinxveen", "alphen aan den rijn", "gouda",
    "bergen op zoom", "milsbeek", "kerkrade", "born", "echt", "bladel", "oirschot", "tholen",
    "vianen", "houten", "woerden", "hendrik-ido-ambacht", "zwijndrecht", "alblasserdam",
    "heteren", "nieuwkuijk", "son en breugel", "veldhoven", "cuijk", "boxmeer",
    "ede", "geldermalsen", "bunschoten", "hoogeveen", "meppel", "assen", "deventer",
    "zutphen", "oldenzaal", "wijchen", "naaldwijk", "aalsmeer", "rijnsburg", "uithoorn",
    "badhoevedorp", "diemen", "amstelveen", "velsen", "ijmuiden", "beverwijk", "den helder",
    "hoorn", "purmerend", "geleen",
]
# German places, kept apart from the foreign list now that German employers
# are watched. Named cities matter because a Duvenbeck advertisement says
# "Bocholt", never "Germany".
DE_TERMS = ["germany", "deutschland", "duitsland", ", de", "(de)"]

DE_CITIES = [
    "berlin", "hamburg", "munchen", "munich", "koln", "cologne", "frankfurt",
    "stuttgart", "dusseldorf", "dortmund", "essen", "leipzig", "bremen",
    "dresden", "hannover", "nurnberg", "nuremberg", "duisburg", "bochum",
    "wuppertal", "bielefeld", "bonn", "munster", "karlsruhe", "mannheim",
    "augsburg", "wiesbaden", "monchengladbach", "braunschweig", "kiel",
    "chemnitz", "aachen", "halle", "magdeburg", "freiburg", "krefeld",
    "lubeck", "mainz", "erfurt", "rostock", "kassel", "hagen", "saarbrucken",
    "osnabruck", "ludwigshafen", "oldenburg", "leverkusen", "neuss",
    "heidelberg", "darmstadt", "paderborn", "regensburg", "wurzburg",
    "wolfsburg", "ingolstadt", "ulm", "heilbronn", "pforzheim", "gottingen",
    "bottrop", "trier", "recklinghausen", "reutlingen", "koblenz", "siegen",
    "bergisch gladbach", "jena", "hildesheim", "salzgitter", "cottbus",
    "bocholt", "emmerich", "kleve", "gronau", "nordhorn", "lingen", "rheine",
    "versmold", "greven", "dorsten", "wesel", "moers", "viersen", "kempen",
]

FOREIGN_TERMS = [
    "belgium", "belgie", "belgique", "belgium", "belgie", "belgique", "france", "united kingdom",
    "england", "scotland", "ireland", "poland", "polska", "spain", "espana", "italy", "italia",
    "czech", "slovakia", "hungary", "romania", "bulgaria", "greece", "sweden", "denmark",
    "norway", "finland", "austria", "switzerland", "portugal", "luxembourg", "lithuania",
    "latvia", "estonia", "croatia", "slovenia", "serbia", "turkey", "turkiye", "united states",
    "usa", "canada", "mexico", "brazil", "argentina", "chile", "china", "hong kong", "taiwan",
    "japan", "korea", "india", "singapore", "malaysia", "vietnam", "thailand", "indonesia",
    "philippines", "australia", "new zealand", "south africa", "egypt", "morocco", "uae",
    "united arab emirates", "dubai", "saudi", "qatar", "israel",
    "hamburg", "berlin", "munich", "frankfurt", "duisburg", "antwerp", "antwerpen", "brussels",
    "london", "paris", "warsaw", "madrid", "barcelona", "milan", "prague", "budapest",
    "istanbul", "stockholm", "copenhagen", "vienna", "zurich", "lisbon", "dublin",
]
_NL_CODE = re.compile(r"(^|[\s,(/\-])(nl|nld)($|[\s,)/\-])")
_TRAILING_CODE = re.compile(r",\s*([a-z]{2})\s*$")


def _contains_term(folded, term):
    return re.search(r"(^|[^a-z])" + re.escape(term) + r"($|[^a-z])", folded) is not None


def location_status(text):
    """Return 'nl', 'de', 'foreign' or 'unknown' for a free-text location.

    This is the vacancy's own country, read from where the job is. The
    employer's country is not a substitute: a GXO vacancy in Lelystad is a
    Dutch vacancy whichever of its careers portals carried it, and 165
    vacancies were briefly told Germany has no sponsor register because the
    employer's entry said DE.
    """
    folded = fold(text).strip()
    if not folded:
        return "unknown"
    # A named country outranks a two-letter code, because the codes are not
    # unique. "Monterrey, NL 64640, Mexico" was read as the Netherlands: NL is
    # also Nuevo Leon. Six Mexican vacancies were published in her Dutch list,
    # one of them scoring 62, and the note under them read "elsewhere in the
    # Netherlands". The same trap waits in "Bremen, IN, USA" and ", DE" for
    # Delaware, so the country word is settled before any code is consulted.
    foreign = any(_contains_term(folded, t) for t in FOREIGN_TERMS)
    dutch = any(_contains_term(folded, t) for t in NL_TERMS + NL_CITIES)
    german = any(_contains_term(folded, t) for t in DE_TERMS + DE_CITIES)
    if dutch and not foreign:
        return "nl"
    if german and not foreign:
        return "de"
    if foreign:
        # Both a foreign country and a Dutch or German place name: the country
        # is the stronger evidence unless the Dutch or German one is itself a
        # country name, as in "Rotterdam, Netherlands, with travel to Turkey".
        if any(_contains_term(folded, t) for t in NL_TERMS):
            return "nl"
        if any(_contains_term(folded, t) for t in ("germany", "deutschland", "duitsland")):
            return "de"
        return "foreign"
    if _NL_CODE.search(folded):
        return "nl"
    code = _TRAILING_CODE.search(folded)
    if code and code.group(1) != "nl":
        return "foreign"
    return "unknown"


def keep_location(text, strict, countries=("nl",)):
    """Keep a vacancy in one of the countries being watched.

    Strict sources keep only clear matches; a site that only advertises in one
    country may leave the location off, so unknowns are kept there.
    """
    status = location_status(text)
    return status in countries or (status == "unknown" and not strict)


# ---------------------------------------------------------------- language

_DUTCH_WORDS = {"de", "het", "een", "en", "van", "voor", "met", "je", "jij", "wij", "ons",
                "bij", "naar", "zijn", "wordt", "jouw", "onze", "als", "ook", "niet", "die"}
_ENGLISH_WORDS = {"the", "and", "for", "with", "you", "we", "our", "to", "of", "is", "are",
                  "your", "will", "in", "as", "this", "be", "on", "that", "an"}

_DUTCH_REQUIRED = [
    r"(fluent|native|excellent|good|strong|proficient|proficiency)\s+(command\s+of\s+|knowledge\s+of\s+|level\s+of\s+|in\s+)?(the\s+)?dutch",
    r"dutch\s+(language\s+)?(skills\s+)?(is\s+|are\s+)?(required|mandatory|essential|a\s+must)",
    r"(speak|write|written\s+and\s+spoken)\s+(fluent\s+)?dutch",
    r"(uitstekende|goede|zeer\s+goede)\s+beheersing\s+van\s+de\s+nederlandse\s+taal",
    r"nederlands(e\s+taal)?\s+(en\s+engels\s+)?(in\s+woord\s+en\s+geschrift|vloeiend|vereist)",
    r"vloeiend\s+nederlands",
    r"(spreekt|beheerst)\s+(vloeiend\s+|goed\s+)?nederlands",
    # "You communicate professionally in Dutch and English" asks for Dutch as
    # plainly as "Dutch is required" does, and Dachser's ads are written this way.
    r"communicat\w*[^.]{0,60}\bin\s+(the\s+)?dutch",
    r"\bdutch\s+and\s+english\b|\benglish\s+and\s+dutch\b",
    r"\bnederlands\s+en\s+engels\b|\bengels\s+en\s+nederlands\b",
    r"fluency\s+in\s+(the\s+)?dutch",
    r"dutch\s+(and\s+english\s+)?(language\s+)?skills",
    r"(goede|uitstekende)\s+(mondelinge\s+en\s+schriftelijke\s+)?"
    r"(communicatie\s+)?(vaardigheden\s+)?in\s+het\s+nederlands",
]
_DUTCH_OPTIONAL = re.compile(
    r"(\bplus\b|advantage|nice\s+to\s+have|\bpre\b|preferred|pluspunt|is\s+een\s+pre|\basset\b)"
)


def written_in_dutch(text):
    """True if the ad text is mainly Dutch, None if there is too little text to judge."""
    words = re.findall(r"[a-z]+", fold(text))
    if len(words) < 40:
        return None
    dutch = sum(w in _DUTCH_WORDS for w in words)
    english = sum(w in _ENGLISH_WORDS for w in words)
    return dutch > english


def dutch_required(text):
    """True only when the ad explicitly asks for Dutch and does not call it optional."""
    folded = fold(text)
    if len(folded) < 80:
        return None
    for pattern in _DUTCH_REQUIRED:
        for match in re.finditer(pattern, folded):
            after = folded[match.end():match.end() + 45]
            if not _DUTCH_OPTIONAL.search(after):
                return True
    return False


# ------------------------------------------------- open to people from abroad

# An ad almost never says "we hire non-EU candidates". What it does say, when it
# is open to them, is that it arranges the permit, pays to move you, or runs in
# English. Each of these is reported separately so nothing is inferred.

# An employer offering to arrange a permit says so with a verb. Naming a work
# permit on its own is usually the opposite, a demand that the applicant
# already holds one, which is how an advertisement asking for fluent Chinese
# ended up marked as open to her.
_SPONSORSHIP = re.compile(
    r"visa\s+(sponsor|support|application)"
    r"|sponsor(ship|ing)?\s+(of\s+)?(a\s+)?(visa|work\s+permit|residence)"
    r"|(we|company|employer)\s+(can\s+|will\s+|also\s+)*"
    r"(sponsor|arrange|apply\s+for|provide|support|assist\s+with|take\s+care\s+of)"
    r"[^.]{0,40}(visa|work\s+permit|residence\s+permit|werkvergunning|verblijfsvergunning)"
    r"|(sponsor|arrange|apply\s+for|assist\s+with)\s+(your\s+|the\s+|a\s+)?"
    r"(visa|work\s+permit|residence\s+permit)"
    r"|highly\s+skilled\s+migrant|kennismigrant|ind\s+(recognised|recognized|erkend)"
    r"|30%\s*(tax\s+)?(ruling|regeling)|30%-regeling"
)

# Some advertisements ask for a language she does not have. They are open to
# people from abroad, just not to her, so they are recorded rather than hidden.
_OTHER_LANGUAGE = re.compile(
    r"(fluent|native|proficient|proficiency|good\s+command|business\s+level|"
    r"vloeiend|goede\s+beheersing)[^.]{0,40}"
    r"\b(chinese|mandarin|cantonese|japanese|korean|arabic|russian|polish|turkish|"
    r"spanish|italian|portuguese|hungarian|romanian|czech|chinees|japans|koreaans|"
    r"pools|russisch|spaans|italiaans)\b"
    r"|\b(chinese|mandarin|japanese|korean|arabic|russian|polish)\s+"
    r"(language\s+)?(skills\s+)?(is\s+|are\s+)?(required|mandatory|a\s+must)"
)
_RELOCATION = re.compile(
    r"relocation\s+(package|support|assistance|allowance|bonus|costs?)"
    r"|(support|help|assist)\w*\s+(you\s+)?(with\s+)?(your\s+)?relocat"
    r"|verhuiskosten|verhuisvergoeding|verhuizing\s+(vergoed|ondersteun)"
    r"|(temporary\s+)?housing\s+(support|provided|arranged|allowance)|huisvesting\s+(geregeld|verzorgd)"
)
_ENGLISH_WORKPLACE = re.compile(
    r"(our|the|company)\s+(working|business|office|corporate)\s+language\s+is\s+english"
    r"|working\s+language\s+is\s+english|english\s+is\s+our\s+(working|office|company)\s+language"
    r"|dutch\s+is\s+not\s+(required|necessary|needed)|no\s+dutch\s+(is\s+)?(required|needed|necessary)"
    r"|voertaal\s+is\s+engels"
)
# "Sponsorship" also appears as a refusal. Catch the refusal so it is not read
# as an offer.
_NO_SPONSORSHIP = re.compile(
    r"(cannot|can\s?not|do\s+not|does\s+not|unable\s+to|no)\s+(offer\s+|provide\s+|support\s+)?"
    r"(visa\s+)?sponsor(ship)?"
    r"|must\s+(already\s+)?(have|hold)\s+(a\s+)?(valid\s+)?(eu\s+)?(work\s+permit|right\s+to\s+work)"
    r"|(eu|eea)\s+(citizenship|nationality|passport)\s+(is\s+)?required"
)


def international_labels(text):
    """What the ad itself says about hiring someone who is not already here.

    Three separate observations, never merged into a verdict: the employer
    mentions arranging a permit, mentions paying to move you, or says the
    workplace runs in English. A refusal to sponsor is recorded too, because an
    ad that rules it out is worth seeing before applying.
    """
    folded = fold(text or "")
    if len(folded) < 80:
        return None
    refuses = bool(_NO_SPONSORSHIP.search(folded))
    return {
        "sponsorship": bool(_SPONSORSHIP.search(folded)) and not refuses,
        "no_sponsorship": refuses,
        "relocation": bool(_RELOCATION.search(folded)),
        "english_workplace": bool(_ENGLISH_WORKPLACE.search(folded)),
        "other_language": bool(_OTHER_LANGUAGE.search(folded)),
    }


# ---------------------------------------------------------------- dates

_TEXT_DATE_FORMATS = ["%B %d, %Y", "%b %d, %Y", "%d %B %Y", "%d %b %Y", "%d-%m-%Y", "%d/%m/%Y"]


def normalize_date(value):
    """Convert ISO strings, epoch values, RFC 2822 and written dates to YYYY-MM-DD."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        seconds = value / 1000 if value > 10_000_000_000 else value
        return datetime.fromtimestamp(seconds, tz=timezone.utc).date().isoformat()
    text = str(value).strip()
    iso = re.match(r"^(\d{4}-\d{2}-\d{2})", text)
    if iso:
        return iso.group(1)
    try:
        return parsedate_to_datetime(text).date().isoformat()
    except (TypeError, ValueError, IndexError):
        pass
    for fmt in _TEXT_DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def parse_relative_posted(text, today=None):
    """Workday style: 'Posted Today', 'Posted Yesterday', 'Posted 3 Days Ago'."""
    today = today or date.today()
    folded = fold(text)
    if "today" in folded:
        return today.isoformat()
    if "yesterday" in folded:
        return (today - timedelta(days=1)).isoformat()
    match = re.search(r"(\d+)\+?\s+days?\s+ago", folded)
    if match and "+" not in folded:
        return (today - timedelta(days=int(match.group(1)))).isoformat()
    return None


# ------------------------------------------------- the advertisement, alone

# A careers page is mostly not the job. Cookie notices, privacy tables,
# recruiter-scam warnings and equal-opportunity statements all arrive in the
# same block of text, and reading them as the vacancy produced evidence like
# "new relic purpose: collects information" against her reporting experience,
# while a single stray "driver" in a cookie table pushed a forwarder's sector
# score to zero.
_BOILERPLATE = re.compile(
    r"cookie|consent|privacy|gdpr|avg\b|google analytics|new relic|hotjar|linkedin insight|"
    r"beware of unsolicited|unsolicited (e-?mails|applications|cvs)|recruitment agencies|"
    r"acquisitie naar aanleiding|equal opportunit|discriminat|regardless of race|"
    r"all qualified applicants|we are an equal|diversity and inclusion|"
    r"deze website|session id|tracking|ip address|ip-adres|browser|third part|"
    r"terms of use|algemene voorwaarden|copyright|all rights reserved|"
    r"javascript|enable javascript|skip to main|sign in|log in to apply|"
    # Rows of a cookie table, which arrive without the word "cookie" on them.
    r"collects information about the (website|users)|activity on the website|"
    r"\bprocessor:|\bpurpose:|\bexpiry\b|akamai|cloudflare|cloudfront|"
    r"user experience and to tailor|(used )?to deliver personalized|"
    r"adobe analytics|preferred language or region|serving the visitor|"
    r"for reporting and optimi|visitor|pixel|beacon",
    re.I)

MAX_DESCRIPTION = 9000


CHUNK = 320


def vacancy_text(text):
    """Keep the parts of a page that describe the job, drop the furniture.

    Many careers pages arrive as one unbroken block, with no line to split on,
    so the page is cut into short runs of words and each run is judged on its
    own. A run that reads like a notice goes; the rest is the advertisement.
    Capped afterwards, because no honest vacancy runs to nine thousand
    characters and the tail of a long page is never the job.
    """
    if not text:
        return ""
    pieces, kept = [], []
    # Sentences first, so a duty standing next to a notice is not thrown out
    # with it; only text that runs on without punctuation is cut by length.
    for block in re.split(r"[\n\r]+|(?<=[.!?;])\s+|(?<=•)\s*", text):
        block = block.strip()
        while len(block) > CHUNK:
            cut = block.rfind(" ", 0, CHUNK) or CHUNK
            pieces.append(block[:cut])
            block = block[cut:].strip()
        if block:
            pieces.append(block)
    for piece in pieces:
        if not _BOILERPLATE.search(piece):
            kept.append(piece)
    cleaned = " ".join(kept).strip()
    # If the furniture was the whole page, there is no advertisement to read:
    # say so with an empty string rather than handing back the cookie notice.
    return cleaned[:MAX_DESCRIPTION]


# ---------------------------------------------------------------- not found

_NOT_FOUND = [
    r"^\s*404\b", r"\b404\s*[-–|:]", r"page not found", r"pagina niet gevonden",
    r"seite nicht gefunden", r"nicht gefunden", r"niet gevonden",
    r"this page (does not|doesn't) exist", r"error\s*404",
]


def looks_like_not_found(markup):
    """Whether a page is a not-found page dressed in the site's own layout.

    Noerpel's pinned careers address returned 5,854 characters of text and I
    took the size as proof it worked. It was the site's 404 page, so the
    collector read its navigation and published "Jetzt bewerben!" as a
    vacancy. A 404 must never count as a source successfully read.
    """
    import re as _re
    text = _re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", markup or "")
    title = ""
    found = _re.search(r"(?is)<title[^>]*>(.*?)</title>", text)
    if found:
        title = " ".join(_re.sub(r"<[^>]+>", " ", found.group(1)).split())
    opening = " ".join(_re.sub(r"<[^>]+>", " ", text).split())[:400]
    for pattern in _NOT_FOUND:
        if _re.search(pattern, title, _re.I) or _re.search(pattern, opening, _re.I):
            return True
    return False


# ---------------------------------------------------------------- addresses

# Parameters that identify where a click came from, never which job it is.
TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "src", "source", "ref", "refid", "referrer", "gh_src", "trackid",
    "fbclid", "gclid", "mc_cid", "mc_eid", "lang_changed", "_ga",
}


def canonical_url(url):
    """One address per vacancy, keeping whatever identifies it.

    Stripping every query parameter looked tidy and destroyed 19 of Noerpel's
    20 vacancies: its postings are told apart by tx_webxzvoove_show[stelle],
    so without the query they are all one page. Only the parameters that say
    where a click came from are dropped.
    """
    import html as _html
    from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
    if not url:
        return ""
    # Listings often carry their links HTML-escaped, which leaves &amp; in the
    # address and breaks it when opened.
    parts = urlsplit(_html.unescape(url.strip()))
    kept = [(name, value) for name, value in parse_qsl(parts.query, keep_blank_values=True)
            if name.lower() not in TRACKING_PARAMS]
    kept.sort()
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path,
                       urlencode(kept), parts.fragment)).lower()
