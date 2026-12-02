"""Read a vacancy's own requirements, and judge each one against her evidence.

Two things are kept apart here that the old engine ran together.

The first is mandatory against preferred. An advertisement that says "Bachelor's
degree in Logistics preferred" is not refusing her, and a score that quietly
docked her for it could not say which kind of condition it had found.

The second is the requirement against the candidate. This module finds what the
vacancy demands; `candidate` decides whether she has it. Nothing here may turn a
requirement into evidence: the Uber Freight advertisement asking for SAP is a
fact about Uber Freight.

Verdicts follow the four the task asks for: meets, not_evidenced, does_not_meet
and unclear. They map onto the candidate module's own levels.
"""
import re

from . import candidate

MEETS = "meets"
NOT_EVIDENCED = "not_evidenced"
DOES_NOT_MEET = "does_not_meet"
UNCLEAR = "unclear"

VERDICT_TEXT = {
    MEETS: "Meets",
    NOT_EVIDENCED: "Not evidenced",
    DOES_NOT_MEET: "Does not meet",
    UNCLEAR: "Unclear",
}

FROM_LEVEL = {
    candidate.HELD: MEETS,
    candidate.RELATED: NOT_EVIDENCED,
    candidate.ABSENT: NOT_EVIDENCED,
    candidate.UNKNOWN: UNCLEAR,
}

# Where an advertisement says its mandatory list begins, and where its preferred
# list begins. Greenhouse, Workday and most Dutch and German sites use one of
# these headings, and anything before the first heading is unlabelled.
MANDATORY_HEADINGS = re.compile(
    r"(basic|minimum|essential)\s+(qualifications?|requirements?|skills)"
    r"|what\s+you.{0,10}ll\s+need|requirements?:|qualifications?:"
    r"|wat\s+(vragen|verwachten)\s+wij|functie.?eisen|wij\s+vragen"
    r"|(ihr|dein)\s+profil|das\s+bringen\s+sie\s+mit|anforderungen", re.I)
PREFERRED_HEADINGS = re.compile(
    r"(preferred|desired|nice\s*to\s*have|bonus|plus)\s*"
    r"(qualifications?|requirements?|skills)?"
    r"|pluspunt|wenselijk|idealiter|von\s+vorteil|w[uü]nschenswert", re.I)

# One bullet or line of a list.
_LINE = re.compile(r"(?:^|\n)\s*(?:[-*•●·]|\d+[.)])?\s*(.{8,300}?)\s*(?=\n|$)")

YEARS = re.compile(r"\\b(\\d{1,2})(?!\\d)\\s*\\+?\\s*(?:year|jaar|jahre)", re.I)
LEVEL = re.compile(r"\b([ABC][12])\b")
LANGUAGE_NAMED = re.compile(
    r"\b(english|engels|englisch|dutch|nederlands|niederl[aä]ndisch"
    r"|german|duits|deutsch|french|frans|spanish|italian)\b", re.I)
LANGUAGE_KEY = {
    "english": "english", "engels": "english", "englisch": "english",
    "dutch": "dutch", "nederlands": "dutch", "niederlandisch": "dutch",
    "niederländisch": "dutch", "german": "german", "duits": "german",
    "deutsch": "german",
}
FLUENT = re.compile(r"fluen|vloeiend|verhandlungssicher|native|moedertaal", re.I)

DEGREE_SUBJECT = re.compile(
    r"(transport|logistic|logistiek|supply\s*chain|spedition|verkehr)\w*", re.I)
DEGREE_WORD = re.compile(r"bachelor|master|\bhbo\b|\bwo\b|degree|diploma|studium", re.I)
VOCATIONAL = re.compile(r"\bmbo\s*-?\s*[1-4]\b|\bmbo\b|\bhavo\b|\bvmbo\b|ausbildung", re.I)

# A residence or commute condition, which is about where she lives rather than
# about where the job is. The old engine had no way to see one.
RESIDENCE = re.compile(
    r"(already|currently|must)\s+(be\s+)?(based|living|reside|located)"
    r"|must\s+(already\s+)?live"
    r"|(based|living|residing)\s+in\s+the\s+netherlands"
    r"|woonachtig|in\s+het\s+bezit\s+van\s+een\s+nederlands"
    r"|wohnsitz\s+in\s+deutschland", re.I)
COMMUTE = re.compile(
    r"(\d)\s*(?:x|times|days?|dagen|tage)\s*(?:per|a|pro)?\s*week[^.]{0,40}office"
    r"|commut\w+|(\d)\s*(?:days?|dagen)\s*(?:per|a)\s*week\s*(?:in|at|on)\s*(?:the\s*)?"
    r"(?:office|site|location)", re.I)
FULL_TIME = re.compile(r"full.?time|fulltime|vollzeit|voltijd|40\s*(?:hours|uur|stunden)", re.I)


def _sections(description):
    """The advertisement split into unlabelled, mandatory and preferred parts."""
    text = description or ""
    mandatory_at = MANDATORY_HEADINGS.search(text)
    preferred_at = PREFERRED_HEADINGS.search(text)
    # A preferred heading inside the mandatory list ends it, and the other way
    # round, so the two are cut at whichever comes second.
    marks = sorted([m for m in (("mandatory", mandatory_at), ("preferred", preferred_at))
                    if m[1]], key=lambda pair: pair[1].start())
    parts = {"unlabelled": text, "mandatory": "", "preferred": ""}
    if not marks:
        return parts
    parts["unlabelled"] = text[:marks[0][1].start()]
    for index, (name, mark) in enumerate(marks):
        end = marks[index + 1][1].start() if index + 1 < len(marks) else len(text)
        parts[name] = text[mark.end():end]
    return parts


CONTEXT = 90


def _around(block, match):
    """The words either side of a cue, as the requirement's own wording.

    Advertisements reach us flattened: the list markup is gone and the items
    run together. Splitting that back into lines cannot be done safely, because
    an item break looks exactly like the capital in "in the Netherlands" or in
    "degree in Transportation, Logistics". Breaking there cost the subject of
    the degree requirement and the "must be based" clause, so each requirement
    is read from a window around its own cue instead.
    """
    start = max(0, match.start() - CONTEXT)
    end = min(len(block), match.end() + CONTEXT)
    return " ".join(block[start:end].split())


def _judge(block):
    """Every requirement this block states, each read from its own cue."""
    found = []

    def add(kind, what, verdict, level, why, stated):
        found.append({"kind": kind, "what": what, "verdict": verdict,
                      "level": level, "why": why, "stated": stated[:200]})

    for match in LANGUAGE_NAMED.finditer(block):
        name = LANGUAGE_KEY.get(match.group(1).lower())
        if not name:
            continue
        near = _around(block, match)
        level = LEVEL.search(near)
        demanded = level.group(1) if level else ("C1" if FLUENT.search(near) else None)
        got, why = candidate.language(name, demanded)
        # Her level is on file for every language a vacancy is likely to ask
        # for, so falling short of a demanded level is a shortfall we can
        # state, not an absence of evidence. "No evidence" is for a tool her CV
        # does not mention at all.
        verdict = DOES_NOT_MEET if got == candidate.ABSENT else FROM_LEVEL[got]
        add("language", f"{name.title()} {demanded or 'level unspecified'}",
            verdict, got, why, near)

    for key, spellings in list(candidate.SYSTEMS_HELD.items()) + \
            list(candidate.SYSTEMS_ABSENT.items()):
        for spelling in spellings:
            match = re.search(r"(^|[^a-z])" + re.escape(spelling) + r"($|[^a-z])",
                              block, re.I)
            if not match:
                continue
            _, got, why = candidate.system(spelling)
            add("system", key.upper() if len(key) <= 3 else key.replace("_", " ").title(),
                FROM_LEVEL[got], got, why, _around(block, match))
            break

    for match in list(DEGREE_WORD.finditer(block)) + list(VOCATIONAL.finditer(block)):
        near = _around(block, match)
        vocational = bool(VOCATIONAL.search(match.group(0)))
        subject = bool(DEGREE_SUBJECT.search(near)) and not vocational
        got, why = candidate.degree(wants_logistics_subject=subject,
                                    wants_vocational=vocational)
        verdict = DOES_NOT_MEET if (subject and got == candidate.ABSENT) \
            else UNCLEAR if got == candidate.RELATED else FROM_LEVEL[got]
        add("education",
            "Vocational level" if vocational
            else "Degree in a transport subject" if subject else "Degree",
            verdict, got, why, near)

    for match in YEARS.finditer(block):
        near = _around(block, match)
        if not re.search(r"experien|ervaring|erfahrung", near, re.I):
            continue
        got, why = candidate.experience(int(match.group(1)))
        add("experience", f"{match.group(1)} years of experience",
            FROM_LEVEL[got], got, why, near)

    match = RESIDENCE.search(block)
    if match:
        # She is in Istanbul and open to relocation, so a standing residence
        # condition is not met today, and that is a fact about timing rather
        # than a judgement on her.
        add("residence", "Must already be resident in the country",
            DOES_NOT_MEET, candidate.ABSENT,
            "she is in Istanbul and open to relocation, so this is not met at "
            "the date of applying", _around(block, match))

    match = COMMUTE.search(block)
    if match:
        # "commute to Leusden 3 times per week" states the days after the cue,
        # so they are read from the window rather than from the cue's groups.
        near_commute = _around(block, match)
        stated_days = re.search(r"(\d)\s*(?:x|times|days?|dagen|tage)\s*"
                                r"(?:per|a|pro)?\s*(?:week|woche)", near_commute, re.I)
        days = (next((group for group in match.groups() if group), None)
                or (stated_days.group(1) if stated_days else None))
        add("commute", f"Commute to the office{f', {days} days a week' if days else ''}",
            DOES_NOT_MEET, candidate.ABSENT,
            "not feasible from Istanbul; it becomes feasible on relocation",
            _around(block, match))

    match = FULL_TIME.search(block)
    if match:
        add("availability", "Full-time availability", MEETS, candidate.HELD,
            "available immediately and for full-time work", _around(block, match))
    return found


def read(description):
    """Every requirement this advertisement states, mandatory and preferred apart.

    Unlabelled requirements are reported as unlabelled rather than assumed
    mandatory: guessing in either direction would either invent a blocker or
    hide one. A requirement already found in the mandatory list is not repeated
    as an unlabelled one.
    """
    parts = _sections(description)
    out = {"mandatory": [], "preferred": [], "unlabelled": []}
    seen = set()
    for where in ("mandatory", "preferred", "unlabelled"):
        for judged in _judge(parts[where]):
            fingerprint = (judged["kind"], judged["what"])
            if fingerprint in seen:
                continue
            seen.add(fingerprint)
            out[where].append(judged)
    return out


def blockers(found):
    """The mandatory requirements she does not meet today, as plain reasons."""
    return [item for item in found.get("mandatory", [])
            if item["verdict"] == DOES_NOT_MEET]


def gaps(found):
    """Mandatory requirements with no evidence either way."""
    return [item for item in found.get("mandatory", [])
            if item["verdict"] in (NOT_EVIDENCED, UNCLEAR)]
