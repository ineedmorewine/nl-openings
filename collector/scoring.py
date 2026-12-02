"""Score a vacancy against her experience, and show the working.

Out of 100, from six parts:

    responsibility overlap        35
    logistics sector relevance    20
    experience and seniority      15
    customer, carrier, accounts   15
    systems, documents, reporting 10
    location and arrangement       5

Every point is traceable: each matched responsibility carries the sentence from
the advertisement that matched and the line of her CV that backs it. A vacancy
is never rejected for one missing requirement, and the score says nothing about
language or visas, which are judged separately and on their own terms.
"""
import re

from . import profile
from .text import fold

WEIGHTS = {
    "responsibilities": 35,
    "sector": 20,
    "seniority": 15,
    "customer_carrier": 15,
    "systems": 10,
    "location": 5,
}

# Responsibilities that are customer, carrier or account work, scored again
# under their own heading because she was the account's operational owner.
CUSTOMER_CARRIER = {"customer_operations", "carrier_management", "account_recovery", "invoicing"}
# Responsibilities that are systems, documents and reporting work.
SYSTEMS_GROUP = {"systems", "documents_customs", "kpi_reporting"}

# A title that names her own job is worth something even when the page gave us
# nothing, but only enough to put the vacancy in front of her. A floor can
# never produce a strong recommendation on a title alone, so the floors apply
# only to a vacancy whose text was actually read; unread ones get the lower
# provisional floors and are marked as provisional.
TIER_FLOOR = {1: 55, 2: 40, 3: 25}
PROVISIONAL_FLOOR = {1: 35, 2: 28, 3: 20}
PROVISIONAL_CEILING = 45
# An office job in a logistics company that names no transport duty.
NO_CORE_CEILING = 55
# A job whose title says it manages a team or a department.
MANAGEMENT_CEILING = 62
EXCERPT = 170

# How much of the advertisement we actually hold.
FULL_DESCRIPTION = 700
PARTIAL_DESCRIPTION = 120

CONFIDENCE = {
    "full": "Full description read",
    "partial": "Partial description read",
    "title_only": "Title only, not enough to judge properly",
}


def evidence_confidence(description):
    """How much the score can be trusted, by how much text stood behind it."""
    size = len(description or "")
    if size >= FULL_DESCRIPTION:
        return "full"
    if size >= PARTIAL_DESCRIPTION:
        return "partial"
    return "title_only"


def _sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?•;])\s+|\n+", text or "") if s.strip()]


def _excerpt(text, match):
    """The sentence an advertisement used, so a match can be checked by eye."""
    start = max(0, match.start() - 90)
    piece = " ".join(text[start:match.start() + EXCERPT - 90].split())
    return piece.strip()


_BLURB = re.compile("|".join(profile.EMPLOYER_BLURB), re.I)


def duties_only(text):
    """The advertisement with the employer's self-description taken out.

    A company blurb names every service the group sells, and those words were
    being counted as duties of the job: DSV's "air, sea, rail, courier or road"
    gave a warehouse team leader credit for rail and carrier experience.
    """
    kept = [part for part in re.split(r"(?<=[.!?;•])\s+|\n+", text or "")
            if part.strip() and not _BLURB.search(part)]
    return " ".join(kept)


def matched_responsibilities(title, description):
    """Which of her responsibilities this vacancy asks for, with the words that say so."""
    haystack = fold(f"{title}\n{duties_only(description or '')}")
    found = []
    for item in profile.RESPONSIBILITIES:
        for pattern in item["patterns"]:
            hit = re.search(pattern, haystack)
            if hit:
                found.append({
                    "id": item["id"],
                    "label": item["label"],
                    "weight": item["weight"],
                    "core": item.get("core", False),
                    "ad": _excerpt(haystack, hit),
                    "cv": item["cv"],
                })
                break
    return found


def title_tier(title):
    """The closest tier this title belongs to, or None when no title matches."""
    folded = fold(title)
    for tier in (1, 2, 3):
        for name in profile.TIERS[tier]:
            if name in folded:
                return tier
    return None


def _sector_score(title, description, sector_weight=1.0):
    """How much of this is her industry.

    The employer counts for most of it. Every company on this list was taken
    from the IND register's logistics entries, so a vacancy there is in the
    trade whether or not its text repeats the word, and an advertisement that
    simply says "you coordinate shipments for our customers" was scoring as if
    it belonged to another industry.
    """
    folded_title = fold(title)
    haystack = fold(f"{title}\n{description or ''}")
    hits = sum(1 for word in profile.SECTOR_WORDS if re.search(word, haystack))
    # The employer's own trade carries most of this, and the words in the
    # advertisement add the rest.
    score = min(1.0, sector_weight * 0.7 + hits * 0.1)

    # A planner's advertisement naturally mentions drivers and warehouses: she
    # speaks to them all day. One passing mention proves nothing. The job is
    # off-target when its own title says so, or when the work is described in
    # those terms again and again.
    in_title = [word for word in profile.OFF_TARGET_WORDS if re.search(word, folded_title)]
    insistent = [word for word in profile.OFF_TARGET_WORDS
                 if len(re.findall(word, haystack)) >= 3]
    if in_title:
        score = 0.0
    elif insistent:
        score = min(score, 0.4)
    return score, in_title + [word for word in insistent if word not in in_title]


def _seniority(title, description):
    """How well the level fits, and what to say about it."""
    haystack = fold(f"{title}\n{description or ''}")
    if any(re.search(p, haystack) for p in profile.TOO_JUNIOR):
        return 0.15, "written for a student or trainee"
    wanted = [int(m.group(1)) for m in re.finditer(profile.YEARS_WANTED, haystack)
              if int(m.group(1)) <= 25]
    if any(re.search(p, haystack) for p in profile.TOO_SENIOR):
        return 0.3, "a level above her, which is worth a look but not a safe bet"
    if wanted:
        asked = min(wanted)
        if asked <= profile.YEARS_OF_EXPERIENCE:
            return 1.0, f"asks for {asked} years, which she has"
        if asked <= profile.YEARS_OF_EXPERIENCE + 2:
            return 0.65, f"asks for {asked} years against her {profile.YEARS_OF_EXPERIENCE:g}"
        return 0.3, f"asks for {asked} years, well above her {profile.YEARS_OF_EXPERIENCE:g}"
    return 0.75, "no stated number of years"


# The strongest places are Dutch corridor towns, so they only mean anything
# about a Dutch vacancy. German logistics regions are their own list.
_GERMAN_CORRIDORS = [
    r"\bbremen", r"\bhamburg", r"duisburg", r"\bk[oö]ln", r"d[uü]sseldorf",
    r"\bbocholt", r"\bemmerich", r"\bkleve", r"venlo", r"nordrhein",
    r"niederrhein", r"\bwesel", r"\bmoers", r"\bkrefeld", r"ruhrgebiet",
]


def _location(description, country="nl"):
    """How the place suits her, judged in the country the job is in.

    91 German vacancies were published with the note "elsewhere in the
    Netherlands", because this read every vacancy as Dutch. A note that names
    the wrong country is worse than no note: it reads like a verdict.
    """
    haystack = fold(description or "")
    where = (country or "nl").lower()
    if where == "de":
        for place in _GERMAN_CORRIDORS:
            if re.search(place, haystack):
                return 1.0, "in a German region on her Turkey to Europe corridor"
        if re.search(r"remote|homeoffice|home.office|hybrid", haystack):
            return 0.9, "partly remote or hybrid"
        return 0.8, "elsewhere in Germany"
    if where not in ("nl", ""):
        return 0.8, "location not established"
    for place in profile.STRONGEST_PLACES:
        if re.search(place, haystack):
            return 1.0, "in a region where her corridor work is the local trade"
    if re.search(r"remote|thuiswerk|hybride|hybrid", haystack):
        return 0.9, "partly remote or hybrid"
    return 0.8, "elsewhere in the Netherlands"


def score_vacancy(title, description, company=None, country="nl"):
    """The full judgement on one vacancy, with its reasons.

    'company' gives the employer's trade, which decides how much the sector is
    worth before a word of the advertisement is read.
    """
    group = (company or {}).get("group")
    sector_weight = profile.SECTOR_BY_GROUP.get(group, profile.DEFAULT_SECTOR)
    found = matched_responsibilities(title, description)
    total_weight = sum(item["weight"] for item in profile.RESPONSIBILITIES)
    got = sum(item["weight"] for item in found)
    # A vacancy cannot be expected to name every part of her job, so the overlap
    # is measured against a realistic share of it rather than all of it.
    overlap = min(1.0, got / (total_weight * 0.45))

    # Without one transport duty there is no transport job, however much
    # customer contact, reporting and systems work the advertisement mentions.
    core_found = [item for item in found if item["core"]]
    if not core_found:
        overlap = min(overlap, 0.4)

    sector, off_target = _sector_score(title, description, sector_weight)
    seniority, seniority_note = _seniority(title, description)
    location, location_note = _location(description, country)

    matched_ids = {item["id"] for item in found}
    customer = min(1.0, len(matched_ids & CUSTOMER_CARRIER) / 2.0)
    systems = min(1.0, len(matched_ids & SYSTEMS_GROUP) / 2.0)

    parts = {
        "responsibilities": overlap * WEIGHTS["responsibilities"],
        "sector": sector * WEIGHTS["sector"],
        "seniority": seniority * WEIGHTS["seniority"],
        "customer_carrier": customer * WEIGHTS["customer_carrier"],
        "systems": systems * WEIGHTS["systems"],
        "location": location * WEIGHTS["location"],
    }
    score = round(sum(parts.values()))

    confidence = evidence_confidence(description)
    no_core = not core_found and bool(description)
    tier = title_tier(title)
    if tier and not off_target:
        # A title that names her own job cannot score as a stranger's, however
        # thin the advertisement is: some employers write three lines. Without
        # a description the floor is lower, and the score is capped, because a
        # title is a reason to look and not a reason to be confident.
        floor = TIER_FLOOR[tier] if confidence != "title_only" else PROVISIONAL_FLOOR[tier]
        score = max(score, floor)
    if confidence == "title_only":
        score = min(score, PROVISIONAL_CEILING)
    if re.search("|".join(profile.MANAGEMENT_TITLE), fold(title)):
        score = min(score, MANAGEMENT_CEILING)
    if no_core:
        # It may still be worth her time, so it stays on the list; it cannot
        # present itself as a close match to work it never mentions.
        score = min(score, NO_CORE_CEILING)
    if tier is None:
        tier = 1 if score >= 70 else 2 if score >= 50 else 3 if score >= 30 else None
    if no_core and tier is not None and tier < 3:
        # A warehouse control room post, a WMS key user and a trainee programme
        # were all sitting in tier 2 on the strength of belonging to a
        # logistics company. Without a duty of hers in the advertisement, an
        # adjacent opportunity is as much as it can claim to be.
        tier = 3

    return {
        "score": min(100, score),
        "tier": tier,
        "confidence": confidence,
        "no_core_duty": no_core,
        "confidence_text": CONFIDENCE[confidence],
        "provisional": confidence == "title_only",
        "sector_weight": sector_weight,
        "employer_group": group,
        "parts": {key: round(value, 1) for key, value in parts.items()},
        # No "cv" here: the public record carries the capability identifier and
        # the advertisement's own sentence, never her profile evidence. The
        # descriptors were short but still profile-derived.
        "responsibilities": [{k: item[k] for k in ("id", "label", "ad")} for item in found],
        "seniority_note": seniority_note,
        "location_note": location_note,
        "off_target": off_target,
        "core_duties": [item["id"] for item in core_found],
        "read": bool(description),
    }
