"""Search links for the platforms we may not collect from.

Five of the ten platforms refuse automated collection and three more have no
verified permission, so their vacancies cannot be read into the list. A search
link reads nothing: it opens the platform's own search, in a new tab, with her
terms and location already filled in. The platform serves its own page to her
own browser, which is what it is for.

These are never counted as monitored sources. A monitored source yields
vacancy records; this yields a link she clicks.
"""
from urllib.parse import quote_plus

from .profile import TIER_1, TIER_2

# Her own vocabulary, in the language of the market being searched. The Dutch
# and German titles matter more than the English ones: a Disponent vacancy will
# not say "transport planner" anywhere in it.
TERMS = {
    "NL": [
        "transport planner", "transportplanner", "transport coordinator",
        "logistics coordinator", "logistiek coordinator", "expediteur",
        "freight forwarder", "operations specialist logistiek",
        "international logistics", "intermodal transport",
        "rail freight", "import export coordinator",
        "customer operations logistics", "supply chain operations",
    ],
    "DE": [
        "Transportplaner", "Disponent", "Speditionsdisponent",
        "Speditionskaufmann", "Sachbearbeiter Logistik", "Logistikkoordinator",
        "Transportkoordinator", "Internationale Logistik",
        "Import Export Sachbearbeiter", "Supply Chain Specialist",
        "Fuhrparkdisponent", "Verkehrsplaner",
        "transport planner", "operations specialist logistics",
    ],
}

# Where each platform's own search lives, and how it takes a query. Built from
# the public search pages, so each link lands on a real result list.
TEMPLATES = {
    "linkedin": "https://www.linkedin.com/jobs/search/?keywords={q}&location={place}",
    "indeed-nl": "https://nl.indeed.com/jobs?q={q}&l=Nederland",
    "indeed-de": "https://de.indeed.com/jobs?q={q}&l=Deutschland",
    "nationale-vacaturebank": "https://www.nationalevacaturebank.nl/vacature/zoeken?zoekterm={q}",
    "iamexpat": "https://www.iamexpat.nl/career/jobs-netherlands/search?keywords={q}",
    "undutchables": "https://undutchables.nl/vacancies?search={q}",
    "stepstone": "https://www.stepstone.de/jobs/{slug}",
    "arbeitsagentur": "https://www.arbeitsagentur.de/jobsuche/suche?was={q}&wo=Deutschland",
    "xing": "https://www.xing.com/jobs/search?keywords={q}",
}

PLACE = {"NL": "Netherlands", "DE": "Germany"}


def link_for(board_id, term, country):
    """One search link, or nothing if we have no search address for it."""
    template = TEMPLATES.get(board_id)
    if not template:
        return None
    return (template
            .replace("{q}", quote_plus(term))
            .replace("{slug}", quote_plus(term.lower().replace(" ", "-")))
            .replace("{place}", quote_plus(PLACE.get(country, ""))))


def build(boards):
    """Every search link, grouped by country and then by platform.

    Each entry carries the platform's permission status, so the page can say
    why a platform is a link rather than a monitored source.
    """
    out = []
    for country in ("NL", "DE"):
        for board in boards:
            if country not in board.get("country", []):
                continue
            links = [{"term": term, "url": link_for(board["id"], term, country)}
                     for term in TERMS[country]]
            links = [link for link in links if link["url"]]
            if not links:
                continue
            out.append({
                "id": f"{board['id']}-{country.lower()}",
                "board_id": board["id"],
                "country": country,
                "platform": board["platform"],
                "website": board["website"],
                "status": board["status"],
                "why": board["notes"],
                "monitored": False,
                "searches": links,
            })
    return out
