"""Vacancies she submits by hand, assessed by the same engine as the rest.

Most of the large job boards will not let us read their vacancies. When she
finds one there herself, this is how it reaches her list: she files the
address and the text she can see on the page, and the assessment runs here,
on text she supplied. Nothing is fetched from the platform, so a restricted
source is never collected through the back door.

Where she files it matters. This repository is public, so its issue tracker
is public, and a submission there would publish which vacancies she is
pursuing, when, and in what order, to anyone who looked. The inbox is
therefore a separate private repository, named in the INBOX_REPO secret and
read with a token that has access to it. With no secret set there is no
manual import: an absent inbox is not a reason to fall back to the public
one, and `inbox()` refuses the repository it is running in.

The scoring, the language reading and the work-authorisation reading are the
same functions the collection uses. There is no second engine to drift.
"""
import json
import os
import re
import urllib.request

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


class InboxRefused(Exception):
    """The configured inbox is not one we are willing to read from."""


def inbox(environ=None, this_repo=None):
    """The private inbox to read, or None when none is configured.

    Refuses the public repository itself, however it is spelled, because the
    whole point of a separate inbox is that the submissions are not published.
    """
    environ = environ if environ is not None else os.environ
    named = (environ.get("INBOX_REPO") or "").strip()
    if not named:
        return None
    here = (this_repo if this_repo is not None
            else environ.get("GITHUB_REPOSITORY") or "").strip()
    if here and named.lower() == here.lower():
        raise InboxRefused(
            "INBOX_REPO names the public repository, where submissions would "
            "be published; point it at a private repository instead")
    return named


def submissions(environ=None, opener=None):
    """Every open submission in the private inbox, oldest first.

    An unreachable or unconfigured inbox yields nothing rather than failing
    the collection: the manual route is an addition to it, never a condition.
    """
    environ = environ if environ is not None else os.environ
    where = inbox(environ)
    token = (environ.get("INBOX_TOKEN") or "").strip()
    if not where or not token:
        return []
    request = urllib.request.Request(
        f"https://api.github.com/repos/{where}/issues?state=open&per_page=100",
        headers={"Authorization": f"Bearer {token}",
                 "Accept": "application/vnd.github+json",
                 "User-Agent": "nl-openings"})
    read = opener or urllib.request.urlopen
    with read(request, timeout=30) as answer:
        payload = json.loads(answer.read().decode("utf-8"))
    return [(item.get("number"), item.get("body") or "")
            for item in payload if not item.get("pull_request")]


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
    # The country she stated, so a German submission is read against German
    # and a Dutch one against Dutch. Without this every hand-submitted vacancy
    # was judged by Dutch rules and given a Dutch work-authorisation reading.
    result = assess(answers["title"], answers["description"], company, country)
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
