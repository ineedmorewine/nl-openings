"""What language a vacancy actually demands, and the sentence that says so.

Judged on its own, never mixed into the professional score: a job she could do
well that asks for Dutch C1 stays on the list, flagged, rather than disappearing.

An advertisement written in English is not evidence that Dutch is unnecessary.
Plenty of Dutch employers advertise in English and still expect Dutch in the
office, so silence is recorded as silence.
"""
import re

from .text import fold

HER_DUTCH = "A2-B1"
HER_GERMAN = "A2"
HER_ENGLISH = "C2"

# In the order they are tested: the most specific statement wins.
DUTCH_RULES = [
    ("dutch_not_required", [
        r"no\s+dutch\s+(is\s+)?(required|needed|necessary)",
        r"dutch\s+is\s+not\s+(required|needed|necessary|mandatory)",
        r"you\s+do\s+not\s+need\s+to\s+speak\s+dutch",
        r"geen\s+nederlands\s+(vereist|nodig)",
        # "Dutch is a plus but not required" contains the word required, which
        # read as a demand for it.
        r"(dutch|nederlands)[^.]{0,40}\bnot\s+(required|mandatory|needed|necessary)",
        r"(dutch|nederlands)[^.]{0,40}\bniet\s+(vereist|nodig|verplicht)",
    ]),
    ("dutch_c1", [r"(dutch|nederlands)[^.]{0,30}\b(c1|c2)\b",
                  r"\b(c1|c2)\b[^.]{0,30}(dutch|nederlands)",
                  r"(near.)?native\s+(level\s+)?dutch", r"moedertaal\s+niveau\s+nederlands"]),
    ("dutch_b2", [r"(dutch|nederlands)[^.]{0,30}\bb2\b", r"\bb2\b[^.]{0,30}(dutch|nederlands)"]),
    ("dutch_b1", [r"(dutch|nederlands)[^.]{0,30}\bb1\b", r"\bb1\b[^.]{0,30}(dutch|nederlands)"]),
    ("dutch_preferred", [
        r"(dutch|nederlands)[^.]{0,40}(is\s+)?(a\s+)?(plus|\bpre\b|\bpré\b|preferred|advantage|nice\s+to\s+have|bonus)",
        r"(\bpre\b|plus|voordeel)[^.]{0,30}(dutch|nederlands)",
        r"(preferably|bij\s+voorkeur)[^.]{0,30}(dutch|nederlands)",
    ]),
    ("dutch_mandatory", [
        r"(fluent|fluency|vloeiend|excellent|goede?\s+beheersing)[^.]{0,40}(dutch|nederlands)",
        r"(dutch|nederlands)[^.]{0,40}(is\s+)?(required|mandatory|a\s+must|essential|vereist|noodzakelijk)",
        r"(you|je|jij)\s+(speak|spreekt|beheerst)[^.]{0,25}(dutch|nederlands)",
        r"(dutch|nederlands)\s+and\s+english|nederlands\s+en\s+engels",
        r"communicat\w*[^.]{0,50}\bin\s+(the\s+)?dutch",
        r"(dutch|nederlands)[^.]{0,30}(in\s+)?(woord\s+en\s+geschrift|spoken\s+and\s+written)",
        r"(beheersing\s+van\s+de\s+)?nederlandse\s+taal",
    ]),
]

# German, read in German as well as in English, because a German vacancy says
# "sehr gute Deutschkenntnisse", never "fluent German". The levels are kept
# apart from the bare requirement: an advertisement that demands German without
# saying how much is a risk, not a proved gap.
GERMAN_RULES = [
    ("german_not_required", [
        r"no\s+german\s+(is\s+)?(required|needed|necessary)",
        r"german\s+is\s+not\s+(required|needed|necessary|mandatory)",
        r"ohne\s+deutschkenntnisse", r"keine\s+deutschkenntnisse\s+(erforderlich|n[oö]tig)",
    ]),
    ("german_c1", [
        r"(german|deutsch\w*)[^.]{0,30}\b(c1|c2)\b", r"\b(c1|c2)\b[^.]{0,30}(german|deutsch\w*)",
        r"(verhandlungssicher\w*|muttersprach\w*)[^.]{0,25}deutsch",
        r"deutsch[^.]{0,25}(verhandlungssicher|muttersprache)",
        r"(near.)?native\s+(level\s+)?german",
    ]),
    ("german_b2", [
        r"(german|deutsch\w*)[^.]{0,30}\bb2\b", r"\bb2\b[^.]{0,30}(german|deutsch\w*)",
        r"sehr\s+gute?\s+deutschkenntnisse", r"fliessend\w*\s+deutsch", r"flie[sß]end\w*\s+deutsch",
        r"(fluent|fluency)[^.]{0,25}german",
    ]),
    ("german_b1", [
        r"(german|deutsch\w*)[^.]{0,30}\bb1\b", r"\bb1\b[^.]{0,30}(german|deutsch\w*)",
        r"gute?\s+deutschkenntnisse",
    ]),
    ("german_a2", [
        r"(german|deutsch\w*)[^.]{0,30}\b(a1|a2)\b", r"\b(a1|a2)\b[^.]{0,30}(german|deutsch\w*)",
        r"grundkenntnisse\w*\s+(in\s+)?deutsch", r"deutsch\w*\s+grundkenntnisse",
        r"basic\s+german",
    ]),
    ("german_preferred", [
        r"(german|duits)[^.]{0,40}(is\s+)?(a\s+)?(plus|\bpre\b|\bpré\b|preferred|advantage|nice\s+to\s+have)",
        r"(preferably|bij\s+voorkeur)[^.]{0,25}(german|duits)",
        r"deutschkenntnisse[^.]{0,30}(von\s+vorteil|w[uü]nschenswert|vorteilhaft)",
        r"(von\s+vorteil|w[uü]nschenswert)[^.]{0,30}deutsch",
    ]),
    ("german_mandatory", [
        r"(fluent|fluency|vloeiend|excellent)[^.]{0,30}(german|duits)",
        r"(german|duits)[^.]{0,40}(is\s+)?(required|mandatory|a\s+must|essential|vereist)",
        r"deutschkenntnisse[^.]{0,30}(erforderlich|vorausgesetzt|zwingend|notwendig)",
        r"(sehr\s+)?gute?\s+deutsch\w*\s+in\s+wort\s+und\s+schrift",
        r"deutsch\s+in\s+wort\s+und\s+schrift",
        r"setzen\s+\w*\s*deutschkenntnisse\s+voraus",
    ]),
]

# What she has, per country, kept here so the comparison is in one place.
HER_LEVELS = {"nl": {"local": "A2-B1", "english": "C2"},
              "de": {"local": "A2", "english": "C2"}}

# The level each finding proves the employer wants.
DEMANDED = {
    "dutch_a2": "A2", "dutch_b1": "B1", "dutch_b2": "B2", "dutch_c1": "C1",
    "german_a2": "A2", "german_b1": "B1", "german_b2": "B2", "german_c1": "C1",
}

# How her level compares with the level demanded. A2 is what she has in
# German, so an A2 demand is met; B1 is the edge of her Dutch and above her
# German, so it is borderline in both rather than a gap.
VERDICTS = {
    ("nl", "A2"): "compatible", ("nl", "B1"): "borderline",
    ("nl", "B2"): "gap", ("nl", "C1"): "gap",
    ("de", "A2"): "compatible", ("de", "B1"): "borderline",
    ("de", "B2"): "gap", ("de", "C1"): "gap",
}

COMPATIBILITY = {
    "compatible": "Within her languages",
    "borderline": "At the edge of her level, worth asking about",
    "gap": "Beyond her level, a confirmed gap",
    "not_stated": "The requirement is not stated, so it is unknown",
    "unreadable": "No description to assess",
}

# A vacancy can be wide open to people from abroad and still shut to her,
# because it wants a language she does not speak.
OTHER_LANGUAGE_RULES = [
    ("other_language", [
        r"(fluent|native|proficient|proficiency|good\s+command|business\s+level|vloeiend)"
        r"[^.]{0,40}\b(chinese|mandarin|cantonese|japanese|korean|arabic|russian|polish|"
        r"spanish|italian|portuguese|hungarian|romanian|czech|chinees|japans|pools|russisch)\b",
        r"\b(chinese|mandarin|japanese|korean|arabic|russian|polish)\s+"
        r"(language\s+)?(skills\s+)?(is\s+|are\s+)?(required|mandatory|a\s+must)",
    ]),
]

ENGLISH_RULES = [
    ("english_workplace", [
        r"(working|business|office|company|corporate)\s+language\s+is\s+english",
        r"english\s+is\s+(our|the)\s+(working|office|company|main)\s+language",
        r"voertaal\s+is\s+engels", r"we\s+(work|communicate)\s+in\s+english",
        r"international\s+(team|environment)[^.]{0,40}english",
    ]),
]

# The eight states a vacancy can be in, in the order of how much they tell us.
# Kept separate on purpose: "Dutch preferred" is not "English is enough", and a
# posting we could not read is not a posting that asked for nothing.
CLASSES = {
    "english_workplace": "English is the working language",
    "english_enough": "English confirmed, Dutch not mandatory",
    "dutch_preferred": "Dutch preferred, not required",
    "dutch_b1": "Dutch B1 required, borderline and worth asking about",
    "dutch_mandatory": "Dutch required, level unstated, a risk rather than a proved gap",
    "dutch_high": "Dutch B2 or higher required, a confirmed gap",
    "dutch_unclear": "Dutch not mentioned, requirement unclear",
    "unreadable": "No description available, cannot assess",
}

# How each outcome reads on the site, and whether it stops her applying.
MEANING = {
    "dutch_not_required": ("English is enough, Dutch not required", False),
    "dutch_preferred": ("Dutch preferred, not required", False),
    "dutch_b1": ("Dutch B1 required", False),
    "dutch_b2": ("Dutch B2 required", True),
    "dutch_c1": ("Dutch C1 or higher required", True),
    "dutch_mandatory": ("Dutch required, level unstated", True),
    "dutch_unclear": ("Dutch not mentioned, requirement unclear", False),
    "german_preferred": ("German preferred", False),
    "german_mandatory": ("German required, level unstated", True),
    "german_not_required": ("German not required", False),
    "german_a2": ("German A2 required", False),
    "german_b1": ("German B1 required", False),
    "german_b2": ("German B2 required", True),
    "german_c1": ("German C1 or higher required", True),
    "dutch_a2": ("Dutch A2 required", False),
    "english_workplace": ("English is the working language", False),
    "other_language": ("Another language required that she does not speak", True),
}


def _find(text, rules):
    for name, patterns in rules:
        for pattern in patterns:
            hit = re.search(pattern, text)
            if hit:
                start = max(0, hit.start() - 70)
                return name, " ".join(text[start:hit.end() + 70].split())
    return None, ""


def classify(description, written_in_dutch=False):
    """What this advertisement asks for, the sentence proving it, and whether it blocks her.

    'gap' is true only where the demand is above her level: Dutch B2 or higher,
    Dutch required without a level, or German required. Dutch B1 is within reach
    of A2 to B1 and is not counted as a gap.
    """
    if not description:
        return {"dutch": "dutch_unclear", "dutch_text": MEANING["dutch_unclear"][0],
                "evidence": "", "german": None, "english": None, "gap": False, "read": False}

    text = fold(description)
    dutch, evidence = _find(text, DUTCH_RULES)
    german, german_evidence = _find(text, GERMAN_RULES)
    other, other_evidence = _find(text, OTHER_LANGUAGE_RULES)
    english, english_evidence = _find(text, ENGLISH_RULES)

    if dutch is None:
        # Written in Dutch and silent about language: the office very probably
        # runs in Dutch, but the advertisement does not say so, so neither do we.
        dutch = "dutch_unclear"
        evidence = ""

    gap = MEANING[dutch][1] or (german == "german_mandatory") or bool(other)
    return {
        "dutch": dutch,
        "dutch_text": MEANING[dutch][0],
        "evidence": evidence,
        "german": german,
        "german_text": MEANING[german][0] if german else None,
        "german_evidence": german_evidence,
        "english": english,
        "english_evidence": english_evidence,
        "other": other,
        "other_text": MEANING[other][0] if other else None,
        "other_evidence": other_evidence,
        "written_in_dutch": bool(written_in_dutch),
        "gap": gap,
        "read": True,
    }


def classify_level(found):
    """Which of the eight states this vacancy is in. Exactly one, always.

    The level is not the same question as whether she can apply. Dutch
    required without a level is a risk: it may mean B1, it may mean native.
    It is recorded as a risk rather than counted as a proved gap.
    """
    if not found or not found.get("read"):
        return "unreadable"
    # German and other languages are not part of this axis: they are recorded
    # in their own fields and shown as their own labels, so folding them in
    # here would report a Chinese requirement as a Dutch one.
    dutch = found["dutch"]
    if dutch in ("dutch_b2", "dutch_c1"):
        return "dutch_high"
    if dutch == "dutch_mandatory":
        return "dutch_mandatory"
    if dutch == "dutch_b1":
        return "dutch_b1"
    if dutch == "dutch_preferred":
        return "dutch_preferred"
    if dutch == "dutch_not_required":
        return "english_enough"
    if found.get("english") == "english_workplace":
        return "english_workplace"
    return "dutch_unclear"


def english_friendly(found):
    """Whether she can work here on English, by what the advertisement says.

    Yes when the workplace runs in English, or Dutch is explicitly unnecessary,
    preferred only, or asked at B1. No when Dutch or German is demanded above
    her level. Silence counts as unknown, not as yes.
    """
    if not found or not found.get("read"):
        return None
    if found.get("gap"):
        return False
    if found.get("english") == "english_workplace":
        return True
    if found["dutch"] in ("dutch_not_required", "dutch_preferred", "dutch_b1"):
        return True
    return None


# ------------------------------------------------- what the advert is written in

_GERMAN_WORDS = [r"\bund\b", r"\bmit\b", r"\bf[uü]r\b", r"\bsie\b", r"\bwir\b",
                 r"\baufgaben\b", r"\bihre\b", r"\bunser\w*\b", r"\bnicht\b",
                 r"\bbei\b", r"\bdurch\b", r"\bkenntnisse\b"]
_DUTCH_WORDS = [r"\ben\b", r"\bvan\b", r"\bvoor\b", r"\bje\b", r"\bwij\b",
                r"\bwerkzaamheden\b", r"\bonze\b", r"\bniet\b", r"\bmet\b"]
_ENGLISH_WORDS = [r"\band\b", r"\bthe\b", r"\byou\b", r"\bwith\b", r"\bfor\b",
                  r"\bour\b", r"\bwill\b", r"\bexperience\b"]


def written_in(description):
    """Which language the advertisement itself is written in.

    This is not the same question as which language the job requires, and
    conflating the two is how a German advertisement came to be recorded as
    written in Dutch. An advertisement in German may well be open to English
    speakers, and one in English may demand fluent German.
    """
    text = fold(description or "")
    if len(text) < 60:
        return "unknown"
    counts = {
        "de": sum(len(re.findall(word, text)) for word in _GERMAN_WORDS),
        "nl": sum(len(re.findall(word, text)) for word in _DUTCH_WORDS),
        "en": sum(len(re.findall(word, text)) for word in _ENGLISH_WORDS),
    }
    ranked = sorted(counts.items(), key=lambda pair: -pair[1])
    best, second = ranked[0], ranked[1]
    if best[1] < 3:
        return "unknown"
    if second[1] and best[1] < second[1] * 1.6:
        return "mixed"
    return best[0]


def _find_every(text, rules):
    """Each rule that matches, with its evidence."""
    out = {}
    for name, patterns in rules:
        for pattern in patterns:
            hit = re.search(pattern, text)
            if hit:
                out[name] = _sentence_around(text, hit.start())
                break
    return out


def _sentence_around(text, at):
    """The sentence a match sits in, as the evidence for it."""
    start = max(text.rfind(".", 0, at), text.rfind(";", 0, at)) + 1
    end = min([x for x in (text.find(".", at), text.find(";", at)) if x != -1]
              or [len(text)])
    return text[start:end].strip()[:240]


def requirements(description, country):
    """What this advertisement actually asks for, language by language.

    Mandatory, preferred and explicitly-not-required statements are separate.
    A preferred CEFR level is not a mandatory level, and contradictory
    statements are reported as a conflict rather than silently treating the
    vacancy as English-friendly.
    """
    found = _find_every(fold(description or ""), DUTCH_RULES + GERMAN_RULES
                        + ENGLISH_RULES + OTHER_LANGUAGE_RULES)
    local = "dutch" if country == "nl" else "german"
    local_keys = {name: evidence for name, evidence in found.items()
                  if name.startswith(local + "_")}
    mandatory_evidence = local_keys.get(local + "_mandatory", "")
    preferred_evidence = local_keys.get(local + "_preferred", "")
    not_required_evidence = local_keys.get(local + "_not_required", "")

    level_names = [f"{local}_{level.lower()}" for level in ("A2", "B1", "B2", "C1")]
    level_keys = [name for name in level_names if name in local_keys]
    preferred = bool(preferred_evidence)
    explicitly_not_required = bool(not_required_evidence)
    declared_mandatory = bool(mandatory_evidence)

    # A level mentioned without "preferred" or "not required" is normally a
    # requirement. A level in a preferred statement remains preferred.
    mandatory = declared_mandatory or (
        bool(level_keys) and not preferred and not explicitly_not_required
    )

    # "Fluent/fluency" is a qualitative proficiency requirement, not an
    # unspecified one. Match requirements.py, which treats fluency as C1.
    if mandatory:
        order = ["A2", "B1", "B2", "C1"]
        levels = [DEMANDED[name] for name in level_keys if name in DEMANDED]
        level_demanded = max(levels, key=order.index) if levels else ""
        if not level_demanded and re.search(
                r"fluen|vloeiend|verhandlungssicher|native|moedertaal",
                mandatory_evidence, re.I):
            level_demanded = "C1"
    else:
        level_demanded = ""

    conflicting = mandatory and explicitly_not_required
    return {
        "local_language": local,
        "mandatory": mandatory,
        "preferred": preferred,
        "explicitly_not_required": explicitly_not_required,
        "conflicting": conflicting,
        "level_demanded": level_demanded,
        "english_is_the_workplace_language": "english_workplace" in found,
        "another_language_required": "other_language" in found,
        "found": sorted(found),
        "evidence": found,
        "mandatory_evidence": mandatory_evidence,
        "preferred_evidence": preferred_evidence,
        "not_required_evidence": not_required_evidence,
    }


def compatibility(description, country):
    """Whether she could do this job, on language alone, in this country.

    A Dutch requirement is compared with Dutch A2-B1 and a German requirement
    with German A2. Mandatory language demands take precedence over an English
    workplace statement or a preferred-language phrase. Silence is unknown.
    """
    where = country if country in HER_LEVELS else "nl"
    if not (description or "").strip():
        return {"verdict": "unreadable", "why": COMPATIBILITY["unreadable"],
                "requirements": {}, "ad_language": "unknown"}

    asked = requirements(description, where)
    ad_language = written_in(description)
    if asked["another_language_required"]:
        verdict = "gap"
        why = COMPATIBILITY[verdict]
    elif asked["conflicting"]:
        verdict = "borderline"
        why = "the advertisement contains conflicting statements about the local language"
    elif asked["mandatory"]:
        if asked["level_demanded"]:
            verdict = VERDICTS.get((where, asked["level_demanded"]), "gap")
            why = COMPATIBILITY[verdict]
        else:
            verdict = "borderline"
            why = "the local language is required but the level is not stated"
    elif asked["explicitly_not_required"] or asked["english_is_the_workplace_language"] or asked["preferred"]:
        verdict = "compatible"
        why = COMPATIBILITY[verdict]
    else:
        verdict = "not_stated"
        why = COMPATIBILITY[verdict]

    return {
        "verdict": verdict,
        "why": why,
        "ad_language": ad_language,
        "requirements": asked,
        "her_levels": HER_LEVELS[where],
    }
