"""One record per configured employer, saying exactly how well we can watch it.

The point of this file is that "attempted" and "monitored" are different
things, and so are "checked and found nothing" and "could not be checked".
Everything here is written from what the collection actually did, never from
the configuration's intentions.
"""
from .sponsorship import employer_status

# What we can honestly say about an employer, in the order we would rather be in.
STATES = {
    "monitored": "Successfully inspected, relevant vacancies found",
    "read_nothing_relevant": "Successfully inspected, no relevant vacancies found",
    "zero_open": "Successfully inspected, no open vacancies",
    "partial": "Partially inspected, some listings unread",
    "unsupported_ats": "Careers page verified, its recruitment system is not supported",
    "incomplete": "Careers page found, reading it not finished",
    "no_careers_page": "Website verified, no careers page found",
    "unreachable": "Website could not be reached",
    "unidentified": "Company identity unresolved, no verified website",
    "none_published": "Checked by hand, the company publishes no vacancies anywhere",
    "elsewhere": "Checked by hand, recruits only through job boards or a parent group site",
    "set_aside": "Not an employer for this profession, left out on purpose",
}

# How a collection outcome maps onto those states.
FROM_STATUS = {
    "no_careers_system_found": "no_careers_page",
    "site_unreachable": "unreachable",
    "no_address": "unidentified",
    "read_failed": "incomplete",
}


def state_for(entry, vacancies, company=None):
    """The honest state of one employer, from its last collection result.

    Two of these come from looking at the site by hand rather than from the
    collection: a company that publishes nothing is not a company we failed to
    read, and one that turned out to sell trucks rather than move freight is
    not a gap in coverage.
    """
    company = company or {}
    if company.get("watch") is False:
        return "set_aside"
    if company.get("careers_status") == "none_published":
        return "none_published"
    # Checked by hand and found to recruit somewhere we cannot watch. This is
    # not a careers page we failed to find, so it does not belong among the
    # gaps still worth working on.
    if company.get("careers_status") in ("publishes_via_job_boards",
                                         "parent_group_recruitment_only"):
        return "elsewhere"
    if entry.get("status") == "ok":
        # "ok" on its own only ever meant the request succeeded. What matters
        # is whether vacancy listings were inspected and what came of them.
        if not vacancies:
            # Nothing published is two different findings. A page that offered
            # listings and had all of them discarded was inspected and found
            # nothing for her; only a page that offered none is advertising
            # nothing. The field is absent on entries written by older runs,
            # and those keep the reading they were given.
            if entry.get("listings_found"):
                return "read_nothing_relevant"
            return "zero_open"
        read = entry.get("descriptions_read") or 0
        relevant = entry.get("relevant_matches") or 0
        if relevant:
            return "monitored"
        if read or entry.get("reads_descriptions") is False:
            return "read_nothing_relevant"
        return "partial"
    return FROM_STATUS.get(entry.get("status"), "unidentified")


def state_reason(state, entry, vacancies):
    """Why this employer is in that state, counted from its own collection.

    The state alone invites the question. Six German sources sat under four
    different states and the page could not say what separated them.
    """
    listings = entry.get("listings_found")
    read = entry.get("descriptions_read") or 0
    relevant = entry.get("relevant_matches") or 0
    if state == "monitored":
        return f"{vacancies} vacancies kept, {relevant} relevant to her"
    if state == "read_nothing_relevant":
        if not vacancies and listings:
            return (f"{listings} listings offered, none kept: every one was "
                    "outside the countries watched or outside the profession")
        return f"{vacancies} vacancies kept, {read} descriptions read, none relevant to her"
    if state == "zero_open":
        return "the careers page was read and offered no listings"
    if state == "partial":
        return f"{vacancies} listings found, none of their descriptions read"
    if state in ("incomplete", "unreachable", "no_careers_page"):
        return (entry.get("detail") or "")[:160]
    return ""


def record(company, entry, last_ok, last_try, renders_in_browser, reads_descriptions):
    """Everything known about watching one employer, in one flat record."""
    entry = entry or {}
    vacancies = entry.get("vacancies_total") or entry.get("nl_jobs") or 0
    state = state_for(entry, vacancies, company)
    identity = employer_status(company)
    return {
        "id": company["id"],
        "brand": company.get("name"),
        "legal_entities": company.get("entities") or [],
        "identity": identity["state"],
        "identity_text": identity["text"],
        "website": company.get("domain") or "",
        "careers_url": entry.get("careers_link") or company.get("careers_url") or "",
        "ats": (entry.get("method") or "").split(" ")[0],
        "method": entry.get("method") or "",
        "needs_browser": bool(renders_in_browser),
        "reads_descriptions": bool(reads_descriptions),
        "vacancies": vacancies,
        "vacancies_by_country": entry.get("vacancies_by_country") or {},
        "relevant_matches": entry.get("relevant_matches") or 0,
        "descriptions_read": entry.get("descriptions_read") or 0,
        "last_attempt": last_try or entry.get("checked_at") or "",
        "last_success": last_ok or "",
        "state": state,
        "state_text": STATES[state],
        "state_reason": state_reason(state, entry, vacancies),
        "listings_found": entry.get("listings_found"),
        "why": (entry.get("detail") or entry.get("rendering") or "")[:200],
        "next_action": next_action(state, company, entry),
    }


def next_action(state, company, entry):
    """What would actually move this employer forward, in plain words."""
    if state in ("monitored", "zero_open", "read_nothing_relevant",
                 "none_published", "set_aside", "elsewhere"):
        return ""
    if state == "partial":
        return "Listings were found but their descriptions were not read"
    if state == "unidentified":
        return "Find and confirm the company's own website"
    if state == "unreachable":
        return "Check whether the site blocks us or is simply down"
    if state == "no_careers_page":
        return "Find the careers page by hand and pin it in the configuration"
    return "Finish reading the careers page that was found"


def summary(records):
    """The counts the page shows, each from the records themselves."""
    counts = {state: 0 for state in STATES}
    for item in records:
        counts[item["state"]] += 1
    return {
        "configured": len(records),
        "by_state": counts,
        "monitored": (counts["monitored"] + counts["zero_open"]
                      + counts["read_nothing_relevant"]),
        "needs_attention": sum(counts[state] for state in
                               ("partial", "unsupported_ats", "incomplete", "no_careers_page",
                                "unreachable", "unidentified")),
        "settled": sum(counts[state] for state in
                        ("none_published", "set_aside", "elsewhere")),
        "vacancies": sum(item["vacancies"] for item in records),
    }
