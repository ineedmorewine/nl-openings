"""Checks that her own words cannot reach a public place.

The repository is public. Fourteen CV bullet points were published verbatim
in 2,412 places before this was noticed, and a manual-import form briefly
would have published every description she pasted. These tests exist so that
neither can happen again by accident rather than by decision.
"""
import json
import pathlib
import re
import unittest

REPO = pathlib.Path(__file__).resolve().parents[1]

# The opening words of each bullet as her CV actually words it. Fragments, not
# whole sentences, so this file does not itself republish them.
# Recognised by shape, not by quoting her: this file is public too.
from collector.audit import PROSE_LIMIT, LONG_IS_FINE  # noqa: E402

# What a published vacancy record is allowed to carry.
PUBLIC_FIELDS = {
    "id", "company_id", "company", "country", "title", "url", "location",
    "first_seen", "last_seen", "posted_at", "match", "labels", "rules",
    "submitted_by_hand", "issue", "also_listed_by", "source", "ext_id",
    # Operational flags: when the posting was first seen and whether its
    # reading is current. Neither says anything about her.
    "baseline", "labels_checked",
    # Which recruitment system the vacancy is advertised on, read from its own
    # address. A fact about the employer's hiring tooling, not about her.
    "platform", "platform_label",
}

PUBLIC_PLACES = ["docs", "collector", "config", "README.md", ".github"]


def public_text():
    """Every text file a visitor to the repository can read."""
    for place in PUBLIC_PLACES:
        root = REPO / place
        paths = [root] if root.is_file() else sorted(root.rglob("*"))
        for path in paths:
            if not path.is_file() or path.suffix in (".png", ".jpg", ".ico", ".webp"):
                continue
            try:
                yield path, path.read_text(encoding="utf-8", errors="ignore").lower()
            except OSError:
                continue


class HerCvWordingIsNotPublic(unittest.TestCase):
    def test_no_public_file_quotes_her_cv(self):
        from collector import audit
        offenders = []
        for job in self.published():
            for name, item in audit._walk(job):
                if (isinstance(item, str) and len(item) > audit.PROSE_LIMIT
                        and name not in audit.LONG_IS_FINE):
                    offenders.append(f"{job.get('id')}:{name}")
        self.assertEqual(offenders, [], f"long prose published in {offenders[:3]}")

    def published(self):
        path = REPO / "docs" / "data" / "jobs.json"
        if not path.exists():
            self.skipTest("nothing published yet")
        return json.loads(path.read_text())["jobs"]

    def test_the_evidence_descriptors_are_short_enough_not_to_be_quotations(self):
        from collector.profile import RESPONSIBILITIES
        for item in RESPONSIBILITIES:
            self.assertLess(len(item["cv"]), 70, item["id"])

    def test_the_matching_still_explains_itself(self):
        """Removing the quotations must not remove the explanation."""
        from collector import assess
        result = assess.assess(
            "Transport Planner",
            "You plan daily road transport orders, book capacity from carriers, "
            "negotiate rates per lane and monitor shipments in transit.", {})
        verdict = result.get("match", result)
        matched = verdict["responsibilities"]
        self.assertTrue(matched)
        for item in matched:
            self.assertNotIn("cv", item, "profile evidence must stay private")
            self.assertTrue(item["id"], "the capability is named by a stable identifier")
            self.assertTrue(item["label"], "with a generic label")
            self.assertTrue(item["ad"], "and the advertisement's own sentence")


class OnlyApprovedFieldsArePublished(unittest.TestCase):
    def test_published_vacancies_carry_no_unexpected_field(self):
        path = REPO / "docs" / "data" / "jobs.json"
        if not path.exists():
            self.skipTest("nothing published yet")
        seen = set()
        for job in json.loads(path.read_text())["jobs"]:
            seen |= set(job)
        self.assertEqual(seen - PUBLIC_FIELDS, set(),
                         f"unapproved fields published: {seen - PUBLIC_FIELDS}")

    def test_no_raw_submission_text_is_published(self):
        """A pasted description belongs in the private inbox, never here."""
        path = REPO / "docs" / "data" / "jobs.json"
        if not path.exists():
            self.skipTest("nothing published yet")
        for job in json.loads(path.read_text())["jobs"]:
            self.assertNotIn("description", job)
            self.assertNotIn("submitted_text", job)

    def test_the_description_store_stays_out_of_the_published_folder(self):
        from collector import run
        self.assertNotIn("docs", str(pathlib.Path(run.DESCRIPTIONS_FILE).parent))


class NoPublicIssueIntake(unittest.TestCase):
    def test_there_is_no_issue_form_or_workflow_for_vacancies(self):
        """On a public repository an issue submission is public."""
        self.assertFalse((REPO / ".github/ISSUE_TEMPLATE/vacancy.yml").exists())
        self.assertFalse((REPO / ".github/workflows/vacancy.yml").exists())

    def test_no_workflow_prints_an_assessment_explanation(self):
        """Workflow logs on a public repository are public too."""
        for path in sorted((REPO / ".github" / "workflows").glob("*.yml")):
            body = path.read_text()
            self.assertNotIn('["cv"]', body, path.name)
            self.assertNotIn("responsibilities", body, path.name)


class NoCredentialIsCommitted(unittest.TestCase):
    SECRET = re.compile(r"gh[pousr]_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{20,}")

    def test_no_token_appears_in_any_public_file(self):
        offenders = [str(path.relative_to(REPO)) for path, body in public_text()
                     if self.SECRET.search(body)]
        self.assertEqual(offenders, [], f"credential-shaped text in {offenders}")

    def test_workflows_take_credentials_only_from_secrets(self):
        for path in sorted((REPO / ".github" / "workflows").glob("*.yml")):
            for line in path.read_text().splitlines():
                if "token" in line.lower() and "secrets." not in line \
                        and "github.token" not in line.lower():
                    self.assertNotRegex(line, r":\s*[A-Za-z0-9_\-]{20,}\s*$",
                                        f"{path.name}: {line.strip()}")


class EveryVacancyKnowsItsOwnCountry(unittest.TestCase):
    """91 German vacancies were published with the note "elsewhere in the
    Netherlands", because every record was read as Dutch."""

    def verdict(self, country, description):
        from collector import assess
        result = assess.assess("Disponent", description,
                               {"id": "x", "country": "DE", "entities": []}, country)
        return result.get("match", result)

    def test_a_german_vacancy_is_de_with_a_german_note(self):
        verdict = self.verdict("de", "Standort Bremen, Disposition von Transporten.")
        self.assertEqual(verdict["country"], "DE")
        self.assertNotIn("Netherlands", verdict["location_note"])

    def test_a_dutch_vacancy_is_nl_with_a_dutch_note(self):
        verdict = self.verdict("nl", "Standplaats Venlo, transportplanning.")
        self.assertEqual(verdict["country"], "NL")

    def test_no_location_leaves_the_country_unknown(self):
        verdict = self.verdict("unknown", "Planning of transport orders.")
        self.assertEqual(verdict["country"], "UNKNOWN")
        self.assertNotIn("Netherlands", verdict["location_note"])
        self.assertNotIn("Germany", verdict["location_note"])

    def test_the_country_says_where_it_came_from(self):
        self.assertIn("location", self.verdict("de", "Bremen")["country_from"])


class SourceStatisticsMeanWhatTheySay(unittest.TestCase):
    """L.I.T.'s feed delivered 100 vacancies with their descriptions and the
    source record said descriptions_read: 0."""

    def test_a_description_arriving_with_the_vacancy_counts_as_read(self):
        from collector import run
        source = __import__("inspect").getsource(run.collect_company)
        self.assertIn("descriptions_inline", source)
        self.assertIn("described_ok + inline", source)

    def test_no_internal_marker_reaches_a_published_record(self):
        path = REPO / "docs" / "data" / "jobs.json"
        if not path.exists():
            self.skipTest("nothing published yet")
        for job in json.loads(path.read_text())["jobs"]:
            for field in job:
                self.assertFalse(field.startswith("_"), field)

    def test_the_collector_writes_a_country_neutral_count(self):
        """Asserted on the collector, not on the published file: that file is
        only regenerated by a collection, and a collection runs these tests
        first, so asserting on it here would deadlock."""
        source = (REPO / "collector" / "run.py").read_text()
        self.assertIn('entry["vacancies_total"]', source)
        self.assertIn('entry["vacancies_by_country"]', source)
        self.assertIn("def _by_country", source)


class CorrectionsReachEveryPublishedRecord(unittest.TestCase):
    """A run reads about half the employers, so the published file was a
    mixture of shapes: 635 vacancies carried the country field while 975
    carried forward from older runs still held 2,163 profile descriptors."""

    def carried_forward(self):
        return [{
            "id": "old:1", "company_id": "x", "title": "Transport Planner",
            "url": "https://x/1", "location": "Venlo, NL",
            "match": {"score": 70, "location_note": "elsewhere in the Netherlands",
                      "responsibilities": [
                          {"id": "ftl_ltl", "label": "FTL", "ad": "you plan loads",
                           "cv": "Weekly FTL shipments for contracted Dutch accounts"}]},
        }, {
            "id": "old:2", "company_id": "y", "title": "Disponent",
            "url": "https://y/2", "location": "Bremen",
            "match": {"score": 60, "country": "DE",
                      "location_note": "elsewhere in the Netherlands",
                      "responsibilities": []},
        }, {
            "id": "old:3", "company_id": "z", "title": "Forwarder",
            "url": "https://z/3", "location": "",
            "match": {"score": 50, "responsibilities": []},
        }]

    def test_profile_descriptors_are_stripped_from_carried_records(self):
        from collector.run import bring_up_to_date
        for job in bring_up_to_date(self.carried_forward()):
            for item in job["match"].get("responsibilities") or []:
                self.assertNotIn("cv", item)

    def test_a_carried_record_gains_its_country(self):
        from collector.run import bring_up_to_date
        jobs = {j["id"]: j for j in bring_up_to_date(self.carried_forward())}
        self.assertEqual(jobs["old:1"]["match"]["country"], "NL")
        self.assertEqual(jobs["old:3"]["match"]["country"], "UNKNOWN")
        self.assertIn("country_from", jobs["old:1"]["match"])

    def test_a_german_record_loses_a_dutch_location_note(self):
        from collector.run import bring_up_to_date
        jobs = {j["id"]: j for j in bring_up_to_date(self.carried_forward())}
        self.assertNotIn("Netherlands", jobs["old:2"]["match"]["location_note"])

    def test_the_obsolete_source_field_is_no_longer_written(self):
        source = (REPO / "collector" / "run.py").read_text()
        self.assertNotIn('entry["nl_jobs"] =', source)
        self.assertIn('entry.pop("nl_jobs", None)', source)


class EveryRecordSaysWhichCountryEvenUnassessed(unittest.TestCase):
    """17 published records had no country at all: listing artefacts such as a
    "Send CV" link, which were never assessed and so had no match block."""

    def test_an_unassessed_record_still_names_its_country(self):
        from collector.run import bring_up_to_date
        jobs = bring_up_to_date([
            {"id": "a", "company_id": "x", "title": "Send CV", "location": "",
             "url": "https://x/apply", "match": None},
            {"id": "b", "company_id": "y", "title": "Send CV",
             "location": "Rotterdam", "url": "https://y/apply", "match": None},
        ])
        self.assertEqual(jobs[0]["country"], "UNKNOWN")
        self.assertEqual(jobs[1]["country"], "NL")

    def test_an_assessed_record_carries_the_country_on_the_record_too(self):
        from collector.run import bring_up_to_date
        job = bring_up_to_date([{
            "id": "c", "company_id": "z", "title": "Disponent", "location": "Bremen",
            "url": "https://z/1", "match": {"score": 60, "responsibilities": []}}])[0]
        self.assertEqual(job["country"], "DE")
        self.assertEqual(job["match"]["country"], "DE")

    def test_source_counts_are_written_before_the_file_is_saved(self):
        """L.I.T. published 100 vacancies while its source record said nought."""
        source = (REPO / "collector" / "run.py").read_text()
        counted = source.index("published_per_company = {}")
        saved = source.index("save_json(SOURCES_FILE")
        self.assertLess(counted, saved, "the counts must exist before the save")


class PublicationIsRefusedIfItWouldExposeHer(unittest.TestCase):
    """Several reports in this project described the published data wrongly,
    mine included. The collection now audits what it is about to publish and
    refuses rather than reporting the problem afterwards."""

    def job(self, **extra):
        base = {"id": "a", "company_id": "x", "title": "T", "url": "https://x/1",
                "country": "NL", "match": {"score": 70, "country": "NL",
                                           "core_duties": ["transport_planning"],
                                           "responsibilities": []}}
        base.update(extra)
        return base

    def test_a_clean_dataset_is_publishable(self):
        from collector import audit
        report = audit.manifest([self.job()], [{"id": "x", "status": "ok"}],
                                "1", "abc", "now")
        audit.must_be_publishable(report)
        self.assertEqual(report["privacy"]["cv_fields"], 0)

    def test_a_cv_field_refuses_publication(self):
        from collector import audit
        job = self.job()
        job["match"]["responsibilities"] = [
            {"id": "ftl_ltl", "label": "FTL", "ad": "loads", "cv": "anything"}]
        report = audit.manifest([job], [], "1", "abc", "now")
        with self.assertRaises(audit.PublicationRefused):
            audit.must_be_publishable(report)

    def test_long_prose_that_is_not_in_the_advertisement_refuses_publication(self):
        from collector import audit
        job = self.job()
        job["match"]["note"] = "x" * 400  # prose far too long for a record
        report = audit.manifest([job], [], "1", "abc", "now")
        # Length raises the question; attribution answers it. With no
        # advertisement to trace this to, it stays a suspect.
        self.assertEqual(report["privacy"]["unattributed_prose"], 1)
        self.assertEqual(report["privacy"]["unattributed_fields"], ["note"])
        with self.assertRaises(audit.PublicationRefused):
            audit.must_be_publishable(report)

    def test_raw_submission_text_refuses_publication(self):
        from collector import audit
        report = audit.manifest([self.job(description="the whole advert")],
                                [], "1", "abc", "now")
        with self.assertRaises(audit.PublicationRefused):
            audit.must_be_publishable(report)

    def test_the_manifest_reconciles_what_it_counts(self):
        from collector import audit
        report = audit.manifest([self.job()], [{"id": "x", "status": "ok"}],
                                "99", "sha", "now")
        self.assertEqual(report["vacancy_records"], 1)
        self.assertEqual(report["by_country"], {"NL": 1})
        self.assertEqual(report["records_missing_country"], 0)
        self.assertEqual(report["obsolete_nl_jobs_fields"], 0)
        self.assertEqual(report["collection_run"], "99")

    def test_an_unexpected_field_is_reported(self):
        from collector import audit
        report = audit.manifest([self.job(private_note="x")], [], "1", "a", "now")
        self.assertIn("private_note", report["privacy"]["unexpected_fields"])


class TheManualInboxIsNotPublic(unittest.TestCase):
    """A submission says which vacancy she is pursuing and when. On a public
    repository the issue tracker publishes that, so the inbox has to be a
    separate private repository and must never fall back to this one."""

    def test_no_inbox_configured_means_no_manual_import(self):
        from collector import manual
        self.assertIsNone(manual.inbox({}))
        self.assertEqual(manual.submissions({}), [])

    def test_the_public_repository_is_refused_as_an_inbox(self):
        from collector import manual
        with self.assertRaises(manual.InboxRefused):
            manual.inbox({"INBOX_REPO": "Ineedmorewine/NL-Openings",
                          "GITHUB_REPOSITORY": "ineedmorewine/nl-openings"})

    def test_a_private_inbox_is_accepted(self):
        from collector import manual
        self.assertEqual(
            manual.inbox({"INBOX_REPO": "ineedmorewine/vacancy-inbox",
                          "GITHUB_REPOSITORY": "ineedmorewine/nl-openings"}),
            "ineedmorewine/vacancy-inbox")

    def test_an_inbox_without_a_token_reads_nothing(self):
        from collector import manual
        self.assertEqual(manual.submissions({"INBOX_REPO": "x/private"}), [])


class AHandSubmittedGermanVacancyIsReadAsGerman(unittest.TestCase):
    """Every hand-submitted vacancy was assessed with Dutch rules, so a
    German one was told what the Dutch register says about its employer."""

    def test_the_stated_country_reaches_the_assessment(self):
        from collector import manual
        record = manual.build({"title": "Disponent (m/w/d)", "company": "Beispiel",
                               "country": "Germany", "location": "Duisburg",
                               "description": "Disposition von Transporten, "
                                              "gute Deutschkenntnisse erwuenscht."},
                              7, "2026-12-02")
        self.assertEqual(record["country"], "DE")
        self.assertEqual(record["match"]["country"], "DE")


class ANavigationLinkCannotSurviveAPublication(unittest.TestCase):
    """An employer whose page cannot be read keeps its last good records, so
    the five Duvenbeck menu entries could outlive the adapter correction that
    stopped collecting them. No publication may carry one."""

    def test_the_menu_entries_are_dropped_at_publication(self):
        from collector.run import bring_up_to_date
        kept = bring_up_to_date([
            {"id": "a", "title": "Alle Jobs Nach Standorten", "location": ""},
            {"id": "b", "title": "kaufmännische Stellen", "location": ""},
            {"id": "c", "title": "Berufskraftfahrer / Berufskraftfahrerin", "location": ""},
            {"id": "d", "title": "Disponent (m/w/d)", "location": "Duisburg"},
        ])
        self.assertEqual([job["id"] for job in kept], ["d"])
