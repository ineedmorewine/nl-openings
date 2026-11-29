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
    ]),
    ("dutch_c1", [r"(dutch|nederlands)[^.]{0,30}\b(c1|c2)\b",
                  r"\b(c1|c2)\b[^.]{0,30}(dutch|nederlands)",
                  r"(near.)?native\s+(level\s+)?dutch", r"moedertaal\s+niveau\s+nederlands"]),
    ("dutch_b2", [r"(dutch|nederlands)[^.]{0,30}\bb2\b", r"\bb2\b[^.]{0,30}(dutch|nederlands)"]),
    ("dutch_b1", [r"(dutch|nederlands)[^.]{0,30}\bb1\b", r"\bb1\b[^.]{0,30}(dutch|nederlands)"]),
    ("dutch_preferred", [
        r"(dutch|nederlands)[^.]{0,40}(is\s+)?(a\s+)?(plus|pre|pré|preferred|advantage|nice\s+to\s+have|bonus)",
        r"(pre|plus|voordeel)[^.]{0,30}(dutch|nederlands)",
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

GERMAN_RULES = [
    ("german_preferred", [
        r"(german|duits)[^.]{0,40}(is\s+)?(a\s+)?(plus|pre|pré|preferred|advantage|nice\s+to\s+have)",
        r"(preferably|bij\s+voorkeur)[^.]{0,25}(german|duits)",
    ]),
    ("german_mandatory", [
        r"(fluent|fluency|vloeiend|excellent)[^.]{0,30}(german|duits)",
        r"(german|duits)[^.]{0,40}(is\s+)?(required|mandatory|a\s+must|essential|vereist)",
        r"(german|duits)[^.]{0,30}\b(b2|c1|c2)\b",
    ]),
]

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
    "german_mandatory": ("German required", True),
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
