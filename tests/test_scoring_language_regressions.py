"""Regression coverage for false language-friendly labels and stale match scores."""

import unittest

from collector.assess import ASSESSMENT_RULES, assess
from collector.language import classify, classify_level
from collector.run import refresh_stored_assessments


MAERSK_LANGUAGE_EXCERPT = (
    "The majority of the tasks are related to the coordination of US Army transports. "
    "Job requires to speak/write the Dutch language. "
    "You will organize, optimize and monitor inland transportation and coordinate with "
    "internal and external stakeholders. "
    "Fluency in both Dutch and English are required. "
    "Have previous experience in container business."
)


class MaerskLanguageRegression(unittest.TestCase):
    def test_mandatory_dutch_fluency_is_not_mislabelled_as_preferred(self):
        result = assess(
            "Transport Coordinator - Germany/Switzerland/US Military",
            MAERSK_LANGUAGE_EXCERPT,
            {"id": "maersk", "name": "Maersk", "group": "forwarders", "country": "NL"},
            "nl",
        )
        language = result["language"]
        self.assertEqual(language["level"], "dutch_high")
        self.assertTrue(language["gap"])
        self.assertEqual(language["compatibility"], "gap")
        self.assertFalse(language["english_friendly"])
        self.assertTrue(language["requires"]["mandatory"])
        self.assertEqual(language["requires"]["level"], "C1")
        self.assertNotEqual(language["level"], "dutch_preferred")

    def test_english_c1_requirement_is_separately_met_by_english_c2(self):
        result = assess(
            "Transport Coordinator",
            MAERSK_LANGUAGE_EXCERPT,
            {"id": "maersk", "name": "Maersk", "group": "forwarders", "country": "NL"},
            "nl",
        )
        mandatory_languages = {
            item["what"]: item["verdict"]
            for section in ("mandatory", "preferred", "unlabelled")
            for item in result["requirements"][section]
            if item["kind"] == "language"
        }
        self.assertEqual(mandatory_languages.get("English C1"), "meets")
        self.assertEqual(mandatory_languages.get("Dutch C1"), "does_not_meet")

    def test_a_german_vacancy_uses_the_german_language_axis(self):
        found = classify(
            "Sie koordinieren internationale Transporte. Gute Deutschkenntnisse sind erforderlich.",
            country="de",
        )
        self.assertEqual(found["local_language"], "german")
        self.assertEqual(classify_level(found), "german_b1")
        self.assertEqual(found["compatibility"], "borderline")

    def test_dutch_plus_but_not_required_is_not_counted_as_mandatory(self):
        found = classify("Dutch is a plus but not required.", country="nl")
        self.assertFalse(found["requirements"]["mandatory"])
        self.assertTrue(found["requirements"]["preferred"])
        self.assertEqual(found["compatibility"], "compatible")
        self.assertTrue(found["english_friendly"])

    def test_fluent_dutch_is_not_required_overrides_the_word_fluent(self):
        found = classify("Fluent Dutch is not required for this position.", country="nl")
        self.assertFalse(found["requirements"]["mandatory"])
        self.assertTrue(found["requirements"]["explicitly_not_required"])
        self.assertEqual(found["compatibility"], "compatible")
        self.assertTrue(found["english_friendly"])

    def test_dutch_a2_requirement_does_not_claim_english_is_enough(self):
        found = classify("Dutch A2 is required for this position.", country="nl")
        self.assertEqual(found["compatibility"], "compatible")
        self.assertFalse(found["english_friendly"])

    def test_a_dutch_vacancy_with_mandatory_german_b2_is_not_open_to_english_only(self):
        found = classify(
            "Transport planning for international customers. German B2 is required.",
            country="nl",
        )
        self.assertEqual(found["compatibility"], "gap")
        self.assertFalse(found["english_friendly"])
        self.assertTrue(found["additional_language"]["mandatory"])
        self.assertEqual(found["additional_language"]["level_demanded"], "B2")
        self.assertIn("German B2", found["additional_language_text"])

    def test_a_german_vacancy_with_mandatory_dutch_b2_is_a_language_gap(self):
        found = classify(
            "Sie koordinieren Transporte. Dutch B2 is required for communication with customers.",
            country="de",
        )
        self.assertEqual(found["compatibility"], "gap")
        self.assertTrue(found["additional_language"]["mandatory"])
        self.assertEqual(found["additional_language"]["level_demanded"], "B2")

    def test_explicit_english_workplace_is_compatible_when_local_language_is_unstated(self):
        found = classify("Our working language is English. You coordinate international transport.", country="nl")
        self.assertEqual(found["compatibility"], "compatible")
        self.assertTrue(found["english_friendly"])


class ExperienceNumberRegression(unittest.TestCase):
    def test_employer_100_year_history_is_not_zero_years_of_candidate_experience(self):
        result = assess(
            "Transport Coordinator",
            "Our company has more than 100 years of industry experience. "
            "You coordinate road transport orders and monitor deliveries.",
            {"id": "forwarder", "name": "Forwarder", "group": "forwarders", "country": "NL"},
            "nl",
        )
        self.assertNotIn("0 years", result["seniority_note"])
        self.assertNotIn("a level above her", result["seniority_note"])



class ScoringAuditRegression(unittest.TestCase):
    def test_six_non_overlapping_components_sum_to_one_hundred(self):
        from collector.scoring import WEIGHTS
        self.assertEqual(
            WEIGHTS,
            {
                "direct": 45,
                "transferable": 15,
                "experience": 15,
                "systems": 10,
                "industry": 10,
                "education": 5,
            },
        )
        self.assertEqual(sum(WEIGHTS.values()), 100)

    def test_component_total_plus_adjustments_equals_final_score(self):
        from collector.scoring import score_vacancy

        description = (
            "You plan daily FTL and LTL road shipments for international customers. "
            "You source carrier capacity, negotiate transport rates, monitor shipments "
            "from collection through delivery, resolve delays, communicate with carriers "
            "and customers, work in a TMS, review KPIs and check transport documents."
        )
        found = score_vacancy(
            "Teamlead Charter",
            description,
            {"id": "forwarder", "name": "Forwarder", "group": "forwarders"},
            "nl",
        )
        self.assertAlmostEqual(sum(found["parts"].values()), found["base_score"], places=1)
        self.assertEqual(
            found["score"],
            found["base_score"] + sum(item["delta"] for item in found["score_adjustments"]),
        )
        self.assertLessEqual(found["score"], 62)
        self.assertTrue(any(
            item["reason"] == "management-role ceiling"
            for item in found["score_adjustments"]
        ))

    def test_title_only_floor_and_cap_are_reported_as_adjustments(self):
        from collector.scoring import score_vacancy

        found = score_vacancy(
            "Transport Coordinator",
            "",
            {"id": "software", "name": "Software Vendor", "group": "software"},
            "nl",
        )
        self.assertEqual(found["confidence"], "title_only")
        self.assertTrue(found["score_adjustments"])
        self.assertEqual(
            found["score"],
            found["base_score"] + sum(item["delta"] for item in found["score_adjustments"]),
        )
        self.assertLessEqual(found["score"], 45)




class StoredAssessmentRegression(unittest.TestCase):
    COMPANY = {
        "id": "sample-forwarder",
        "name": "Sample Forwarder",
        "group": "forwarders",
        "country": "NL",
    }

    DESCRIPTION = (
        "You plan daily FTL and LTL road shipments for international customers. "
        "You source carrier capacity, negotiate buy rates and monitor shipments "
        "from collection through delivery. You communicate with customers and carriers "
        "when delays occur, update transport systems and check shipment documentation. "
        "You coordinate cross-border operations and work with internal teams. "
    ) * 3

    def test_stale_scores_are_recomputed_from_the_private_description_store(self):
        job = {
            "id": "sample-forwarder:123",
            "company_id": "sample-forwarder",
            "title": "Transport Planner",
            "location": "Rotterdam",
            "country": "NL",
            "labels": {"dutch_required": False},
            "labels_checked": True,
            "match": {
                "rules": "obsolete-rules",
                "score": 100,
                "confidence": "full",
            },
        }
        stats = refresh_stored_assessments(
            [job],
            {job["id"]: self.DESCRIPTION},
            [self.COMPANY],
        )
        self.assertEqual(stats["from_saved_description"], 1)
        self.assertEqual(job["match"]["rules"], ASSESSMENT_RULES)
        self.assertNotEqual(job["match"]["score"], 100)
        self.assertEqual(job["match"]["confidence"], "full")
        self.assertTrue(job["labels_checked"])

    def test_stale_score_without_saved_text_becomes_title_only_provisional(self):
        job = {
            "id": "sample-forwarder:456",
            "company_id": "sample-forwarder",
            "title": "Transport Planner",
            "location": "Rotterdam",
            "country": "NL",
            "match": {
                "rules": "obsolete-rules",
                "score": 100,
                "confidence": "full",
            },
        }
        stats = refresh_stored_assessments([job], {}, [self.COMPANY])
        self.assertEqual(stats["title_only_fallback"], 1)
        self.assertEqual(job["match"]["confidence"], "title_only")
        self.assertTrue(job["match"]["provisional"])
        self.assertLessEqual(job["match"]["score"], 45)
        self.assertFalse(job["labels_checked"])


if __name__ == "__main__":
    unittest.main()
