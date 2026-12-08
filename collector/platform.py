"""Which recruitment system a vacancy actually lives on.

Separate from the employer's industry group, which is what the "company types"
selector filters and which says nothing about where she will be filling in the
form. This is read from two pieces of evidence: the adapter that collected the
vacancy, and the hostname of the vacancy's own address.

Nothing is guessed. A hostname that matches no known system is reported as
"other", and a vacancy with no usable address as "unknown", because an
explicit gap is more useful than a confident mistake.
"""
import re
from urllib.parse import urlparse

# Hostnames the systems serve from. These are checked against the vacancy's own
# address, which is the strongest evidence available: a Workday vacancy is on
# myworkdayjobs.com whoever collected it.
BY_HOST = [
    ("workday", "Workday", r"myworkdayjobs\.com|myworkdaysite\.com|workday\.com"),
    ("greenhouse", "Greenhouse", r"greenhouse\.io|grnh\.se"),
    ("smartrecruiters", "SmartRecruiters", r"smartrecruiters\.com"),
    ("successfactors", "SAP SuccessFactors", r"successfactors\.(com|eu)|sapsf\.(com|eu)|jobs\.sap\.com"),
    ("oracle", "Oracle Recruiting", r"oraclecloud\.com|taleo\.net|oracle\.com/.*recruit"),
    ("avature", "Avature", r"avature\.net"),
    ("teamtailor", "Teamtailor", r"teamtailor\.com"),
    ("lever", "Lever", r"lever\.co"),
    ("recruitee", "Recruitee", r"recruitee\.com"),
    ("personio", "Personio", r"personio\.(de|com)|jobs\.personio"),
    ("workable", "Workable", r"workable\.com"),
    ("icims", "iCIMS", r"icims\.com"),
    ("bamboohr", "BambooHR", r"bamboohr\.com"),
    ("phenom", "Phenom", r"phenompeople\.com"),
    ("dvinci", "d.vinci", r"dvinci\.de|dvinci-hr\.com"),
    ("softgarden", "softgarden", r"softgarden\.(de|io)"),
    ("prescreen", "Prescreen", r"prescreen\.io"),
    ("concludis", "concludis", r"concludis\.de"),
    ("rexx", "rexx systems", r"rexx-systems\.com"),
    ("jobvite", "Jobvite", r"jobvite\.com"),
    ("eightfold", "Eightfold", r"eightfold\.ai"),
]

# The adapter that read it, for a system that serves from the employer's own
# domain and cannot be recognised by hostname alone.
BY_ADAPTER = {
    "workday": ("workday", "Workday"),
    "greenhouse": ("greenhouse", "Greenhouse"),
    "smartrecruiters": ("smartrecruiters", "SmartRecruiters"),
    "successfactors": ("successfactors", "SAP SuccessFactors"),
    "rmk": ("successfactors", "SAP SuccessFactors"),
    "oracle": ("oracle", "Oracle Recruiting"),
    "teamtailor": ("teamtailor", "Teamtailor"),
    "lever": ("lever", "Lever"),
    "recruitee": ("recruitee", "Recruitee"),
    "personio": ("personio", "Personio"),
    "workable": ("workable", "Workable"),
    "icims": ("icims", "iCIMS"),
    "bamboohr": ("bamboohr", "BambooHR"),
    "phenom": ("phenom", "Phenom"),
    "amazon": ("amazon", "Amazon Jobs"),
    "careerpage": ("company_site", "Company careers page"),
    "sitemap": ("company_site", "Company careers page"),
    "jsonld": ("company_site", "Company careers page"),
    "jobfeed": ("company_feed", "Company job feed"),
}

UNKNOWN = ("unknown", "Unknown")
OTHER = ("other", "Other or direct site")


def identify(url, adapter=None):
    """The system this vacancy is advertised on, as an id and a label."""
    host = ""
    try:
        host = (urlparse(url or "").hostname or "").lower()
    except ValueError:
        host = ""

    # The address is the better evidence, so it is consulted first.
    for pid, label, pattern in BY_HOST:
        if host and re.search(pattern, host):
            return pid, label

    named = BY_ADAPTER.get((adapter or "").lower())
    if named:
        # An adapter that reads an employer's own pages tells us only that, and
        # only when there is an address to agree with it.
        if named[0] in ("company_site", "company_feed") and not host:
            return UNKNOWN
        return named

    if host:
        return OTHER
    return UNKNOWN
