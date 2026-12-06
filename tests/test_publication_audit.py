"""The privacy audit, against the failure that stopped production.

Run 47521922154 collected 1,494 vacancies in about 150 minutes and published
none of them. The audit refused over "154 verbatim CV quotations", the recovery
command refused over 134, and every one of those strings was employer
advertisement text held under a language-evidence key the allow-list had not
been told about. Four consecutive scheduled runs failed the same way, and the
site served data from 2 December throughout.

The audit was right to be suspicious of long prose and wrong about what it had
found. These tests fix both halves in place: it must still refuse a real CV
leak, and it must not refuse the employer's own words.
"""
import json
import os
import unittest

from collector import audit, language
from collector.run import bring_up_to_date

CHECKPOINT = os.path.join(os.path.dirname(__file__), "..", "data", "partial.json")

# A sentence shaped like the ones that really were published, from her CV,
# written here as a test fixture and nowhere near the published files.
A_CV_SENTENCE = (
    "Coordinated a weekly portfolio of full truckload shipments between Turkiye "
    "and the European Union, owning carrier selection, rate negotiation and the "
    "operational relationship with each account from booking through to delivery "
    "and invoice reconciliation, across twenty-one countries."
)

AN_ADVERTISEMENT = (
    "wat ga je doen je plant ritten voor onze klanten in de benelux je koopt "
    "vervoer in bij charters en onderhandelt tarieven je bewaakt zendingen van "
    "laden tot lossen en je bent het operationele aanspreekpunt voor de klant "
    "wat wij bieden een goed salaris vakantiegeld een pensioenregeling reiskosten "
    "en de mogelijkheid om door te groeien binnen een internationaal bedrijf"
)


def record(language_block=None, ident="x:1"):
    return {"id": ident, "company_id": "x", "company": "X", "country": "NL",
            "title": "Transportplanner", "url": "https://x.example/1",
            "location": "Rotterdam", "first_seen": "2026-12-05",
            "last_seen": "2026-12-05", "rules": "r",
            "match": {"score": 60, "language": language_block or {}}}


class ALeakIsStillRefused(unittest.TestCase):
    """The protection the audit exists for, unchanged."""

    def test_a_cv_field_refuses_on_sight(self):
        job = record()
        job["match"]["responsibilities"] = [{"id": "a", "label": "b",
                                             "cv": A_CV_SENTENCE}]
        report = audit.privacy([job], {})
        self.assertEqual(report["cv_fields"], 1)
        with self.assertRaises(audit.PublicationRefused):
            audit.must_be_publishable({"privacy": report})

    def test_cv_prose_under_an_innocent_key_is_refused(self):
        # The leak this audit was written for would not announce itself with a
        # field called "cv". What gives it away is that it is long and it is
        # not in the employer's advertisement.
        job = record({"evidence_note": A_CV_SENTENCE})
        report = audit.privacy([job], {"x:1": AN_ADVERTISEMENT})
        self.assertEqual(report["unattributed_prose"], 1)
        self.assertEqual(report["unattributed_fields"], ["evidence_note"])
        with self.assertRaises(audit.PublicationRefused):
            audit.must_be_publishable({"privacy": report})

    def test_cv_prose_is_refused_under_a_language_key_too(self):
        # A field name must not be able to excuse the content under it.
        job = record({"dutch_mandatory": A_CV_SENTENCE})
        report = audit.privacy([job], {"x:1": AN_ADVERTISEMENT})
        self.assertEqual(report["unattributed_prose"], 1)

    def test_a_raw_description_is_refused(self):
        job = record()
        job["match"]["description"] = AN_ADVERTISEMENT
        report = audit.privacy([job], {})
        self.assertEqual(report["raw_submission_text"], 1)
        with self.assertRaises(audit.PublicationRefused):
            audit.must_be_publishable({"privacy": report})

    def test_the_refusal_says_where_to_look(self):
        job = record({"some_new_field": A_CV_SENTENCE})
        report = audit.privacy([job], {"x:1": AN_ADVERTISEMENT})
        with self.assertRaises(audit.PublicationRefused) as refused:
            audit.must_be_publishable({"privacy": report})
        # An allow-list fails silently when a new field appears. This names it.
        self.assertIn("some_new_field", str(refused.exception))


class TheEmployersOwnWordsAreNotALeak(unittest.TestCase):

    def test_a_long_quotation_from_the_advertisement_is_allowed(self):
        quotation = AN_ADVERTISEMENT[:260]
        self.assertGreater(len(quotation), audit.PROSE_LIMIT)
        job = record({"dutch_mandatory": quotation})
        report = audit.privacy([job], {"x:1": AN_ADVERTISEMENT})
        self.assertEqual(report["unattributed_prose"], 0)
        self.assertEqual(report["employer_evidence"], 1)
        audit.must_be_publishable({"privacy": report})

    def test_evidence_is_now_bounded_so_the_question_rarely_arises(self):
        # The windows were 240 characters because the advertisement had no full
        # stop to end the sentence on. A bounded window sits under the limit.
        found = language.requirements(
            "wij vragen vloeiend nederlands in woord en geschrift " + AN_ADVERTISEMENT,
            "nl")
        for key, value in (found.get("evidence") or {}).items():
            self.assertLessEqual(len(value), language.EVIDENCE_LIMIT, key)

    def test_the_window_is_centred_on_the_match_not_ended_by_it(self):
        text = ("x" * 400) + " vloeiend nederlands vereist " + ("y" * 400)
        found = language.requirements(text, "nl")
        evidence = " ".join((found.get("evidence") or {}).values())
        self.assertIn("vloeiend nederlands", evidence)
        self.assertIn("y", evidence)


class TheFailureFromRun47521922154(unittest.TestCase):
    """The production dataset that could not be published, audited again.

    This reads the checkpoint the failing run left behind, which is in the
    repository, so the test is the real 1,494 records rather than a synthetic
    stand-in. It skips if the checkpoint is not on the machine.
    """

    @classmethod
    def setUpClass(cls):
        if not os.path.exists(CHECKPOINT):
            raise unittest.SkipTest("no checkpoint on this machine")
        with open(CHECKPOINT, encoding="utf-8") as handle:
            cls.checkpoint = json.load(handle)

    def test_the_checkpoint_is_production_sized(self):
        self.assertGreater(len(self.checkpoint["jobs"]), 1000)

    def test_it_publishes_once_the_stale_evidence_is_bounded(self):
        jobs = bring_up_to_date(json.loads(json.dumps(self.checkpoint["jobs"])))
        report = audit.privacy(jobs, self.checkpoint.get("descriptions") or {})
        self.assertEqual(report["cv_fields"], 0)
        self.assertEqual(report["raw_submission_text"], 0)
        self.assertEqual(report["unattributed_prose"], 0,
                         report.get("unattributed_examples"))
        audit.must_be_publishable({"privacy": report})

    def test_the_same_records_were_refused_before_the_fix(self):
        # Without the publish-time bound, the oversized quotations are there to
        # be found. This is the state production was stuck in.
        jobs = json.loads(json.dumps(self.checkpoint["jobs"]))
        long_ones = sum(
            1 for job in jobs for name, item in audit._walk(job)
            if isinstance(item, str) and len(item) > audit.PROSE_LIMIT
            and name not in audit.LONG_IS_FINE)
        self.assertGreater(long_ones, 100)
