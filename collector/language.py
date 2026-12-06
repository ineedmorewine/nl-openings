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
    ("dutch_a2", [r"(dutch|nederlands)[^.]{0,30}\ba2\b", r"\ba2\b[^.]{0,30}(dutch|nederlands)"]),
    ("dutch_preferred", [
        r"(dutch|nederlands)[^.]{0,40}(is\s+)?(a\s+)?(plus|\bpre\b|\bpré\b|preferred|advantage|nice\s+to\s+have|bonus)",
        r"(\bpre\b|plus|voordeel)[^.]{0,30}(dutch|nederlands)",
        r"(preferably|bij\s+voorkeur)[^.]{0,30}(dutch|nederlands)",
    ]),
    ("dutch_mandatory", [
        r"(fluent|fluency|vloeiend|excellent|goede?\s+beheersing)[^.]{0,40}(dutch|nederlands)",
        r"(?<!no )(dutch|nederlands)(?![^.]{0,40}\bnot\b[^.]{0,20}\b(required|mandatory|needed|necessary)\b)(?![^.]{0,40}\bniet\b[^.]{0,20}\b(vereist|nodig|verplicht)\b)[^.]{0,40}(is\s+)?(required|mandatory|a\s+must|essential|vereist|noodzakelijk)",
        r"(you|je|jij)\s+(speak|spreekt|beheerst)[^.]{0,25}(dutch|nederlands)",
        r"(dutch|nederlands)\s+and\s+english|nederlands\s+en\s+engels",
        r"communicat\w*[^.]{0,50}\bin\s+(the\s+)?dutch",
        r"(dutch|nederlands)[^.]{0,30}(in\s+)?(woord\s+en\s+geschrift|spoken\s+and\s+written)",
        r"(beheersing\s+van\s+de\s+)?nederlandse\s+taal",
        r"requires?\s+to\s+(speak|write)[^.]{0,25}(dutch|nederlands)",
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
        r"(?<!no )(german|duits)(?![^.]{0,40}\bnot\b[^.]{0,20}\b(required|mandatory|needed|necessary)\b)[^.]{0,40}(is\s+)?(required|mandatory|a\s+must|essential|vereist)",
        r"deutschkenntnisse[^.]{0,30}(erforderlich|vorausgesetzt|zwingend|notwendig)",
        r"(sehr\s+)?gute?\s+deutsch\w*\s+in\s+wort\s+und\s+schrift",
        r"deutsch\s+in\s+wort\s+und\s+schrift",
        r"setzen\s+\w*\s*deutschkenntnisse\s+voraus",
        r"requires?\s+to\s+(speak|write)[^.]{0,25}(german|deutsch)",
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
    "english_enough": "English confirmed, local language not required",
    "dutch_preferred": "Dutch preferred, not required",
    "dutch_b1": "Dutch B1 required, borderline and worth asking about",
    "dutch_mandatory": "Dutch required, level unstated, a risk rather than a proved gap",
    "dutch_high": "Dutch B2 or higher required, a confirmed gap",
    "dutch_a2": "Dutch A2 required",
    "dutch_unclear": "Dutch not mentioned, requirement unclear",
    "german_high": "German B2 or higher required, a confirmed gap",
    "german_a2": "German A2 required",
    "german_b1": "German B1 required, borderline and worth asking about",
    "german_preferred": "German preferred, not required",
    "german_mandatory": "German required, level unstated, a risk rather than a proved gap",
    "german_not_required": "German not required",
    "german_unclear": "German not mentioned, requirement unclear",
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
    "german_unclear": ("German not mentioned, requirement unclear", False),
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


def classify(description, written_in_dutch=False, country="nl"):
    """One canonical language reading for the vacancy's own country.

    This compatibility assessment is the source for both the visible labels
    and the Open to you filter. The advert's language, what it requires, what
    it prefers, and whether the candidate meets it are not interchangeable.
    """
    if not (description or "").strip():
        return {
            "dutch": "dutch_unclear", "dutch_text": MEANING["dutch_unclear"][0],
            "evidence": "", "german": None, "english": None, "gap": False,
            "english_friendly": None, "read": False,
            "local_language": "dutch" if country == "nl" else "german",
            "compatibility": "unreadable", "compatibility_text": COMPATIBILITY["unreadable"],
        }

    fit = compatibility(description, country)
    asked = fit.get("requirements") or {}
    local = asked.get("local_language", "dutch")
    evidence_map = asked.get("evidence") or {}

    def local_state(language_name):
        if asked.get("conflicting"):
            return f"{language_name}_mandatory"
        if asked.get("mandatory"):
            level = asked.get("level_demanded")
            return f"{language_name}_{level.lower()}" if level else f"{language_name}_mandatory"
        if asked.get("explicitly_not_required"):
            return f"{language_name}_not_required"
        if asked.get("preferred"):
            return f"{language_name}_preferred"
        return f"{language_name}_unclear"

    local_state_name = local_state(local)
    local_evidence = (asked.get("mandatory_evidence")
                      or asked.get("preferred_evidence")
                      or asked.get("not_required_evidence") or "")

    # Keep any explicit requirement for the other local language visible too.
    dutch = local_state_name if local == "dutch" else "dutch_unclear"
    german = local_state_name if local == "german" else None
    if local == "dutch" and any(k.startswith("german_") for k in evidence_map):
        german = next(k for k in evidence_map if k.startswith("german_"))
    if local == "german" and any(k.startswith("dutch_") for k in evidence_map):
        dutch = next(k for k in evidence_map if k.startswith("dutch_"))

    english = "english_workplace" if asked.get("english_is_the_workplace_language") else None
    other = "other_language" if asked.get("another_language_required") else None
    gap = fit.get("verdict") == "gap"
    explicitly_open_to_english = (
        not asked.get("mandatory")
        and not asked.get("conflicting")
        and not asked.get("another_language_required")
        and not (asked.get("additional_language") or {}).get("mandatory")
        and (asked.get("explicitly_not_required")
             or asked.get("preferred")
             or asked.get("english_is_the_workplace_language"))
    )
    english_friendly_value = (
        True if explicitly_open_to_english
        else False if (asked.get("mandatory") or (asked.get("additional_language") or {}).get("mandatory") or fit.get("verdict") in ("gap", "borderline"))
        else None
    )

    if local == "dutch":
        dutch_text = {
            "dutch_not_required": MEANING["dutch_not_required"][0],
            "dutch_preferred": MEANING["dutch_preferred"][0],
            "dutch_a2": MEANING["dutch_a2"][0],
            "dutch_b1": MEANING["dutch_b1"][0],
            "dutch_b2": MEANING["dutch_b2"][0],
            "dutch_c1": MEANING["dutch_c1"][0],
            "dutch_mandatory": MEANING["dutch_mandatory"][0],
            "dutch_unclear": MEANING["dutch_unclear"][0],
        }.get(dutch, MEANING["dutch_unclear"][0])
        language_evidence = local_evidence
    else:
        dutch_text = MEANING.get(dutch, (MEANING["dutch_unclear"][0], False))[0]
        language_evidence = local_evidence

    german_evidence = evidence_map.get(german, "") if german else ""
    english_evidence = evidence_map.get("english_workplace", "")
    other_evidence = evidence_map.get("other_language", "")
    additional_signal = asked.get("additional_language") or {}
    additional_key = next(
        (key for key in evidence_map if key.startswith(additional_signal.get("language", "") + "_")),
        None,
    )
    additional_text = (
        MEANING[additional_key][0] if additional_key in MEANING
        else CLASSES.get(additional_key, "") if additional_key else ""
    )

    return {
        "dutch": dutch,
        "dutch_text": dutch_text,
        "evidence": language_evidence,
        "german": german,
        "german_text": MEANING[german][0] if german in MEANING else None,
        "german_evidence": german_evidence,
        "english": english,
        "english_evidence": english_evidence,
        "other": other,
        "other_text": MEANING[other][0] if other in MEANING else None,
        "other_evidence": other_evidence,
        "written_in_dutch": bool(written_in_dutch),
        "gap": gap,
        "english_friendly": english_friendly_value,
        "read": True,
        "local_language": local,
        "compatibility": fit.get("verdict"),
        "compatibility_text": fit.get("why"),
        "requirements": asked,
        "additional_language": additional_signal,
        "additional_language_text": additional_text,
        "additional_language_verdict": fit.get("additional_language_verdict"),
        "ad_language": fit.get("ad_language"),
        "her_levels": fit.get("her_levels", {}),
    }


def classify_level(found):
    """One display class for the country-specific local-language verdict."""
    if not found or not found.get("read"):
        return "unreadable"

    local = found.get("local_language", "nl")
    key = found.get("german") if local == "german" else found.get("dutch")

    if local == "german":
        if key in ("german_b2", "german_c1", "german_c2"):
            return "german_high"
        if key == "german_mandatory":
            return "german_mandatory"
        if key in ("german_a1", "german_a2"):
            return "german_a2"
        if key == "german_b1":
            return "german_b1"
        if key == "german_preferred":
            return "german_preferred"
        if key == "german_not_required":
            return "german_not_required"
        if found.get("english") == "english_workplace":
            return "english_workplace"
        return "german_unclear"

    if key in ("dutch_b2", "dutch_c1"):
        return "dutch_high"
    if key == "dutch_mandatory":
        return "dutch_mandatory"
    if key == "dutch_b1":
        return "dutch_b1"
    if key == "dutch_a2":
        return "dutch_a2"
    if key == "dutch_preferred":
        return "dutch_preferred"
    if key == "dutch_not_required":
        return "english_enough"
    if found.get("english") == "english_workplace":
        return "english_workplace"
    return "dutch_unclear"

def english_friendly(found):
    """Whether the canonical language verdict supports working in English."""
    if not found or not found.get("read"):
        return None
    return found.get("english_friendly")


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
                out[name] = _sentence_around(text, hit.start(), hit.end())
                break
    return out


# How far either side of a match the evidence may reach. Advertisements arrive
# flattened, with the list markup and most of the punctuation stripped, so
# there is frequently no full stop for thousands of characters. Looking for the
# sentence first therefore returned the whole block, cut at 240 characters,
# with the matched words at the very end and a page of benefits in front of
# them. Those windows were the 134 strings the privacy audit refused to publish
# as "verbatim CV quotations" in run 47521922154, and they were advertisement
# text throughout. The window is bounded first, and a sentence boundary is used
# only when one falls inside it.
WINDOW = 85
EVIDENCE_LIMIT = 190


def _sentence_around(text, at, until=None):
    """The words around a match, as the evidence for it."""
    until = at if until is None else until
    left, right = max(0, at - WINDOW), min(len(text), until + WINDOW)
    # A boundary inside the window makes for a tidier quotation. One outside it
    # is not this sentence in any useful sense.
    before = max(text.rfind(".", left, at), text.rfind(";", left, at))
    if before != -1:
        left = before + 1
    after = min([x for x in (text.find(".", until, right),
                             text.find(";", until, right)) if x != -1] or [right])
    return text[left:after].strip()[:EVIDENCE_LIMIT]


def requirements(description, country):
    """Extract requirements for both local and additional European languages."""
    found = _find_every(fold(description or ""), DUTCH_RULES + GERMAN_RULES
                        + ENGLISH_RULES + OTHER_LANGUAGE_RULES)
    local = "dutch" if country == "nl" else "german"
    additional = "german" if local == "dutch" else "dutch"

    def language_signal(name):
        keys = {key: evidence for key, evidence in found.items()
                if key.startswith(name + "_")}
        mandatory_evidence = keys.get(name + "_mandatory", "")
        preferred_evidence = keys.get(name + "_preferred", "")
        not_required_evidence = keys.get(name + "_not_required", "")
        level_names = [f"{name}_{level.lower()}" for level in ("A2", "B1", "B2", "C1")]
        level_keys = [key for key in level_names if key in keys]
        preferred = bool(preferred_evidence)
        explicitly_not_required = bool(not_required_evidence)
        same_statement = bool(mandatory_evidence and not_required_evidence
                              and mandatory_evidence == not_required_evidence)
        mandatory = (bool(mandatory_evidence) and not same_statement) or (
            bool(level_keys) and not preferred and not explicitly_not_required
        )
        if mandatory:
            order = ["A2", "B1", "B2", "C1"]
            levels = [DEMANDED[key] for key in level_keys if key in DEMANDED]
            demanded = max(levels, key=order.index) if levels else ""
            if not demanded and re.search(
                    r"fluen|vloeiend|verhandlungssicher|native|moedertaal",
                    mandatory_evidence, re.I):
                demanded = "C1"
        else:
            demanded = ""
        return {
            "language": name,
            "mandatory": mandatory,
            "preferred": preferred,
            "explicitly_not_required": explicitly_not_required,
            "conflicting": bool(mandatory and explicitly_not_required),
            "level_demanded": demanded,
            "mandatory_evidence": mandatory_evidence,
            "preferred_evidence": preferred_evidence,
            "not_required_evidence": not_required_evidence,
            "found": sorted(keys),
        }

    local_signal = language_signal(local)
    additional_signal = language_signal(additional)
    return {
        **local_signal,
        "local_language": local,
        "additional_language": additional_signal,
        "english_is_the_workplace_language": "english_workplace" in found,
        "another_language_required": "other_language" in found,
        "found": sorted(found),
        "evidence": found,
    }


def compatibility(description, country):
    """Compare every stated local and additional Dutch/German requirement."""
    where = country if country in HER_LEVELS else "nl"
    if not (description or "").strip():
        return {"verdict": "unreadable", "why": COMPATIBILITY["unreadable"],
                "requirements": {}, "ad_language": "unknown"}

    asked = requirements(description, where)
    ad_language = written_in(description)

    def verdict_for(signal, country_code):
        if signal.get("conflicting"):
            return "borderline"
        if signal.get("mandatory"):
            level = signal.get("level_demanded")
            return VERDICTS.get((country_code, level), "gap") if level else "borderline"
        if signal.get("explicitly_not_required") or signal.get("preferred"):
            return "compatible"
        return "not_stated"

    local_verdict = verdict_for(asked, where)
    additional = asked.get("additional_language") or {}
    additional_country = "de" if where == "nl" else "nl"
    additional_verdict = verdict_for(additional, additional_country)

    checks = [local_verdict, additional_verdict]
    if asked.get("another_language_required"):
        checks.append("gap")
    if asked.get("english_is_the_workplace_language") and local_verdict == "not_stated":
        local_verdict = "compatible"
        checks[0] = "compatible"

    if "gap" in checks:
        verdict = "gap"
        why = COMPATIBILITY[verdict]
    elif "borderline" in checks:
        verdict = "borderline"
        why = "one or more required language levels are borderline"
    elif local_verdict == "not_stated":
        # A separate language being optional or met does not prove that the
        # country's own working language is unnecessary.
        verdict = "not_stated"
        why = COMPATIBILITY[verdict]
    else:
        verdict = "compatible"
        why = COMPATIBILITY[verdict]

    return {
        "verdict": verdict,
        "why": why,
        "ad_language": ad_language,
        "requirements": asked,
        "her_levels": HER_LEVELS[where],
        "additional_language_verdict": additional_verdict,
    }
