"""Vacancies she submits by hand, assessed by the same engine as the rest.

Most of the large job boards will not let us read their vacancies. When she
finds one there herself, this is how it reaches her list: she opens an issue
on the repository with the address and the text she can see on the page, and
the assessment runs here, on text she supplied. Nothing is fetched from the
platform, so a restricted source is never collected through the back door.

The scoring, the language reading and the work-authorisation reading are the
same functions the collection uses. There is no second engine to drift.
"""
import re

from .assess import ASSESSMENT_RULES, assess

# The issue form writes one heading per answer. GitHub renders them exactly
# like this, so the parser looks for the headings rather than guessing.
FIELD = re.compile(r"^###\s+(?P<label>.+?)\s*$", re.M)

LABELS = {
    "vacancy url": "url",
    "employer": "company",
    "job title": "title",
    "location": "location",
    "country": "country",
    "job description": "description",
}

EMPTY = {"_no response_", "_No response_", "", "none"}


def read_issue(body):
    """Pull the answers out of an issue written with the vacancy form."""
    answers, marks = {}, list(FIELD.finditer(body or ""))
    for index, mark in enumerate(marks):
        end = marks[index + 1].start() if index + 1 < len(marks) else len(body)
        label = mark.group("label").strip().lower()
        value = body[mark.end():end].strip()
        if label in LABELS and value.strip() not in EMPTY:
            answers[LABELS[label]] = value
    return answers


def country_of(answers):
    """Netherlands unless she says otherwise, since that is the main search."""
    said = (answers.get("country") or "").strip().lower()
    if said.startswith("de") or "german" in said or "duits" in said:
        return "DE"
    return "NL"


def vacancy_id(url, title):
    """Stable enough that submitting the same posting twice does not duplicate."""
    cleaned = re.sub(r"[?#].*$", "", (url or "").strip()).rstrip("/")
    return f"manual:{cleaned or (title or '').strip().lower()}"


def build(answers, issue_number, today):
    """One vacancy record, in the same shape as a collected one.

    It carries where it came from, because a vacancy she typed in and one read
    from an employer's careers page do not deserve equal trust, and the page
    should be able to say which is which.
    """
    if not (answers.get("title") and answers.get("description")):
        return None
    country = country_of(answers)
    company = {"id": "manual", "name": answers.get("company") or "",
               "country": country, "group": "forwarders"}
    result = assess(answers["title"], answers["description"], company)
    return {
        "id": vacancy_id(answers.get("url"), answers["title"]),
        "company_id": "manual",
        "company": answers.get("company") or "",
        "country": country,
        "title": answers["title"].strip(),
        "url": (answers.get("url") or "").strip(),
        "location": (answers.get("location") or "").strip(),
        "first_seen": today,
        "last_seen": today,
        "submitted_by_hand": True,
        "issue": issue_number,
        "match": result["match"] if "match" in result else result,
        "rules": ASSESSMENT_RULES,
    }


def merge(collected, by_hand):
    """Hand-submitted vacancies alongside collected ones, without duplicates.

    A posting she submitted that the collection later finds on the employer's
    own careers page is the same job. The collected one wins, because it came
    from the employer rather than from a copy on a job board.
    """
    def key(job):
        url = re.sub(r"[?#].*$", "", (job.get("url") or "").rstrip("/")).lower()
        if url:
            return url
        return f"{(job.get('company') or '').lower()}|{(job.get('title') or '').lower()}"

    seen = {key(job) for job in collected}
    extra = [job for job in by_hand if key(job) not in seen]
    return collected + extra
