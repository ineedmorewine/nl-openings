"""Daily collection run.

Usage:
  python -m collector.run                 # all companies
  python -m collector.run --only dsv      # one company, everything else carried over

Writes docs/data/jobs.json, docs/data/sources.json and docs/data/discovery.json.
A company whose site cannot be read today keeps its previous jobs, so a bad day
never wipes the list or makes old jobs look new tomorrow.
"""
import argparse
import re
import json
import os
import signal
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from .adapters import ADAPTERS, careerpage
from . import audit, directory, expatboard, language, manual, searches
from .sponsorship import EMPLOYER_STATES
from .discovery import career_links, detect_source, discover, find_domain, homepages
from .render import BrowserUnavailable, PageRenderer
from .assess import ASSESSMENT_RULES, assess
from .filters import is_suitable
from .scoring import title_tier
from .net import Net
from .text import (dutch_required, international_labels, keep_location,
                   location_status, written_in_dutch, canonical_url)

ROOT = Path(__file__).resolve().parent.parent
COMPANIES_FILE = ROOT / "config" / "companies.json"
DATA_DIR = ROOT / "docs" / "data"
JOBS_FILE = DATA_DIR / "jobs.json"
SOURCES_FILE = DATA_DIR / "sources.json"
DISCOVERY_FILE = DATA_DIR / "discovery.json"
FILTERS_FILE = DATA_DIR / "filters.json"
BOARD_FILE = DATA_DIR / "board_jobs.json"
DIRECTORY_FILE = DATA_DIR / "directory.json"
# The text of each advertisement, kept outside docs/ so the site never
# downloads it. Without it a change to the scoring rules can only reach a
# vacancy when its posting happens to be opened again, and the reading budget
# means most never are: 443 of 1591 vacancies were still carrying the verdicts
# of three rule versions ago.
DESCRIPTIONS_FILE = ROOT / "data" / "descriptions.json"
BOARDS_FILE = ROOT / "config" / "boards.json"
SEARCHES_FILE = DATA_DIR / "searches.json"
AUDIT_FILE = DATA_DIR / "privacy_audit.json"
MANUAL_FILE = ROOT / "data" / "manual.json"
# Written after every company, so that work already done survives the process
# being killed. Three collections were lost whole because everything was held
# in memory until the end and one company never returned.
PARTIAL_FILE = ROOT / "data" / "partial.json"
KEPT_DESCRIPTION = 4000
BOARD_SECONDS = 300
# No single employer may hold the run. A collection spent three hours on 107
# companies and was still reading when it was stopped, because the time budget
# was only consulted between companies and one of them never came back.
COMPANY_SECONDS = 8 * 60


def _out_of_time(signum, frame):
    raise TimeoutError("the board took too long")

MAX_DESCRIPTIONS_PER_SOURCE = 150
MAX_LINK_DESCRIPTIONS = 200
# Rendering is slow, so it is reserved for companies that would otherwise be
# reported as unreadable, and capped for the run as a whole.
RENDER_PAGE_BUDGET = 500
RENDER_PAGES_PER_COMPANY = 3
# Extra pages allowed when a rendered page points at the real careers page.
RENDER_FOLLOWED_PAGES = 3
# Well inside the job's own limit. A run that is killed saves nothing at all,
# and the companies it did not reach go first in the next run anyway.
TIME_BUDGET_SECONDS = 150 * 60


def load_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save_json(path, data):
    """Write one data file, creating its folder if it is not there yet.

    A new output file was added in a folder that git does not track, because
    git does not track empty folders. The collection ran for two and a half
    hours, read every company, and then threw the whole result away on the
    first write. No output should be lost to a missing folder.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def is_strict(company, careers_page=None):
    """Whether a job must name a Dutch place before we believe it is in the Netherlands.

    A careers site on a .nl address lists Dutch vacancies, whatever the parent
    company's own address is. Barsan's site is barsan.nl while the group is
    barsan.com, and judging by the group address alone threw away its open
    Senior Transport Planner.
    """
    if company.get("scope"):
        return company["scope"] != "nl"
    # The employer's own national site, whichever country it is watched for.
    # Noerpel advertises in Nersingen and Dettingen, which no city list will
    # ever hold, and on noerpel.de those are plainly German vacancies.
    home = ".de" if company.get("country") == "DE" else ".nl"
    for address in (careers_page, company.get("careers_url"), company.get("domain")):
        if address and urlparse(address if "//" in address else f"//{address}").netloc.endswith(home):
            return False
    return True


def make_job_id(company_id, raw):
    return f"{company_id}:{raw.get('ext_id') or raw.get('url')}"


# Raised whenever the reading rules change, so postings already on the list are
# read again with the new rules instead of keeping an answer from the old ones.
LABEL_RULES = 3


def language_labels(text):
    if not text:
        return None
    return {"rules": LABEL_RULES,
            "dutch_required": dutch_required(text), "written_in_dutch": written_in_dutch(text),
            **(international_labels(text) or {})}


def describe_the_likely_ones_first(raw_jobs, filters, extra):
    """Order a company's postings so the budget is spent where it matters.

    Opening a posting costs a page, and there is a limit per company. Action
    advertises six hundred shop and warehouse jobs, which used the whole
    allowance before a single relevant vacancy was reached: 450 of the 515
    postings judged on their title alone were Action's. Postings whose title
    names her work are opened first, then the rest.
    """
    def rank(raw):
        title = (raw.get("title") or "").strip()
        tier = title_tier(title) or 9
        return (tier, 0 if is_suitable(title, filters, extra) else 1, title)

    return sorted(raw_jobs, key=rank)


def labels_are_current(labels):
    """Whether a label set an earlier run saved was read with today's questions.

    When a new question is added, such as whether the ad mentions a work permit,
    the postings already in the list were never asked it. Rather than leave them
    blank for as long as they stay open, they are read once more.
    """
    return isinstance(labels, dict) and labels.get("rules") == LABEL_RULES


def careers_link(company, discovery_cache):
    """A page the person can open themselves when we cannot read the company.

    Prefers a careers page discovery actually reached, then anything configured,
    then the company website. Both spellings of the front page count as the
    front page, otherwise "https://www.x.com/" is mistaken for a careers page.
    """
    if company.get("careers_url"):
        return company["careers_url"]
    pages = (discovery_cache.get(company["id"]) or {}).get("checked_pages") or []
    fronts = set(homepages(company.get("domain")))
    for page in pages:
        if page not in fronts:
            return page
    return next(iter(sorted(fronts)), None)


# A recruitment system's own result page is where its jobs are listed; its brand
# landing page usually holds none. Try both when reading a site as plain links.
SEARCH_PATHS = ["/search/", "/search", "/search-results", "/jobs", "/go/"]


def second_opinion_pages(company, discovery_cache, source):
    """Pages worth reading as plain links, best first, without repeats."""
    candidates = []
    base = (source or {}).get("base_url")
    if base:
        candidates.extend(base.rstrip("/") + path for path in SEARCH_PATHS)
    candidates.append(careers_link(company, discovery_cache))
    for page in (discovery_cache.get(company["id"]) or {}).get("checked_pages") or []:
        candidates.append(page)
    seen, pages = set(), []
    for url in candidates:
        if url and url not in seen:
            seen.add(url)
            pages.append(url)
    def careers_first(url):
        return 0 if re.search(r"(vacature|vacancy|career|job|werken)", url, re.I) else 1

    return sorted(pages, key=careers_first)[:12]


def second_opinion(net, company, discovery_cache, source=None):
    """Read the company's careers pages as plain links. None if nothing is found."""
    pages = second_opinion_pages(company, discovery_cache, source)
    if not pages:
        return None
    params = {"urls": pages}
    try:
        jobs = careerpage.fetch(net, params, is_strict(company, pages[0]))
    except Exception:
        return None
    return {"jobs": jobs, "params": params} if jobs else None


def _by_country(jobs):
    """How many of these vacancies are in each country, from the vacancies."""
    counts = {}
    for job in jobs:
        where = ((job.get("match") or {}).get("country")) or "UNKNOWN"
        counts[where] = counts.get(where, 0) + 1
    return counts


def descriptions_work(entry, before, adapter=None):
    """Whether reading this employer's advertisements actually yields text.

    An adapter having a describe step is an intention. What belongs in the
    directory is the outcome, carried over from the last run that tried.
    An adapter with no describe step at all cannot yield text, whatever an
    earlier run recorded: DP World kept reporting readable descriptions from
    a step that had since been removed as unworkable.
    """
    if adapter is not None and not hasattr(adapter, "describe"):
        return False
    if entry.get("descriptions_attempted"):
        return bool(entry.get("descriptions_read"))
    return bool(before.get("reads_descriptions"))


def least_recently_checked_first(companies, previous_sources):
    """Order the run so the same companies are not always the ones left out.

    A run can end before the list does. In a fixed order that means the tail is
    skipped every time, and those companies are never looked at again, however
    many runs go by: forty of them had not been touched since the morning.
    Starting with whoever waited longest gives every company its turn.
    """
    def waited_longest(company):
        before = previous_sources.get(company["id"]) or {}
        return (before.get("checked_at") or "", company["id"])

    return sorted(companies, key=waited_longest)


def rendering_order(company, discovery_cache, source=None):
    """Pages worth opening in a browser, best first.

    Different from reading a page as plain text. The addresses that look most
    like careers pages are usually the guessed ones that returned 404, and
    rendering a 404 teaches nothing. The front page is the one page we know
    answers, and when it is built in the browser it is also the page holding
    the careers link we could not see.

    Only addresses that answered when read as text are offered. Rendering a
    guessed address that returned 404 spends the browser budget to learn
    nothing, and it was spending so much of it that forty companies got no
    browser attempt at all.
    """
    cached = discovery_cache.get(company["id"]) or {}
    reached = cached.get("reached_pages")
    if reached is None:
        # An older cache entry does not record this; fall back to the old order.
        reached = second_opinion_pages(company, discovery_cache, source)
    pages, seen = [], set()
    for url in homepages(company.get("domain"))[:1] + list(reached):
        # One page, not two: a site answers on both www and the bare name, and
        # rendering each twice spent half the browser budget on a copy.
        key = url.replace("://www.", "://").rstrip("/") if url else url
        if url and key not in seen:
            seen.add(key)
            pages.append(url)
    return pages


def rendered_second_opinion(renderer, company, discovery_cache, source=None):
    """Last resort: open the careers pages in a browser and read what appears.

    A page that builds its vacancy list after loading is empty when downloaded,
    so nothing above can see it. Returns None when a browser is unavailable,
    the budget is spent, or the rendered pages still list nothing.
    """
    if renderer is None:
        return None
    if renderer.exhausted:
        return {"jobs": [], "params": {}, "report": f"skipped: {renderer.last_error or 'budget spent'}"}
    jobs, seen, pages, trouble, samples, opened = [], set(), 0, None, [], []
    queue = rendering_order(company, discovery_cache, source)[:RENDER_PAGES_PER_COMPANY]
    followed = 0
    for url in queue:
        try:
            markup = renderer.render(url)
            pages += 1
            # Which addresses were actually opened, so a company that comes back
            # empty can be told apart from one the browser never reached.
            opened.append(url)
        except BrowserUnavailable as error:
            return {"jobs": [], "params": {}, "report": f"no browser: {error}"}
        except Exception as error:
            trouble = f"{type(error).__name__}: {str(error)[:90]}"
            continue
        # The page we could not read may simply have loaded its recruitment
        # system in the browser. If it did, say which one: the proper reader
        # gives locations and dates that scraped links never do.
        rendered_source, _ = detect_source(markup, url)
        if rendered_source and rendered_source["type"] not in ("jsonld", "careerpage"):
            return {"jobs": [], "params": {}, "source": rendered_source,
                    "report": f"rendered {pages} page(s), found a {rendered_source['type']} site"}

        found = careerpage.find_posting_links(markup, url)
        if not found:
            found = careerpage.find_posting_headings(markup, url)
        if not found:
            if not samples:
                # Keep a few of the links the page did offer, so a page that
                # lists no vacancy can be told from one we misread.
                samples = careerpage.sample_links(markup, url)
            # Often this is a homepage or a dead guess that simply points at the
            # real careers page. Follow that rather than give up on the company.
            if followed < RENDER_FOLLOWED_PAGES:
                # Not restricted to the same site: Dutch employers routinely
                # keep their vacancies on werkenbij<brand>.nl, a different host
                # from the company's own, and that link was being discarded.
                for link in career_links(markup, url):
                    if link not in queue:
                        queue.append(link)
                        followed += 1
                        if followed >= RENDER_FOLLOWED_PAGES:
                            break
        for link, title in found:
            if link in seen:
                continue
            seen.add(link)
            jobs.append({"ext_id": link, "title": title, "location": "",
                         "url": link, "posted_at": None})
        if jobs:
            break
    report = (f"rendered {opened}, found {len(jobs)} link(s)"
              + (f"; {trouble}" if trouble else "")
              + (f"; saw {samples}" if samples and not jobs else ""))
    return {"jobs": jobs, "params": {"urls": [j["url"] for j in jobs]}, "report": report}


def usable_source(source):
    """A recruitment system we can actually read, or nothing.

    'source' in the configuration means a pinned recruitment system and must
    be a record with a type. A free-text note left in that field once reached
    the adapter lookup and ended a three-hour collection on its first company.
    """
    return source if isinstance(source, dict) and source.get("type") else None


def resolve_source(net, company, discovery_cache, today):
    """Return (source, discovered, failure_status). failure_status is None when a source exists.

    Mutates nothing: a company whose address had to be looked up carries it in
    the dict returned to the caller through ``company["domain"]``.
    """
    if usable_source(company.get("source")):
        return usable_source(company["source"]), False, None
    cached = discovery_cache.get(company["id"])
    if cached and usable_source(cached.get("source")):
        return usable_source(cached["source"]), True, None
    if not company.get("domain") and not company.get("careers_url"):
        # No website on file. Look one up, and keep it only if the page names
        # the company back, so a wrong address is never written down as fact.
        looked_up = (cached or {}).get("looked_up_domain")
        if not looked_up:
            # A failed look-up is not remembered, so a search that was merely
            # unavailable today is tried again tomorrow.
            looked_up = find_domain(net, company["name"])
            if looked_up:
                discovery_cache[company["id"]] = dict(cached or {}, looked_up_domain=looked_up,
                                                      checked_at=today)
        if not looked_up:
            return None, False, {"status": "no_address"}
        company["domain"] = looked_up
    result = discover(net, company)
    discovery_cache[company["id"]] = dict(result, checked_at=today)
    if result["source"]:
        return result["source"], True, None
    return None, True, {"status": result["reason"], "vendor": result.get("vendor"),
                        "notes": result.get("notes") or []}


def collect_company(net, company, discovery_cache, filters, previous_by_id, today,
                    renderer=None, kept_descriptions=None, deadline=None):
    """Return (status_entry, jobs). jobs is None when the company could not be read today."""
    kept_descriptions = kept_descriptions if kept_descriptions is not None else {}
    source, discovered, failure = resolve_source(net, company, discovery_cache, today)
    if failure:
        # A site that refuses our download often answers a real browser, so an
        # unreachable site is worth one rendered attempt before it is written
        # off. Only an address we do not have is hopeless here.
        if failure["status"] not in ("no_careers_system_found", "site_unreachable"):
            return failure, None
        # No recruitment system recognised, but the careers pages we reached may
        # still list vacancies as ordinary links. Giving up here is what kept
        # most of the list unread: a company without a known system was never
        # read at all, however plainly its vacancies were published.
        blocked = failure["status"] == "site_unreachable"
        fallback = None if blocked else second_opinion(net, company, discovery_cache)
        rendered = False
        # An empty answer is not an answer. Reading the page as plain text can
        # return a result carrying no vacancies at all, and that was being
        # treated as success, so thirteen companies never reached the browser.
        if not (fallback and fallback["jobs"]):
            attempt = rendered_second_opinion(renderer, company, discovery_cache)
            failure["rendering"] = attempt["report"] if attempt else "not attempted"
            fallback = attempt
            rendered = bool(attempt and attempt["jobs"])
            # The browser recognised a recruitment system the plain page hid.
            # Remember it, so from the next run on this company is read
            # properly, by its own system, with no browser needed.
            if attempt and attempt.get("source"):
                discovery_cache[company["id"]] = dict(discovery_cache.get(company["id"]) or {},
                                                      source=attempt["source"], checked_at=today)
                source, failure, fallback = attempt["source"], None, None
        if failure and (not fallback or not fallback["jobs"]):
            return failure, None
        if fallback and fallback["jobs"]:
            source, adapter = {"type": "careerpage"}, careerpage
            params = fallback["params"]
            method = "careerpage (rendered)" if rendered else "careerpage"
            discovered = True
            raw_jobs = fallback["jobs"]
        else:
            # The browser named the recruitment system; read it properly below.
            adapter = ADAPTERS.get(source.get("type"))
            if adapter is None:
                return {"status": "read_failed",
                        "detail": f"unknown source type {source.get('type')}"}, None
            params = {key: value for key, value in source.items() if key != "type"}
            method = f"{source['type']} (found by browser)"
            discovered = True
            raw_jobs = None
    else:
        adapter = ADAPTERS.get(source.get("type"))
        if adapter is None:
            return {"status": "read_failed",
                    "detail": f"unknown source type {source.get('type')}"}, None
        params = {key: value for key, value in source.items() if key != "type"}
        method = source["type"]
        raw_jobs = None

    if raw_jobs is None:
        try:
            raw_jobs = adapter.fetch(net, params, is_strict(company))
        except Exception as error:
            if discovered:
                # Forget the guess so the next run looks for the careers system again.
                discovery_cache.pop(company["id"], None)
            # A recruitment system that refuses us is not the end of the company.
            # Its vacancies are usually also published as ordinary pages, and
            # four companies were being written off on a wrong guess alone.
            detail = f"{type(error).__name__}: {str(error)[:160]}"
            rescue = (second_opinion(net, company, discovery_cache)
                      or rendered_second_opinion(renderer, company, discovery_cache))
            if not (rescue and rescue["jobs"]):
                return {"status": "read_failed", "method": method, "detail": detail}, None
            raw_jobs, adapter, params = rescue["jobs"], careerpage, rescue["params"]
            method = "careerpage (after {} failed)".format(source.get("type"))

    if not raw_jobs:
        # The recruitment system answered but listed nothing. That is sometimes
        # true and sometimes means its page layout is one we cannot parse, which
        # looks identical from here. Read the page as plain links before believing
        # the zero: this is what kept CEVA and Kuehne+Nagel showing no vacancies.
        fallback = second_opinion(net, company, discovery_cache, source)
        if fallback:
            raw_jobs, adapter, params = fallback["jobs"], careerpage, fallback["params"]
            method = f"{method}+careerpage"

    jobs, described, described_ok, inline = {}, 0, 0, 0
    extra = company.get("extra_keywords") or []
    for raw in describe_the_likely_ones_first(raw_jobs, filters, extra):
        url = (raw.get("url") or "").strip()
        title = (raw.get("title") or "").strip()
        if not title or not url.startswith("http"):
            continue
        job_id = make_job_id(company["id"], raw)
        previous = previous_by_id.get(job_id)

        # Carry forward what an earlier run learned by opening this posting.
        # Without this the location is lost and the job is then discarded as one
        # we cannot place.
        if previous and previous.get("location") and not raw.get("location"):
            raw["location"] = previous["location"]

        assessment = previous.get("match") if previous else None
        if (previous and previous.get("labels_checked")
                and labels_are_current(previous.get("labels"))
                and (assessment or {}).get("rules") == ASSESSMENT_RULES):
            labels, checked = previous.get("labels"), True
        else:
            text = raw.get("description") or ""
            if not text:
                text = kept_descriptions.get(job_id) or ""
                if text:
                    raw["_from_store"] = True
            describe = getattr(adapter, "describe", None)
            # Opening a posting is the only way to learn where it is, so a
            # link-read source is given more of them: without a location its
            # jobs are discarded above.
            budget = (MAX_LINK_DESCRIPTIONS if "careerpage" in method
                      else MAX_DESCRIPTIONS_PER_SOURCE)
            # Every posting is opened once. Which ones are shown is a matter of
            # keywords, edited in the browser and changeable; whether an ad asks
            # for Dutch is a fact about the ad, and it is only learnt by reading
            # it. A posting read once keeps its labels, so this costs one page
            # in the posting's life, not one page a day.
            if deadline and time.monotonic() > deadline:
                # The run is out of time. Judging the rest on their titles is
                # worse than a full reading and far better than being killed
                # mid-collection with the whole run discarded.
                describe = None
            if text and not raw.get("_from_store"):
                # A feed carries the description with the vacancy. L.I.T.'s
                # hundred postings all arrive described, and reporting zero
                # descriptions read for them was simply wrong.
                inline += 1
            if not text and describe and described < budget:
                described += 1
                try:
                    details = describe(net, params, raw)
                    text = details.get("description") or ""
                    for key in ("url", "location", "posted_at"):
                        if details.get(key) and not raw.get(key):
                            raw[key] = details[key]
                    url = raw.get("url") or url
                except Exception:
                    text = ""
                if text:
                    described_ok += 1
            labels = language_labels(text)
            checked = labels is not None
            # Judged while the advertisement is in hand: its text is far too
            # large to keep for a thousand postings, but the reasons drawn from
            # it are small, and they are what she needs to see.
            assessment = assess(title, text, company,
                                location_status(raw.get("location") or ""))
            if text:
                kept_descriptions[job_id] = text[:KEPT_DESCRIPTION]

        # A reader that lists links cannot see where a job is until the posting
        # itself is opened. Once the location is known, a foreign one must be
        # dropped, or a Bangkok vacancy sits in a list of Dutch openings.
        place = raw.get("location") or ""
        # The countries this employer is watched for. A Dutch employer's
        # German vacancy is not wanted and the reverse is equally true.
        wanted = ("nl", "de") if company.get("country") == "DE" else ("nl",)
        if place and not keep_location(place, is_strict(company), wanted):
            continue
        # A company that hires across the world lists its foreign vacancies on
        # the same page as its Dutch ones. Reading that page as links tells us
        # nothing about where a job is, so an unconfirmed one must not be
        # presented as a Dutch opening. A Dutch-only site needs no such proof.
        if not place and "careerpage" in method and is_strict(company):
            continue

        jobs[job_id] = {
            "id": job_id,
            "company_id": company["id"],
            "title": title,
            "location": (raw.get("location") or "").strip(),
            "url": url,
            "posted_at": raw.get("posted_at"),
            "labels": labels,
            "labels_checked": checked,
            "match": assessment,
        }
    # Attempts and successes are both recorded. DP World's adapter has a
    # describe step, so the directory called it a company whose descriptions
    # are read, while every one of its 28 vacancies was judged on its title:
    # Oracle rejects every form of its own requisition finder.
    return ({"status": "ok", "method": method,
             # How many listings the careers page offered, before any filter.
             # Without this a company whose every listing was rejected looks
             # identical to one advertising nothing at all, and BLG and
             # Gebrueder Weiss were both reported as having no open vacancies
             # while their pages carried listings we had read and discarded.
             "listings_found": len(raw_jobs or []),
             # Attempted means a page was opened for it. Read means text was
             # obtained, whether from that page or inline from a feed.
             "descriptions_attempted": described,
             "descriptions_inline": inline,
             "descriptions_read": described_ok + inline,
             "relevant_matches": sum(
                 1 for job in jobs.values()
                 if ((job.get("match") or {}).get("score") or 0) >= 55)},
            list(jobs.values()))


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", help="company id to collect; others are carried over")
    parser.add_argument("--assemble", action="store_true",
                        help="publish what a killed collection left behind")
    args = parser.parse_args(argv)

    started = time.monotonic()
    today = date.today().isoformat()
    now = datetime.now(timezone.utc).isoformat(timespec="minutes")

    companies = load_json(COMPANIES_FILE, {"companies": []})["companies"]
    kept_descriptions = load_json(DESCRIPTIONS_FILE, {})
    filters = load_json(FILTERS_FILE, {})

    if args.assemble:
        # A collection was killed part way. Publish what it had reached rather
        # than throwing away hours of successful reading.
        held = load_json(PARTIAL_FILE, {})
        if not held.get("sources"):
            print("nothing partial to assemble", flush=True)
            return
        print(f"assembling {len(held['sources'])} companies "
              f"and {len(held['jobs'])} vacancies from a killed collection", flush=True)
        publish(held["jobs"], held["sources"], held.get("discovery") or {},
                held.get("descriptions") or {}, companies, filters,
                held.get("generated_at") or now, today)
        PARTIAL_FILE.unlink(missing_ok=True)
        return
    previous_jobs = load_json(JOBS_FILE, {"jobs": []}).get("jobs", [])
    previous_sources = {s["id"]: s for s in load_json(SOURCES_FILE, {"sources": []}).get("sources", [])}
    # What the last run reached, whether or not it managed to publish it. The
    # order employers are read in comes from their checked_at, and that lived
    # only in the published file: when publication was refused on 4 and 5
    # December, every employer still read 2 December, so four consecutive runs
    # re-read the same first 161 employers and never reached the last 71.
    # Progress has to survive a failed publication, and the checkpoint is
    # committed on every run, so it is the other half of this state.
    previous_jobs, previous_sources = _with_checkpoint(previous_jobs, previous_sources)
    discovery_cache = load_json(DISCOVERY_FILE, {})

    previous_by_id = {job["id"]: job for job in previous_jobs}
    previous_by_company = {}
    for job in previous_jobs:
        previous_by_company.setdefault(job["company_id"], []).append(job)

    net = Net()
    renderer = PageRenderer(RENDER_PAGE_BUDGET)
    all_jobs, sources = [], []

    companies = least_recently_checked_first(companies, previous_sources)

    for company in companies:
        cid = company["id"]
        before = previous_sources.get(cid, {})
        entry = {
            "id": cid,
            "name": company["name"],
            "entities": company.get("entities", []),
            "group": company["group"],
            "extra_keywords": company.get("extra_keywords", []),
            "last_success": before.get("last_success"),
            "checked_at": now,
        }

        over_budget = time.monotonic() - started > TIME_BUDGET_SECONDS
        if (args.only and cid != args.only) or over_budget:
            carried = dict(before) if before else dict(entry, status="not_checked_yet")
            carried.update({k: entry[k] for k in ("name", "entities", "group", "extra_keywords")})
            sources.append(carried)
            all_jobs.extend(previous_by_company.get(cid, []))
            continue

        try:
            signal.signal(signal.SIGALRM, _out_of_time)
            signal.alarm(COMPANY_SECONDS)
            status, jobs = collect_company(net, company, discovery_cache, filters,
                                           previous_by_id, today, renderer,
                                           kept_descriptions,
                                           started + TIME_BUDGET_SECONDS)
        except Exception as error:
            # Whatever went wrong here, the rest of the companies and the day's
            # results are worth more than this one.
            status = {"status": "read_failed",
                      "detail": f"{type(error).__name__}: {str(error)[:120]}"}
            jobs = previous_by_company.get(cid, [])
        finally:
            signal.alarm(0)
        entry.update(status)
        entry["careers_link"] = careers_link(company, discovery_cache)

        if jobs is None:
            kept = previous_by_company.get(cid, [])
            all_jobs.extend(kept)
            entry["vacancies_total"] = len(kept)
            entry["vacancies_by_country"] = _by_country(kept)
            entry["showing_old_data"] = bool(kept)
        else:
            first_success = not before.get("last_success")
            for job in jobs:
                previous = previous_by_id.get(job["id"])
                job["first_seen"] = previous["first_seen"] if previous else today
                job["baseline"] = previous["baseline"] if previous else first_success
            all_jobs.extend(jobs)
            entry["vacancies_total"] = len(jobs)
            entry["vacancies_by_country"] = _by_country(jobs)
            entry["last_success"] = today
            if not jobs and not company.get("source"):
                # A guessed careers system that finds nothing may simply be the
                # wrong one, and a cached guess would never be reconsidered.
                # Forget it so the next run looks the company up again.
                discovery_cache.pop(cid, None)
                entry["retry_discovery"] = True
        sources.append(entry)
        for job in (jobs or []):
            job.pop("_from_store", None)
        print(f"{cid:<32} {entry['status']:<24} "
              f"{entry.get('vacancies_total', 0):>4} vacancies", flush=True)
        # Cheap insurance: if the next company never returns and the step is
        # killed, everything up to here can still be published.
        save_json(PARTIAL_FILE, {"generated_at": now, "jobs": all_jobs,
                                 "sources": sources, "discovery": discovery_cache,
                                 "descriptions": kept_descriptions})

    # The companies are done with the browser, so close it before the board
    # opens one of its own: two browsers at once is how the board came back
    # empty while the same search worked perfectly on its own.
    renderer.close()
    publish(all_jobs, sources, discovery_cache, kept_descriptions, companies,
            filters, now, today)
    PARTIAL_FILE.unlink(missing_ok=True)


def _with_checkpoint(published_jobs, published_sources):
    """The published state brought forward by anything newer in the checkpoint.

    Per employer, not wholesale: the checkpoint is by definition incomplete, so
    it may only contribute employers it actually reached more recently than the
    published file did. An employer the checkpoint never got to keeps whatever
    was published for it, which is what stops a partial collection from
    standing in for a complete one.
    """
    held = load_json(PARTIAL_FILE, None)
    if not isinstance(held, dict) or not held.get("sources"):
        return published_jobs, published_sources

    newer = set()
    sources = dict(published_sources)
    for entry in held["sources"]:
        cid = entry.get("id")
        if not cid or entry.get("status") in (None, "not_checked_yet"):
            continue
        was = (sources.get(cid) or {}).get("checked_at") or ""
        if (entry.get("checked_at") or "") > was:
            sources[cid] = entry
            newer.add(cid)

    if not newer:
        return published_jobs, published_sources

    jobs = [job for job in published_jobs if job.get("company_id") not in newer]
    jobs.extend(job for job in held.get("jobs") or []
                if job.get("company_id") in newer)
    print(f"carrying {len(newer)} employers forward from the checkpoint, "
          f"{len(jobs)} vacancies in hand", flush=True)
    return jobs, sources


def _trim_evidence(block):
    """Bound every quotation inside one language block, at any depth.

    The evidence sits three levels down in places
    (requirements_evidence.evidence.dutch_mandatory), so this walks rather
    than reaching for the keys it happens to know.
    """
    if isinstance(block, dict):
        for key, value in list(block.items()):
            if isinstance(value, str):
                if len(value) > language.EVIDENCE_LIMIT:
                    block[key] = value[:language.EVIDENCE_LIMIT].strip()
            else:
                _trim_evidence(value)
    elif isinstance(block, list):
        for item in block:
            _trim_evidence(item)


def bring_up_to_date(jobs):
    """Put every published record in the current shape, not only today's.

    A run reads about half the employers, so the published file was a mixture:
    635 vacancies carried the country field while 975 carried forward from
    older runs still had the old shape, with 2,163 of her profile descriptors
    among them. A correction that only reaches the employers read today is not
    a correction to the published data.
    """
    # A link to a family of vacancies is not a vacancy. The adapter stopped
    # collecting them, but an employer whose careers page cannot be read on a
    # given day keeps the records of its last good read, so five of
    # Duvenbeck's menu entries could outlive the correction that removed them.
    # Dropping them here means no publication can carry one, whether it was
    # collected today or carried over.
    jobs = [job for job in jobs
            if not careerpage.names_a_family_of_jobs(job.get("title") or "")]
    # Language evidence from before the window was bounded. Those quotations
    # ran to 240 characters because the advertisement had no full stop to end
    # them, and a record carried forward keeps whatever it was given. The
    # employer's text beyond the stored 4,000 characters cannot be attributed
    # any more, so it cannot be published, and it is the quotation that is
    # oversized rather than the record that is wrong. Confined to the language
    # block, which language.py takes from the advertisement: a shortened
    # quotation elsewhere could hide a leak instead of fixing one.
    for job in jobs:
        speech = (job.get("match") or {}).get("language")
        if not isinstance(speech, dict):
            continue
        _trim_evidence(speech)

    for job in jobs:
        match = job.get("match")
        if not isinstance(match, dict):
            # Never assessed, usually a listing artefact such as a "Send CV"
            # link. It still has to say which country it is in, or the answer
            # is silence rather than UNKNOWN.
            where = location_status(job.get("location") or "")
            job["country"] = {"nl": "NL", "de": "DE"}.get(where, "UNKNOWN")
            continue
        for item in match.get("responsibilities") or []:
            item.pop("cv", None)
        if not match.get("country"):
            where = location_status(job.get("location") or "")
            match["country"] = {"nl": "NL", "de": "DE"}.get(where, "UNKNOWN")
            match["country_from"] = (
                "the location stated on the vacancy" if where in ("nl", "de")
                else "no usable location, so the country is not established")
        if "Netherlands" in str(match.get("location_note") or "") \
                and match["country"] == "DE":
            match["location_note"] = "elsewhere in Germany"
        job["country"] = match["country"]
    return jobs


def one_record_per_vacancy(jobs):
    """One record per posting, however many employers' pages carried it.

    Related companies share a careers portal: DP World and P&O Ferrymasters,
    Maersk and APM Terminals, Emons' Dutch and German entries. The same
    posting was therefore listed several times. The posting's own address is
    its identity, and the copy with a confirmed IND entity is the one kept,
    because that is the one whose sponsorship answer is worth having.
    """
    groups = {}
    for job in jobs:
        # The address with its identifying parameters intact. Stripping every
        # parameter collapsed 19 of Noerpel's 20 vacancies into one.
        key = canonical_url(job.get("url")) or job["id"]
        groups.setdefault(key, []).append(job)

    kept = []
    for rows in groups.values():
        rows.sort(key=lambda job: -((job.get("match") or {}).get("score") or 0))
        winner = dict(rows[0])
        brands = sorted({row["company_id"] for row in rows})
        if len(brands) > 1:
            # Which of them would actually employ her cannot be read off a
            # shared portal, and picking the brand that happens to hold an IND
            # entity would manufacture a sponsorship answer out of nothing.
            match = dict(winner.get("match") or {})
            sponsor = dict(match.get("sponsor") or {})
            sponsor["employer"] = "ambiguous"
            sponsor["employer_text"] = EMPLOYER_STATES["ambiguous"]
            sponsor["brands"] = brands
            match["sponsor"] = sponsor
            winner["match"] = match
            winner["also_listed_by"] = brands
        kept.append(winner)
    return kept


def refresh_stored_assessments(jobs, kept_descriptions, companies):
    """Re-score every carried-forward vacancy when assessment rules change.

    Collection only reads a subset of employers per run. Previously, postings
    belonging to companies not reached on that run retained their old score
    indefinitely, even though their descriptions were already stored privately.
    This pass updates every published vacancy from that private text store.
    Where no description survives, it replaces a stale score with an honest
    provisional title-only assessment rather than presenting an old score as
    current.
    """
    by_id = {company["id"]: company for company in companies}
    refreshed = {"from_saved_description": 0, "title_only_fallback": 0, "already_current": 0}

    for job in jobs:
        if job.get("company_id") == "manual":
            # Manual submissions are rebuilt from the private inbox before
            # publish(), using the current assessment functions.
            continue
        match = job.get("match") or {}
        if match.get("rules") == ASSESSMENT_RULES:
            refreshed["already_current"] += 1
            continue

        company = by_id.get(job.get("company_id")) or {
            "name": job.get("company") or job.get("company_id") or "",
            "group": match.get("employer_group"),
        }
        stated = location_status(job.get("location") or "")
        if stated in ("nl", "de"):
            country = stated
        else:
            saved_country = str(job.get("country") or match.get("country") or "").lower()
            company_country = str(company.get("country") or "").lower()
            country = (saved_country if saved_country in ("nl", "de")
                       else company_country if company_country in ("nl", "de")
                       else "unknown")

        description = kept_descriptions.get(job.get("id")) or ""
        if description:
            job["match"] = assess(job.get("title") or "", description, company, country)
            job["labels"] = language_labels(description)
            job["labels_checked"] = job["labels"] is not None
            job["country"] = job["match"].get("country", "UNKNOWN")
            refreshed["from_saved_description"] += 1
        else:
            # Never keep a high-confidence score from an obsolete ruleset when
            # the text needed to reproduce it is no longer available.
            job["match"] = assess(job.get("title") or "", "", company, country)
            job["labels"] = None
            job["labels_checked"] = False
            job["country"] = job["match"].get("country", "UNKNOWN")
            refreshed["title_only_fallback"] += 1

    return refreshed


def publish(all_jobs, sources, discovery_cache, kept_descriptions, companies,
            filters, now, today):
    """Write every file the site reads. Called by a finished collection, or by
    --assemble over what a killed one managed to collect."""
    all_jobs = bring_up_to_date(all_jobs)
    refreshed = refresh_stored_assessments(all_jobs, kept_descriptions, companies)
    print("Assessment refresh: "
          f"{refreshed['from_saved_description']} from saved descriptions, "
          f"{refreshed['title_only_fallback']} title-only fallbacks, "
          f"{refreshed['already_current']} already current.", flush=True)
    # Deduplicate only after scores are current: shared portals can publish the
    # same vacancy under more than one employer record.
    all_jobs = one_record_per_vacancy(all_jobs)
    all_jobs = bring_up_to_date(all_jobs)
    all_jobs.sort(key=lambda j: (j.get("posted_at") or j["first_seen"], j["first_seen"]), reverse=True)
    # Vacancies she submitted by hand, kept unless the employer's own careers
    # page has since produced the same posting. They are rebuilt from the private
    # inbox on every run and already carry today's assessment rules.
    all_jobs = manual.merge(
        all_jobs, load_json(MANUAL_FILE, {"vacancies": []})["vacancies"])

    # Checked before anything is written. A publication that would expose her
    # is refused rather than reported afterwards.
    run_id = os.environ.get("GITHUB_RUN_ID", "local")
    # What this run actually covered, so a partial collection cannot be read as
    # a complete one. The states come from the source records themselves.
    coverage = {
        "employers_configured": len(companies),
        "employers_in_this_publication": len(sources),
        "checked_in_this_run": sum(1 for e in sources if e.get("checked_at") == now),
        "read_successfully": sum(1 for e in sources if e.get("status") == "ok"),
        "unreachable": sum(1 for e in sources
                           if e.get("status") in ("site_unreachable", "read_failed")),
        "no_careers_system": sum(1 for e in sources
                                 if e.get("status") == "no_careers_system_found"),
        "showing_earlier_results": sum(1 for e in sources if e.get("showing_old_data")),
        "never_yet_checked": sum(1 for e in sources
                                 if e.get("status") == "not_checked_yet"),
        "deferred_to_a_later_run": sum(
            1 for e in sources
            if e.get("checked_at") != now and e.get("status") not in
            (None, "not_checked_yet")),
    }
    coverage["complete"] = (coverage["checked_in_this_run"]
                            >= coverage["employers_configured"])

    report = audit.manifest(all_jobs, sources, run_id,
                            os.environ.get("GITHUB_SHA", "")[:12], now,
                            kept_descriptions, coverage)
    audit.must_be_publishable(report)
    save_json(AUDIT_FILE, report)

    # The run id travels with the data, so the workflow can check that what is
    # being served came from the run that claims to have published it. Seven
    # "Daily data update" commits carried only the checkpoint while the site
    # went on serving 2 December, and every one of those runs reported its save
    # step as a success.
    save_json(JOBS_FILE, {"generated_at": now, "collection_run": run_id,
                          "coverage": coverage, "jobs": all_jobs})
    # Counted from the vacancies actually published, before sources.json is
    # written. Setting these afterwards is why L.I.T. published 100 vacancies
    # and its source record said nought.
    published_per_company = {}
    for job in all_jobs:
        cid = job.get("company_id")
        published_per_company[cid] = published_per_company.get(cid, 0) + 1
    # Every statistic about a source is counted from the records it published,
    # so the numbers reconcile whether or not the company was read today.
    # Counting only freshly read descriptions reported nought for L.I.T. while
    # all 100 of its records carried a full description, because they were
    # already current and so skipped the reading step entirely.
    counted = {}
    for job in all_jobs:
        where = counted.setdefault(job.get("company_id"),
                                   {"total": 0, "by_country": {}, "read": 0,
                                    "relevant": 0})
        where["total"] += 1
        country = (job.get("match") or {}).get("country") or job.get("country") or "UNKNOWN"
        where["by_country"][country] = where["by_country"].get(country, 0) + 1
        match = job.get("match") or {}
        if match.get("confidence") in ("full", "partial"):
            where["read"] += 1
        # A relevant match needs a duty of hers in it. Five of L.I.T.'s eight
        # sat exactly on the tier floor with no core duty at all, among them a
        # WMS key user and a trainee programme.
        if (match.get("score") or 0) >= 55 and (match.get("core_duties") or []):
            where["relevant"] += 1
    for entry in sources:
        # A carried-forward entry keeps whatever it was written with, so the
        # obsolete field has to be removed here as well as stopped at source.
        entry.pop("nl_jobs", None)
        figures = counted.get(entry["id"], {"total": 0, "by_country": {},
                                            "read": 0, "relevant": 0})
        entry["vacancies_total"] = figures["total"]
        entry["vacancies_by_country"] = figures["by_country"]
        entry["descriptions_read"] = figures["read"]
        entry["relevant_matches"] = figures["relevant"]
    save_json(SOURCES_FILE, {"generated_at": now, "sources": sources})
    save_json(DISCOVERY_FILE, discovery_cache)
    # Only the advertisements still open are worth keeping text for.
    live = {job["id"] for job in all_jobs}
    save_json(DESCRIPTIONS_FILE, {k: v for k, v in kept_descriptions.items() if k in live})

    # One record per employer, carrying when it was last read successfully, so
    # the page can show what is actually being watched rather than what was
    # attempted. The success times survive a run that could not reach a site.
    was = {item["id"]: item for item in
           load_json(DIRECTORY_FILE, {"companies": []}).get("companies", [])}
    entries = {entry["id"]: entry for entry in sources}
    directory_rows = []
    for company in companies:
        entry = entries.get(company["id"], {})
        before = was.get(company["id"], {})
        succeeded = entry.get("status") == "ok"
        directory_rows.append(directory.record(
            company, entry,
            last_ok=(entry.get("checked_at") if succeeded else before.get("last_success")),
            last_try=entry.get("checked_at") or before.get("last_attempt"),
            renders_in_browser="rendered" in (entry.get("method") or ""),
            reads_descriptions=descriptions_work(
                entry, before, ADAPTERS.get((entry.get("method") or "").split(" ")[0])),
        ))
    # Links to the platforms we may not collect from. Refreshed every run so a
    # change to a permission status reaches the page with everything else.
    boards = load_json(BOARDS_FILE, {"boards": []})
    save_json(SEARCHES_FILE, {"generated_at": today,
                              "sources": searches.build(boards["boards"])})

    save_json(DIRECTORY_FILE, {"generated_at": now,
                               "summary": directory.summary(directory_rows),
                               "companies": directory_rows})

    # The Welcome to NL board, read after the companies and kept in its own
    # file: a separate source, and a failure there must not cost the day's work.
    # Driving a page's search box can wait for something that never comes, and
    # the day's results are not committed until this process ends, so the board
    # is given a few minutes and no more.
    try:
        signal.signal(signal.SIGALRM, _out_of_time)
        signal.alarm(BOARD_SECONDS)
        # A browser of its own, so the board is read whatever the companies
        # spent, and so nothing here can disturb their collection.
        board_browser = PageRenderer(expatboard.PAGES)
        try:
            if board_browser.exhausted:
                raise RuntimeError(board_browser.last_error or "no browser")
            was = load_json(BOARD_FILE, {"jobs": []}).get("jobs", [])
            board = expatboard.merge(was, expatboard.collect(board_browser, filters, today), today)
            save_json(BOARD_FILE, {"generated_at": now, "jobs": board})
            print(f"Welcome to NL board: {len(board)} suitable jobs"
                  f" from {board_browser.pages_rendered} searches.")
        finally:
            board_browser.close()
    except Exception as error:
        print(f"Welcome to NL board: not read ({type(error).__name__}: {str(error)[:90]})")
    finally:
        signal.alarm(0)

    readable = sum(1 for s in sources if s.get("status") == "ok")
    print(f"Done: {readable} of {len(sources)} sources read, {len(all_jobs)} Dutch jobs stored.")


if __name__ == "__main__":
    main()
