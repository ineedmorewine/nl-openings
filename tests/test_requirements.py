"""A requirement is a fact about the employer, never evidence about her.

The Uber Freight vacancy scored 100 of 100, and ten of those points were the
systems component: the advertisement asks for SAP, SAP was in the collector's
systems vocabulary, and finding the word counted as her having the skill. Her
CV does not mention SAP anywhere.
"""
import json
import unittest

from collector import candidate, requirements as rq

# The advertisement as the collector read it, flattened exactly as it arrives:
# no list markup, every item running into the next.
UBER_FREIGHT = (
    "Schedule: Full Time Job Type: Hybrid Salary Type: Salary Req #: 3764 About the Role "
    "Uber Freight is looking for Logistics Specialists with a background in the "
    "Transportation, Supply Chain or Logistics field. What the Candidate Will Do "
    "Use the Transportation Management System (TMS) to its fullest potential in order to "
    "facilitate the lifecycle of an order Effective and timely freight coverage and carrier "
    "selection through systemic routing guide and spot shipments Communicate effectively with "
    "all stakeholders throughout order lifecycle Monitoring and resolving shipment data errors "
    "Lead KPI review meetings with carriers to improve service Resolve carrier invoice "
    "discrepancies in TMS Basic Qualifications Minimum Vocational Education Level 4 (MBO-4) "
    "Fluent in English (minimum C1 level) 2+ years of related experience in transportation, "
    "logistics, or warehousing Experience worknig with SAP Must be based in the Netherlands "
    "and able to commute to Leusden 3 times per week Availability for full-time employment "
    "(5 working days per week) Preferred Qualifications Bachelor's degree in Transportation, "
    "Logistics or Supply Chain Management Proficiency in an additional language (German, "
    "French, Spanish or Italian) at a minimum B2 level Intermediate proficiency with TMS "
    "Basic understanding of BI tools and Tableau Intermediate proficiency with Google Workspace"
)


def verdicts(found, where):
    return {item["what"]: item["verdict"] for item in found[where]}


class TheUberFreightMatrix(unittest.TestCase):
    """Every row of the assessment this vacancy should produce."""

    @classmethod
    def setUpClass(cls):
        cls.found = rq.read(UBER_FREIGHT)
        cls.mandatory = verdicts(cls.found, "mandatory")
        cls.preferred = verdicts(cls.found, "preferred")

    def test_english_c1_is_met_by_her_c2(self):
        self.assertEqual(self.mandatory["English C1"], rq.MEETS)

    def test_two_years_is_met(self):
        self.assertEqual(self.mandatory["2 years of experience"], rq.MEETS)

    def test_sap_is_not_evidenced_rather_than_scored(self):
        self.assertEqual(self.mandatory["SAP"], rq.NOT_EVIDENCED)

    def test_the_residence_condition_is_a_blocker(self):
        self.assertEqual(self.mandatory["Must already be resident in the country"],
                         rq.DOES_NOT_MEET)

    def test_the_commute_is_not_feasible_from_istanbul(self):
        commute = next(key for key in self.mandatory if key.startswith("Commute"))
        self.assertEqual(self.mandatory[commute], rq.DOES_NOT_MEET)
        self.assertIn("3 days a week", commute)

    def test_mbo4_equivalence_is_unclear_not_a_pass_or_a_fail(self):
        self.assertEqual(self.mandatory["Vocational level"], rq.UNCLEAR)
        why = next(item["why"] for item in self.found["mandatory"]
                   if item["what"] == "Vocational level")
        self.assertIn("equivalence", why)

    def test_full_time_availability_is_met(self):
        self.assertEqual(self.mandatory["Full-time availability"], rq.MEETS)

    def test_a_preferred_transport_degree_is_not_a_mandatory_failure(self):
        self.assertEqual(self.preferred["Degree in a transport subject"], rq.DOES_NOT_MEET)
        self.assertNotIn("Degree in a transport subject", self.mandatory)

    def test_a_language_below_the_demanded_level_does_not_meet_it(self):
        # A level on file and below what is asked is a shortfall we can state.
        self.assertEqual(self.preferred["German B2"], rq.DOES_NOT_MEET)

    def test_tools_her_cv_never_mentions_are_not_evidenced(self):
        self.assertEqual(self.preferred["Tableau"], rq.NOT_EVIDENCED)
        self.assertEqual(self.preferred["Google Workspace"], rq.NOT_EVIDENCED)

    def test_her_own_tms_experience_meets_a_tms_requirement(self):
        self.assertEqual(self.preferred["TMS"], rq.MEETS)

    def test_the_blockers_are_the_two_location_conditions(self):
        kinds = sorted(item["kind"] for item in rq.blockers(self.found))
        self.assertEqual(kinds, ["commute", "residence"])

    def test_sap_is_reported_as_a_gap_not_as_a_blocker(self):
        self.assertIn("SAP", [item["what"] for item in rq.gaps(self.found)])
        self.assertNotIn("SAP", [item["what"] for item in rq.blockers(self.found)])


class RequirementsAreNotEvidence(unittest.TestCase):
    """The principle, on its own, for every kind of requirement."""

    def test_an_advertisement_asking_for_sap_proves_nothing_about_her(self):
        key, level, _ = candidate.system("deep experience with SAP S/4 required")
        self.assertEqual(key, "sap")
        self.assertEqual(level, candidate.ABSENT)

    def test_a_tool_she_has_is_held_not_merely_mentioned(self):
        key, level, _ = candidate.system("Alpega TMS day to day")
        self.assertEqual((key, level), ("alpega", candidate.HELD))

    def test_an_unrecognised_tool_is_unknown_rather_than_absent(self):
        key, level, _ = candidate.system("experience with Plantune required")
        self.assertIsNone(key)
        self.assertEqual(level, candidate.UNKNOWN)

    def test_a_warehouse_system_is_related_through_her_tms_work(self):
        key, level, why = candidate.system("WMS experience")
        self.assertEqual((key, level), ("wms", candidate.RELATED))
        self.assertIn("tms", why)

    def test_dutch_is_judged_at_its_lower_bound(self):
        # Dutch is A2 to B1, so a B1 demand is one level short rather than met.
        self.assertEqual(candidate.language("dutch", "B1")[0], candidate.RELATED)
        self.assertEqual(candidate.language("dutch", "A2")[0], candidate.HELD)
        self.assertEqual(candidate.language("dutch", "C1")[0], candidate.ABSENT)

    def test_her_years_are_never_rounded_up(self):
        self.assertEqual(candidate.MONTHS_OF_EXPERIENCE, 48)
        self.assertEqual(candidate.experience(4)[0], candidate.HELD)
        self.assertEqual(candidate.experience(8)[0], candidate.ABSENT)

    def test_no_number_of_years_is_unknown_rather_than_a_pass(self):
        self.assertEqual(candidate.experience(None)[0], candidate.UNKNOWN)


class UnlabelledRequirementsAreNotAssumedMandatory(unittest.TestCase):
    """Guessing in either direction either invents a blocker or hides one."""

    def test_an_advertisement_with_no_headings_labels_nothing_mandatory(self):
        found = rq.read("We are looking for someone with 2 years of experience "
                        "and fluent English who can use a TMS.")
        self.assertEqual(found["mandatory"], [])
        self.assertTrue(found["unlabelled"])
        self.assertEqual(rq.blockers(found), [])

    def test_a_dutch_advertisement_is_read_through_its_own_heading(self):
        found = rq.read("Wij vragen: minimaal 2 jaar ervaring in de logistiek. "
                        "Pluspunt: ervaring met SAP.")
        self.assertTrue(found["mandatory"])
        self.assertIn("SAP", [item["what"] for item in found["preferred"]])


class ProfessionalFitIsNotApplicationFeasibility(unittest.TestCase):
    """A person can be able to do a job and still fail a residence condition.
    One number cannot say both, and the score used to absorb everything."""

    def judge(self, title, text, group="road_rail"):
        from collector.assess import assess
        return assess(title, text, {"group": group, "name": "X", "country": "NL"}, "nl")

    def test_uber_freight_is_a_strong_fit_to_clarify_rather_than_a_perfect_match(self):
        got = self.judge("Logistics Specialist II, Netherlands", UBER_FREIGHT)
        self.assertEqual(got["recommendation"], "clarify_first")
        self.assertGreaterEqual(got["score"], 70)
        self.assertLess(got["score"], 90)
        what = [item["what"] for item in got["feasibility"]["blockers"]]
        self.assertIn("Must already be resident in the country", what)
        self.assertIn("SAP", [item["what"] for item in got["feasibility"]["gaps"]])

    def test_a_relocation_condition_is_not_an_outright_refusal(self):
        got = self.judge("Logistics Specialist II, Netherlands", UBER_FREIGHT)
        self.assertTrue(got["feasibility"]["relocation_only"])
        self.assertNotEqual(got["recommendation"], "unsuitable")

    def test_a_clean_strong_match_is_a_strong_opportunity(self):
        text = ("Wij vragen: 3 jaar ervaring in de logistiek. Je plant FTL en LTL ritten, "
                "koopt vervoer in bij charters, onderhandelt tarieven, bewaakt zendingen "
                "van laden tot lossen, bent het operationele aanspreekpunt voor klanten, "
                "voert KPI reviews en werkt in ons TMS. Standplaats Rotterdam. "
                "Je hebt ervaring met internationaal wegtransport en spoedzendingen.")
        got = self.judge("Transportplanner", text)
        self.assertEqual(got["feasibility"]["blockers"], [])
        self.assertIn(got["recommendation"], ("strong", "worth_applying"))

    def test_the_score_is_never_the_chance_of_being_hired(self):
        # The fit and the feasibility are separate fields, and the blockers
        # are named rather than subtracted from the number.
        got = self.judge("Logistics Specialist II, Netherlands", UBER_FREIGHT)
        self.assertIn("recommendation", got)
        self.assertIn("feasibility", got)
        self.assertEqual(got["feasibility"]["mandatory_total"], 7)
        self.assertEqual(got["feasibility"]["met"], 3)
