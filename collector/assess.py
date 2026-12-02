"""One judgement per vacancy, drawn while its text is in hand.

Three separate verdicts travel together but never contaminate each other: how
well the work fits, what language it demands, and what it says about hiring
someone from outside the EU. A vacancy she could do well keeps its score when
it asks for Dutch C1; it is simply flagged.

The advertisement itself is not kept. A thousand postings of full text would be
a file too large to send to a browser, and the useful part is small: the score,
the matched responsibilities with the sentence that matched, and the language
and sponsorship evidence.
"""
import hashlib
import json

from . import language, profile, scoring, sponsorship
from .text import vacancy_text


def _rules_fingerprint():
    """A short digest of everything a verdict depends on.

    This used to be a number raised by hand, and the hand forgot. The staffing
    correction shipped with the number unchanged, so every stored verdict
    counted as current and nothing was recalculated: DSV's Personeelsplanner
    stayed at 80 through a full collection. A digest cannot be forgotten.
    """
    parts = [
        [[item["id"], item["core"], item["weight"], item["patterns"]]
         for item in profile.RESPONSIBILITIES],
        profile.OFF_TARGET_WORDS, profile.EMPLOYER_BLURB, profile.MANAGEMENT_TITLE,
        sorted(profile.SECTOR_BY_GROUP.items()), profile.MONTHS_OF_EXPERIENCE,
        sorted(scoring.WEIGHTS.items()), sorted(scoring.TIER_FLOOR.items()),
        [language.DUTCH_RULES, language.OTHER_LANGUAGE_RULES, language.ENGLISH_RULES],
    ]
    blob = json.dumps(parts, sort_keys=True, default=str).encode("utf-8")
    return "r" + hashlib.sha256(blob).hexdigest()[:10]


# Changes with the profile, the scoring or the classifications, so postings
# already on the list are judged again instead of keeping an older answer.
ASSESSMENT_RULES = _rules_fingerprint()


def assess(title, description, company, country=None):
    """Score and classify one vacancy. Safe to call with no text at all.

    `country` is where the job is, read from the vacancy's own location. The
    immigration reading follows it rather than the employer's entry, because a
    Dutch vacancy carried on an employer's German careers portal is still a
    Dutch vacancy and still answerable by the IND register.
    """
    # The page is not the job: strip the cookie notices and legal furniture
    # before anything is read, or they end up quoted back as evidence.
    description = vacancy_text(description)
    # Where the job is, as a country code the whole record can rely on.
    where = (country or "").lower()
    if where not in ("nl", "de"):
        where = "unknown" if where in ("", "unknown", "foreign") else where
    match = scoring.score_vacancy(title, description, company,
                                  where if where in ("nl", "de") else "unknown")
    speech = language.classify(description, written_in_dutch=False)
    fit = language.compatibility(description, where if where in ("nl", "de") else "nl")
    permit = sponsorship.vacancy_status(description)
    employer = sponsorship.employer_status(company or {}, country)

    return {
        "rules": ASSESSMENT_RULES,
        # The country the job is in, settled once, so nothing downstream has to
        # guess. 91 German vacancies were published with a Dutch location note
        # because every record was read as Dutch.
        "country": {"nl": "NL", "de": "DE"}.get(where, "UNKNOWN"),
        "country_from": ("the location stated on the vacancy"
                         if where in ("nl", "de")
                         else "no usable location, so the country is not established"),
        "score": match["score"],
        "tier": match["tier"],
        "parts": match["parts"],
        "responsibilities": match["responsibilities"],
        "seniority_note": match["seniority_note"],
        "location_note": match["location_note"],
        "off_target": match["off_target"],
        "read": match["read"],
        "confidence": match["confidence"],
        "core_duties": match["core_duties"],
        "no_core_duty": match["no_core_duty"],
        "confidence_text": match["confidence_text"],
        "provisional": match["provisional"],
        "employer_group": match["employer_group"],
        "language": {
            # Whether we could judge at all. "Dutch not mentioned" in an
            # advertisement we read is a finding; the same words about a
            # posting we never opened are an absence of evidence.
            "read": speech["read"],
            "level": language.classify_level(speech),
            "level_text": language.CLASSES[language.classify_level(speech)],
            "dutch": speech["dutch"],
            "text": speech["dutch_text"],
            "evidence": speech["evidence"],
            "german": speech.get("german"),
            "german_text": speech.get("german_text"),
            "english": speech.get("english"),
            "other": speech.get("other"),
            "other_text": speech.get("other_text"),
            "other_evidence": speech.get("other_evidence"),
            "gap": speech["gap"],
            "english_friendly": language.english_friendly(speech),
            # The country's own comparison. A German vacancy is judged against
            # German A2 and English C2, never against her Dutch, and the four
            # things this engine keeps apart are reported separately: what the
            # advertisement is written in, what it demands, what it prefers,
            # and whether she could do it.
            "ad_language": fit["ad_language"],
            "compatibility": fit["verdict"],
            "compatibility_text": fit["why"],
            "requires": {
                "language": fit.get("requirements", {}).get("local_language", ""),
                "mandatory": fit.get("requirements", {}).get("mandatory", False),
                "preferred": fit.get("requirements", {}).get("preferred", False),
                "level": fit.get("requirements", {}).get("level_demanded", ""),
                "english_workplace": fit.get("requirements", {}).get(
                    "english_is_the_workplace_language", False),
            },
            "her_levels": fit.get("her_levels", {}),
        },
        "sponsor": {
            "vacancy": permit["state"],
            "vacancy_text": permit["text"],
            "evidence": permit["evidence"],
            "employer": employer["state"],
            "employer_text": employer["text"],
            "entity": employer["entity"],
            "entities": employer.get("entities") or [],
            "brand": employer.get("brand"),
            "worth_applying": sponsorship.worth_applying(permit["state"], employer["state"]),
        },
    }
