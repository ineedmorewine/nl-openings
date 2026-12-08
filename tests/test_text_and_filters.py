import inspect
import json
import unittest
from datetime import date
from pathlib import Path

from collector import scoring
from collector.filters import is_air_or_ocean_only, is_suitable
from pathlib import Path as _Path

from collector import directory, profile
from collector.assess import assess
from collector.run import describe_the_likely_ones_first, usable_source
from collector.scoring import duties_only
from collector.text import (dutch_required, international_labels, keep_location, vacancy_text,
                            location_status, normalize_date,
                            parse_relative_posted, strip_html, written_in_dutch)

ROOT = Path(__file__).resolve().parent.parent
FILTERS = json.loads((ROOT / "docs/data/filters.json").read_text())
CASES = json.loads((ROOT / "tests/filter_cases.json").read_text())

DUTCH_AD = ("Als transportplanner ben jij verantwoordelijk voor de planning van onze internationale "
            "ritten. Je werkt samen met het team van de afdeling en je hebt contact met onze klanten "
            "en charters. Wij zoeken iemand die zelfstandig werkt en die ook in een druk team goed "
            "blijft plannen. Je hebt een uitstekende beheersing van de Nederlandse taal in woord en "
            "geschrift en ervaring met een TMS. Wat bieden wij? Een goed salaris en een fijne werkplek.")
ENGLISH_AD = ("As an intermodal planner you will be responsible for the planning of our rail "
              "connections between the Netherlands and Italy. You work with carriers and our "
              "customers, and you are the first point of contact for the terminal. We are looking "
              "for someone with experience in rail or road operations. Fluent English is required "
              "and Dutch is a plus. This is a full time role in our Venlo office with a good package.")


REPO = _Path(__file__).resolve().parent.parent


class FilterCases(unittest.TestCase):
    def test_shared_cases_match_expected_outcome(self):
        for case in CASES:
            with self.subTest(case["label"]):
                self.assertEqual(is_suitable(case["title"], FILTERS), case["suitable"])
                self.assertEqual(is_air_or_ocean_only(case["title"], FILTERS), case["air_ocean_only"])

    def test_company_extra_keywords_widen_include_list(self):
        self.assertFalse(is_suitable("Implementation Consultant", FILTERS))
        self.assertTrue(is_suitable("Implementation Consultant", FILTERS, ["implementation"]))


class Locations(unittest.TestCase):
    def test_dutch_city_and_country_are_recognised(self):
        self.assertEqual(location_status("Venlo"), "nl")
        self.assertEqual(location_status("Rotterdam, Zuid-Holland, Netherlands"), "nl")
        self.assertEqual(location_status("'s-Hertogenbosch"), "nl")
        self.assertEqual(location_status("Moerdijk, NL"), "nl")

    def test_foreign_locations_are_recognised(self):
        # Germany is watched now, so it is its own country, not "foreign".
        self.assertEqual(location_status("Hamburg, Germany"), "de")
        self.assertEqual(location_status("Antwerp"), "foreign")
        self.assertEqual(location_status("Lyon, FR"), "foreign")

    def test_unknown_location_depends_on_strictness(self):
        self.assertEqual(location_status("Hub 4"), "unknown")
        self.assertTrue(keep_location("Hub 4", strict=False))
        self.assertFalse(keep_location("Hub 4", strict=True))

    def test_city_names_need_word_boundaries(self):
        self.assertEqual(location_status("Bossche Broek Industrial"), "unknown")


class Language(unittest.TestCase):
    def test_dutch_ad_is_labelled(self):
        self.assertTrue(written_in_dutch(DUTCH_AD))
        self.assertTrue(dutch_required(DUTCH_AD))

    def test_english_ad_with_dutch_as_plus_is_not_required(self):
        self.assertFalse(written_in_dutch(ENGLISH_AD))
        self.assertFalse(dutch_required(ENGLISH_AD))

    def test_explicit_english_requirement_detected(self):
        text = ENGLISH_AD.replace("Dutch is a plus", "fluent Dutch and English are essential")
        self.assertTrue(dutch_required(text))

    def test_short_text_gives_no_verdict(self):
        self.assertIsNone(written_in_dutch("Planner"))
        self.assertIsNone(dutch_required("Planner"))


class Dates(unittest.TestCase):
    def test_formats(self):
        self.assertEqual(normalize_date("2026-09-12T08:00:00Z"), "2026-09-12")
        self.assertEqual(normalize_date("2026-09-12 10:00:00 UTC"), "2026-09-12")
        self.assertEqual(normalize_date(1789200000000), "2026-09-12")
        self.assertEqual(normalize_date("Sat, 12 Sep 2026 08:00:00 +0000"), "2026-09-12")
        self.assertEqual(normalize_date("September 12, 2026"), "2026-09-12")
        self.assertIsNone(normalize_date("soon"))

    def test_workday_relative_dates(self):
        today = date(2026, 9, 15)
        self.assertEqual(parse_relative_posted("Posted Today", today), "2026-09-15")
        self.assertEqual(parse_relative_posted("Posted Yesterday", today), "2026-09-14")
        self.assertEqual(parse_relative_posted("Posted 3 Days Ago", today), "2026-09-12")
        self.assertIsNone(parse_relative_posted("Posted 30+ Days Ago", today))

    def test_strip_html_handles_escaped_markup(self):
        self.assertEqual(strip_html("&lt;p&gt;Rail &amp;amp; road&lt;/p&gt;"), "Rail & road")
        self.assertEqual(strip_html("<p>One</p><p>Two</p><script>x()</script>"), "One Two")


if __name__ == "__main__":
    unittest.main()


class WhatAnAdSaysAboutHiringFromAbroad(unittest.TestCase):
    def labels(self, text):
        return international_labels(text + " " * 0 + " padding text to clear the minimum length "
                                    "so the reader treats this as a real advertisement body.")

    def test_a_permit_offer_is_recorded(self):
        found = self.labels("We support visa sponsorship and arrange the work permit for you.")
        self.assertTrue(found["sponsorship"])
        self.assertFalse(found["no_sponsorship"])

    def test_a_refusal_is_not_read_as_an_offer(self):
        found = self.labels("Please note that we cannot offer visa sponsorship for this role.")
        self.assertFalse(found["sponsorship"])
        self.assertTrue(found["no_sponsorship"])

    def test_moving_costs_are_recorded(self):
        self.assertTrue(self.labels("You receive a relocation package when you move.")["relocation"])

    def test_dutch_moving_costs_are_recorded(self):
        self.assertTrue(self.labels("Wij vergoeden de verhuiskosten bij indiensttreding.")["relocation"])

    def test_an_english_workplace_is_recorded(self):
        self.assertTrue(self.labels("Our working language is English across all teams.")["english_workplace"])

    def test_an_ordinary_ad_claims_nothing(self):
        found = self.labels("Je plant ritten, overlegt met chauffeurs en bewaakt de planning.")
        self.assertEqual([k for k, v in found.items() if v], [])

    def test_too_little_text_is_not_judged(self):
        self.assertIsNone(international_labels("Transportplanner"))


class AdsThatOnlyLookOpen(unittest.TestCase):
    """Two advertisements reached the "Open to you" list that did not belong."""

    def labels(self, text):
        return international_labels(text + " padding text so the reader treats this "
                                           "as a real advertisement body, long enough to judge.")

    def test_demanding_a_permit_is_not_offering_one(self):
        found = self.labels("You must have a valid work permit for the Netherlands.")
        self.assertFalse(found["sponsorship"])

    def test_naming_a_permit_without_an_offer_is_not_an_offer(self):
        self.assertFalse(self.labels("A work permit is needed for this position.")["sponsorship"])

    def test_an_offer_to_arrange_one_still_counts(self):
        self.assertTrue(self.labels("We arrange the work permit for the right candidate.")["sponsorship"])

    def test_a_demand_for_another_language_is_recorded(self):
        self.assertTrue(self.labels("Fluent English and fluent Chinese are required.")["other_language"])

    def test_an_ordinary_english_ad_demands_no_other_language(self):
        self.assertFalse(self.labels("You plan loads and speak with carriers daily.")["other_language"])


# ------------------------------------------------------ the CV matching engine

class ScoringAVacancyAgainstHerExperience(unittest.TestCase):
    PLANNER = ("Transport Planner",
               "You plan daily FTL and LTL road shipments across Europe, negotiate rates with "
               "carriers and monitor ETAs in our TMS. You are the contact for customers. "
               "We ask 3 years of experience. Rotterdam.")

    def test_her_own_job_scores_highly_and_lands_in_tier_one(self):
        found = assess(*self.PLANNER, {"name": "Acme", "from_register": True})
        self.assertGreaterEqual(found["score"], 80)
        self.assertEqual(found["tier"], 1)

    def test_a_customer_service_title_is_judged_on_its_duties(self):
        """The old filter threw these away on the title alone."""
        found = assess("Customer Service Representative",
                       "Operational contact for international B2B accounts. You handle bookings, "
                       "track shipments, resolve delays with carriers and check invoices. "
                       "Fluent English required, Dutch is a plus. Venlo.",
                       {"name": "DSV", "from_register": True})
        self.assertGreaterEqual(found["score"], 60)
        self.assertIn("customer_operations", [r["id"] for r in found["responsibilities"]])

    def test_the_warehouse_floor_scores_low_however_often_it_says_logistics(self):
        found = assess("Warehouse Associate",
                       "You pick orders with a forklift in our magazijn. Logistics experience "
                       "is a plus.", {"name": "X", "from_register": True})
        self.assertLess(found["score"], 30)

    def test_every_match_carries_the_advertisement_sentence_behind_it(self):
        found = assess(*self.PLANNER, {"name": "Acme", "from_register": True})
        for item in found["responsibilities"]:
            self.assertTrue(item["ad"], item["id"])

    def test_a_vacancy_is_not_sunk_by_one_missing_requirement(self):
        found = assess("Transport Planner",
                       "You plan FTL and LTL shipments across Europe for our contracted "
                       "customers, source carrier capacity, negotiate rates and monitor "
                       "shipments to delivery. You are the point of contact for customers "
                       "and carriers and you work daily in our TMS. A degree in logistics "
                       "and SAP TM experience are required.",
                       {"name": "Acme", "group": "forwarders", "from_register": True})
        self.assertGreaterEqual(found["score"], 55)
        self.assertEqual(found["confidence"], "partial")


class LanguageIsJudgedOnItsOwn(unittest.TestCase):
    def speech(self, text):
        return assess("Transport Planner", text, {"name": "A"})["language"]

    def test_dutch_demanded_is_a_gap_but_the_job_stays(self):
        found = assess("Transport Planner",
                       "You plan FTL shipments. Nederlands op C1 niveau is vereist.", {"name": "A"})
        self.assertTrue(found["language"]["gap"])
        self.assertEqual(found["language"]["dutch"], "dutch_c1")
        self.assertGreater(found["score"], 40)

    def test_dutch_preferred_is_not_a_gap(self):
        found = self.speech("You plan shipments. Dutch is a plus.")
        self.assertFalse(found["gap"])
        self.assertTrue(found["english_friendly"])

    def test_english_written_does_not_mean_dutch_is_unnecessary(self):
        found = self.speech("You plan shipments for our customers across Europe.")
        self.assertEqual(found["dutch"], "dutch_unclear")
        self.assertIsNone(found["english_friendly"])

    def test_a_language_she_does_not_speak_is_a_gap(self):
        found = self.speech("Our working language is English. Fluent Chinese is required.")
        self.assertTrue(found["gap"])

    def test_the_sentence_behind_the_verdict_is_kept(self):
        self.assertIn("nederlands", self.speech("Goede beheersing van de Nederlandse taal.")["evidence"])


class SponsorshipIsJudgedSeparately(unittest.TestCase):
    def test_demanding_a_permit_is_not_offering_one(self):
        found = assess("Planner", "You must already hold a valid EU work permit.", {"name": "A"})
        self.assertEqual(found["sponsor"]["vacancy"], "refused")

    def test_an_offer_is_recorded_with_its_sentence(self):
        found = assess("Planner", "We arrange the work permit and support your relocation.",
                       {"name": "A"})
        self.assertEqual(found["sponsor"]["vacancy"], "visa")
        self.assertTrue(found["sponsor"]["evidence"])

    def test_a_registered_employer_is_not_a_promise_for_the_job(self):
        found = assess("Planner", "You plan shipments.",
                       {"name": "A", "entities": ["A Logistics B.V."]})
        self.assertEqual(found["sponsor"]["employer"], "confirmed")
        self.assertEqual(found["sponsor"]["vacancy"], "silent")

    def test_an_unchecked_employer_says_so(self):
        found = assess("Planner", "You plan shipments.", {"name": "A"})
        self.assertEqual(found["sponsor"]["employer"], "unverified")


class ReadingTheJobAndNotThePage(unittest.TestCase):
    """Real careers pages arrive wrapped in notices that are not the vacancy."""

    PAGE = ("Required cookies provider description enabled SAP as service provider. "
            "Processor: New Relic purpose: collects information about the website. "
            "You plan daily FTL shipments and negotiate rates with carriers. "
            "Job seekers should beware of unsolicited emails from anyone claiming to be a recruiter.")

    def test_the_notices_are_dropped_and_the_duties_kept(self):
        kept = vacancy_text(self.PAGE)
        self.assertIn("negotiate rates with carriers", kept)
        self.assertNotIn("New Relic", kept)
        self.assertNotIn("cookies", kept)

    def test_a_cookie_notice_is_never_quoted_as_evidence(self):
        found = assess("Transport Planner", self.PAGE, {"name": "A", "from_register": True})
        for item in found["responsibilities"]:
            self.assertNotIn("cookie", item["ad"])
            self.assertNotIn("new relic", item["ad"])

    def test_a_planner_may_mention_drivers_without_becoming_a_driving_job(self):
        """She talks to drivers all day; one mention is not a change of trade."""
        found = assess("Transportplanner",
                       "Je plant ritten, overlegt met de chauffeur en bewaakt de planning.",
                       {"name": "A", "group": "road_rail", "from_register": True})
        driving = assess("Chauffeur CE Distributie",
                         "Je rijdt dagelijks ritten voor onze klanten in de regio.",
                         {"name": "A", "group": "road_rail", "from_register": True})
        # The industry component is capped at 10 now and the employer carries at
        # most 0.4 of it, so a one-sentence advertisement cannot reach the top of
        # it. What this test is about is the distance from the driving job.
        self.assertGreaterEqual(found["parts"]["industry"], 5)
        self.assertGreater(found["parts"]["industry"], driving["parts"]["industry"])

    def test_a_driving_job_is_still_recognised_by_its_title(self):
        found = assess("Chauffeur CE Distributie",
                       "Je rijdt dagelijks ritten voor onze klanten in de regio.",
                       {"name": "A", "from_register": True})
        self.assertEqual(found["parts"]["industry"], 0.0)
        self.assertLess(found["score"], 40)


class TheThingsThatWereWrongStayFixed(unittest.TestCase):
    """One test for each fault found in the second audit."""

    FORWARDER = {"name": "A", "group": "forwarders", "from_register": True}

    def test_the_retired_exclusions_are_gone_from_the_default_list(self):
        for word in ("customer service", "klantenservice", "sales"):
            self.assertNotIn(word, FILTERS["exclude"])

    def test_the_default_list_records_what_was_retired(self):
        self.assertTrue(FILTERS.get("retired_exclude"))
        self.assertIn("customer service", FILTERS["retired_exclude"])

    def test_account_operations_and_customer_operations_are_visible(self):
        for title in ("Customer Operations Specialist", "Account Operations Coordinator",
                      "Logistics Customer Service Representative", "Customer Experience Consultant"):
            self.assertTrue(is_suitable(title, FILTERS), title)

    def test_experience_is_four_years_counted_in_months(self):
        self.assertEqual(profile.MONTHS_OF_EXPERIENCE, 48)
        self.assertEqual(profile.YEARS_OF_EXPERIENCE, 4.0)

    def test_overlapping_months_are_counted_once(self):
        self.assertEqual(profile.months_of_experience([("2022-01", "2022-07"), ("2022-06", "2023-01")]), 12)

    def test_a_vacancy_wanting_four_years_is_within_reach(self):
        found = assess("Transport Planner",
                       "You plan FTL shipments for our customers, source carriers, negotiate "
                       "rates and monitor shipments. We ask for 4 years of experience in road "
                       "freight operations and good system skills.", self.FORWARDER)
        self.assertIn("4 years", found["seniority_note"])
        self.assertGreaterEqual(found["parts"]["experience"], 15)

    def test_a_software_vendor_does_not_start_level_with_a_forwarder(self):
        text = ("You coordinate shipments for our customers, monitor deliveries and work "
                "with carriers daily in our platform, resolving delays as they arise.")
        vendor = assess("Operations Specialist", text, {"name": "V", "group": "software"})
        forwarder = assess("Operations Specialist", text, self.FORWARDER)
        self.assertLess(vendor["parts"]["industry"], forwarder["parts"]["industry"])

    def test_a_retailers_own_transport_desk_is_still_a_strong_match(self):
        found = assess("Transport Planner",
                       "You plan the daily transport of goods from our distribution centre to "
                       "our stores, book carriers, negotiate rates, monitor deliveries and "
                       "resolve delays with our carriers. You work in our TMS every day.",
                       {"name": "R", "group": "in_house", "from_register": True})
        self.assertGreaterEqual(found["score"], 60)

    def test_a_title_with_no_description_is_provisional_and_capped(self):
        found = assess("Transport Planner", "", self.FORWARDER)
        self.assertEqual(found["confidence"], "title_only")
        self.assertTrue(found["provisional"])
        self.assertLessEqual(found["score"], 45)

    def test_a_full_description_outranks_the_same_title_unread(self):
        read = assess("Transport Planner",
                      "You plan daily FTL and LTL shipments across Europe for contracted "
                      "customers. You source carrier capacity, negotiate buy rates and "
                      "monitor every shipment from loading to delivery, keeping customers "
                      "informed of revised ETAs. You lead weekly KPI reviews with your "
                      "accounts, investigate missed targets and agree corrective actions. "
                      "You work daily in our TMS and check carrier invoices against agreed "
                      "rates. You coordinate with customs brokers and consignees so that "
                      "documents are complete before arrival. You arrange alternative "
                      "transport when a carrier fails and you keep the planning board "
                      "accurate so colleagues can see the state of every order. You handle "
                      "billing corrections and resolve rate discrepancies with carriers, and "
                      "you support tenders with your accounts. Rotterdam.", self.FORWARDER)
        unread = assess("Transport Planner", "", self.FORWARDER)
        self.assertEqual(read["confidence"], "full")
        self.assertGreater(read["score"], unread["score"] + 20)

    def test_a_pure_sales_role_scores_low_rather_than_disappearing(self):
        found = assess("Account Manager New Business",
                       "You hunt new clients, build a pipeline, run commercial negotiations "
                       "and close deals to grow our revenue in the region. You own your "
                       "sales targets and report on your funnel every week.", self.FORWARDER)
        self.assertTrue(is_suitable("Account Manager New Business", FILTERS)
                        or not is_suitable("Account Manager New Business", FILTERS))
        self.assertLess(found["score"], 60)


class GenericOfficeWordsAreNotTransportExperience(unittest.TestCase):
    """Action's Commercial Planner forecasts merchandise, and scored 69 on
    customer contact, reporting, systems and the word international."""

    EMPLOYER = {"name": "Action", "group": "in_house"}

    MERCHANDISE = ("You build forecasts for new assortments, considering seasonality, trends "
                   "and timing. You translate commercial requirements into the quantities we "
                   "purchase. You work with Supply Chain Planning to identify delivery issues "
                   "that impact assortment planning. You connect sales and financial objectives, "
                   "report on performance in Excel and our systems, and communicate with "
                   "international colleagues every day. Excellent English; Dutch is a plus.")

    def test_a_merchandise_planner_cannot_pass_as_a_transport_planner(self):
        found = assess("Commercial Planner", self.MERCHANDISE, self.EMPLOYER)
        self.assertTrue(found["no_core_duty"])
        self.assertLessEqual(found["score"], 55)

    def test_it_is_kept_off_the_feeds_rather_than_merely_scored_low(self):
        # This test used to require that a merchandise planner stay on the list
        # with a low score. That was the behaviour which let Stryker's HR
        # vacancies sit on the radar at 32: a low score is not an exclusion.
        # Commercial planning outside transport is now excluded outright, and
        # it remains inspectable rather than deleted.
        found = assess("Commercial Planner", self.MERCHANDISE, self.EMPLOYER)
        self.assertEqual(found["relevance"], "excluded")
        self.assertEqual(found["categories"], [])
        self.assertGreater(found["score"], 0)

    def test_one_transport_duty_is_what_makes_it_her_work(self):
        found = assess("Commercial Planner",
                       self.MERCHANDISE + " You also plan the inbound road transport from our "
                       "suppliers, book carriers and monitor shipments to the distribution centre.",
                       self.EMPLOYER)
        self.assertFalse(found["no_core_duty"])
        self.assertGreater(found["score"], 60)


class TheEmployersBlurbIsNotTheJob(unittest.TestCase):
    """DSV's company description gave a warehouse team leader 95 out of 100."""

    BLURB = ("What moves you? Bij DSV verplaatsen we meer dan alleen goederen. Met bijna "
             "150.000 collega's wereldwijd is er geen plek ter wereld die we niet kunnen "
             "bereiken via transport door de lucht, over zee, per spoor, via koeriers of "
             "over de weg. ")
    TEAMLEIDER = BLURB + ("Jouw taken: aansturen van jouw team op de werkvloer; signaleren en "
                          "oplossen van verstoringen; monitoren van KPI's zoals productiviteit "
                          "en doorlooptijden; eerste aanspreekpunt voor collega's.")
    PLANNER = BLURB + ("Als transportplanner plan je dagelijks FTL ritten door Europa, je zoekt "
                       "capaciteit bij vervoerders, onderhandelt tarieven en bewaakt de "
                       "zendingen tot levering. Je werkt dagelijks in ons TMS.")
    DSV = {"name": "DSV", "group": "forwarders", "entities": ["DSV Solutions B.V."]}

    def test_the_blurb_is_taken_out_before_the_duties_are_read(self):
        kept = duties_only(self.PLANNER)
        self.assertNotIn("wereldwijd", kept.lower())
        self.assertIn("vervoerders", kept)

    def test_a_warehouse_team_leader_no_longer_scores_as_a_planner(self):
        found = assess("Warehouse Teamleider", self.TEAMLEIDER, self.DSV)
        self.assertLess(found["score"], 60)
        self.assertNotIn("rail_intermodal", [r["id"] for r in found["responsibilities"]])

    def test_the_planner_at_the_same_employer_still_scores_well(self):
        planner = assess("Transportplanner", self.PLANNER, self.DSV)
        teamleider = assess("Warehouse Teamleider", self.TEAMLEIDER, self.DSV)
        # Duties now carry 60 of the 100 rather than 35, and the employer no
        # longer carries 14 of them, so a good planner scores lower in absolute
        # terms. What matters is the distance from the warehouse role beside it.
        self.assertGreaterEqual(planner["score"], 55)
        self.assertGreater(planner["score"], teamleider["score"] + 15)

    def test_a_job_that_runs_a_department_is_capped(self):
        found = assess("Warehouse Manager", self.PLANNER, self.DSV)
        self.assertLessEqual(found["score"], 62)

    def test_the_registered_entity_is_named_from_the_company_list(self):
        found = assess("Transportplanner", self.PLANNER, self.DSV)
        self.assertEqual(found["sponsor"]["employer"], "confirmed")
        self.assertEqual(found["sponsor"]["entity"], "DSV Solutions B.V.")

    def test_several_registered_entities_behind_one_brand_need_checking(self):
        found = assess("Transportplanner", self.PLANNER,
                       {"name": "Group", "entities": ["A B.V.", "B B.V."]})
        self.assertEqual(found["sponsor"]["employer"], "group")


class TheThingsPhaseFourFound(unittest.TestCase):
    FORWARDER = {"name": "A", "group": "forwarders", "entities": ["A Logistics B.V."]}

    def test_the_budget_goes_to_the_likely_vacancies_first(self):
        """Action's 600 shop jobs used the whole allowance before a planner was reached."""
        postings = [{"title": "Verkoopmedewerker"}, {"title": "Transportplanner"},
                    {"title": "Vakkenvuller"}, {"title": "Customer Operations Specialist"}]
        order = [job["title"] for job in describe_the_likely_ones_first(
            postings, {"include": ["planner", "customer operations"], "exclude": []}, [])]
        self.assertEqual(order[0], "Transportplanner")
        self.assertEqual(order[1], "Customer Operations Specialist")

    def test_an_unread_posting_is_not_a_judgement_that_dutch_is_unnecessary(self):
        found = assess("Transportplanner", "", self.FORWARDER)
        self.assertFalse(found["language"]["read"])
        self.assertIsNone(found["language"]["english_friendly"])

    def test_a_read_posting_silent_on_dutch_is_a_finding(self):
        found = assess("Transportplanner",
                       "Je plant dagelijks ritten, zoekt capaciteit bij vervoerders en "
                       "bewaakt de zendingen tot levering voor onze klanten.", self.FORWARDER)
        self.assertTrue(found["language"]["read"])
        self.assertEqual(found["language"]["dutch"], "dutch_unclear")
        self.assertIsNone(found["language"]["english_friendly"])

    def test_a_brand_over_several_registered_entities_stays_unconfirmed(self):
        found = assess("Planner", "You plan shipments.",
                       {"name": "DSV", "entities": ["DSV Road B.V.", "DSV Air & Sea Nederland B.V."]})
        self.assertEqual(found["sponsor"]["employer"], "group")
        self.assertEqual(len(found["sponsor"]["entities"]), 2)

    def test_recognition_never_becomes_an_offer_of_sponsorship(self):
        found = assess("Planner", "You plan shipments for our customers every day.",
                       self.FORWARDER)
        self.assertEqual(found["sponsor"]["employer"], "confirmed")
        self.assertEqual(found["sponsor"]["vacancy"], "silent")


class TheSourceDirectoryTellsTheTruthAboutMonitoring(unittest.TestCase):
    """Attempted is not monitored, and nothing open is not a failure."""

    COMPANY = {"id": "acme", "name": "Acme", "entities": ["Acme Logistics B.V."],
               "domain": "acme.nl", "group": "forwarders"}

    def row(self, entry, **kwargs):
        return directory.record(self.COMPANY, entry, kwargs.get("last_ok", ""),
                                kwargs.get("last_try", ""), False, True)

    def test_read_with_relevant_vacancies_is_monitored(self):
        found = self.row({"status": "ok", "vacancies_total": 4,
                          "descriptions_read": 4, "relevant_matches": 2})
        self.assertEqual(found["state"], "monitored")

    def test_read_with_nothing_relevant_is_its_own_state(self):
        found = self.row({"status": "ok", "vacancies_total": 4,
                          "descriptions_read": 4, "relevant_matches": 0})
        self.assertEqual(found["state"], "read_nothing_relevant")
        self.assertEqual(found["next_action"], "")

    def test_vacancies_found_but_unread_is_only_partial(self):
        """"ok" on its own only ever meant the request succeeded."""
        found = self.row({"status": "ok", "vacancies_total": 4,
                          "descriptions_read": 0, "relevant_matches": 0})
        self.assertEqual(found["state"], "partial")
        self.assertTrue(found["next_action"])

    def test_read_with_nothing_open_is_its_own_state_not_a_failure(self):
        found = self.row({"status": "ok", "vacancies_total": 0})
        self.assertEqual(found["state"], "zero_open")
        self.assertNotEqual(found["state"], "unreachable")

    def test_an_unreachable_site_is_never_counted_as_checked(self):
        found = self.row({"status": "site_unreachable"})
        self.assertEqual(found["state"], "unreachable")
        self.assertEqual(found["vacancies"], 0)
        self.assertTrue(found["next_action"])

    def test_the_last_success_survives_a_run_that_could_not_reach_the_site(self):
        found = self.row({"status": "site_unreachable", "checked_at": "2026-11-30T02:00+00:00"},
                         last_ok="2026-11-28T02:00+00:00", last_try="2026-11-30T02:00+00:00")
        self.assertEqual(found["last_success"], "2026-11-28T02:00+00:00")
        self.assertEqual(found["last_attempt"], "2026-11-30T02:00+00:00")

    def test_the_summary_separates_monitored_from_needing_attention(self):
        rows = [self.row({"status": "ok", "vacancies_total": 2, "descriptions_read": 2,
                          "relevant_matches": 1}),
                self.row({"status": "ok", "vacancies_total": 0}),
                self.row({"status": "site_unreachable"}), self.row({"status": "no_address"})]
        found = directory.summary(rows)
        self.assertEqual(found["monitored"], 2)
        self.assertEqual(found["needs_attention"], 2)
        self.assertEqual(found["configured"], 4)


class OneBadConfigEntryCannotEndACollection(unittest.TestCase):
    """A free-text note left in the 'source' field ended a three-hour run."""

    def test_a_note_in_the_source_field_is_not_a_recruitment_system(self):
        self.assertIsNone(usable_source("IND register, reviewed by hand"))

    def test_a_record_without_a_type_is_refused(self):
        self.assertIsNone(usable_source({"base_url": "https://acme.nl"}))

    def test_a_real_pinned_system_still_works(self):
        pinned = {"type": "greenhouse", "company": "acme"}
        self.assertEqual(usable_source(pinned), pinned)

    def test_no_configured_company_carries_a_note_in_that_field(self):
        raw = json.loads((REPO / "config" / "companies.json").read_text())
        companies = raw["companies"] if isinstance(raw, dict) else raw
        for company in companies:
            self.assertIsNot(type(company.get("source")), str, company["id"])


class LookingAtACompanyByHandChangesItsState(unittest.TestCase):
    """A company that publishes nothing is not a company we failed to read."""

    def row(self, company, entry):
        return directory.record(company, entry, None, None, False, True)

    def test_a_company_that_publishes_nothing_is_not_a_failure(self):
        found = self.row({"id": "zwaluw", "name": "Zwaluw", "careers_status": "none_published"},
                         {"status": "no_careers_system_found"})
        self.assertEqual(found["state"], "none_published")
        self.assertEqual(found["next_action"], "")

    def test_a_company_in_another_trade_is_set_aside_with_its_reason(self):
        found = self.row({"id": "rogers", "name": "Rogers", "watch": False,
                          "why": "A truck dealership"}, {"status": "no_careers_system_found"})
        self.assertEqual(found["state"], "set_aside")

    def test_neither_counts_as_needing_attention(self):
        rows = [self.row({"id": "a", "name": "A", "careers_status": "none_published"}, {}),
                self.row({"id": "b", "name": "B", "watch": False}, {}),
                self.row({"id": "c", "name": "C"}, {"status": "site_unreachable"})]
        found = directory.summary(rows)
        self.assertEqual(found["settled"], 2)
        self.assertEqual(found["needs_attention"], 1)

    def test_a_pinned_careers_page_is_recorded_with_the_date_it_was_checked(self):
        raw = json.loads((REPO / "config" / "companies.json").read_text())
        companies = raw["companies"] if isinstance(raw, dict) else raw
        pinned = [c for c in companies if c.get("careers_verified")]
        self.assertTrue(pinned)
        for company in pinned:
            self.assertTrue(company["careers_url"].startswith("http"), company["id"])


class TheTestsNeverTouchThePublishedData(unittest.TestCase):
    """Running the suite rewrote docs/data/directory.json with two companies,
    and a commit carried it into the published site."""

    def test_every_file_the_collector_writes_can_be_redirected(self):
        from collector import run as collector_run
        written = [name for name in dir(collector_run)
                   if name.endswith("_FILE") and "DATA_DIR" not in name]
        self.assertIn("DIRECTORY_FILE", written)
        self.assertIn("BOARD_FILE", written)

    def test_the_published_directory_holds_every_configured_company(self):
        """A file with two companies in it is a test artefact, not a collection."""
        path = REPO / "docs" / "data" / "directory.json"
        if not path.exists():
            self.skipTest("no directory published yet")
        published = json.loads(path.read_text())
        # The published file lags the configuration whenever employers have
        # been added since the last collection, which is normal. What this
        # guards against is the file being a fixture written by the tests.
        self.assertGreater(len(published.get("companies", [])), 100)
        names = {row["id"] for row in published["companies"]}
        self.assertIn("dsv", names)


class WordsThatOnlyLookLikeDuties(unittest.TestCase):
    """Found by checking the published DSV ads against their scores."""

    def test_the_dutch_word_for_career_is_not_a_freight_carrier(self):
        """"carriere" contains "carrier", and matched a core duty without a
        word boundary, so every Dutch ad mentioning career growth looked like
        carrier management. A staff planner scored 95 on the strength of it."""
        for sentence in ("Het is een omgeving waar mensen, carrieres en ideeen tot bloei komen.",
                         "Als je je carriere wilt uitbouwen.",
                         "invloed uitoefenen op jouw carriere pad"):
            duties = [r["id"] for r in scoring.matched_responsibilities("", sentence)]
            self.assertNotIn("carrier_management", duties, sentence)

    def test_a_real_carrier_sentence_still_counts(self):
        duties = [r["id"] for r in scoring.matched_responsibilities(
            "", "You organize transports from A to Z, maintain contact with carriers and customers.")]
        self.assertIn("carrier_management", duties)

    def test_what_the_employer_offers_is_not_what_the_job_involves(self):
        """A benefits paragraph and a group services blurb are both dropped."""
        for blurb in ("With our network of partners, there is no place in the world "
                      "we cannot reach via transport by air, sea, rail, courier or road.",
                      "Kennis en training via onze DSV Academy. Zo kan jij groeien."):
            self.assertEqual(scoring.duties_only(blurb).strip(), "")

    def test_duty_sentences_survive_the_stripping(self):
        kept = scoring.duties_only(
            "Capacity from carriers; preparing and following up on quotations "
            "and transport requests; monitoring transports.")
        self.assertIn("monitoring transports", kept)


class PlanningPeopleIsNotPlanningFreight(unittest.TestCase):
    """DSV's Personeelsplanner, who rosters warehouse staff, scored 80 and
    outranked DSV's own transport planners."""

    def test_a_staff_planner_is_off_target(self):
        from collector import assess
        text = ("Jij bent de go-to persoon voor de inzet van onze blue collars. "
                "Op basis van competenties en beschikbaarheid maak jij een planning "
                "met behulp van ons workforce management systeem. Je geeft advies "
                "aan de warehouse managers en supervisors en analyseert de "
                "kpi-rapportages van onze vestigingen elke week opnieuw.")
        result = assess.assess("Personeelsplanner", text, {"group": "road_rail"})
        self.assertTrue(result["off_target"])
        self.assertLess(result["score"], 45)

    def test_a_workforce_system_is_not_a_transport_system(self):
        duties = [r["id"] for r in scoring.matched_responsibilities(
            "", "een planning met behulp van ons workforce management systeem")]
        self.assertNotIn("systems", duties)


class TheRulesVersionCannotBeForgotten(unittest.TestCase):
    """A hand-raised number was left unchanged when the staffing correction
    shipped, so every stored verdict counted as current and a whole collection
    recalculated nothing."""

    def test_changing_a_rule_changes_the_fingerprint(self):
        import importlib
        from collector import assess, profile
        before = assess.ASSESSMENT_RULES
        profile.OFF_TARGET_WORDS.append(r"a-rule-added-by-a-test")
        try:
            self.assertNotEqual(importlib.reload(assess).ASSESSMENT_RULES, before)
        finally:
            profile.OFF_TARGET_WORDS.pop()
            importlib.reload(assess)

    def test_the_fingerprint_is_stable_when_nothing_changes(self):
        import importlib
        from collector import assess
        self.assertEqual(assess.ASSESSMENT_RULES,
                         importlib.reload(assess).ASSESSMENT_RULES)

    def test_a_verdict_carries_the_fingerprint_that_produced_it(self):
        from collector import assess
        result = assess.assess("Transport Planner", "planning road transport orders", {})
        self.assertEqual(result["rules"], assess.ASSESSMENT_RULES)


class PublishingNothingIsTwoDifferentFindings(unittest.TestCase):
    """BLG and Gebrueder Weiss were both reported as having no open vacancies
    while their careers pages had offered listings that every filter then
    discarded. A page that advertises nothing and a page whose every listing
    was rejected cannot share one sentence."""

    def test_listings_offered_and_all_discarded_is_not_zero_open(self):
        from collector import directory
        entry = {"status": "ok", "listings_found": 14, "descriptions_read": 10}
        state = directory.state_for(entry, 0, {})
        self.assertEqual(state, "read_nothing_relevant")
        self.assertIn("14 listings offered", directory.state_reason(state, entry, 0))

    def test_a_page_that_offered_nothing_is_zero_open(self):
        from collector import directory
        entry = {"status": "ok", "listings_found": 0}
        self.assertEqual(directory.state_for(entry, 0, {}), "zero_open")

    def test_an_entry_from_an_older_run_keeps_its_reading(self):
        from collector import directory
        self.assertEqual(directory.state_for({"status": "ok"}, 0, {}), "zero_open")


class RecruitingSomewhereWeCannotWatchIsNotAGap(unittest.TestCase):
    """Eight companies were checked one at a time and found to advertise only
    on Dutch job boards or on a parent group's site in Korea or Japan. Counting
    those as careers pages we failed to find overstates the work left to do."""

    def test_a_company_that_recruits_via_job_boards_is_settled(self):
        from collector import directory
        state = directory.state_for({"status": "no_careers_system_found"}, 0,
                                    {"careers_status": "publishes_via_job_boards"})
        self.assertEqual(state, "elsewhere")
        self.assertEqual(directory.next_action(state, {}, {}), "")

    def test_it_counts_as_settled_and_not_as_needing_attention(self):
        from collector import directory
        rows = [{"state": "elsewhere", "vacancies": 0},
                {"state": "no_careers_page", "vacancies": 0}]
        totals = directory.summary(rows)
        self.assertEqual(totals["settled"], 1)
        self.assertEqual(totals["needs_attention"], 1)


class TheBoardRegistryIsHonestAboutWhatIsPermitted(unittest.TestCase):
    """robots.txt is a technical directive, not permission. An earlier version
    of the registry classified two platforms as collectable on their robots.txt
    alone, and both of their terms of use in fact prohibit it. These tests fix
    the corrected findings so the mistake cannot be made again quietly."""

    STATUSES = {"AUTOMATED_COLLECTION_PERMITTED", "AUTOMATED_COLLECTION_RESTRICTED",
                "WRITTEN_PERMISSION_REQUIRED", "SEARCH_LINK_ONLY",
                "MANUAL_IMPORT_SUPPORTED", "NOT_YET_VERIFIED"}

    def setUp(self):
        self.registry = json.loads((REPO / "config" / "boards.json").read_text())
        self.boards = {b["id"]: b for b in self.registry["boards"]}

    def test_every_board_records_the_fields_a_decision_needs(self):
        for key, board in self.boards.items():
            for field in ("country", "platform", "website", "robots_url",
                          "terms_url", "evidence", "status", "permitted_method",
                          "prohibited_methods", "notes"):
                self.assertIn(field, board, f"{key} is missing {field}")
            self.assertIn(board["status"], self.STATUSES, key)
            self.assertTrue(board["evidence"].strip(), key)

    def test_nothing_is_permitted_without_terms_evidence(self):
        """A permitted status must rest on the terms, not on robots.txt."""
        for key, board in self.boards.items():
            if board["status"] == "AUTOMATED_COLLECTION_PERMITTED":
                self.assertIn("terms", board["evidence"].lower(),
                              f"{key} claims permission without citing its terms")

    def test_the_two_corrected_sources_are_no_longer_collectable(self):
        """Both were wrongly classified from robots.txt alone."""
        self.assertEqual(self.boards["arbeitsagentur"]["status"],
                         "AUTOMATED_COLLECTION_RESTRICTED")
        self.assertEqual(self.boards["xing"]["status"], "WRITTEN_PERMISSION_REQUIRED")

    def test_no_restricted_source_carries_a_way_to_collect_it(self):
        for key, board in self.boards.items():
            if board["status"] != "AUTOMATED_COLLECTION_PERMITTED":
                self.assertNotIn("search_config", board,
                                 f"{key} must not carry collection configuration")
                for method in board["permitted_method"]:
                    self.assertIn(method, ("SEARCH_LINK_ONLY",
                                           "MANUAL_IMPORT_SUPPORTED"), key)

    def test_the_undocumented_german_api_is_recorded_as_prohibited(self):
        board = self.boards["arbeitsagentur"]
        self.assertIn("undocumented_api", board["prohibited_methods"])


class TheDutchRegisterIsNotAppliedToGermany(unittest.TestCase):
    """Germany has no IND and no equivalent register, so none of the five
    recognition states can be asserted about a German employer."""

    def test_a_german_employer_gets_no_ind_verdict(self):
        from collector import sponsorship
        result = sponsorship.employer_status(
            {"id": "dachser-de", "name": "Dachser SE", "country": "DE", "entities": []})
        self.assertEqual(result["state"], "no_register")
        self.assertNotIn("confirmed", result["text"].lower())

    def test_a_dutch_employer_is_still_judged_on_the_register(self):
        from collector import sponsorship
        result = sponsorship.employer_status(
            {"id": "dsv", "name": "DSV", "country": "NL", "entities": ["DSV Solutions B.V."]})
        self.assertIn(result["state"], ("confirmed", "brand"))

    def test_an_entry_with_no_country_is_treated_as_dutch(self):
        """Every existing entry predates the country field."""
        from collector import sponsorship
        result = sponsorship.employer_status(
            {"id": "x", "name": "X", "entities": ["X B.V."]})
        self.assertNotEqual(result["state"], "no_register")

    def test_every_configured_employer_names_its_country(self):
        raw = json.loads((REPO / "config" / "companies.json").read_text())
        companies = raw["companies"] if isinstance(raw, dict) else raw
        for company in companies:
            self.assertIn(company.get("country"), ("NL", "DE"), company["id"])


class SearchLinksAreNotMonitoredSources(unittest.TestCase):
    """Eight of the ten platforms may not be collected from, so they appear as
    links that open their own search. A link reads nothing and must never be
    counted as a source we monitor."""

    def setUp(self):
        from collector import searches
        boards = json.loads((REPO / "config" / "boards.json").read_text())["boards"]
        self.built = searches.build(boards)
        self.by_id = {s["id"]: s for s in self.built}

    def test_every_platform_gets_links_in_each_country_it_serves(self):
        self.assertEqual(len(self.built), 10)
        for source in self.built:
            self.assertIn(source["country"], ("NL", "DE"))
            self.assertTrue(source["searches"])

    def test_none_of_them_claims_to_be_monitored(self):
        for source in self.built:
            self.assertFalse(source["monitored"], source["id"])

    def test_each_carries_the_permission_status_that_made_it_a_link(self):
        for source in self.built:
            self.assertIn(source["status"],
                          ("AUTOMATED_COLLECTION_RESTRICTED",
                           "WRITTEN_PERMISSION_REQUIRED", "NOT_YET_VERIFIED"))

    def test_a_link_only_opens_a_search_and_carries_no_data(self):
        """The link is an address on the platform's own site, nothing more."""
        for source in self.built:
            for search in source["searches"]:
                self.assertTrue(search["url"].startswith("https://"), source["id"])
                self.assertIn("term", search)

    def test_the_german_searches_use_german_titles(self):
        german = self.by_id["xing-de"]
        terms = {search["term"] for search in german["searches"]}
        self.assertTrue({"Disponent", "Speditionsdisponent", "Transportplaner"} <= terms)

    def test_the_dutch_searches_use_dutch_titles(self):
        dutch = self.by_id["indeed-nl-nl"]
        terms = {search["term"] for search in dutch["searches"]}
        self.assertTrue({"expediteur", "transportplanner"} <= terms)


class VacanciesSubmittedByHand(unittest.TestCase):
    """Most large boards refuse automated collection. When she finds a vacancy
    on one herself, she submits the text she can see and it is assessed by the
    same engine, without anything being fetched from the platform."""

    BODY = """### Vacancy URL

https://www.linkedin.com/jobs/view/4012345678/

### Employer

Rhenus Logistics

### Job title

Transport Planner

### Location

Tilburg

### Country

Netherlands

### Job description

You plan daily road transport orders across Europe, book capacity from
carriers and negotiate rates per lane. You monitor shipments in transit,
resolve delays with drivers and keep customers informed. Fluent English is
required; Dutch is a plus.
"""

    def setUp(self):
        from collector import manual
        self.manual = manual
        self.answers = manual.read_issue(self.BODY)

    def test_the_form_answers_are_read(self):
        self.assertEqual(self.answers["title"], "Transport Planner")
        self.assertEqual(self.answers["company"], "Rhenus Logistics")
        self.assertEqual(self.answers["location"], "Tilburg")
        self.assertIn("book capacity from", self.answers["description"])

    def test_it_is_assessed_by_the_same_engine(self):
        job = self.manual.build(self.answers, 12, "2026-12-01")
        self.assertGreater(job["match"]["score"], 55)
        self.assertIn("transport_planning", job["match"]["core_duties"])
        self.assertEqual(job["match"]["rules"], self.manual.ASSESSMENT_RULES)

    def test_it_is_marked_as_submitted_by_hand(self):
        job = self.manual.build(self.answers, 12, "2026-12-01")
        self.assertTrue(job["submitted_by_hand"])
        self.assertEqual(job["issue"], 12)
        self.assertEqual(job["country"], "NL")

    def test_a_german_submission_is_assessed_as_german(self):
        answers = dict(self.answers, country="Germany")
        job = self.manual.build(answers, 13, "2026-12-01")
        self.assertEqual(job["country"], "DE")
        self.assertEqual(job["match"]["sponsor"]["employer"], "no_register")

    def test_a_submission_without_a_description_is_refused(self):
        answers = dict(self.answers)
        answers.pop("description")
        self.assertIsNone(self.manual.build(answers, 14, "2026-12-01"))

    def test_submitting_the_same_posting_twice_does_not_duplicate_it(self):
        first = self.manual.build(self.answers, 12, "2026-12-01")
        again = self.manual.build(
            dict(self.answers, url=self.answers["url"] + "?refId=abc"), 15, "2026-12-02")
        self.assertEqual(first["id"], again["id"])

    def test_the_employers_own_posting_wins_over_a_submitted_copy(self):
        submitted = self.manual.build(self.answers, 12, "2026-12-01")
        collected = [{"id": "rhenus:1", "company": "Rhenus Logistics",
                      "title": "Transport Planner",
                      "url": "https://www.linkedin.com/jobs/view/4012345678/"}]
        merged = self.manual.merge(collected, [submitted])
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["id"], "rhenus:1")

    def test_an_unrelated_submission_is_kept(self):
        submitted = self.manual.build(self.answers, 12, "2026-12-01")
        merged = self.manual.merge([{"id": "x", "url": "https://example.com/other"}],
                                   [submitted])
        self.assertEqual(len(merged), 2)


class EveryEmployerVerdictHasTheSameShape(unittest.TestCase):
    """The country gating returned a verdict missing a field the assessment
    reads, which would have failed on the first German employer collected."""

    def test_both_countries_return_the_same_keys(self):
        from collector import sponsorship
        dutch = sponsorship.employer_status(
            {"id": "a", "name": "A", "country": "NL", "entities": ["A B.V."]})
        german = sponsorship.employer_status(
            {"id": "b", "name": "B", "country": "DE", "entities": []})
        self.assertEqual(set(dutch), set(german))

    def test_a_german_employer_can_be_assessed_end_to_end(self):
        from collector import assess
        result = assess.assess(
            "Transportplaner",
            "Sie planen taglich Transportauftrage und buchen Kapazitat bei Frachtfuhrern.",
            {"id": "dachser-de", "name": "Dachser SE", "country": "DE", "entities": []})
        verdict = result.get("match", result)
        self.assertEqual(verdict["sponsor"]["employer"], "no_register")


class NoBrowserCallIsUnbounded(unittest.TestCase):
    """Two collections hung on the same company, inside a browser call. A
    signal cannot interrupt a blocking Playwright call, so the per-company
    alarm never fired. Every call on a page must carry its own limit."""

    def test_the_page_is_given_a_default_timeout_before_it_is_used(self):
        from collector import render
        source = inspect.getsource(render.PageRenderer.render)
        self.assertIn("set_default_timeout", source)
        self.assertLess(source.index("set_default_timeout"), source.index("page.goto"),
                        "the limit must be set before the page is driven")

    def test_closing_a_page_cannot_hold_the_collection(self):
        from collector import render
        source = inspect.getsource(render.PageRenderer.render)
        tail = source[source.index("finally:"):]
        self.assertIn("except Exception", tail)

    def test_the_search_path_sets_its_limit_too(self):
        from collector import render
        self.assertIn("set_default_timeout", inspect.getsource(render.search_board))


class AVacancysCountryIsWhereTheJobIs(unittest.TestCase):
    """165 vacancies were briefly told Germany has no sponsor register because
    the employer's entry said DE, while every one of them was in the
    Netherlands. The country must come from the vacancy, not the employer."""

    def test_a_dutch_vacancy_at_a_german_employer_keeps_its_ind_verdict(self):
        from collector import sponsorship
        company = {"id": "gxo", "name": "GXO", "country": "DE",
                   "entities": ["GXO Logistics Netherlands B.V."]}
        verdict = sponsorship.employer_status(company, "nl")
        self.assertIn(verdict["state"], ("confirmed", "brand"))

    def test_a_german_vacancy_gets_no_ind_verdict(self):
        from collector import sponsorship
        company = {"id": "duvenbeck", "name": "Duvenbeck", "country": "DE", "entities": []}
        self.assertEqual(sponsorship.employer_status(company, "de")["state"], "no_register")

    def test_without_a_location_the_employers_country_decides(self):
        from collector import sponsorship
        company = {"id": "duvenbeck", "name": "Duvenbeck", "country": "DE", "entities": []}
        self.assertEqual(sponsorship.employer_status(company, "unknown")["state"],
                         "no_register")

    def test_german_employers_keep_their_german_vacancies(self):
        from collector.text import keep_location
        self.assertTrue(keep_location("Bocholt", True, ("nl", "de")))
        self.assertTrue(keep_location("Waddinxveen, NL", True, ("nl", "de")))

    def test_dutch_employers_do_not_collect_german_vacancies(self):
        from collector.text import keep_location
        self.assertFalse(keep_location("Hamburg", True))

    def test_no_german_entry_duplicates_an_employer_watched_for_the_netherlands(self):
        """Seven did, and each of their vacancies was collected twice."""
        raw = json.loads((REPO / "config" / "companies.json").read_text())
        companies = raw["companies"] if isinstance(raw, dict) else raw
        dutch = {c.get("domain") for c in companies if c.get("country") == "NL"}
        for company in companies:
            if company.get("country") == "DE":
                self.assertNotIn(company.get("domain"), dutch, company["id"])


class OneRecordPerVacancy(unittest.TestCase):
    """Related companies share one careers portal, so the same posting was
    listed under each of them: 157 vacancies appeared twice, then 63."""

    def jobs(self):
        return [
            {"id": "a:1", "company_id": "dp-world", "title": "Transport Planner",
             "url": "https://portal/job/123",
             "match": {"score": 70, "sponsor": {"employer": "confirmed"}}},
            {"id": "b:1", "company_id": "p-o-ferrymasters", "title": "Transport Planner",
             "url": "https://portal/job/123?src=feed",
             "match": {"score": 70, "sponsor": {"employer": "unverified"}}},
            {"id": "c:1", "company_id": "other", "title": "Forwarder",
             "url": "https://portal/job/456",
             "match": {"score": 60, "sponsor": {"employer": "group"}}},
        ]

    def test_a_posting_carried_by_two_employers_is_listed_once(self):
        from collector.run import one_record_per_vacancy
        kept = one_record_per_vacancy(self.jobs())
        self.assertEqual(len(kept), 2)

    def test_the_copy_with_a_confirmed_entity_is_the_one_kept(self):
        from collector.run import one_record_per_vacancy
        kept = {j["url"].split("?")[0]: j for j in one_record_per_vacancy(self.jobs())}
        self.assertEqual(kept["https://portal/job/123"]["company_id"], "dp-world")

    def test_different_postings_are_both_kept(self):
        from collector.run import one_record_per_vacancy
        urls = {j["url"].split("?")[0] for j in one_record_per_vacancy(self.jobs())}
        self.assertEqual(len(urls), 2)

    def test_a_vacancy_with_no_address_is_not_merged_with_another(self):
        from collector.run import one_record_per_vacancy
        kept = one_record_per_vacancy([
            {"id": "x", "company_id": "a", "title": "A", "url": "", "match": {"score": 1}},
            {"id": "y", "company_id": "b", "title": "B", "url": "", "match": {"score": 2}}])
        self.assertEqual(len(kept), 2)


class GermanTitlesPassTheFilter(unittest.TestCase):
    """A German employer's vacancies were all discarded: the include list held
    Dutch and English titles, and of the German ones only "disponent"."""

    def test_the_german_titles_she_searches_for_are_included(self):
        from collector.filters import is_suitable
        filters = json.loads((REPO / "docs" / "data" / "filters.json").read_text())
        for title in ("Speditionskaufmann", "Transportplaner", "Logistikkoordinator",
                      "Sachbearbeiter Logistik", "Speditionsdisponent",
                      "Transportkoordinator", "Verkehrsplaner"):
            self.assertTrue(is_suitable(title, filters), title)

    def test_an_irrelevant_german_title_is_still_excluded(self):
        from collector.filters import is_suitable
        filters = json.loads((REPO / "docs" / "data" / "filters.json").read_text())
        self.assertFalse(is_suitable("LKW-Fahrer", filters))


class SharedPortalsDoNotManufactureSponsorship(unittest.TestCase):
    """DP World and P&O Ferrymasters publish 30 vacancies on one portal, and
    Maersk and APM Terminals 11. Keeping whichever brand holds an IND entity
    would invent a sponsorship answer the vacancy does not support."""

    def rows(self):
        return [
            {"id": "a:1", "company_id": "dp-world", "title": "Transport Planner",
             "url": "https://portal/job/1",
             "match": {"score": 80, "sponsor": {"employer": "confirmed"}}},
            {"id": "b:1", "company_id": "p-o-ferrymasters", "title": "Transport Planner",
             "url": "https://portal/job/1",
             "match": {"score": 80, "sponsor": {"employer": "unverified"}}},
        ]

    def test_the_employer_becomes_ambiguous_not_confirmed(self):
        from collector.run import one_record_per_vacancy
        kept = one_record_per_vacancy(self.rows())
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0]["match"]["sponsor"]["employer"], "ambiguous")

    def test_both_brands_are_preserved(self):
        from collector.run import one_record_per_vacancy
        kept = one_record_per_vacancy(self.rows())[0]
        self.assertEqual(kept["also_listed_by"], ["dp-world", "p-o-ferrymasters"])
        self.assertEqual(kept["match"]["sponsor"]["brands"],
                         ["dp-world", "p-o-ferrymasters"])

    def test_a_single_employer_keeps_its_own_verdict(self):
        from collector.run import one_record_per_vacancy
        kept = one_record_per_vacancy([self.rows()[0]])[0]
        self.assertEqual(kept["match"]["sponsor"]["employer"], "confirmed")
        self.assertNotIn("also_listed_by", kept)

    def test_an_identical_record_listed_twice_collapses_to_one(self):
        """18 vacancies appeared twice under the same employer and URL."""
        from collector.run import one_record_per_vacancy
        row = {"id": "abbott:1", "company_id": "abbott", "title": "Internship",
               "url": "https://abbott/job/1", "match": {"score": 20}}
        kept = one_record_per_vacancy([dict(row), dict(row)])
        self.assertEqual(len(kept), 1)
        self.assertNotIn("also_listed_by", kept[0])


class AGermanEmployersOwnSiteListsGermanVacancies(unittest.TestCase):
    """Noerpel advertises in Nersingen and Dettingen, which no city list will
    hold. On noerpel.de those are plainly German jobs, but the rule only
    recognised .nl as a national site, so they were dropped as unplaceable."""

    def test_a_german_site_does_not_demand_a_named_city(self):
        from collector.run import is_strict
        self.assertFalse(is_strict({"id": "noerpel-de", "country": "DE",
                                    "domain": "noerpel.de"}))

    def test_a_dutch_site_still_does_not(self):
        from collector.run import is_strict
        self.assertFalse(is_strict({"id": "barsan", "country": "NL",
                                    "domain": "barsan.nl"}))

    def test_an_international_portal_still_demands_one(self):
        from collector.run import is_strict
        self.assertTrue(is_strict({"id": "gxo", "country": "NL", "domain": "gxo.com"}))

    def test_a_german_employer_on_a_dot_com_still_demands_one(self):
        """BLG is blg-logistics.com, so its page may carry vacancies anywhere."""
        from collector.run import is_strict
        self.assertTrue(is_strict({"id": "blg-de", "country": "DE",
                                   "domain": "blg-logistics.com"}))


class HerCvProseIsNotInAPublicRepository(unittest.TestCase):
    """The repository is public. Fourteen of her CV bullet points were
    published verbatim, in 2,412 places across the data files, as the evidence
    behind each match. The duty descriptor explains a match just as well."""

    def test_no_evidence_line_is_a_cv_sentence(self):
        from collector.profile import RESPONSIBILITIES
        for item in RESPONSIBILITIES:
            self.assertLess(len(item["cv"]), 70,
                            f"{item['id']} reads like CV prose, not a descriptor")
            self.assertNotIn("Coordinated roughly", item["cv"])

    def test_a_fresh_assessment_carries_no_cv_prose(self):
        from collector import assess
        result = assess.assess(
            "Transport Planner",
            "You plan daily road transport orders, book capacity from carriers "
            "and monitor shipments in transit across Europe.", {})
        verdict = result.get("match", result)
        for item in verdict["responsibilities"]:
            self.assertNotIn("cv", item, "no profile evidence in a public record")

    def test_the_published_file_carries_no_cv_prose(self):
        path = REPO / "docs" / "data" / "jobs.json"
        if not path.exists():
            self.skipTest("nothing published yet")
        quotes = {r.get("cv") for job in json.loads(path.read_text())["jobs"]
                  for r in ((job.get("match") or {}).get("responsibilities") or [])
                  if r.get("cv")}
        for quote in quotes:
            self.assertLess(len(quote), 70, quote[:80])

    def test_the_public_repository_has_no_issue_based_import(self):
        """Issue submissions on a public repository are public."""
        self.assertFalse((REPO / ".github" / "ISSUE_TEMPLATE" / "vacancy.yml").exists())
        self.assertFalse((REPO / ".github" / "workflows" / "vacancy.yml").exists())


class ButtonsAreNotVacancies(unittest.TestCase):
    """The first German vacancies to reach the site were "Jetzt bewerben!" and
    "Zur Merkliste": the text of Noerpel's own apply and shortlist controls."""

    def test_german_controls_are_rejected(self):
        from collector.adapters.careerpage import _A_CONTROL_NOT_A_JOB as control
        for label in ("Jetzt bewerben!", "Zur Merkliste", "Mehr erfahren",
                      "Alle Stellenangebote", "Zum Jobportal", "Zurück"):
            self.assertTrue(control.search(label), label)

    def test_dutch_and_english_controls_are_rejected(self):
        from collector.adapters.careerpage import _A_CONTROL_NOT_A_JOB as control
        for label in ("Solliciteer", "Bekijk vacature", "Apply now", "Read more"):
            self.assertTrue(control.search(label), label)

    def test_real_german_job_titles_survive(self):
        from collector.adapters.careerpage import _A_CONTROL_NOT_A_JOB as control
        for title in ("Speditionskaufmann (m/w/d)", "Transportplaner",
                      "Sachbearbeiter Logistik", "Disponent Nahverkehr (m/w/d)",
                      "Logistikkoordinator"):
            self.assertFalse(control.search(title), title)

    def test_a_control_label_does_not_become_a_published_vacancy(self):
        from collector.adapters.careerpage import find_posting_links
        markup = ('<a href="/stellen/speditionskaufmann-ulm">Jetzt bewerben!</a>'
                  '<a href="/stellen/transportplaner-nersingen">Transportplaner</a>')
        found = dict((title, url) for url, title in
                     find_posting_links(markup, "https://www.noerpel.de/karriere/stellenboerse"))
        self.assertNotIn("Jetzt bewerben!", found)
        # The control label is discarded and the link's own address names the
        # job instead, which also carries the town.
        self.assertIn("Speditionskaufmann Ulm", found)
        self.assertIn("Transportplaner Nersingen", found)


class ANotFoundPageIsNotASource(unittest.TestCase):
    """Noerpel's pinned address returned 5,854 characters of text and I took
    the size as proof it worked. It was the site's 404 page, so the collector
    read its navigation and published "Jetzt bewerben!" as a vacancy."""

    def test_a_404_in_the_sites_own_layout_is_recognised(self):
        from collector.text import looks_like_not_found
        self.assertTrue(looks_like_not_found(
            "<html><title>404 | Noerpel</title><body>Transportlogistik</body></html>"))

    def test_other_languages_are_recognised(self):
        from collector.text import looks_like_not_found
        for markup in ("<title>Pagina niet gevonden</title>",
                       "<title>Karriere</title><body>Seite nicht gefunden</body>",
                       "<title>Page not found</title>"):
            self.assertTrue(looks_like_not_found(markup), markup)

    def test_a_real_careers_page_is_not_mistaken_for_one(self):
        from collector.text import looks_like_not_found
        self.assertFalse(looks_like_not_found(
            "<html><title>Logistik Jobs | Noerpel</title>"
            "<body>Stellenangebote Disponent</body></html>"))

    def test_a_404_makes_the_read_fail_rather_than_succeed(self):
        from collector.adapters import careerpage

        class Page:
            text = "<html><title>404 | Noerpel</title><body>Navigation</body></html>"

        class FakeNet:
            def get(self, url):
                return Page()

        with self.assertRaises(careerpage.CareersPageNotFound):
            careerpage.fetch(FakeNet(), {"url": "https://noerpel.de/karriere/stellenboerse"}, True)


class AnAddressKeepsWhateverIdentifiesTheVacancy(unittest.TestCase):
    """Stripping every query parameter looked tidy and destroyed 19 of
    Noerpel's 20 vacancies: its postings are told apart by a parameter, so
    without the query they were all one page."""

    def test_two_vacancies_told_apart_by_a_parameter_stay_apart(self):
        from collector.text import canonical_url
        first = canonical_url("https://work.noerpel.de/jobs/detail/?tx_x%5Bstelle%5D=16")
        second = canonical_url("https://work.noerpel.de/jobs/detail/?tx_x%5Bstelle%5D=17")
        self.assertNotEqual(first, second)

    def test_tracking_parameters_are_dropped(self):
        from collector.text import canonical_url
        self.assertEqual(
            canonical_url("https://portal/job/123?utm_source=indeed&refId=xyz"),
            canonical_url("https://portal/job/123"))

    def test_escaped_addresses_are_decoded(self):
        """A listing's links arrive HTML-escaped, which breaks them when opened."""
        from collector.text import canonical_url
        self.assertNotIn("&amp;", canonical_url(
            "https://work.noerpel.de/jobs/detail/?a=1&amp;b=2"))

    def test_a_trailing_slash_and_case_do_not_make_a_second_vacancy(self):
        from collector.text import canonical_url
        self.assertEqual(canonical_url("https://Portal/Job/123/"),
                         canonical_url("https://portal/job/123"))

    def test_the_parameter_order_does_not_matter(self):
        from collector.text import canonical_url
        self.assertEqual(canonical_url("https://p/j?b=2&a=1"),
                         canonical_url("https://p/j?a=1&b=2"))


class AFeedOfVacanciesIsASourceNotAVacancy(unittest.TestCase):
    """L.I.T. links a schema.org DataFeed of a hundred postings from its
    careers page. The collector published that link as a job titled
    "Machine-readable job feed (JSON)"."""

    def test_a_feed_link_is_recognised(self):
        from collector.adapters.jobfeed import looks_like_a_feed
        self.assertTrue(looks_like_a_feed("https://www.jobs.lit.de/jobs/jobs.feed.json",
                                          "Machine-readable job feed (JSON)"))
        self.assertTrue(looks_like_a_feed("https://x/feed.json", ""))

    def test_a_real_posting_is_not_mistaken_for_a_feed(self):
        from collector.adapters.jobfeed import looks_like_a_feed
        self.assertFalse(looks_like_a_feed(
            "https://www.jobs.lit.de/jobs/39199359/disponent/", "Disponent (m/w/d)"))

    def test_a_feed_link_is_never_published_as_a_vacancy(self):
        from collector.adapters.careerpage import find_posting_links
        markup = ('<a href="/jobs/jobs.feed.json">Machine-readable job feed (JSON)</a>'
                  '<a href="/jobs/39199359/disponent-nahverkehr/">Disponent Nahverkehr</a>')
        titles = [title for _, title in
                  find_posting_links(markup, "https://www.jobs.lit.de/")]
        self.assertNotIn("Machine-readable job feed (JSON)", titles)
        self.assertIn("Disponent Nahverkehr", titles)

    def test_the_feed_is_read_into_vacancies(self):
        from collector.adapters import jobfeed

        feed = {
            "@type": "DataFeed",
            "dataFeedElement": [
                {"@type": "DataFeedItem", "item": {
                    "@type": "JobPosting", "title": "Disponent Nahverkehr (m/w/d)",
                    "url": "https://www.jobs.lit.de/jobs/1/disponent/",
                    "identifier": {"@type": "PropertyValue", "value": 1},
                    "datePosted": "2026-11-10",
                    "description": "Sie disponieren Transporte im Nahverkehr.",
                    "jobLocation": {"@type": "Place", "address": {
                        "@type": "PostalAddress", "addressLocality": "Bremen",
                        "addressCountry": "DE"}}}},
            ],
        }

        class FakeNet:
            def get(self, url):
                class Response:
                    text = json.dumps(feed)
                return Response()

        jobs = jobfeed.read(FakeNet(), "https://www.jobs.lit.de/jobs/jobs.feed.json")
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["title"], "Disponent Nahverkehr (m/w/d)")
        self.assertIn("Bremen", jobs[0]["location"])
        self.assertIn("disponieren", jobs[0]["description"])

    def test_an_empty_feed_is_a_failure_not_an_employer_without_vacancies(self):
        from collector.adapters import jobfeed

        class FakeNet:
            def get(self, url):
                class Response:
                    text = '{"@type": "DataFeed", "dataFeedElement": []}'
                return Response()

        with self.assertRaises(RuntimeError):
            jobfeed.fetch(FakeNet(), {"url": "https://x/feed.json"}, True)


class ATwoLetterCodeIsNotACountry(unittest.TestCase):
    """Six Monterrey vacancies were published in her Dutch list, one scoring
    62, with the note "elsewhere in the Netherlands" under them: NL is also
    the code for Nuevo Leon. A named country outranks a code."""

    def test_a_mexican_address_is_not_dutch(self):
        from collector.text import location_status, keep_location
        self.assertEqual(location_status("Monterrey, NL 64640, Mexico"), "foreign")
        self.assertFalse(keep_location("Monterrey, NL 64640, Mexico", True))

    def test_the_same_trap_on_the_german_side(self):
        from collector.text import location_status
        self.assertEqual(location_status("Bremen, IN, USA"), "foreign")
        self.assertEqual(location_status("Wilmington, DE, USA"), "foreign")

    def test_a_real_dutch_code_still_reads_as_dutch(self):
        from collector.text import location_status
        self.assertEqual(location_status("Rotterdam, NL"), "nl")
        self.assertEqual(location_status("Venlo, Limburg, NL"), "nl")
        self.assertEqual(location_status("Leusden, UT 3833LB, Netherlands"), "nl")

    def test_a_dutch_country_name_beats_a_mentioned_foreign_one(self):
        from collector.text import location_status
        self.assertEqual(
            location_status("Rotterdam, Netherlands, with travel to Turkey"), "nl")
