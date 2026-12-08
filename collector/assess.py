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
import inspect
import json

from . import candidate, language, platform, profile, requirements, roles, scoring, sponsorship
from .text import vacancy_text


def _rules_fingerprint():
    """Digest every input that can change a stored assessment.

    A fingerprint that omits candidate capabilities, requirement parsing or
    language precedence lets old assessments masquerade as current. Include
    the actual rule data rather than relying on a manually bumped version.
    """
    requirement_patterns = {
        name: getattr(requirements, name).pattern
        for name in ("MANDATORY_HEADINGS", "PREFERRED_HEADINGS", "YEARS",
                     "LEVEL", "LANGUAGE_NAMED", "FLUENT", "DEGREE_SUBJECT",
                     "DEGREE_WORD", "VOCATIONAL", "RESIDENCE", "COMMUTE",
                     "FULL_TIME")
    }
    candidate_profile = {
        name: getattr(candidate, name)
        for name in ("MONTHS_OF_EXPERIENCE", "YEARS_OF_EXPERIENCE",
                     "SYSTEMS_HELD", "SYSTEMS_ABSENT", "RELATED_TO", "SCALE",
                     "LANGUAGES", "LANGUAGE_FLOOR", "EDUCATION",
                     "VOCATIONAL_ABOVE", "LIVES_IN", "OPEN_TO_RELOCATION",
                     "AVAILABLE_IMMEDIATELY", "FULL_TIME")
    }
    scoring_rules = {
        name: getattr(scoring, name)
        for name in ("WEIGHTS", "DIRECT_TARGET", "TRANSFERABLE_TARGET",
                     "EMPLOYER_SHARE", "SECTOR_WORD_SHARE", "TIER_FLOOR",
                     "PROVISIONAL_FLOOR", "PROVISIONAL_CEILING",
                     "NO_CORE_CEILING", "TRAINEE_CEILING",
                     "OFF_TARGET_CEILING", "MANAGEMENT_CEILING",
                     "FULL_DESCRIPTION", "PARTIAL_DESCRIPTION", "EXCERPT",
                     "_GERMAN_CORRIDORS")
    }
    profile_rules = {
        name: getattr(profile, name)
        for name in ("RESPONSIBILITIES", "TIERS", "SECTOR_BY_GROUP",
                     "SECTOR_WORDS", "OFF_TARGET_WORDS", "OFF_TARGET_TITLES",
                     "EMPLOYER_BLURB", "MANAGEMENT_TITLE", "DEFAULT_SECTOR", "YEARS_WANTED",
                     "TOO_JUNIOR", "TOO_SENIOR", "STRONGEST_PLACES")
    }
    language_rules = {
        "dutch": language.DUTCH_RULES,
        "german": language.GERMAN_RULES,
        "english": language.ENGLISH_RULES,
        "other": language.OTHER_LANGUAGE_RULES,
        "levels": {f"{name}:{level}": verdict
                   for (name, level), verdict in language.VERDICTS.items()},
        "demanded": language.DEMANDED,
        "classes": language.CLASSES,
        "meanings": language.MEANING,
        "compatibility_text": language.COMPATIBILITY,
        "candidate_levels": language.HER_LEVELS,
    }
    # Data constants are not enough: a parser bug fix can change the verdict
    # without changing its regex list. Include the implementation of every
    # decision function so algorithm changes necessarily invalidate old rows.
    decision_functions = [
        scoring.score_vacancy, scoring.matched_responsibilities,
        scoring._seniority, scoring._systems, scoring._education,
        scoring._sector_score, scoring._location, scoring.duties_only,
        scoring.title_tier,
        language.classify, language.classify_level, language.requirements,
        language.compatibility, language._find, language._find_every,
        language._sentence_around, candidate.language, candidate.system,
        candidate.degree, candidate.experience, requirements.read,
        requirements._sections, requirements._judge, requirements.blockers,
        requirements.gaps, sponsorship.vacancy_status,
        sponsorship.employer_status, sponsorship.worth_applying,
        vacancy_text,
    ]
    implementations = [inspect.getsource(function) for function in decision_functions]
    parts = [profile_rules, scoring_rules, candidate_profile,
             requirement_patterns, language_rules, implementations,
             sponsorship.VACANCY_RULES,
             sorted(sponsorship.EMPLOYER_STATES.items()),
             sorted(sponsorship.VACANCY_STATES.items())]
    blob = json.dumps(parts, sort_keys=True, default=str).encode("utf-8")
    return "r" + hashlib.sha256(blob).hexdigest()[:10]


# Changes with the profile, the scoring or the classifications, so postings
# already on the list are judged again instead of keeping an older answer.
ASSESSMENT_RULES = _rules_fingerprint()


RECOMMENDATIONS = {
    "strong": "Strong opportunity",
    "worth_applying": "Worth applying",
    "clarify_first": "Apply after clarification",
    "low_priority": "Low priority",
    "unsuitable": "Currently unsuitable due to an explicit requirement",
}


def _recommend(score, blockers, gaps, language_fit, permit):
    """What to do about this vacancy, as a step rather than a probability.

    The score says how closely the work matches her experience. It is not the
    chance of being hired, and it must never absorb a residence condition or a
    missing qualification: a vacancy she could do well with a condition she
    cannot meet today is a different thing from a vacancy that does not suit
    her, and one number cannot say which.
    """
    relocation_only = bool(blockers) and all(
        item["kind"] in ("residence", "commute") for item in blockers)
    if blockers and not relocation_only:
        return "unsuitable", ("an explicit requirement is not met: "
                              + "; ".join(item["what"] for item in blockers))
    if language_fit.get("verdict") == "gap":
        return "unsuitable", "the advertisement demands a level of the local language she does not have"
    if permit.get("state") == "refused":
        return "unsuitable", "the advertisement rules out applicants who need sponsorship"
    if relocation_only or gaps:
        reasons = [item["what"] for item in blockers + gaps]
        if score >= 55:
            return "clarify_first", ("a strong professional fit, worth applying once these "
                                     "are clarified: " + "; ".join(reasons))
        return "low_priority", ("the work is only a partial fit and these are unresolved: "
                                + "; ".join(reasons))
    if score >= 70:
        return "strong", "the duties match her experience and nothing stated stands in the way"
    if score >= 55:
        return "worth_applying", "a good professional fit with no stated obstacle"
    return "low_priority", "the duties are only a partial fit"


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
    language_country = where if where in ("nl", "de") else "nl"
    speech = language.classify(description, written_in_dutch=False, country=language_country)
    fit = language.compatibility(description, language_country)
    permit = sponsorship.vacancy_status(description)
    employer = sponsorship.employer_status(company or {}, where)

    # What the vacancy demands, judged against what she has. Separate from the
    # score on purpose: a person can be able to do a job and still fail a
    # residence condition, and one number cannot say both.
    demands = requirements.read(description)
    stopped = requirements.blockers(demands)
    missing = requirements.gaps(demands)
    advice, advice_text = _recommend(match["score"], stopped, missing, fit, permit)

    # What profession this is, from its own title and duties rather than from
    # the employer's trade, and whether it belongs on her radar at all. The
    # score is not that decision: a ceiling of 32 lowered Stryker's HR
    # vacancies and left them on the list.
    # The duties only. An employer's description of its own freight services is
    # not a description of this job: read whole, it filed forklift drivers and
    # facility technicians under freight forwarding.
    duties = scoring.duties_only(description or "")
    found_categories = roles.categories(title, duties)
    status, status_why = roles.classify(
        title, duties, match["core_duties"], found_categories,
        match["read"], match["score"])

    return {
        "rules": ASSESSMENT_RULES,
        "relevance": status,
        "relevance_text": roles.STATUS_TEXT[status],
        "relevance_why": status_why,
        "categories": [{"id": c["id"], "label": c["label"],
                        "from_title": c["from_title"]} for c in found_categories],
        "category_evidence": [{"id": c["id"], "ad": c["ad"]} for c in found_categories],
        "requirements": demands,
        "feasibility": {
            "blockers": [{"what": item["what"], "why": item["why"]} for item in stopped],
            "gaps": [{"what": item["what"], "why": item["why"]} for item in missing],
            "met": sum(1 for item in demands["mandatory"]
                       if item["verdict"] == requirements.MEETS),
            "mandatory_total": len(demands["mandatory"]),
            "relocation_only": bool(stopped) and all(
                item["kind"] in ("residence", "commute") for item in stopped),
        },
        "recommendation": advice,
        "recommendation_text": advice_text,
        # The country the job is in, settled once, so nothing downstream has to
        # guess. 91 German vacancies were published with a Dutch location note
        # because every record was read as Dutch.
        "country": {"nl": "NL", "de": "DE"}.get(where, "UNKNOWN"),
        "country_from": ("the location stated on the vacancy"
                         if where in ("nl", "de")
                         else "no usable location, so the country is not established"),
        "score": match["score"],
        "base_score": match["base_score"],
        "score_adjustments": match["score_adjustments"],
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
            "english_friendly": speech["english_friendly"],
            "local_language": speech["local_language"],
            "requirements_evidence": speech.get("requirements", {}),
            "additional_language": speech.get("additional_language", {}),
            "additional_language_text": speech.get("additional_language_text", ""),
            "additional_language_verdict": speech.get("additional_language_verdict"),
            "ad_language": speech.get("ad_language"),
            "compatibility": speech["compatibility"],
            "compatibility_text": speech["compatibility_text"],
            # The country's own comparison. A German vacancy is judged against
            # German A2 and English C2, never against her Dutch, and the four
            # things this engine keeps apart are reported separately: what the
            # advertisement is written in, what it demands, what it prefers,
            # and whether she could do it.
            "requires": {
                "language": speech.get("requirements", {}).get("local_language", ""),
                "mandatory": speech.get("requirements", {}).get("mandatory", False),
                "preferred": speech.get("requirements", {}).get("preferred", False),
                "level": speech.get("requirements", {}).get("level_demanded", ""),
                "english_workplace": speech.get("requirements", {}).get(
                    "english_is_the_workplace_language", False),
                "conflicting": speech.get("requirements", {}).get("conflicting", False),
                "additional_language": speech.get("requirements", {}).get("additional_language", {}),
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
