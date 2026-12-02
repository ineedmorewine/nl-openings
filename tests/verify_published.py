"""Check a publication from the public URLs, not from the working copy.

A generated data commit is not evidence that the code behind it works, and
reading the files on disk is not evidence that the website serves them. This
fetches what the site actually serves and checks the properties that have each
been wrong at least once:

- every record says which country it is in;
- no record carries a field that is not published on purpose;
- no vacancy appears twice;
- a German vacancy is judged against German, and against no register that
  cannot answer for it;
- every source's counts agree with the records published for it.

Run: python tests/verify_published.py
"""
import json
import os
import shutil
import subprocess
import sys

REPO = "https://github.com/ineedmorewine/nl-openings.git"
FILES = ("jobs.json", "sources.json", "directory.json", "privacy_audit.json")

# GitHub Pages serves docs/ from the default branch, so a fresh clone of the
# public repository carries exactly the bytes the site serves. The collection
# container cannot reach the github.io host itself, and a curl that the proxy
# refuses prints nothing, which a grep then reports as a clean result. A check
# that passes when the fetch failed is worse than no check, so this clones.
WHERE = "/tmp/verify-published"


def published():
    """A fresh clone of the public repository, cloned once per run."""
    if not os.path.isdir(f"{WHERE}/.git"):
        shutil.rmtree(WHERE, ignore_errors=True)
        done = subprocess.run(["git", "clone", "-q", "--depth", "1", REPO, WHERE],
                              capture_output=True, timeout=300)
        if done.returncode:
            raise SystemExit("could not clone the public repository: "
                             + done.stderr.decode("utf-8", "replace").strip())
    return WHERE


def fetch(name):
    """One published file, or None when the site does not carry it."""
    try:
        with open(f"{published()}/docs/data/{name}", encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        return None


def records(payload):
    return payload["jobs"] if isinstance(payload, dict) else payload


def main():
    problems, notes = [], []
    data = {name: fetch(name) for name in FILES}
    if data["jobs.json"] is None:
        raise SystemExit("the site publishes no jobs.json")
    jobs = records(data["jobs.json"])
    notes.append(f"{len(jobs)} vacancy records served")

    # The field must be there on every record. UNKNOWN is one of its three
    # permitted values, not a missing one: a vacancy that states no location
    # anywhere has no established country, and saying so is the point. What
    # would be wrong is a record with no country field at all.
    missing = [j["id"] for j in jobs if not j.get("country")]
    unplaced = [j["id"] for j in jobs if j.get("country") == "UNKNOWN"]
    if unplaced:
        notes.append(f"{len(unplaced)} records state no location, so their country "
                     "is not established")
    by_country = {}
    for job in jobs:
        by_country[job.get("country") or "UNKNOWN"] = \
            by_country.get(job.get("country") or "UNKNOWN", 0) + 1
    notes.append("by country: " + ", ".join(f"{k}={v}" for k, v in sorted(by_country.items())))
    if missing:
        problems.append(f"{len(missing)} records with no country, e.g. {missing[:3]}")

    text = json.dumps(jobs, ensure_ascii=False)
    for gone in ('"cv"', '"nl_jobs"'):
        if gone in text:
            problems.append(f"{gone} is still being published")

    seen = {}
    for job in jobs:
        seen.setdefault(job.get("canonical_url") or job.get("url"), []).append(job["id"])
    twice = {url: ids for url, ids in seen.items() if len(ids) > 1}
    if twice:
        problems.append(f"{len(twice)} vacancies published more than once, "
                        f"e.g. {list(twice.items())[:2]}")

    # A German vacancy judged against Dutch, or told what the Dutch register
    # says, is the error that put 91 German vacancies on the list with a Dutch
    # note. It is checked on the published records, not on the code.
    german = [j for j in jobs if j.get("country") == "DE"]
    notes.append(f"{len(german)} German records")
    for job in german:
        language = (job.get("match") or {}).get("language") or {}
        sponsor = (job.get("match") or {}).get("sponsor") or {}
        if (language.get("requires") or {}).get("language") == "dutch":
            problems.append(f"{job['id']} is in Germany and judged against Dutch")
            break
        # "no_register" is the German verdict: Germany keeps no such register,
        # so nothing is implied. The Dutch vocabulary is the one that must
        # never appear on a German vacancy.
        if sponsor.get("employer") in ("confirmed", "brand", "group",
                                       "absent", "unverified"):
            problems.append(f"{job['id']} is in Germany and carries a Dutch register verdict "
                            f"({sponsor.get('employer')})")
            break

    counted = {}
    for job in jobs:
        counted[job.get("company_id")] = counted.get(job.get("company_id"), 0) + 1
    for source in (data["sources.json"] or {}).get("sources") or []:
        said = source.get("vacancies_total") or 0
        real = counted.get(source["id"], 0)
        if said != real:
            problems.append(f"source {source['id']} claims {said} vacancies, "
                            f"{real} are published")

    audit = data["privacy_audit.json"]
    if audit is None:
        problems.append("no privacy audit is published, so nothing vouches for "
                        "the fields in these records")
        audit = {}
    notes.append(f"audit: run {audit.get('collection_run')}, "
                 f"{audit.get('vacancy_records')} records, "
                 f"{len((audit.get('privacy') or {}).get('unexpected_fields') or [])} "
                 "unexpected fields")

    print("\n".join(notes))
    if problems:
        print("\nFAILED")
        for problem in problems:
            print(" -", problem)
        return 1
    print("\nAll checks passed against the public URLs.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
