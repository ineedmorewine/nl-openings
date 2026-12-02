"""What she actually has, as the only thing a requirement may be matched against.

The engine used to read a requirement out of an advertisement and score it as
though finding the word proved she had the skill. The Uber Freight vacancy asks
for SAP; the word SAP is in the collector's systems vocabulary; so the vacancy
collected the full ten systems points, and her CV does not mention SAP anywhere.
That is the difference between "this job needs X" and "she has X", and the two
were the same number.

Nothing here is a quotation from her CV. These are capability labels in the
collector's own vocabulary, which is what keeps them publishable: a public
record may say a vacancy's SAP requirement is "not evidenced" without saying
anything about her. The evidence that justifies each label stays private, in
the project, and is never written into the published files.

Levels, used throughout:

    held        she has it, named in her CV
    related     she has something close enough to transfer, named as such
    absent      nothing in her CV supports it
    unknown     the requirement could not be read well enough to judge
"""

HELD = "held"
RELATED = "related"
ABSENT = "absent"
UNKNOWN = "unknown"

VERDICTS = {
    HELD: "evidenced in her CV",
    RELATED: "related experience, not the same tool",
    ABSENT: "not evidenced in her CV",
    UNKNOWN: "the requirement could not be read",
}

# Total months of logistics work, from the CV's own month-level dates:
# 10/2022 to 08/2023 at Flash, 08/2023 to 04/2024 at OCI, 04/2024 to 10/2026 at
# CEVA. Continuous, so 48 months. Never rounded up, and never attributed to one
# employer.
MONTHS_OF_EXPERIENCE = 48
YEARS_OF_EXPERIENCE = MONTHS_OF_EXPERIENCE / 12

# Systems named in her CV, and what each one can stand in for. A transport
# management system she has used is related experience for another one; it is
# not the same product, and the engine says so rather than claiming it.
SYSTEMS_HELD = {
    "alpega": ["alpega"],
    "transwide": ["transwide"],
    "tms": ["tms", "transport management system", "transportmanagementsystem",
            "transport management"],
    "erp": ["erp"],
    "excel": ["excel", "microsoft office", "ms office", "office 365"],
}

# Systems a vacancy may ask for that she has no evidence of. Naming them keeps
# the engine honest: an unlisted tool is unknown, a listed one is absent.
SYSTEMS_ABSENT = {
    "sap": ["sap", "sap r/3", "sap s/4"],
    "tableau": ["tableau"],
    "power_bi": ["power bi", "powerbi"],
    "google_workspace": ["google workspace", "google suite", "g suite",
                         "google sheets"],
    "wms": ["wms", "warehouse management system"],
    "salesforce": ["salesforce"],
    "oracle": ["oracle"],
}

# A TMS she has used transfers to a TMS requirement, and to nothing else.
RELATED_TO = {
    "wms": ["tms"],
}

# Her languages, as levels on the Council of Europe scale.
LANGUAGES = {"turkish": "native", "english": "C2", "german": "A2", "dutch": "B1"}
# Dutch is A2 to B1. The lower bound is what a requirement is judged against,
# so a B1 demand is borderline rather than met.
LANGUAGE_FLOOR = {"dutch": "A2"}
SCALE = ["A1", "A2", "B1", "B2", "C1", "C2", "native"]

# Her degree. A four-year BSc, and not in a transport subject: a vacancy asking
# for a logistics degree is not satisfied by it, and one asking for any degree
# is. Both answers come from the same two facts.
EDUCATION = {
    "level": "bachelor",
    "years": 4,
    "field": "molecular biology and genetics",
    "logistics_subject": False,
}
# Where a degree sits against the Dutch and German vocational levels a vacancy
# may ask for. A bachelor's degree is above MBO-4, but equivalence of a foreign
# degree is an assessment, not something this engine may assert.
VOCATIONAL_ABOVE = ("mbo", "mbo-4", "mbo 4", "havo", "vmbo", "ausbildung")

# Where she lives, and what that means for a vacancy's own conditions.
LIVES_IN = "TR"
OPEN_TO_RELOCATION = True
AVAILABLE_IMMEDIATELY = True
FULL_TIME = True


def _rank(level):
    return SCALE.index(level) if level in SCALE else -1


def language(name, demanded):
    """Her level against a demanded one, as a verdict and a sentence."""
    name = (name or "").lower()
    has = LANGUAGE_FLOOR.get(name, LANGUAGES.get(name))
    if not has:
        return UNKNOWN, f"no level on file for {name}"
    if not demanded or demanded not in SCALE:
        return UNKNOWN, f"{name} is asked for without a level"
    if _rank(has) >= _rank(demanded):
        return HELD, f"{name} {has} against {demanded} asked for"
    if _rank(has) == _rank(demanded) - 1:
        return RELATED, f"{name} {has} against {demanded} asked for, one level short"
    return ABSENT, f"{name} {has} against {demanded} asked for"


def system(named):
    """Her position on one named system, by the labels above and nothing else."""
    text = (named or "").lower()
    for key, spellings in SYSTEMS_HELD.items():
        if any(spelling in text for spelling in spellings):
            return key, HELD, f"{key} is named in her CV"
    for key, spellings in SYSTEMS_ABSENT.items():
        if any(spelling in text for spelling in spellings):
            for stands_in in RELATED_TO.get(key, []):
                if stands_in in SYSTEMS_HELD:
                    return key, RELATED, (f"no {key} in her CV; her {stands_in} "
                                          "experience is the nearest thing")
            return key, ABSENT, f"{key} is not named in her CV"
    return None, UNKNOWN, "no system recognised in the requirement"


def degree(wants_logistics_subject=False, wants_vocational=False):
    """Her education against what a vacancy asks for."""
    if wants_logistics_subject:
        return ABSENT, ("a four-year BSc, but in molecular biology and genetics, "
                        "not a transport subject")
    if wants_vocational:
        # Higher than the level asked for, but a foreign degree's equivalence is
        # assessed by an authority, not asserted here.
        return RELATED, ("a four-year BSc, above the vocational level asked for; "
                         "equivalence of a foreign degree needs assessment")
    return HELD, "a four-year BSc"


def experience(years_wanted):
    """Her years against a demanded number."""
    if years_wanted is None:
        return UNKNOWN, "no number of years is stated"
    if years_wanted <= YEARS_OF_EXPERIENCE:
        return HELD, f"{years_wanted:g} years asked for, {YEARS_OF_EXPERIENCE:g} on file"
    if years_wanted <= YEARS_OF_EXPERIENCE + 1:
        return RELATED, (f"{years_wanted:g} years asked for against "
                         f"{YEARS_OF_EXPERIENCE:g} on file")
    return ABSENT, (f"{years_wanted:g} years asked for, well above "
                    f"{YEARS_OF_EXPERIENCE:g} on file")
