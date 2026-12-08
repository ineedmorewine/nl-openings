"""Whether a vacancy is logistics work, which is not the same as its score.

Stryker's "HR Operations Specialist (French and English)" was published on the
radar with shipment_monitoring as a core duty. Two faults put it there. The
pattern for that duty is the bare word `exception`, and the advertisement's
benefits section offers recognition for "exceptional achievements". And nothing
excluded it: off_target capped its score at 32 and left it on the list, because
lowering a number is not the same as excluding a job.

Every test here is one of the acceptance conditions for that work.
"""
import unittest

from collector import assess as assessment
from collector import platform, roles, scoring

FORWARDER = {"id": "x", "name": "A Forwarder", "group": "road_rail", "country": "NL"}

HR_ADVERTISEMENT = (
    "HR Operations Specialist. As part of our HR Operations team you support "
    "employees across EMEA with their questions. You monitor workload and "
    "service levels within the team, report on HR KPIs in Excel, and escalate "
    "issues to the HR Business Partner. What we offer: a pension plan, "
    "recognition of your performance, ideas, projects or other exceptional "
    "achievements can be submitted for various awards. We are a global company "
    "with an international supply chain of medical devices."
)

PLANNER_ADVERTISEMENT = (
    "Wat ga je doen. Als transportplanner plan je dagelijks ritten voor onze "
    "klanten in de Benelux. Je koopt vervoer in bij charters, onderhandelt "
    "tarieven en bewaakt zendingen van laden tot lossen. Je bent het "
    "operationele aanspreekpunt voor de klant bij afwijkingen in het transport "
    "en voert periodieke KPI reviews met vervoerders."
)


def judge(title, text, company=None, country="nl"):
    return assessment.assess(title, text, company or FORWARDER, country)


class TheStrykerVacanciesAreExcluded(unittest.TestCase):
    """Acceptance 1 and 2."""

    def test_neither_is_eligible_for_the_ordinary_feeds(self):
        for language in ("French and English", "German & English"):
            got = judge(f"HR Operations Specialist ({language})", HR_ADVERTISEMENT)
            self.assertEqual(got["relevance"], roles.EXCLUDED)
            self.assertEqual(got["relevance_why"], "a human resources role")

    def test_it_produces_no_transport_core_duty(self):
        got = judge("HR Operations Specialist (French and English)", HR_ADVERTISEMENT)
        self.assertEqual(got["core_duties"], [])

    def test_generic_office_monitoring_is_not_shipment_monitoring(self):
        found = {item["id"] for item in scoring.matched_responsibilities(
            "Operations Specialist", HR_ADVERTISEMENT)}
        self.assertNotIn("shipment_monitoring", found)

    def test_exceptional_achievements_is_not_an_exception_to_manage(self):
        found = {item["id"] for item in scoring.matched_responsibilities(
            "Specialist", "ideas, projects, or other exceptional achievements "
                          "can be submitted for various awards")}
        self.assertEqual(found, set())

    def test_monitoring_a_shipment_still_counts(self):
        found = {item["id"] for item in scoring.matched_responsibilities(
            "Coordinator", "you monitor shipment status from loading to delivery "
                           "and resolve transport exceptions")}
        self.assertIn("shipment_monitoring", found)

    def test_an_employers_own_services_are_not_this_jobs_duties(self):
        # Acceptance 2, last clause. The HR advertisement describes a global
        # supply chain of medical devices; that is the company, not the job.
        got = judge("HR Operations Specialist (French and English)", HR_ADVERTISEMENT)
        self.assertEqual(got["categories"], [])


class OtherProfessionsAreNotAcceptedForTheirTitles(unittest.TestCase):
    """Acceptance 3, 4 and 7."""

    def test_a_finance_role_at_a_forwarder_is_a_finance_role(self):
        got = judge("Finance Specialist Global Freight Forwarding",
                    "You prepare monthly reports for our freight forwarding "
                    "branches, reconcile invoices and support the controller.")
        self.assertEqual(got["relevance"], roles.EXCLUDED)
        self.assertIn("finance", got["relevance_why"])

    def test_operations_specialist_alone_establishes_nothing(self):
        for title in ("Security Operations Specialist", "IT Operations Specialist",
                      "Marketing Operations Specialist", "Payroll Operations Specialist"):
            got = judge(title, "You work in our operations team, monitor service "
                               "levels and report on performance in Excel.")
            self.assertEqual(got["relevance"], roles.EXCLUDED, title)

    def test_a_transport_capacity_planner_is_not_workforce_scheduling(self):
        got = judge("Capacity Planner Transport",
                    "Je plant de beschikbare vrachtwagens en charters tegen de "
                    "transportvraag, koopt extra vervoer in op de spotmarkt en "
                    "bewaakt de bezetting van ritten.")
        self.assertEqual(got["relevance"], roles.RELEVANT)
        self.assertIn("carrier_procurement", [c["id"] for c in got["categories"]])

    def test_workforce_planning_is_excluded(self):
        got = judge("Personeelsplanner",
                    "Je maakt de dienstplanning voor onze medewerkers en regelt "
                    "uitzendkrachten bij piekdrukte in het warehouse.")
        self.assertEqual(got["relevance"], roles.EXCLUDED)
        self.assertIn("people", got["relevance_why"])

    def test_pure_sales_is_not_logistics_operations(self):
        got = judge("Sales Manager Freight Forwarding",
                    "You win new accounts for our freight forwarding services "
                    "and own the commercial relationship.")
        self.assertEqual(got["relevance"], roles.EXCLUDED)

    def test_warehouse_floor_and_driving_roles_are_excluded(self):
        for title in ("Kommissionierer/in (m/w/d)", "LKW-Fahrer/in Nahverkehr",
                      "Heftruckchauffeur", "Warehouse Operative",
                      "Fachlagerist (m/w/d) Produktionslogistik"):
            got = judge(title, "Je werkt in ons warehouse en verwerkt zendingen "
                               "voor transport naar klanten in Europa.")
            self.assertEqual(got["relevance"], roles.EXCLUDED, title)


class GenuineLogisticsWorkStaysVisible(unittest.TestCase):
    """Acceptance 5 and 6."""

    def test_a_transport_planner_is_relevant(self):
        got = judge("Transportplanner", PLANNER_ADVERTISEMENT)
        self.assertEqual(got["relevance"], roles.RELEVANT)
        self.assertIn("road_transport", [c["id"] for c in got["categories"]])

    def test_a_thin_advertisement_for_a_named_profession_is_still_relevant(self):
        # The title names the profession; waiting for a duty to be spelled out
        # filed real planner vacancies as merely adjacent.
        got = judge("Transportplanner", "Standplaats Rotterdam. Fulltime. "
                                        "Wij zoeken een transportplanner voor ons "
                                        "team wegtransport.")
        self.assertEqual(got["relevance"], roles.RELEVANT)

    def test_each_profession_she_works_in_is_recognised(self):
        cases = {
            "forwarding": ("Senior Forwarder Import",
                           "Als expediteur verzorg je import zendingen, je boekt "
                           "vervoer en stemt af met douane agenten."),
            "import_export": ("Export Coordinator",
                              "You prepare export documentation, book freight and "
                              "coordinate customs clearance for shipments."),
            "rail_intermodal": ("Intermodal Planner",
                                "Je plant intermodale transporten over spoor en "
                                "binnenvaart en bewaakt de zendingen."),
            "control_tower": ("Control Tower Specialist",
                              "You monitor shipments in our control tower, manage "
                              "transport exceptions and keep customers informed."),
            "carrier_procurement": ("Carrier Procurement Specialist",
                                    "You source carriers for FTL freight, negotiate "
                                    "rates and buy transport on the spot market."),
            "customer_operations": ("Customer Service Representative Logistics",
                                    "You handle customer orders for shipments, "
                                    "monitor deliveries and resolve transport issues."),
        }
        for expected, (title, text) in cases.items():
            got = judge(title, text)
            self.assertIn(got["relevance"], (roles.RELEVANT, roles.ADJACENT), title)
            self.assertIn(expected, [c["id"] for c in got["categories"]], title)

    def test_a_hard_language_requirement_does_not_make_a_job_irrelevant(self):
        # Professional relevance and application feasibility stay separate.
        got = judge("Transportplanner", PLANNER_ADVERTISEMENT + " Je spreekt "
                    "vloeiend Nederlands in woord en geschrift, niveau C1.")
        self.assertEqual(got["relevance"], roles.RELEVANT)
        self.assertEqual(got["language"]["compatibility"], "gap")

    def test_a_vacancy_may_belong_to_several_categories(self):
        got = judge("Air Freight Export Forwarder",
                    "Als expediteur luchtvracht verzorg je export zendingen, "
                    "boek je vracht bij airlines en regel je douane documenten.")
        found = [c["id"] for c in got["categories"]]
        self.assertGreaterEqual(len(found), 2)
        self.assertIn("air_ocean", found)


class WhenTheEvidenceIsThin(unittest.TestCase):

    def test_an_unreadable_advertisement_goes_to_review_not_to_the_feeds(self):
        got = judge("Logistics Engineer", "")
        self.assertEqual(got["relevance"], roles.NEEDS_REVIEW)

    def test_a_generic_coordinator_with_no_evidence_is_not_invented_into_a_category(self):
        got = judge("Coordinator", "You coordinate with colleagues and suppliers "
                                   "and keep our records up to date.")
        self.assertEqual(got["categories"], [])
        self.assertEqual(got["relevance"], roles.EXCLUDED)


class ThePlatformComesFromEvidence(unittest.TestCase):
    """Acceptance 13, in part."""

    def test_known_systems_are_read_from_the_address(self):
        cases = {
            "https://dsv.wd3.myworkdayjobs.com/en-US/DSV/job/Planner_R-123": "workday",
            "https://job-boards.greenhouse.io/uberfreight/jobs/5483361008": "greenhouse",
            "https://jobs.smartrecruiters.com/Company/743999": "smartrecruiters",
            "https://career5.successfactors.eu/career?company=X": "successfactors",
            "https://careers.example.avature.net/jobs/12": "avature",
            "https://company.teamtailor.com/jobs/planner": "teamtailor",
            "https://x.fa.em2.oraclecloud.com/hcmUI/CandidateExperience/job/9": "oracle",
        }
        for url, expected in cases.items():
            self.assertEqual(platform.identify(url)[0], expected, url)

    def test_an_employers_own_page_is_not_dressed_up_as_a_system(self):
        found, label = platform.identify("https://werkenbij.example.nl/vacature/1",
                                         "careerpage")
        self.assertEqual(found, "company_site")
        self.assertIn("careers page", label.lower())

    def test_an_unrecognised_host_is_other_rather_than_a_guess(self):
        self.assertEqual(platform.identify("https://jobs.unknown-ats.co/1")[0], "other")

    def test_no_address_is_unknown(self):
        self.assertEqual(platform.identify("")[0], "unknown")
        self.assertEqual(platform.identify(None, "careerpage")[0], "unknown")
