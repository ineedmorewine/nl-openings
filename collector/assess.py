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
from . import language, scoring, sponsorship
from .text import vacancy_text

# Raised whenever the profile, the scoring or the classifications change, so
# postings already on the list are judged again under the new rules instead of
# keeping an answer from the old ones.
ASSESSMENT_RULES = 5


def assess(title, description, company):
    """Score and classify one vacancy. Safe to call with no text at all."""
    # The page is not the job: strip the cookie notices and legal furniture
    # before anything is read, or they end up quoted back as evidence.
    description = vacancy_text(description)
    match = scoring.score_vacancy(title, description, company)
    speech = language.classify(description, written_in_dutch=False)
    permit = sponsorship.vacancy_status(description)
    employer = sponsorship.employer_status(company or {})

    return {
        "rules": ASSESSMENT_RULES,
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
