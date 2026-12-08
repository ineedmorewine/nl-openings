"""Score a vacancy against her experience, and show the working.

Out of 100, from six non-overlapping parts:

    direct transport duties       45
    transferable duties           15
    experience and seniority      15
    systems she has used           10
    industry relevance              10
    education                        5

Each responsibility is assigned to one duty component only. Systems and
education are judged against the candidate's recorded profile, not inferred
from words that happen to appear in an advertisement. Language, work
authorisation and application feasibility are assessed separately.
"""
import re

from . import candidate, profile, roles
from .text import fold

# Six components, none of which may score the same evidence as another. The
# old six could: a matched carrier_management scored under responsibilities,
# again under customer_carrier and, with kpi_reporting, a third time under
# systems. Twenty-five of the hundred points were the first thirty-five
# counted twice over, which is most of how a vacancy reached 99.5.
WEIGHTS = {
    "direct": 45,
    "transferable": 15,
    "experience": 15,
    "systems": 10,
    "industry": 10,
    "education": 5,
}

# Every responsibility has exactly one destination. The core duties are the
# work she has actually done; the rest is adjacent work that transfers.
# "systems" belongs to neither: it is scored under systems, against what her
# CV names rather than against what an advertisement asks for.
SCORED_ELSEWHERE = {"systems"}

# How much matched duty weight counts as full marks. Not every vacancy names
# every part of her job, so this is below the total; measuring against 45% of
# it let three duties out of seven overshoot the ceiling by 11%, which the cap
# then hid. A full direct score now needs evidence across most of the core.
DIRECT_TARGET = 10.0     # of 19 core weight
TRANSFERABLE_TARGET = 7.0  # of 11 adjacent weight, systems excluded

# An employer's own trade can never carry the industry component on its own. A
# logistics company advertises finance, HR and warehouse roles too, and the
# employer used to deliver 14 of 20 sector points before a word was read.
EMPLOYER_SHARE = 0.4
SECTOR_WORD_SHARE = 0.15

# A title that names her own job is worth something even when the page gave us
# nothing, but only enough to put the vacancy in front of her. A floor can
# never produce a strong recommendation on a title alone, so the floors apply
# only to a vacancy whose text was actually read; unread ones get the lower
# provisional floors and are marked as provisional.
TIER_FLOOR = {1: 55, 2: 40, 3: 25}
PROVISIONAL_FLOOR = {1: 35, 2: 28, 3: 20}
PROVISIONAL_CEILING = 45
# An office job in a logistics company that names no transport duty. It stays
# on the list, because an adjacent opportunity is worth seeing, but the
# experience, industry and systems components alone used to carry such a
# vacancy into the fifties on the strength of its employer.
NO_CORE_CEILING = 42
# A vacancy written for a student or a trainee. Its duties can match hers
# exactly and still be the wrong job: an MBO placement scored 67 against four
# years of experience.
TRAINEE_CEILING = 35
# A role whose own title says it is another profession.
OFF_TARGET_CEILING = 32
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
            for hit in re.finditer(pattern, haystack):
                # The patterns are bare words: monitor, delay, exception,
                # account, reporting, excel, europe. Any office advertisement
                # satisfies several, and Stryker's "HR Operations Specialist"
                # was published with shipment_monitoring as a core duty because
                # its benefits section offers recognition for "exceptional
                # achievements". A duty counts only where something that moves
                # is named near the words that matched. Every occurrence is
                # tried, so one stray use does not hide a real one later on.
                if not roles.in_transport_context(haystack, hit.start(), hit.end()):
                    continue
                found.append({
                    "id": item["id"],
                    "label": item["label"],
                    "weight": item["weight"],
                    "core": item.get("core", False),
                    "ad": _excerpt(haystack, hit),
                    "cv": item["cv"],
                })
                break
            else:
                continue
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
    # The employer's trade is a floor, not the answer. It is capped so that a
    # vacancy has to show its own industry evidence to score well here: a
    # logistics employer advertising an accounting internship should not
    # collect full marks for the company it belongs to.
    score = min(1.0, sector_weight * EMPLOYER_SHARE + hits * SECTOR_WORD_SHARE)

    # A planner's advertisement naturally mentions drivers and warehouses: she
    # speaks to them all day. One passing mention proves nothing. The job is
    # off-target when its own title says so, or when the work is described in
    # those terms again and again.
    # A job function is named in the title. A customer's industry is named in
    # the text, which is why the office-function words are title-only.
    in_title = [word for word in profile.OFF_TARGET_WORDS + profile.OFF_TARGET_TITLES
                if re.search(word, folded_title)]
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


def _systems(description):
    """How her own systems experience answers the ones this vacancy names.

    Scored against her CV and nothing else. The advertisement's wish list is a
    fact about the employer: Uber Freight asks for SAP, the word SAP was in the
    collector's vocabulary, and the vacancy collected all ten points while her
    CV does not mention SAP anywhere.

    A vacancy that names no system cannot be scored either way, so it takes the
    middle of the component and says so rather than being rewarded or punished
    for the silence.
    """
    from . import requirements
    named = [item for item in requirements._judge(description or "")
             if item["kind"] == "system"]
    if not named:
        return 0.5, "no system named in the advertisement", []
    worth = {candidate.HELD: 1.0, candidate.RELATED: 0.5,
             candidate.ABSENT: 0.0, candidate.UNKNOWN: 0.5}
    got = sum(worth.get(item["level"], 0.0) for item in named) / len(named)
    held = [item["what"] for item in named if item["level"] == candidate.HELD]
    missing = [item["what"] for item in named if item["level"] == candidate.ABSENT]
    if missing and held:
        note = f"has {', '.join(held)}; no evidence of {', '.join(missing)}"
    elif missing:
        note = f"no evidence of {', '.join(missing)}"
    else:
        note = f"has {', '.join(held)}" if held else "named systems could not be judged"
    return got, note, [{"what": item["what"], "level": item["level"]} for item in named]


def _education(description):
    """Her degree against the qualification this vacancy asks for."""
    from . import requirements
    named = [item for item in requirements._judge(description or "")
             if item["kind"] == "education"]
    if not named:
        return 0.6, "no qualification named in the advertisement"
    # The strictest requirement decides, since the others are satisfied by it.
    worst = min(named, key=lambda item: {candidate.ABSENT: 0, candidate.UNKNOWN: 1,
                                         candidate.RELATED: 2, candidate.HELD: 3}
                .get(item["level"], 1))
    worth = {candidate.HELD: 1.0, candidate.RELATED: 0.7,
             candidate.UNKNOWN: 0.5, candidate.ABSENT: 0.2}
    return worth.get(worst["level"], 0.5), worst["why"]


def score_vacancy(title, description, company=None, country="nl"):
    """The full judgement on one vacancy, with its reasons.

    'company' gives the employer's trade, which decides how much the sector is
    worth before a word of the advertisement is read.
    """
    group = (company or {}).get("group")
    sector_weight = profile.SECTOR_BY_GROUP.get(group, profile.DEFAULT_SECTOR)
    found = matched_responsibilities(title, description)
    # One destination each. Nothing below counts a matched duty twice.
    scored = [item for item in found if item["id"] not in SCORED_ELSEWHERE]
    core_found = [item for item in scored if item["core"]]
    adjacent = [item for item in scored if not item["core"]]

    direct = min(1.0, sum(item["weight"] for item in core_found) / DIRECT_TARGET)
    transferable = min(1.0, sum(item["weight"] for item in adjacent) / TRANSFERABLE_TARGET)
    # Without one transport duty there is no transport job, however much
    # customer contact and reporting the advertisement mentions.
    if not core_found:
        direct = 0.0
        transferable = min(transferable, 0.4)

    sector, off_target = _sector_score(title, description, sector_weight)
    seniority, seniority_note = _seniority(title, description)
    location, location_note = _location(description, country)

    # Systems are judged against her CV, never against the advertisement's own
    # wish list. A vacancy asking for SAP used to collect the full ten points.
    systems, systems_note, systems_detail = _systems(description)
    education, education_note = _education(description)

    parts = {
        "direct": direct * WEIGHTS["direct"],
        "transferable": transferable * WEIGHTS["transferable"],
        "experience": seniority * WEIGHTS["experience"],
        "systems": systems * WEIGHTS["systems"],
        "industry": sector * WEIGHTS["industry"],
        "education": education * WEIGHTS["education"],
    }
    base_score = round(sum(parts.values()))
    score = base_score
    adjustments = []

    def apply_floor(value, reason):
        nonlocal score
        if score < value:
            delta = value - score
            score = value
            adjustments.append({"kind": "floor", "delta": delta, "reason": reason})

    def apply_cap(value, reason):
        nonlocal score
        if score > value:
            delta = value - score
            score = value
            adjustments.append({"kind": "cap", "delta": delta, "reason": reason})

    confidence = evidence_confidence(description)
    no_core = not core_found and bool(description)
    tier = title_tier(title)
    if tier and not off_target:
        # A title that names her own job cannot score as a stranger's, however
        # thin the advertisement is: some employers write three lines. Without
        # a description the floor is lower, and the score is capped, because a
        # title is a reason to look and not a reason to be confident.
        floor = TIER_FLOOR[tier] if confidence != "title_only" else PROVISIONAL_FLOOR[tier]
        apply_floor(floor, "relevant-title floor" if confidence != "title_only"
                    else "provisional title-only floor")
    if confidence == "title_only":
        apply_cap(PROVISIONAL_CEILING, "title-only evidence ceiling")
    if re.search("|".join(profile.MANAGEMENT_TITLE), fold(title)):
        apply_cap(MANAGEMENT_CEILING, "management-role ceiling")
    if no_core:
        # It may still be worth her time, so it stays on the list; it cannot
        # present itself as a close match to work it never mentions.
        apply_cap(NO_CORE_CEILING, "no core transport duty")
    if off_target:
        apply_cap(OFF_TARGET_CEILING, "off-target job title")
    if "student or trainee" in seniority_note:
        apply_cap(TRAINEE_CEILING, "student or trainee role")
    # A title names the kind of role; the evidence says how close it is. The
    # two are combined so that a relevant job with an unfamiliar title is still
    # recognised: "Logistics Specialist II" is tier 3 vocabulary and scored 77
    # on its duties, and reporting it as a tier 3 lead contradicted its own
    # score. The duties can only raise a tier, never lower one, and the
    # no-core rule below still overrides both.
    from_score = 1 if score >= 70 else 2 if score >= 50 else 3 if score >= 30 else None
    if tier is None:
        tier = from_score
    elif from_score is not None:
        tier = min(tier, from_score)
    if no_core and tier is not None and tier < 3:
        # A warehouse control room post, a WMS key user and a trainee programme
        # were all sitting in tier 2 on the strength of belonging to a
        # logistics company. Without a duty of hers in the advertisement, an
        # adjacent opportunity is as much as it can claim to be.
        tier = 3

    return {
        "score": min(100, score),
        "base_score": base_score,
        "score_adjustments": adjustments,
        "tier": tier,
        "confidence": confidence,
        "no_core_duty": no_core,
        "confidence_text": CONFIDENCE[confidence],
        "provisional": confidence == "title_only",
        "sector_weight": sector_weight,
        "employer_group": group,
        "systems_note": systems_note,
        "systems_detail": systems_detail,
        "education_note": education_note,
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
