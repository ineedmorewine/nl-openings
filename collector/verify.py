"""Check that a publication actually happened, before a run calls itself done.

Seven consecutive "Daily data update" commits carried nothing but
data/partial.json while the website went on serving 2 December, and every one
of those runs reported its save step as a success. A commit is not a
publication: the save step commits whatever changed, and when the audit refuses
to write docs/data, what changed is the checkpoint alone.

So the run has to prove the claim. This reads the published files back and
checks that they came from this run, that they are internally consistent, and
that they are not thinner than what they replaced. It exits non-zero with the
reason when any of that fails, which is what makes a failed publication visible
instead of silent.

    python -m collector.verify --run-id 47521922154 --was 1641
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PUBLISHED = ROOT / "docs" / "data"

# A publication may not lose more than this share of the vacancies it replaces.
# A collection that reaches fewer employers legitimately publishes fewer
# records, because every employer it did not reach keeps its previous ones; a
# large drop means something was dropped rather than carried.
KEEP_AT_LEAST = 0.75


def _read(name):
    try:
        with open(PUBLISHED / name, encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        return None
    except json.JSONDecodeError as broken:
        raise SystemExit(f"published {name} is not valid JSON: {broken}")


def check(run_id=None, was=None):
    """Every reason this publication should not be trusted, as plain sentences."""
    problems = []
    jobs_file = _read("jobs.json")
    sources_file = _read("sources.json")
    report = _read("privacy_audit.json")

    for name, payload in (("jobs.json", jobs_file), ("sources.json", sources_file),
                          ("privacy_audit.json", report)):
        if payload is None:
            problems.append(f"{name} is not published at all")
    if problems:
        return problems, {}

    jobs = jobs_file.get("jobs") or []
    sources = sources_file.get("sources") or []
    facts = {
        "run": jobs_file.get("collection_run"),
        "generated_at": jobs_file.get("generated_at"),
        "vacancies": len(jobs),
        "employers": len(sources),
        "coverage": jobs_file.get("coverage") or {},
    }

    if run_id and str(facts["run"]) != str(run_id):
        problems.append(
            f"the published data says it came from run {facts['run']!r}, not from "
            f"run {run_id!r}: this run did not publish, whatever else it committed")
    if not facts["generated_at"]:
        problems.append("the published data carries no generation time")

    # The three files have to describe the same publication.
    if report.get("collection_run") and facts["run"] and \
            str(report["collection_run"]) != str(facts["run"]):
        problems.append(f"the audit names run {report['collection_run']} while the "
                        f"vacancies name run {facts['run']}")
    if sources_file.get("generated_at") != facts["generated_at"]:
        problems.append("jobs.json and sources.json were generated at different times, "
                        "so they are not one dataset")
    if report.get("vacancy_records") not in (None, len(jobs)):
        problems.append(f"the audit counted {report['vacancy_records']} vacancies and "
                        f"{len(jobs)} are published")

    # The privacy audit's own verdict, read back from what was served rather
    # than trusted from the run that wrote it.
    privacy = report.get("privacy") or {}
    for field, what in (("cv_fields", "CV fields"),
                        ("unattributed_prose", "untraceable long strings"),
                        ("raw_submission_text", "raw descriptions")):
        if privacy.get(field):
            problems.append(f"the published data contains {privacy[field]} {what}")

    if not jobs:
        problems.append("no vacancies are published")
    if was is None:
        problems.append("the previous vacancy count was not supplied, so this "
                        "publication cannot be checked for losing records")
    elif len(jobs) < was * KEEP_AT_LEAST:
        problems.append(f"{len(jobs)} vacancies published against {was} before, "
                        f"a drop of {100 - round(100 * len(jobs) / was)}%: an "
                        "incomplete collection must not replace a fuller one")

    missing = sum(1 for job in jobs if not job.get("country"))
    if missing:
        problems.append(f"{missing} published vacancies carry no country")

    return problems, facts


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", help="the run that claims to have published")
    # An empty value, not an absent one: the workflow passes --was "" when the
    # step that counts was skipped. Parsing that as an integer crashed the
    # verifier, which failed for the wrong reason while the comparison it
    # exists for never ran at all.
    parser.add_argument("--was", default="", help="vacancies published before this run")
    args = parser.parse_args(argv)

    was = int(args.was) if str(args.was).strip().isdigit() else None
    if str(args.was).strip() and was is None:
        print(f"could not read {args.was!r} as a previous vacancy count", file=sys.stderr)
        return 1
    problems, facts = check(args.run_id, was)
    if facts:
        coverage = facts.get("coverage") or {}
        print(f"published: run {facts['run']} at {facts['generated_at']}, "
              f"{facts['vacancies']} vacancies, {facts['employers']} employers")
        if coverage:
            print(f"coverage: {coverage.get('checked_in_this_run')} of "
                  f"{coverage.get('employers_configured')} employers read in this run, "
                  f"{coverage.get('deferred_to_a_later_run')} deferred, "
                  f"complete={coverage.get('complete')}")
    if problems:
        print("\nthis publication cannot be trusted:", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        return 1
    print("\npublication verified against the files being served.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
