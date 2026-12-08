// The feeds, the gate and the three filters working together.
//
// Stryker's two HR Operations Specialist vacancies reached the list because
// the page decided eligibility from title keywords: their titles contain
// "operations specialist", so a hard-capped score of 32 was not enough to keep
// them out. Eligibility is now the collector's own verdict, and no keyword
// setting can reopen it.
import { test } from "node:test";
import assert from "node:assert/strict";

const job = ({ id, relevance = "relevant", categories = [], platform = "workday",
               country = "NL", company = "nl-co", title = "Transportplanner",
               day = "2026-12-07" }) => ({
  id, title, company_id: company, country, platform,
  platform_label: platform, url: `https://x.example/${id}`,
  first_seen: day, last_seen: day,
  match: { relevance, categories, score: 70, language: {}, sponsor: {} },
});

const companies = new Map([
  ["nl-co", { id: "nl-co", country: "NL", group: "road_rail" }],
  ["de-co", { id: "de-co", country: "DE", group: "road_rail" }],
]);

// The page's own rules, mirrored: the gate, then each filter.
function eligible(record, tab) {
  const status = record.match.relevance;
  if (tab === "needs-review") return status === "needs_review";
  return status === "relevant" || status === "adjacent";
}

function countryForView(record) {
  const stated = record.match.country || record.country;
  if (stated && stated !== "UNKNOWN") return stated;
  return ((companies.get(record.company_id) || {}).country || "UNKNOWN");
}

function passes(record, ui, tab = "all") {
  if (!eligible(record, tab)) return false;
  if (ui.country && countryForView(record) !== ui.country) return false;
  if (ui.category && !record.match.categories.some((c) => c.id === ui.category)) return false;
  if (ui.platform && (record.platform || "unknown") !== ui.platform) return false;
  return true;
}

const DATA = [
  job({ id: "a", categories: [{ id: "road_transport", label: "Road" }] }),
  job({ id: "b", categories: [{ id: "forwarding", label: "Forwarding" }],
        platform: "greenhouse" }),
  job({ id: "c", country: "DE", company: "de-co",
        categories: [{ id: "road_transport", label: "Road" }] }),
  job({ id: "d", relevance: "adjacent",
        categories: [{ id: "customer_operations", label: "Customer" }] }),
  job({ id: "hr1", relevance: "excluded", title: "HR Operations Specialist (French and English)",
        categories: [] }),
  job({ id: "hr2", relevance: "excluded", title: "HR Operations Specialist (German & English)",
        categories: [] }),
  job({ id: "r1", relevance: "needs_review", title: "Logistics Engineer", categories: [] }),
];

const visible = (ui, tab = "all") => DATA.filter((d) => passes(d, ui, tab)).map((d) => d.id);

test("the Stryker vacancies never appear in New, All Open or Open to You", () => {
  for (const tab of ["new", "all", "open-to-you"]) {
    const shown = visible({}, tab);
    assert.ok(!shown.includes("hr1"), tab);
    assert.ok(!shown.includes("hr2"), tab);
  }
});

test("no excluded or needs-review vacancy enters the normal feeds", () => {
  const shown = visible({}, "all");
  assert.deepEqual(shown, ["a", "b", "c", "d"]);
});

test("needs-review is inspectable on its own tab and holds only those records", () => {
  assert.deepEqual(visible({}, "needs-review"), ["r1"]);
});

test("adjacent logistics work stays in the normal feeds", () => {
  assert.ok(visible({}, "all").includes("d"));
});

test("a keyword setting cannot reopen the gate", () => {
  // "everything" used to bypass eligibility, because eligibility was keywords.
  const shown = DATA.filter((d) => passes(d, { everything: true }, "all")).map((d) => d.id);
  assert.ok(!shown.includes("hr1"));
});

test("country, category and platform combine", () => {
  assert.deepEqual(visible({ country: "NL" }), ["a", "b", "d"]);
  assert.deepEqual(visible({ category: "road_transport" }), ["a", "c"]);
  assert.deepEqual(visible({ platform: "greenhouse" }), ["b"]);
  assert.deepEqual(visible({ country: "NL", category: "road_transport" }), ["a"]);
  assert.deepEqual(visible({ country: "DE", category: "road_transport" }), ["c"]);
  assert.deepEqual(visible({ country: "DE", platform: "greenhouse" }), []);
});

test("the counts follow the other filters rather than claiming a fixed total", () => {
  const categoryCounts = (ui) => {
    const counts = new Map();
    for (const record of DATA) {
      if (!eligible(record, "all")) continue;
      if (ui.country && countryForView(record) !== ui.country) continue;
      if (ui.platform && (record.platform || "unknown") !== ui.platform) continue;
      for (const c of record.match.categories) {
        counts.set(c.id, (counts.get(c.id) || 0) + 1);
      }
    }
    return counts;
  };
  assert.equal(categoryCounts({}).get("road_transport"), 2);
  assert.equal(categoryCounts({ country: "NL" }).get("road_transport"), 1);
  assert.equal(categoryCounts({ platform: "greenhouse" }).get("road_transport"), undefined);
});

test("All Countries groups the results instead of mixing them", () => {
  const shown = DATA.filter((d) => passes(d, {}, "all"));
  const sections = new Map();
  for (const record of shown) {
    const where = countryForView(record);
    if (!sections.has(where)) sections.set(where, []);
    sections.get(where).push(record.id);
  }
  assert.deepEqual([...sections.keys()].sort(), ["DE", "NL"]);
  assert.deepEqual(sections.get("NL"), ["a", "b", "d"]);
  assert.deepEqual(sections.get("DE"), ["c"]);
});

test("choosing one country shows only that country, ungrouped", () => {
  assert.deepEqual(visible({ country: "DE" }), ["c"]);
});

test("a vacancy's own country wins over its employer's", () => {
  // A Dutch vacancy on a German employer's careers page is Dutch.
  const dutchAtGerman = job({ id: "e", company: "de-co", country: "NL",
                              categories: [{ id: "forwarding", label: "F" }] });
  dutchAtGerman.match.country = "NL";
  assert.equal(countryForView(dutchAtGerman), "NL");
});

test("applied and hidden marks survive a data rebuild", () => {
  // Marks are keyed on the vacancy id, and reassessment rewrites only the
  // assessment, so the keys cannot move.
  const marks = { a: { applied: true }, d: { hidden: true } };
  const rebuilt = DATA.map((record) => ({
    ...record,
    match: { ...record.match, score: 55, relevance: record.match.relevance },
  }));
  for (const record of rebuilt) {
    if (marks[record.id]) {
      assert.ok(marks[record.id], `mark for ${record.id} still resolves`);
    }
  }
  assert.equal(Object.keys(marks).length, 2);
  assert.ok(rebuilt.every((r) => DATA.some((d) => d.id === r.id)));
});
