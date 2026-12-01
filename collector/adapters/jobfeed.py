"""Employers that publish their vacancies as a machine-readable feed.

L.I.T. links one from its careers page: a schema.org DataFeed of JobPosting
items, a hundred of them, with the description in each. The collector was
reading that link as a vacancy and publishing "Machine-readable job feed
(JSON)" as a job title.

A feed the employer publishes on purpose is the best source there is. It is
complete, it carries the description without opening a page each time, and
nobody has to guess how the listing is laid out.
"""
import json
import re

from .jsonld import to_job

# How such a feed announces itself, in a link or in its own address.
FEED_URL = re.compile(r"(\.feed\.json|/jobs?\.json|feed\.json|/jobs?\.feed)", re.I)
FEED_LABEL = re.compile(
    r"(machine.readable|machine.leesbare|maschinenlesbar)[^.]{0,30}"
    r"(feed|json)|job.?feed\b|\bdata.?feed\b", re.I)

MAX_ITEMS = 300


def looks_like_a_feed(url, title=""):
    """Whether this link is a vacancy feed rather than a vacancy."""
    return bool(FEED_URL.search(url or "") or FEED_LABEL.search(title or ""))


def _items(payload):
    """Every JobPosting in a feed, whichever shape the feed takes."""
    if isinstance(payload, list):
        for entry in payload:
            yield from _items(entry)
        return
    if not isinstance(payload, dict):
        return
    kind = payload.get("@type") or ""
    if kind == "JobPosting":
        yield payload
        return
    for key in ("dataFeedElement", "itemListElement", "jobPostings", "jobs"):
        for entry in payload.get(key) or []:
            if isinstance(entry, dict) and "item" in entry:
                yield from _items(entry["item"])
            else:
                yield from _items(entry)


def read(net, feed_url):
    """The vacancies in one feed, in the collector's own shape."""
    body = net.get(feed_url).text
    payload = json.loads(body)
    found = []
    for posting in _items(payload):
        job = to_job(posting, feed_url)
        if job.get("title") and job.get("url"):
            found.append(job)
        if len(found) >= MAX_ITEMS:
            break
    return found


def fetch(net, params, strict):
    """Adapter entry point. `params["url"]` is the feed itself."""
    jobs = read(net, params["url"])
    if not jobs:
        raise RuntimeError("the feed carried no job postings")
    return jobs
