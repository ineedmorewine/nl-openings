// The Sources tab read fields and state that do not exist. Every vacancy
// count showed zero, L.I.T.'s hundred among them, and choosing a country
// threw on a property the application never had.
import { test } from "node:test";
import assert from "node:assert/strict";

const sourceVacancies = (source) =>
  source.vacancies_total ?? source.vacancies ?? 0;

// state.companies is a Map; state.companyById never existed.
const makeState = (country, companies = []) => ({
  ui: { country },
  companies: new Map(companies.map((company) => [company.id, company])),
});

function sourceIsInScope(state, source) {
  if (!state.ui.country) return true;
  const spread = source.vacancies_by_country || {};
  const countries = Object.keys(spread).filter((key) => key !== "UNKNOWN");
  if (countries.length) return Boolean(spread[state.ui.country]);
  const company = state.companies.get(source.id) || {};
  return (company.country || "NL") === state.ui.country;
}

test("a source's count comes from the field the data actually publishes", () => {
  assert.equal(sourceVacancies({ id: "lit-de", vacancies_total: 100 }), 100);
});

test("an older published file still renders through the old field", () => {
  assert.equal(sourceVacancies({ vacancies: 7 }), 7);
  assert.equal(sourceVacancies({}), 0);
});

test("choosing a country does not throw on a source with no vacancies", () => {
  const state = makeState("NL", [{ id: "quiet-nl", country: "NL" }]);
  assert.doesNotThrow(() => sourceIsInScope(state, { id: "quiet-nl" }));
  assert.equal(sourceIsInScope(state, { id: "quiet-nl" }), true);
  assert.equal(sourceIsInScope(makeState("DE", [{ id: "quiet-nl", country: "NL" }]),
                               { id: "quiet-nl" }), false);
});

test("a source unknown to the company list is treated as Dutch, not as a crash", () => {
  const state = makeState("NL");
  assert.doesNotThrow(() => sourceIsInScope(state, { id: "missing" }));
  assert.equal(sourceIsInScope(state, { id: "missing" }), true);
});

test("a German source appears under Germany and not under the Netherlands", () => {
  const lit = { id: "lit-de", vacancies_by_country: { DE: 100 } };
  assert.equal(sourceIsInScope(makeState("DE"), lit), true);
  assert.equal(sourceIsInScope(makeState("NL"), lit), false);
});

test("an international source appears under both countries", () => {
  const both = { id: "dsv", vacancies_by_country: { NL: 12, DE: 3 } };
  assert.equal(sourceIsInScope(makeState("NL"), both), true);
  assert.equal(sourceIsInScope(makeState("DE"), both), true);
});

test("UNKNOWN is not a country, so its employer decides the view", () => {
  // Cabooter publishes 14 vacancies that state no location. Counting UNKNOWN
  // as a country made it belong to neither view and vanish from both.
  const source = { id: "cabooter", vacancies_by_country: { UNKNOWN: 14 } };
  const dutch = [{ id: "cabooter", country: "NL" }];
  assert.equal(sourceIsInScope(makeState("NL", dutch), source), true);
  assert.equal(sourceIsInScope(makeState("DE", dutch), source), false);
  assert.equal(sourceIsInScope(makeState("", dutch), source), true);
});

test("all countries shows every source", () => {
  const state = makeState("");
  for (const source of [{ id: "a", vacancies_by_country: { NL: 1 } },
                        { id: "b", vacancies_by_country: { DE: 1 } },
                        { id: "c" }]) {
    assert.equal(sourceIsInScope(state, source), true);
  }
});

// The remembered country, restored on load.
const remembered = (raw) => (["", "NL", "DE"].includes(raw) ? raw : "");

test("only a country the page offers is restored from storage", () => {
  assert.equal(remembered("DE"), "DE");
  assert.equal(remembered("NL"), "NL");
  assert.equal(remembered(""), "");
  assert.equal(remembered("BE"), "");
  assert.equal(remembered(undefined), "");
});
