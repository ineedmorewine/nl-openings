"""Judge the vacancies already collected under the rules as they stand now.

The corrected matching only reaches a vacancy when its employer is read again,
and the rotation takes two runs to come round, so without this a vacancy stays
misjudged until its employer happens to advertise. Stryker's two HR vacancies
would have sat in the feeds for another day.

The advertisements are already here, in data/descriptions.json, which is what
makes this possible: the assessment is rerun on the stored text rather than
guessed at. Nothing else about a record is touched. The id, the first-seen
date, the employer and the address are what the website's applied and hidden
marks are keyed on, and they survive exactly as they are.

    python -m collector.reassess          # rewrite docs/data from stored text
    python -m collector.reassess --dry-run
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import assess as assessment
from . import audit, platform, roles, run as collector

ROOT = Path(__file__).resolve().parent.parent


def companies_by_id():
    with open(ROOT / "config" / "companies.json", encoding="utf-8") as handle:
        return {item["id"]: item for item in json.load(handle)["companies"]}


def reassess(jobs, descriptions, companies):
    """Every record judged again, with what changed."""
    changed = {"relevance": 0, "score": 0, "categories": 0, "platform": 0,
               "unreadable": 0}
    for job in jobs:
        text = descriptions.get(job["id"]) or ""
        company = companies.get(job.get("company_id")) or {}
        was = job.get("match") or {}

        if not text:
            # No stored advertisement, so the work cannot be judged. These are
            # real vacancies that were collected before the descriptions were
            # kept, and leaving them unclassified would drop them out of every
            # feed, which is the one thing a reassessment must not do. They go
            # to the review list, where they can be looked at.
            changed["unreadable"] += 1
            if not was.get("relevance"):
                was["relevance"] = roles.NEEDS_REVIEW
                was["relevance_text"] = roles.STATUS_TEXT[roles.NEEDS_REVIEW]
                was["relevance_why"] = ("collected before its advertisement was "
                                        "kept, so the work cannot be judged again")
                was.setdefault("categories", [])
                job["match"] = was
        else:
            now = assessment.assess(job["title"], text, company, job.get("country"))
            if now.get("relevance") != was.get("relevance"):
                changed["relevance"] += 1
            if now.get("score") != was.get("score"):
                changed["score"] += 1
            if [c["id"] for c in now.get("categories") or []] != \
                    [c["id"] for c in was.get("categories") or []]:
                changed["categories"] += 1
            job["match"] = now

        # Nothing reaches the feeds without a profession, including a record
        # whose advertisement was never stored and which therefore still
        # carries the verdict it was given under the old rules. Twenty-five
        # survived that way, "Warehouse Supervisor - Cold Store" among them,
        # and they are the reason a card could still appear with no category.
        verdict = job.get("match") or {}
        # A title-level exclusion needs nothing but the title, so it applies to
        # every record, including the 1,052 whose advertisement was never
        # stored and which therefore keep whatever verdict the old rules gave
        # them. "Warehouse Supervisor - Cold Store" was still relevant that way.
        wrong = roles.wrong_profession(job.get("title"))
        if wrong and verdict.get("relevance") != roles.EXCLUDED:
            verdict["relevance"] = roles.EXCLUDED
            verdict["relevance_text"] = roles.STATUS_TEXT[roles.EXCLUDED]
            verdict["relevance_why"] = wrong
            changed["relevance"] += 1
        if verdict.get("relevance") in (roles.RELEVANT, roles.ADJACENT) \
                and not verdict.get("categories"):
            verdict["relevance"] = roles.NEEDS_REVIEW
            verdict["relevance_text"] = roles.STATUS_TEXT[roles.NEEDS_REVIEW]
            verdict["relevance_why"] = ("no logistics profession is evidenced for this "
                                        "vacancy, so it is held back for review")
            verdict.setdefault("categories", [])
            changed["relevance"] += 1

        found, label = platform.identify(job.get("url"), (job.get("source") or {}).get("adapter")
                                         if isinstance(job.get("source"), dict)
                                         else job.get("source"))
        if job.get("platform") != found:
            changed["platform"] += 1
        job["platform"], job["platform_label"] = found, label
    return jobs, changed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true",
                        help="report what would change and write nothing")
    args = parser.parse_args(argv)

    published = collector.load_json(collector.JOBS_FILE, None)
    if not published or not published.get("jobs"):
        raise SystemExit("there are no published vacancies to reassess")
    descriptions = collector.load_json(collector.DESCRIPTIONS_FILE, {})
    jobs = published["jobs"]
    print(f"{len(jobs)} published vacancies, {len(descriptions)} stored advertisements")

    before = _tally(jobs)
    jobs, changed = reassess(jobs, descriptions, companies_by_id())
    after = _tally(jobs)

    print("\nwhat changed: " + ", ".join(f"{k} {v}" for k, v in changed.items()))
    print("\nrelevance, before and after:")
    for status in sorted(set(before["relevance"]) | set(after["relevance"]), key=str):
        print(f"  {status or 'unclassified':14} {before['relevance'].get(status, 0):>5} "
              f"-> {after['relevance'].get(status, 0):>5}")
    print("\ncategories now:")
    for cid, count in sorted(after["categories"].items(), key=lambda kv: -kv[1]):
        print(f"  {cid:24} {count:>5}")
    print("\nplatforms now:")
    for pid, count in sorted(after["platforms"].items(), key=lambda kv: -kv[1]):
        print(f"  {pid:18} {count:>5}")

    if args.dry_run:
        print("\ndry run, nothing written.")
        return 0

    jobs = collector.bring_up_to_date(jobs)
    report = audit.privacy(jobs, descriptions)
    if report["cv_fields"] or report["unattributed_prose"] or report["raw_submission_text"]:
        print("\nthe reassessed data would not pass the privacy audit:", report, file=sys.stderr)
        return 1

    published["jobs"] = jobs
    published["reassessed_at"] = datetime.now(timezone.utc).isoformat(timespec="minutes")
    collector.save_json(collector.JOBS_FILE, published)
    print(f"\nrewritten {collector.JOBS_FILE} with {len(jobs)} vacancies")
    return 0


def _tally(jobs):
    relevance, categories, platforms = {}, {}, {}
    for job in jobs:
        match = job.get("match") or {}
        status = match.get("relevance")
        relevance[status] = relevance.get(status, 0) + 1
        for category in match.get("categories") or []:
            categories[category["id"]] = categories.get(category["id"], 0) + 1
        platforms[job.get("platform")] = platforms.get(job.get("platform"), 0) + 1
    return {"relevance": relevance, "categories": categories, "platforms": platforms}


if __name__ == "__main__":
    sys.exit(main())
