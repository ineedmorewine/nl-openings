// The real docs/app.js, in a real DOM, against a controlled dataset.
//
// tests/feeds.test.mjs reimplements the page's rules in the test file, which
// is why it passed while the category and platform selectors were dead on the
// published site: applyStaticText built their options before the fetches, so
// both dropdowns were populated from an empty state.jobs and nothing rebuilt
// them afterwards. A test that rewrites the logic cannot catch a wiring fault.
// This loads index.html, serves the data files from a fixture, runs the actual
// script and then reads the DOM.
import { test, before } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { JSDOM } from "jsdom";

const HERE = dirname(fileURLToPath(import.meta.url));
const DOCS = join(HERE, "..", "docs");

const job = (over = {}) => ({
  id: over.id, title: over.title || "Transportplanner",
  company_id: over.company_id || "nl-co", company: "A Company",
  country: over.country ?? "NL",
  url: over.url || `https://x.example/${over.id}`,
  location: over.location || "Rotterdam",
  first_seen: "2026-12-08", last_seen: "2026-12-08",
  platform: over.platform ?? "workday",
  platform_label: over.platform_label ?? "Workday",
  rules: "r1",
  match: {
    rules: "r1", score: over.score ?? 70, tier: 1,
    relevance: over.relevance || "relevant",
    categories: over.categories || [{ id: "road_transport", label: "Road freight & transport operations" }],
    core_duties: ["transport_planning"], no_core_duty: false,
    read: true, confidence: "full", responsibilities: [], parts: {},
    country: over.country ?? "NL",
    language: { read: true, compatibility: "compatible", requires: {}, her_levels: {} },
    sponsor: { vacancy: "silent", employer: "confirmed" },
  },
  ...(over.extra || {}),
});

const DATA = {
  "data/jobs.json": {
    generated_at: "2026-12-08T07:00+00:00", collection_run: "test",
    jobs: [
      job({ id: "nl-road" }),
      job({ id: "nl-fwd", platform: "greenhouse", platform_label: "Greenhouse",
            title: "Senior Forwarder",
            categories: [{ id: "forwarding", label: "Freight forwarding" }] }),
      job({ id: "de-road", company_id: "de-co", country: "DE", title: "Disponent" }),
      job({ id: "unknown-country", country: "UNKNOWN", title: "Expediteur",
            categories: [{ id: "forwarding", label: "Freight forwarding" }],
            company_id: "no-country-co" }),
      job({ id: "adj", relevance: "adjacent", title: "Customer Service Export",
            categories: [{ id: "customer_operations", label: "Logistics customer & account operations" }] }),
      job({ id: "hr1", relevance: "excluded", title: "HR Operations Specialist (French and English)",
            categories: [] }),
      job({ id: "hr2", relevance: "excluded", title: "HR Operations Specialist (German & English)",
            categories: [] }),
      job({ id: "ai", relevance: "excluded", title: "Staff Applied AI Engineer, Autonomous Supply Chains",
            categories: [] }),
      job({ id: "whse", relevance: "excluded", title: "Warehouse Supervisor - Cold Store",
            categories: [] }),
      job({ id: "fin", relevance: "excluded", title: "Logistics Financial Administrator",
            categories: [] }),
      job({ id: "review", relevance: "needs_review", title: "Coordinator", categories: [] }),
    ],
  },
  "data/sources.json": {
    generated_at: "2026-12-08T07:00+00:00",
    sources: [
      { id: "nl-co", name: "A Company", group: "road_rail", country: "NL",
        status: "ok", checked_at: "2026-12-08", vacancies_total: 4, entities: [] },
      { id: "de-co", name: "Ein Unternehmen", group: "road_rail", country: "DE",
        status: "ok", checked_at: "2026-12-08", vacancies_total: 1, entities: [] },
      { id: "no-country-co", name: "Elsewhere BV", group: "road_rail",
        status: "ok", checked_at: "2026-12-08", vacancies_total: 1, entities: [] },
    ],
  },
  "data/filters.json": { include: ["transport", "forwarder", "customer", "disponent",
                                   "expediteur", "hr", "warehouse", "engineer",
                                   "administrator", "coordinator"],
                         exclude: [], air_ocean: [], land: [], version: 4 },
  "data/board_jobs.json": { jobs: [] },
  "data/directory.json": { companies: [], summary: {} },
  "data/searches.json": { sources: [] },
};

let dom;
let doc;

async function fresh() {
  dom = openPage();
  doc = dom.window.document;
  await settle();
}

function openPage() {
  const html = readFileSync(join(DOCS, "index.html"), "utf8");
  const strings = JSON.parse(readFileSync(join(DOCS, "strings.json"), "utf8"));
  const page = new JSDOM(html, { runScripts: "outside-only", url: "https://example.invalid/" });
  const win = page.window;

  // The page's own fetches, answered from the fixture.
  win.fetch = async (path) => {
    const key = String(path).replace(/^\.\//, "");
    const payload = key === "strings.json" ? strings : DATA[key];
    if (payload === undefined) {
      return { ok: false, status: 404, json: async () => ({}) };
    }
    return { ok: true, status: 200, json: async () => payload };
  };
  // A private window: storage that works but starts empty.
  const store = new Map();
  Object.defineProperty(win, "localStorage", {
    configurable: true,
    value: {
      getItem: (k) => (store.has(k) ? store.get(k) : null),
      setItem: (k, v) => store.set(k, String(v)),
      removeItem: (k) => store.delete(k),
      clear: () => store.clear(),
    },
  });

  // Present in every browser the page runs in, absent from jsdom.
  win.structuredClone = (value) => JSON.parse(JSON.stringify(value));

  const script = readFileSync(join(DOCS, "app.js"), "utf8")
    // The page ships app.js as a module with one local import; the test runs
    // the same source with that import inlined.
    .replace(/^import .*$/gm, "");
  const filters = readFileSync(join(DOCS, "filters.js"), "utf8")
    .replace(/^export /gm, "");
  win.eval(`${filters}\n${script}`);
  return page;
}

async function settle(times = 6) {
  for (let i = 0; i < times; i += 1) await new Promise((r) => setTimeout(r, 0));
}

before(fresh);

const options = (id) => [...doc.getElementById(id).options].map((o) => o.value);
const optionText = (id) => [...doc.getElementById(id).options].map((o) => o.textContent);
const cards = () => [...doc.querySelectorAll("#list article.job")];
const cardTitles = () => cards().map((c) => (c.querySelector("h3") || c).textContent.trim());
const countryButton = (code) =>
  [...doc.querySelectorAll(".country-choice")].find((b) => b.dataset.country === code);
async function chooseCountry(code) {
  // Re-queried every time: render() replaces these buttons, so a node held
  // from an earlier call is detached and clicking it does nothing.
  countryButton(code).click();
  await settle(2);
}

async function choose(id, value) {
  const control = doc.getElementById(id);
  control.value = value;
  control.dispatchEvent(new dom.window.Event("change", { bubbles: true }));
  await settle(2);
}

test("a stale assessment still shows the country, category and platform", async () => {
  // The score and the language verdict are hidden when the rules have moved
  // on, but the facts about the vacancy are not verdicts. Replacing the whole
  // label row with the notice stripped them from every card.
  await fresh();
  const card = cards()[0];
  assert.ok(card.querySelector(".label.country"));
  assert.ok(card.querySelector(".label.category"));
  assert.ok(card.querySelector(".label.platform"));
});

test("the category dropdown is populated after the data loads", () => {
  const found = options("category");
  assert.ok(found.length > 1, `category options: ${JSON.stringify(found)}`);
  assert.ok(found.includes("road_transport"));
  assert.ok(found.includes("forwarding"));
});

test("the platform dropdown is populated after the data loads", () => {
  const found = options("platform");
  assert.ok(found.length > 1, `platform options: ${JSON.stringify(found)}`);
  assert.ok(found.includes("workday"));
  assert.ok(found.includes("greenhouse"));
});

test("the options carry counts", () => {
  assert.ok(optionText("category").some((text) => /\(\d+\)/.test(text)));
});

test("selecting a category filters the rendered cards", async () => {
  await choose("category", "forwarding");
  const shown = cardTitles();
  assert.ok(shown.length > 0);
  assert.ok(shown.every((title) => /Forwarder|Expediteur/.test(title)), shown.join(" | "));
  await choose("category", "");
});

test("selecting a platform filters the rendered cards", async () => {
  await choose("platform", "greenhouse");
  assert.deepEqual(cardTitles(), ["Senior Forwarder"]);
  await choose("platform", "");
});

test("country, category and platform combine", async () => {
  await fresh();
  await choose("category", "road_transport");
  await chooseCountry("DE");
  assert.deepEqual(cardTitles(), ["Disponent"]);
  // Workday is the only platform among the German vacancies, so it holds.
  await choose("platform", "workday");
  assert.deepEqual(cardTitles(), ["Disponent"]);
  // A platform the narrowed data does not offer is dropped rather than
  // silently emptying the list, which is what "preserve where still valid"
  // has to mean.
  await choose("platform", "greenhouse");
  assert.equal(doc.getElementById("platform").value, "");
  assert.deepEqual(cardTitles(), ["Disponent"]);
});

test("changing country updates the available options and their counts", async () => {
  await fresh();
  const everywhere = optionText("category").find((text) => text.startsWith("Road"));
  await chooseCountry("DE");
  const inGermany = optionText("category").find((text) => text.startsWith("Road"));
  assert.notEqual(everywhere, inGermany);
  assert.match(inGermany, /\(1\)/);
});

test("clearing filters resets the category and platform controls too", async () => {
  await fresh();
  await choose("category", "forwarding");
  await choose("platform", "greenhouse");
  // The control appears in the count line only while filters are narrowing
  // the list, so it is looked for after a filter is applied.
  const clear = [...doc.querySelectorAll("#count button.linklike")][0]
    || [...doc.querySelectorAll("button.linklike")]
         .find((b) => b.textContent.trim().length > 0);
  assert.ok(clear, "the page offers a clear-filters control");
  clear.click();
  await settle(2);
  assert.equal(doc.getElementById("category").value, "");
  assert.equal(doc.getElementById("platform").value, "");
  assert.equal(doc.getElementById("search").value, "");
});

test("All Countries groups the cards under country headings", async () => {
  await fresh();
  const headings = [...doc.querySelectorAll(".country-heading")].map((h) => h.textContent);
  assert.ok(headings.length >= 2, headings.join(" | "));
  assert.ok(headings.some((h) => h.includes("Netherlands")));
  assert.ok(headings.some((h) => h.includes("Germany")));
});

test("an unknown country is labelled rather than left blank", async () => {
  await fresh();
  const card = cards().find((c) => c.textContent.includes("Expediteur"));
  assert.ok(card, "the vacancy with no country is shown");
  assert.match(card.textContent, /Country not stated/);
});

test("every card in the feed carries a category and a platform", async () => {
  await fresh();
  const shown = cards();
  assert.ok(shown.length > 0);
  for (const card of shown) {
    assert.ok(card.querySelector(".label.category"),
              `a category label on ${card.textContent.slice(0, 40)}`);
    assert.ok(card.querySelector(".label.platform"),
              `a platform label on ${card.textContent.slice(0, 40)}`);
    assert.ok(card.querySelector(".label.country"),
              `a country label on ${card.textContent.slice(0, 40)}`);
  }
});

test("excluded and needs-review vacancies never reach the normal feeds", async () => {
  await fresh();
  const shown = cardTitles().join(" | ");
  for (const kept_out of ["HR Operations Specialist", "Staff Applied AI Engineer",
                          "Warehouse Supervisor", "Logistics Financial Administrator",
                          "Coordinator"]) {
    assert.ok(!shown.includes(kept_out), `${kept_out} is kept out: ${shown}`);
  }
});

test("the all-vacancies toggle cannot reopen the gate", async () => {
  await fresh();
  const toggle = doc.getElementById("everything");
  assert.ok(toggle, "the page offers the all-vacancies toggle");
  toggle.checked = true;
  toggle.dispatchEvent(new dom.window.Event("change", { bubbles: true }));
  await settle(2);
  const shown = cardTitles().join(" | ");
  assert.ok(!shown.includes("HR Operations Specialist"), shown);
  assert.ok(!shown.includes("Warehouse Supervisor"), shown);
  toggle.checked = false;
  toggle.dispatchEvent(new dom.window.Event("change", { bubbles: true }));
  await settle(2);
});

test("genuine logistics work is available across the professions", async () => {
  await fresh();
  const shown = cardTitles().join(" | ");
  for (const kept of ["Transportplanner", "Senior Forwarder", "Disponent",
                      "Customer Service Export"]) {
    assert.ok(shown.includes(kept), `${kept} is shown: ${shown}`);
  }
});

test("the needs-review tab holds the uncertain records and only those", async () => {
  await fresh();
  const tab = doc.querySelector('.tabs button[data-tab="needs-review"]');
  assert.ok(tab, "the page offers a needs-review tab");
  tab.click();
  await settle(2);
  assert.deepEqual(cardTitles(), ["Coordinator"]);
  doc.querySelector('.tabs button[data-tab="all"]').click();
  await settle(2);
});
