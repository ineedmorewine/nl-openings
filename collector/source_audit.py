"""An auditable record for every employer the collector cannot read.

Grouping 105 employers under four status words is not an audit. This writes
one row per employer, and every field in it is either evidence the collector
itself produced or an explicit statement that the thing is unverified. Nothing
is inferred from a directory aggregator or guessed from a company name.

What counts as evidence here:

- the configured website and careers address, from config/companies.json;
- the pages the collector actually requested, from the discovery cache, which
  is the record of what was tried and is what makes a "not found" checkable;
- the recruitment system, only where discovery identified one from a response;
- the recorded reason it could not be read, and the date it last succeeded.

What is deliberately absent: an official careers URL that nobody has verified.
Where the collector probed an employer's own site and found no careers system,
that is reported as exactly that, and the row says the correct address is
unverified rather than offering one.

    python -m collector.source_audit            # write docs/data/source_audit.json
    python -m collector.source_audit --report   # print the readable table
"""
import argparse
import json
import sys
from datetime import datetime, timezone

from . import run as collector

# What each recorded reason means for her, in words rather than status codes.
MEANING = {
    "site_unreachable": ("the employer's own website did not respond to the "
                         "collector, so nothing could be read from it"),
    "no_careers_system_found": ("the website responded and was read, but no "
                                "careers system or vacancy list was found on the "
                                "pages probed"),
    "no_address": ("no website is configured for this employer, so there is "
                   "nothing to probe"),
    "read_failed": ("a careers system was found and the attempt to read it "
                    "failed, with the error recorded below"),
}

# A failure to read is not the same as having no vacancies. Saying so is the
# point of the whole file.
NOT_PROOF_OF_ZERO = ("This is a collection limitation, not a finding that the "
                     "employer has no vacancies.")


def row(company, source, discovery):
    """One employer's auditable record."""
    probe = discovery or {}
    found_system = (probe.get("source") or {})
    status = (source or {}).get("status") or "not_checked_yet"
    reason = probe.get("reason") or status

    return {
        "id": company["id"],
        "name": company.get("name"),
        "country": company.get("country") or "NL",
        # Configured, which is not the same as verified. The distinction is
        # kept explicitly rather than implied.
        "configured_website": company.get("domain"),
        "configured_careers_url": company.get("careers_url"),
        "configured_source": company.get("source"),
        "website_verified": bool(probe.get("checked_pages")) and
                            reason != "site_unreachable",
        "careers_url_verified": status == "ok",
        # Only where a response identified one. Nothing is read off a name.
        "recruitment_system": found_system.get("type"),
        "recruitment_system_host": found_system.get("host"),
        "vendor": probe.get("vendor"),
        # The pages the collector actually requested. This is the evidence for
        # a "not found": it says where it looked.
        "evidence_urls": probe.get("checked_pages") or [],
        "probed_at": probe.get("checked_at"),
        "status": status,
        "limitation": MEANING.get(reason, f"recorded reason: {reason}"),
        "detail": (source or {}).get("detail"),
        "last_success": (source or {}).get("last_success"),
        "vacancies_retained": (source or {}).get("vacancies_total") or 0,
        "means_no_vacancies": False if status != "ok" else None,
        "note": NOT_PROOF_OF_ZERO if status != "ok" else None,
    }


def build():
    companies = collector.load_json(
        collector.ROOT / "config" / "companies.json", {"companies": []})["companies"]
    sources = {item["id"]: item for item in
               collector.load_json(collector.SOURCES_FILE, {"sources": []})["sources"]}
    discovery = collector.load_json(collector.DISCOVERY_FILE, {})

    rows = [row(company, sources.get(company["id"]), discovery.get(company["id"]))
            for company in companies]
    unread = [item for item in rows if item["status"] != "ok"]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "employers_configured": len(rows),
        "readable": len(rows) - len(unread),
        "needing_attention": len(unread),
        "with_evidence_urls": sum(1 for item in unread if item["evidence_urls"]),
        "with_a_last_success": sum(1 for item in unread if item["last_success"]),
        "vacancies_retained_from_earlier_runs":
            sum(item["vacancies_retained"] for item in unread),
        "unverified_careers_url": sum(1 for item in unread
                                      if not item["careers_url_verified"]),
        "employers": rows,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", action="store_true",
                        help="print the readable table instead of writing the file")
    args = parser.parse_args(argv)
    audit = build()

    if args.report:
        unread = [item for item in audit["employers"] if item["status"] != "ok"]
        by_status = {}
        for item in unread:
            by_status.setdefault(item["status"], []).append(item)
        print(f"{audit['employers_configured']} employers configured, "
              f"{audit['readable']} read, {audit['needing_attention']} not")
        for status, items in sorted(by_status.items()):
            print(f"\n=== {status} ({len(items)})")
            for item in items:
                probed = len(item["evidence_urls"])
                print(f"  {item['id']:28} {str(item['name'])[:26]:28} "
                      f"site={item['configured_website'] or '(none configured)':34} "
                      f"probed={probed:>2} last_ok={item['last_success'] or 'never':10} "
                      f"kept={item['vacancies_retained']}")
        return 0

    path = collector.DATA_DIR / "source_audit.json"
    collector.save_json(path, audit)
    print(f"wrote {path}: {audit['needing_attention']} employers needing attention, "
          f"{audit['with_evidence_urls']} with probe evidence, "
          f"{audit['vacancies_retained_from_earlier_runs']} vacancies retained")
    return 0


if __name__ == "__main__":
    sys.exit(main())
