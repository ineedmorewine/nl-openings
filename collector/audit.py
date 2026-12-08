
"""An audit of what was published, in numbers only.

Several reports in this project have described the published data wrongly,
including mine. This file is written by the collection itself, from the
records it is about to publish, so the claims can be checked without taking
anyone's word for them. It carries counts and nothing else: no advertisement
text, no profile evidence, nothing about her.
"""

from .text import canonical_url, fold

# Fields a published vacancy may carry. Anything else is a leak until proven
# otherwise, which is why the audit counts them rather than ignoring them.
ALLOWED_JOB_FIELDS = {
    "id", "company_id", "company", "country", "title", "url", "location",
    "first_seen", "last_seen", "posted_at", "match", "labels", "labels_checked",
    "baseline", "rules", "submitted_by_hand", "issue", "also_listed_by",
    "source", "ext_id",
    # Which recruitment system it is advertised on, read from the vacancy's own
    # address. Separate from the employer's industry group, which says nothing
    # about where she will be filling in the form.
    "platform", "platform_label",
}

# Her profile evidence is recognised by shape, not by quoting it: this file is
# in the public repository too, and a list of her CV openings here would be a
# smaller copy of the exposure it exists to prevent.
#
# What a published record legitimately holds is short: identifiers, labels,
# titles, a sentence lifted from the advertisement. Long prose anywhere else is
# the signal, because that is what a CV bullet looks like when it leaks.
PROSE_LIMIT = 200

# Fields whose value is allowed to be long, because it belongs to the employer
# rather than to her.
LONG_IS_FINE = {"ad", "why", "evidence", "detail", "notes", "careers_note",
                # The employer's own wording of a requirement, and the advice
                # about what to do next. Neither is drawn from her CV: a
                # requirement verdict names a capability ("no evidence of
                # SAP"), never a line of her document.
                "stated", "recommendation_text", "systems_note", "education_note",
                "state_reason", "compatibility_text",
                # Addresses and the identifiers built from them are long by
                # nature and say nothing about her.
                "url", "id", "careers_url", "careers_link", "rendering"}


def _walk(value, key=None):
    """Every (key, value) pair anywhere inside a structure."""
    if isinstance(value, dict):
        for name, item in value.items():
            yield name, item
            yield from _walk(item, name)
    elif isinstance(value, list):
        for item in value:
            yield from _walk(item, key)


def privacy(jobs, descriptions=None):
    """What of hers, if anything, is about to be published.

    Long prose is the signal this started from, because a CV bullet is long
    prose. But so is a quotation from an advertisement, and the audit could not
    tell them apart: its only test was the length of a string under a key it
    did not recognise, and the count was reported as "verbatim CV quotations".
    Run 47521922154 refused to publish 1,494 vacancies over 154 of them, and
    every one was employer text held under a language-evidence key that the
    allow-list had never been told about. An allow-list of field names fails
    exactly when a new field appears, which is the moment it is needed.

    So length only raises the question, and attribution answers it: prose that
    occurs in the employer's own advertisement is the employer's, whatever key
    it sits under. Anything long that cannot be found there is reported with
    its field path and refuses the publication. `cv` fields and raw submission
    text remain refusals on sight.
    """
    descriptions = descriptions or {}
    cv_fields = 0
    raw_text = 0
    attributed = 0
    unattributed = []
    for job in jobs:
        advertisement = fold(descriptions.get(job.get("id")) or "")
        for name, item in _walk(job):
            if name == "cv":
                cv_fields += 1
            if name in ("description", "submitted_text"):
                raw_text += 1
            if not isinstance(item, str) or len(item) <= PROSE_LIMIT:
                continue
            if name in LONG_IS_FINE:
                continue
            if advertisement and (item in advertisement or fold(item) in advertisement):
                attributed += 1
            else:
                unattributed.append({"record": job.get("id"), "field": name,
                                     "length": len(item)})
    unexpected = sorted({field for job in jobs for field in job
                         if field not in ALLOWED_JOB_FIELDS})
    return {
        "records_checked": len(jobs),
        "cv_fields": cv_fields,
        # Long prose found word for word in the employer's own advertisement.
        "employer_evidence": attributed,
        # Long prose that could not be traced to the advertisement. This is
        # what refuses a publication, and it names where it was found so the
        # cause can be fixed rather than allow-listed.
        "unattributed_prose": len(unattributed),
        "unattributed_fields": sorted({item["field"] for item in unattributed}),
        "unattributed_examples": unattributed[:10],
        "raw_submission_text": raw_text,
        "unexpected_fields": unexpected,
    }


def manifest(jobs, sources, run_id, commit, generated_at, descriptions=None,
             coverage=None):
    """Aggregate figures for the whole publication, all reconcilable."""
    by_country, missing, duplicates = {}, 0, 0
    seen = set()
    relevant = {}
    for job in jobs:
        where = (job.get("match") or {}).get("country") or job.get("country")
        if where in ("NL", "DE", "UNKNOWN"):
            by_country[where] = by_country.get(where, 0) + 1
        else:
            missing += 1
        # The same canonicalisation the deduplication uses. Stripping the query
        # here counted 169 Noerpel vacancies as duplicates of one another,
        # because that is exactly what tells them apart.
        key = canonical_url(job.get("url"))
        if key and key in seen:
            duplicates += 1
        seen.add(key)
        match = job.get("match") or {}
        if (match.get("score") or 0) >= 55 and (match.get("core_duties") or []):
            relevant[where] = relevant.get(where, 0) + 1
    statuses = {}
    for entry in sources:
        state = entry.get("status") or "unknown"
        statuses[state] = statuses.get(state, 0) + 1
    return {
        "generated_at": generated_at,
        "collection_run": run_id,
        "coverage": coverage or {},
        "commit": commit,
        "vacancy_records": len(jobs),
        "by_country": by_country,
        "records_missing_country": missing,
        "duplicate_records": duplicates,
        "obsolete_nl_jobs_fields": sum(1 for e in sources if "nl_jobs" in e),
        "sources_by_status": statuses,
        "relevant_matches_by_country": relevant,
        "descriptions_read_by_source": {
            e["id"]: e.get("descriptions_read", 0) for e in sources
            if e.get("descriptions_read")},
        "privacy": privacy(jobs, descriptions),
        "publication_verified": None,
    }


class PublicationRefused(Exception):
    """Raised when the audit says this must not be published."""


def must_be_publishable(report):
    """Stop a publication that would expose her, rather than report it later."""
    checks = report["privacy"]
    problems = []
    if checks["cv_fields"]:
        problems.append(f"{checks['cv_fields']} cv fields")
    if checks.get("unattributed_prose"):
        where = ", ".join(checks.get("unattributed_fields") or []) or "unknown fields"
        problems.append(f"{checks['unattributed_prose']} long strings that are not in "
                        f"the employer's advertisement ({where})")
    if checks["raw_submission_text"]:
        problems.append(f"{checks['raw_submission_text']} raw descriptions")
    if problems:
        raise PublicationRefused("refusing to publish: " + ", ".join(problems))
