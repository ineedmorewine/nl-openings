"""Two separate questions about hiring from outside the EU, kept apart.

The employer: is this legal entity on the IND public register of recognised
sponsors? The register names legal entities, not brands, so a company known by
one name may be registered under another, and a parent's recognition says
nothing about a subsidiary.

The vacancy: does this particular advertisement say anything about a visa, a
work permit or relocation? Recognition does not promise sponsorship for a
given job, and an employer with no recognition may still hire her.

Neither question touches the professional score.
"""
import re

from .text import fold

REGISTER_URL = "https://ind.nl/en/public-register-recognised-sponsors/public-register-work"

# --------------------------------------------------------------- the employer

# Five states, kept distinct because they mean different things to an
# applicant. A brand is not a legal entity, and a parent's recognition is not
# a subsidiary's.
EMPLOYER_STATES = {
    "ambiguous": ("Several employers publish this vacancy on one careers portal, "
                  "so which of them would employ her is unresolved"),
    "confirmed": "Legal entity confirmed on the IND register",
    "brand": "Brand mapped to one recognised legal entity",
    "group": "Brand mapped to several possible legal entities, employer unconfirmed",
    "absent": "Legal entity not found on the current register",
    "unverified": "Employer identity not verified",
}


# Germany has no IND and no equivalent public register of recognised sponsors,
# so none of the states above can be asserted about a German employer. What can
# be said is only what the employer or the advertisement actually states.
GERMANY_EMPLOYER_STATES = {
    "ambiguous": ("Several employers publish this vacancy on one careers portal, "
                  "so which of them would employ her is unresolved"),
    "no_register": "Germany has no sponsor register, so nothing is implied about this employer",
}


def employer_status(company, country=None):
    """What the configuration records about this employer's recognition.

    The company list was built from the IND register, so an entry naming its
    registered legal entity is confirmed. Anything else says so plainly rather
    than implying a recognition nobody checked. The register is Dutch, so it is
    never applied to an employer in another country.
    """
    # Where the job is, when the vacancy says so. "unknown" and "foreign" are
    # not countries: reading them as one sent every Dutch vacancy with no
    # stated location down the Germany path and stripped its IND verdict.
    told = (country or "").lower()
    where = told.upper() if told in ("nl", "de") else \
        ((company or {}).get("country") or "NL").upper()
    if where != "NL":
        name = (company or {}).get("name", "")
        return {"state": "no_register",
                "text": GERMANY_EMPLOYER_STATES["no_register"],
                "entities": [], "brand": name, "entity": name,
                "source": ""}
    state = (company.get("register") or "").strip()
    entities = company.get("entities") or []
    if state not in EMPLOYER_STATES:
        # The company list carries the legal entities copied from the register,
        # so an employer with entities named is on it. Reading a flag that the
        # configuration never had reported every employer as unverified.
        if len(entities) == 1:
            # One registered entity behind the brand. Confirmed when the brand
            # is that entity's own name, otherwise a mapping we made.
            same = fold(entities[0]).replace(" b.v.", "").replace(" n.v.", "").strip()
            state = "confirmed" if same.startswith(fold(company.get("name") or "")[:12]) else "brand"
        elif len(entities) > 1:
            # Several registered entities behind one brand: which one would
            # employ her is a question the register cannot answer for us.
            state = "group"
        else:
            state = "unverified"
    return {"state": state, "text": EMPLOYER_STATES[state],
            "entity": company.get("legal_entity") or (entities[0] if entities else company.get("name")),
            "entities": entities,
            "brand": company.get("name"),
            "source": REGISTER_URL}


# ---------------------------------------------------------------- the vacancy

VACANCY_RULES = [
    ("refused", [
        r"(cannot|can\s?not|do\s+not|does\s+not|unable\s+to|no)\s+(offer\s+|provide\s+|support\s+)?"
        r"(visa\s+)?sponsor(ship)?",
        r"must\s+(already\s+)?(have|hold)\s+(a\s+)?(valid\s+)?(eu\s+)?(work\s+permit|right\s+to\s+work)",
        r"(eu|eea)\s+(citizenship|nationality|passport)\s+(is\s+)?required",
        r"only\s+candidates\s+(with|who\s+have)\s+(a\s+)?(valid\s+)?(eu|work\s+permit)",
    ]),
    ("visa", [
        r"visa\s+(sponsor|support|application|assistance)",
        r"sponsor(ship|ing)?\s+(of\s+)?(a\s+)?(visa|work\s+permit|residence)",
        r"(we|company|employer)\s+(can\s+|will\s+|also\s+)*"
        r"(sponsor|arrange|apply\s+for|provide|support|assist\s+with|take\s+care\s+of)"
        r"[^.]{0,40}(visa|work\s+permit|residence\s+permit|werkvergunning|verblijfsvergunning)",
        r"highly\s+skilled\s+migrant", r"kennismigrant",
        r"ind\s+(recognised|recognized|erkend)", r"30%\s*(tax\s+)?(ruling|regeling)",
    ]),
    ("relocation", [
        r"relocation\s+(package|support|assistance|allowance|bonus|costs?)",
        r"(support|help|assist)\w*\s+(you\s+)?(with\s+)?(your\s+)?relocat",
        r"verhuiskosten", r"verhuisvergoeding",
        r"(temporary\s+)?housing\s+(support|provided|arranged|allowance)",
        r"huisvesting\s+(geregeld|verzorgd)", r"we\s+help\s+you\s+(to\s+)?(find|settle)",
    ]),
]

VACANCY_STATES = {
    "visa": "Visa or work permit sponsorship mentioned",
    "relocation": "Relocation or housing support mentioned",
    "refused": "States it cannot sponsor",
    "silent": "No sponsorship information in the advertisement",
    "unread": "Advertisement not read",
}


def vacancy_status(description):
    """What this advertisement itself says, with the sentence that says it."""
    if not description:
        return {"state": "unread", "text": VACANCY_STATES["unread"], "evidence": ""}
    text = fold(description)
    # A refusal is looked for first: an advertisement that names a permit only
    # to rule sponsorship out is the opposite of an offer.
    for name, patterns in VACANCY_RULES:
        for pattern in patterns:
            hit = re.search(pattern, text)
            if hit:
                start = max(0, hit.start() - 70)
                return {"state": name, "text": VACANCY_STATES[name],
                        "evidence": " ".join(text[start:hit.end() + 70].split())}
    return {"state": "silent", "text": VACANCY_STATES["silent"], "evidence": ""}


def worth_applying(vacancy_state, employer_state):
    """Whether the paperwork side is worth her time, said plainly.

    Silence is the normal case and is not a no: most Dutch employers never
    mention permits, and a recognised sponsor that says nothing is still a
    recognised sponsor.
    """
    if vacancy_state == "refused":
        return False
    if vacancy_state == "visa" or employer_state == "confirmed":
        return True
    return None
