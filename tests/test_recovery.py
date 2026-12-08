"""Recovery, resumption and the honesty of a publication.

Four scheduled runs failed in a row on 4 and 5 December and the site served
2 December data throughout. Two separate faults did that, and each one has its
own tests here.

The first: the audit refused the publication, so `--assemble` refused it too,
and the only thing the runs committed was the checkpoint. That one is in
test_publication_audit.py.

The second is here. The order employers are read in comes from their
checked_at, which lived only in the published file. With publication refused,
every employer still read 2 December, so each run re-read the same first 161
employers and the last 71 were never reached at all. And the save step
committed the checkpoint and exited zero, which reported a successful update of
data that had not moved.
"""
import json
import unittest

from collector import run as collector_run
from collector import verify


def source(cid, checked_at, status="ok"):
    return {"id": cid, "name": cid.upper(), "group": "road_rail",
            "entities": [], "extra_keywords": [],
            "checked_at": checked_at, "status": status}


def job(cid, number=1):
    return {"id": f"{cid}:{number}", "company_id": cid, "title": "Planner",
            "country": "NL", "url": f"https://{cid}.example/{number}"}


class TheNextRunResumesWhereTheLastOneStopped(unittest.TestCase):
    """Progress has to survive a publication that was refused."""

    def setUp(self):
        self.published_jobs = [job("alpha"), job("beta"), job("gamma")]
        self.published_sources = {
            "alpha": source("alpha", "2026-12-02"),
            "beta": source("beta", "2026-12-02"),
            "gamma": source("gamma", "2026-12-02"),
        }

    def merge(self, checkpoint):
        original = collector_run.load_json
        collector_run.load_json = lambda path, default=None: (
            checkpoint if path == collector_run.PARTIAL_FILE else original(path, default))
        try:
            return collector_run._with_checkpoint(self.published_jobs,
                                                  self.published_sources)
        finally:
            collector_run.load_json = original

    def test_an_employer_the_checkpoint_reached_is_brought_forward(self):
        jobs, sources = self.merge({
            "sources": [source("alpha", "2026-12-05")],
            "jobs": [job("alpha", 1), job("alpha", 2)],
        })
        self.assertEqual(sources["alpha"]["checked_at"], "2026-12-05")
        # Its old record is replaced by the newer pair, not added to.
        self.assertEqual(sorted(j["id"] for j in jobs if j["company_id"] == "alpha"),
                         ["alpha:1", "alpha:2"])

    def test_an_employer_the_checkpoint_never_reached_keeps_its_publication(self):
        jobs, sources = self.merge({
            "sources": [source("alpha", "2026-12-05")],
            "jobs": [job("alpha", 1)],
        })
        self.assertEqual(sources["gamma"]["checked_at"], "2026-12-02")
        self.assertIn("gamma:1", [j["id"] for j in jobs])

    def test_the_unread_employers_are_read_first_next_time(self):
        _, sources = self.merge({
            "sources": [source("alpha", "2026-12-05"), source("beta", "2026-12-05")],
            "jobs": [job("alpha"), job("beta")],
        })
        companies = [{"id": cid, "name": cid} for cid in ("alpha", "beta", "gamma")]
        order = [c["id"] for c in
                 collector_run.least_recently_checked_first(companies, sources)]
        self.assertEqual(order[0], "gamma")

    def test_an_employer_the_checkpoint_only_deferred_is_not_counted_as_read(self):
        # A deferred entry carries a checked_at but no real result. Treating it
        # as progress would mark an employer read that was never opened.
        jobs, sources = self.merge({
            "sources": [source("alpha", "2026-12-05", status="not_checked_yet")],
            "jobs": [],
        })
        self.assertEqual(sources["alpha"]["checked_at"], "2026-12-02")
        self.assertIn("alpha:1", [j["id"] for j in jobs])

    def test_a_missing_or_broken_checkpoint_changes_nothing(self):
        for broken in (None, {}, {"jobs": []}, "not a checkpoint"):
            jobs, sources = self.merge(broken)
            self.assertEqual(len(jobs), 3)
            self.assertEqual(sources["alpha"]["checked_at"], "2026-12-02")

    def test_merging_twice_is_the_same_as_merging_once(self):
        checkpoint = {"sources": [source("alpha", "2026-12-05")],
                      "jobs": [job("alpha", 1), job("alpha", 2)]}
        once_jobs, once_sources = self.merge(checkpoint)
        self.published_jobs, self.published_sources = once_jobs, once_sources
        twice_jobs, twice_sources = self.merge(checkpoint)
        self.assertEqual(sorted(j["id"] for j in once_jobs),
                         sorted(j["id"] for j in twice_jobs))
        self.assertEqual(once_sources["alpha"], twice_sources["alpha"])


class APublicationHasToProveItself(unittest.TestCase):
    """The checks the workflow runs against the files actually being served."""

    def published(self, tmp, jobs=3, run="99", when="2026-12-06T01:00+00:00",
                  privacy=None, records=None):
        data = tmp / "docs" / "data"
        data.mkdir(parents=True, exist_ok=True)
        (data / "jobs.json").write_text(json.dumps({
            "generated_at": when, "collection_run": run,
            "coverage": {"employers_configured": 232, "checked_in_this_run": 161,
                         "deferred_to_a_later_run": 71, "complete": False},
            "jobs": [dict(job("alpha", n), country="NL") for n in range(jobs)],
        }))
        (data / "sources.json").write_text(json.dumps(
            {"generated_at": when, "sources": [source("alpha", "2026-12-06")]}))
        (data / "privacy_audit.json").write_text(json.dumps({
            "collection_run": run,
            "vacancy_records": records if records is not None else jobs,
            "privacy": privacy or {"cv_fields": 0, "unattributed_prose": 0,
                                   "raw_submission_text": 0},
        }))
        verify.PUBLISHED = data

    def setUp(self):
        import tempfile
        from pathlib import Path
        self.was = verify.PUBLISHED
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        verify.PUBLISHED = self.was

    def test_a_publication_from_this_run_passes(self):
        self.published(self.tmp, run="99")
        problems, facts = verify.check(run_id="99", was=3)
        self.assertEqual(problems, [])
        self.assertEqual(facts["vacancies"], 3)

    def test_data_from_an_earlier_run_fails_however_much_was_committed(self):
        # This is run 47521922154 exactly: a commit happened, the site did not
        # move, and the save step said success.
        self.published(self.tmp, run="46850587770")
        problems, _ = verify.check(run_id="47521922154", was=1641)
        self.assertTrue(any("did not publish" in p for p in problems))

    def test_an_incomplete_collection_cannot_replace_a_fuller_one(self):
        self.published(self.tmp, jobs=3, run="99")
        problems, _ = verify.check(run_id="99", was=1641)
        self.assertTrue(any("must not replace a fuller one" in p for p in problems))

    def test_files_from_different_moments_are_not_one_dataset(self):
        self.published(self.tmp, run="99")
        data = verify.PUBLISHED
        payload = json.loads((data / "sources.json").read_text())
        payload["generated_at"] = "2026-11-01T00:00+00:00"
        (data / "sources.json").write_text(json.dumps(payload))
        problems, _ = verify.check(run_id="99", was=3)
        self.assertTrue(any("not one dataset" in p for p in problems))

    def test_counts_that_disagree_are_caught(self):
        self.published(self.tmp, jobs=3, run="99", records=99)
        problems, _ = verify.check(run_id="99", was=3)
        self.assertTrue(any("the audit counted" in p for p in problems))

    def test_the_audits_own_verdict_is_read_back_from_what_is_served(self):
        self.published(self.tmp, run="99",
                       privacy={"cv_fields": 2, "unattributed_prose": 0,
                                "raw_submission_text": 0})
        problems, _ = verify.check(run_id="99", was=3)
        self.assertTrue(any("CV fields" in p for p in problems))

    def test_missing_published_files_are_a_failure_not_a_pass(self):
        verify.PUBLISHED = self.tmp / "nothing"
        problems, facts = verify.check(run_id="99")
        self.assertEqual(facts, {})
        self.assertEqual(len(problems), 3)

    def test_a_publication_with_no_vacancies_fails(self):
        self.published(self.tmp, jobs=0, run="99")
        problems, _ = verify.check(run_id="99")
        self.assertTrue(any("no vacancies" in p for p in problems))


class TheSaveStepCannotConflictWithItself(unittest.TestCase):
    """Run 47585624932 collected for 158 minutes, published, passed
    verification, and then threw the result away: its commit deletes the
    checkpoint after a successful publication while an overlapping run had
    modified it, and no merge strategy resolves a modify/delete. The step
    rebased, aborted, pushed a branch that was behind, and gave up.

    The generated files are a run's product, not a shared edit, so the fix is
    to replay them on top of the remote rather than to merge them. These tests
    read the workflow, because that is where the logic lives.
    """

    @classmethod
    def setUpClass(cls):
        import os
        here = os.path.dirname(__file__)
        with open(os.path.join(here, "..", ".github", "workflows", "daily.yml"),
                  encoding="utf-8") as handle:
            cls.workflow = handle.read()

    def test_the_outputs_are_replayed_onto_the_remote_not_rebased(self):
        save = self.workflow[self.workflow.index("- name: Save results"):]
        self.assertIn("git reset --hard FETCH_HEAD", save)
        self.assertNotIn("git rebase", save)

    def test_a_push_is_retried_with_a_growing_pause(self):
        save = self.workflow[self.workflow.index("- name: Save results"):]
        self.assertIn("sleep $((attempt * 15))", save)
        self.assertIn("Could not save results after three attempts.", save)

    def test_verification_decides_whether_docs_data_is_committed(self):
        # The verification used to be a step that failed after the fact, and it
        # watched a 577-vacancy recovery replace 1,641 published vacancies.
        self.assertIn('PUBLISH: ${{ steps.verify.outputs.publish }}', self.workflow)
        save = self.workflow[self.workflow.index("- name: Save results"):]
        self.assertIn('if [ "$PUBLISH" != "yes" ]', save)
        # Restoring docs/data from the run's own checkout was the wrong
        # instrument, and it reverted the site: run 48016662205 started before
        # run 48010481424 published, so its checkout held the older dataset and
        # replaying that over the remote dropped the site from 1,656 vacancies
        # to 1,653. An unverified run must leave docs/data alone entirely.
        self.assertNotIn("git checkout -- docs/data", save)
        self.assertIn("PUBLISH_DATA=no", save)
        self.assertIn('if [ "$PUBLISH_DATA" = "yes" ]', save)
        self.assertIn("git add -A -- data", save)

    def test_an_unverified_run_never_writes_the_published_vacancies(self):
        save = self.workflow[self.workflow.index("- name: Save results"):]
        # The copy is taken only when the vacancies are to be published, so
        # there is nothing to replay over a newer publication.
        self.assertIn('if [ "$PUBLISH_DATA" = "yes" ] && [ -d docs/data ]', save)

    def test_the_checkpoint_is_kept_even_when_nothing_is_published(self):
        # 150 minutes of reading is worth keeping whatever the verdict was,
        # because the next run resumes from it.
        save = self.workflow[self.workflow.index("- name: Save results"):]
        self.assertIn('cp -a "$keep/data" data', save)
        self.assertIn("Checkpoint only, nothing published", save)

    def test_the_previous_count_is_taken_even_when_the_tests_fail(self):
        # It was skipped in run 47651514880, so --was arrived empty and the one
        # check that would have stopped the loss never ran.
        before = self.workflow[self.workflow.index("- name: Note what is published now"):]
        before = before[:before.index("- name: Collect")]
        self.assertIn("if: always()", before)


class AnUnknownPreviousCountIsNotAPass(unittest.TestCase):

    def test_a_missing_count_refuses_rather_than_skipping_the_check(self):
        problems, _ = verify.check(run_id=None, was=None)
        self.assertTrue(any("cannot be checked for losing records" in p
                            for p in problems))
