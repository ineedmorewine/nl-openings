// A correction in the collector must reach someone whose browser kept an older
// copy of the keywords, or the retired exclusions go on hiding her own work.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const source = readFileSync(new URL("../docs/app.js", import.meta.url), "utf8");
const body = source.slice(source.indexOf("function repairSavedFilters"));
const repairSavedFilters = new Function(
  "writeStorage", "structuredClone", "STORAGE_FILTERS",
  `${body.slice(0, body.indexOf("\nfunction boardJobs"))}\nreturn repairSavedFilters;`,
)(() => {}, (value) => JSON.parse(JSON.stringify(value)), "nl-openings:filters");

const defaults = {
  version: 2,
  include: ["planner", "customer operations", "forwarder"],
  exclude: ["chauffeur", "heftruck"],
  retired_exclude: ["customer service", "klantenservice", "sales"],
};

test("a saved copy stops excluding words that were retired", () => {
  const saved = { version: 1, include: ["planner"], exclude: ["chauffeur", "customer service", "sales"] };
  const repaired = repairSavedFilters(saved, defaults);
  assert.deepEqual(repaired.exclude, ["chauffeur"]);
});

test("new default keywords reach a saved copy, widening what she sees", () => {
  const saved = { version: 1, include: ["planner"], exclude: [] };
  const repaired = repairSavedFilters(saved, defaults);
  assert.ok(repaired.include.includes("customer operations"));
  assert.ok(repaired.include.includes("forwarder"));
});

test("words she typed herself are kept", () => {
  const saved = { version: 1, include: ["binnenvaart"], exclude: ["bakkerij"] };
  const repaired = repairSavedFilters(saved, defaults);
  assert.ok(repaired.include.includes("binnenvaart"));
  assert.deepEqual(repaired.exclude, ["bakkerij"]);
});

test("a browser with nothing saved gets the defaults", () => {
  assert.deepEqual(repairSavedFilters(null, defaults).exclude, defaults.exclude);
});

test("an up-to-date copy is left alone", () => {
  const saved = { version: 2, include: ["planner"], exclude: ["customer service"] };
  assert.deepEqual(repairSavedFilters(saved, defaults).exclude, ["customer service"]);
});
