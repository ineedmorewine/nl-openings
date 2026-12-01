"""Careers-system adapters.

Each entry in ADAPTERS exposes:
  fetch(net, params, strict) -> list of job dicts with keys
      ext_id, title, location, url, posted_at (YYYY-MM-DD or None), description (optional)
  describe(net, params, job) -> dict with description and optional url/location/posted_at
      (only for adapters whose listing does not include the ad text)
Only Dutch jobs are returned; 'strict' means unknown locations are dropped.
"""
from types import SimpleNamespace

from . import (amazon, bamboohr, careerpage, greenhouse, jobfeed, jsonld, lever,
               personio, recruitee, rmk,
               sitemap, smartrecruiters, teamtailor, vendors, workable, workday)

ADAPTERS = {
    "amazon": amazon,
    "bamboohr": bamboohr,
    "careerpage": careerpage,
    "greenhouse": greenhouse,
    "icims": SimpleNamespace(fetch=vendors.icims_fetch, describe=vendors.icims_describe),
    "jsonld": jsonld,
    "lever": lever,
    # No describe step: see the note in vendors.py on Oracle postings.
    "oracle": SimpleNamespace(fetch=vendors.oracle_fetch),
    # A feed the employer publishes on purpose: complete, and it
    # carries each description without opening a page per vacancy.
    "jobfeed": SimpleNamespace(fetch=jobfeed.fetch),
    "personio": personio,
    "phenom": SimpleNamespace(fetch=vendors.phenom_fetch),
    "recruitee": recruitee,
    "sitemap": sitemap,
    "rmk": rmk,
    "smartrecruiters": smartrecruiters,
    "teamtailor": teamtailor,
    "workable": workable,
    "workday": workday,
}
