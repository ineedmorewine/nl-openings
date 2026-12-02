// The country selector decides which vacancies are in view. These check the
// rule it applies, which is the vacancy's own country and never the
// employer's: an international careers page carries vacancies in several.
import { test } from "node:test";
import assert from "node:assert/strict";

const countryOf = (job) => (job.match && job.match.country) || job.country || "UNKNOWN";

const inScope = (job, chosen) => !chosen || countryOf(job) === chosen;

test("a German vacancy never appears under the Netherlands", () => {
  const german = { country: "DE", match: { country: "DE" } };
  assert.equal(inScope(german, "NL"), false);
  assert.equal(inScope(german, "DE"), true);
});

test("a Dutch vacancy never appears under Germany", () => {
  const dutch = { country: "NL", match: { country: "NL" } };
  assert.equal(inScope(dutch, "DE"), false);
  assert.equal(inScope(dutch, "NL"), true);
});

test("all countries shows both and the unplaceable too", () => {
  const rows = [{ match: { country: "NL" } }, { match: { country: "DE" } },
                { match: { country: "UNKNOWN" } }];
  assert.equal(rows.filter((job) => inScope(job, "")).length, 3);
});

test("the vacancy's country wins over the employer's", () => {
  // GXO's German portal carrying a Dutch vacancy is a Dutch vacancy.
  const job = { company_country: "DE", match: { country: "NL" } };
  assert.equal(countryOf(job), "NL");
});

test("a record with no country at all is unplaceable, not Dutch", () => {
  assert.equal(countryOf({ match: {} }), "UNKNOWN");
});
