import { isAirOrOceanOnly, isSuitable, fold } from "./filters.js";

const NEW_WINDOW_DAYS = 7;
const STORAGE_MARKS = "nl-openings:marks";
const STORAGE_FILTERS = "nl-openings:filters";
const SOURCE_PROBLEM_ORDER = ["read_failed", "unsupported_vendor", "no_careers_system_found",
  "site_unreachable", "no_address", "not_checked_yet", "ok"];

const state = {
  strings: {},
  jobs: [],
  generatedAt: null,
  sources: [],
  companies: new Map(),
  defaultFilters: {},
  filters: {},
  marks: {},
  board: [],
  directory: [],
  directoryById: new Map(),
  ui: { tab: "new", search: "", group: "", sort: "newest", airOcean: false, abroad: false, everything: false,
    minScore: "", tier: "", language: "", sponsor: "", sortBy: "date", showHidden: false,
    // "" is all countries, which is the default: she is looking in both.
    country: "", category: "", platform: "" },
};

const $ = (id) => document.getElementById(id);

// Where the chosen country is remembered in this browser.
const COUNTRY_KEY = "radar.country";

// ---------------------------------------------------------------- helpers

function t(key, vars = {}) {
  const template = key.split(".").reduce((node, part) => (node ? node[part] : undefined), state.strings);
  if (typeof template !== "string") return key;
  return template.replace(/\{(\w+)\}/g, (_, name) => (name in vars ? String(vars[name]) : `{${name}}`));
}

function readStorage(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

function writeStorage(key, value) {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* Storage unavailable (private mode); marks simply do not persist. */
  }
}

function asDate(isoDay) {
  return isoDay ? new Date(`${isoDay}T12:00:00Z`) : null;
}

function shiftDay(isoDay, days) {
  const d = asDate(isoDay);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

function formatDay(isoDay) {
  const d = asDate(isoDay);
  return `${d.getUTCDate()} ${state.strings.months[d.getUTCMonth()]}`;
}

function safeUrl(url) {
  return /^https?:\/\//i.test(url || "") ? url : null;
}

function el(tag, attributes = {}, children = []) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) {
    if (value === null || value === undefined || value === false) continue;
    if (name === "text") node.textContent = value;
    else if (name === "className") node.className = value;
    else if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else node.setAttribute(name, value);
  }
  for (const child of [].concat(children)) if (child) node.append(child);
  return node;
}

// ---------------------------------------------------------------- job selection

function runDay() {
  return state.generatedAt ? state.generatedAt.slice(0, 10) : null;
}

function recencyDay(job) {
  return job.posted_at || job.first_seen;
}

function isNew(job) {
  const today = runDay();
  if (!today) return false;
  const cutoff = shiftDay(today, -NEW_WINDOW_DAYS);
  if (job.baseline) return Boolean(job.posted_at) && job.posted_at >= cutoff;
  return job.first_seen >= cutoff;
}

function arrivedOnLastRun(job) {
  return !job.baseline && job.first_seen === runDay();
}

// The three things an ad can say that matter to someone applying from outside
// the country. Said, not implied: silence is not a no.
function mentionsAbroad(job) {
  const sponsor = (job.match || {}).sponsor || {};
  const speech = (job.match || {}).language || {};
  return ["visa", "relocation"].includes(sponsor.vacancy) || speech.english === "english_workplace";
}

// Whether a vacancy may appear in the ordinary feeds at all. This is the
// collector's own verdict, not the score: Stryker's two HR Operations
// Specialist vacancies were flagged off_target, had their score capped at 32,
// and stayed on the list, because lowering a number does not exclude a job.
// Keyword settings and "all vacancies at monitored employers" cannot reopen
// this gate, which is the whole point of it being separate from the keywords.
// What the data actually contains, counted from the records that would be
// visible under every filter except this one, so the counts move with the
// country and platform choices rather than claiming a fixed total.
function categoriesPresent() {
  const counts = new Map();
  for (const job of state.jobs) {
    if (!isEligible(job)) continue;
    if (state.ui.country && countryForView(job, state.companies.get(job.company_id) || {})
        !== state.ui.country) continue;
    if (state.ui.platform && (job.platform || "unknown") !== state.ui.platform) continue;
    for (const c of ((job.match || {}).categories) || []) {
      const row = counts.get(c.id) || [c.id, c.label, 0];
      row[2] += 1;
      counts.set(c.id, row);
    }
  }
  return [...counts.values()].sort((a, b) => b[2] - a[2]);
}

function platformsPresent() {
  const counts = new Map();
  for (const job of state.jobs) {
    if (!isEligible(job)) continue;
    if (state.ui.country && countryForView(job, state.companies.get(job.company_id) || {})
        !== state.ui.country) continue;
    if (state.ui.category && !(((job.match || {}).categories) || [])
        .some((c) => c.id === state.ui.category)) continue;
    const id = job.platform || "unknown";
    const row = counts.get(id) || [id, job.platform_label || t("platform_unknown"), 0];
    row[2] += 1;
    counts.set(id, row);
  }
  return [...counts.values()].sort((a, b) => b[2] - a[2]);
}

function refreshDynamicFilters() {
  // Rebuilt from the loaded data, and again whenever a selection changes, so
  // the counts follow the other filters. A selection that is still available
  // is kept; one that the current data no longer offers is dropped, because
  // leaving it set would filter every vacancy away with no way to see why.
  const category = $("category");
  const platform = $("platform");
  if (!category || !platform) return;

  const availableCategories = categoriesPresent();
  if (state.ui.category && !availableCategories.some(([id]) => id === state.ui.category)) {
    state.ui.category = "";
  }
  category.replaceChildren(
    el("option", { value: "", text: t("category_all") }),
    ...availableCategories.map(([id, label, n]) =>
      el("option", { value: id, text: `${label} (${n})` })),
  );
  category.value = state.ui.category;

  const availablePlatforms = platformsPresent();
  if (state.ui.platform && !availablePlatforms.some(([id]) => id === state.ui.platform)) {
    state.ui.platform = "";
  }
  platform.replaceChildren(
    el("option", { value: "", text: t("platform_all") }),
    ...availablePlatforms.map(([id, label, n]) =>
      el("option", { value: id, text: `${label} (${n})` })),
  );
  platform.value = state.ui.platform;
}

function isEligible(job, tab = state.ui.tab) {
  const status = (job.match || {}).relevance;
  if (tab === "needs-review") return status === "needs_review";
  return status === "relevant" || status === "adjacent";
}

function passesFilters(job, tab = state.ui.tab) {
  const company = state.companies.get(job.company_id) || {};
  const { ui, filters } = state;
  const mark = state.marks[job.id] || {};
  if (mark.hidden && !ui.showHidden) return false;
  if (!isEligible(job, tab)) return false;
  if (ui.group && company.group !== ui.group) return false;
  // The profession the vacancy describes, which is not the employer's trade.
  if (ui.category && !(((job.match || {}).categories) || [])
      .some((c) => c.id === ui.category)) return false;
  if (ui.platform && (job.platform || "unknown") !== ui.platform) return false;
  // The vacancy's own country. An international employer's careers page
  // carries vacancies in several countries, so the employer's country would
  // be the wrong answer.
  if (ui.country && countryForView(job, company) !== ui.country) return false;
  if (!ui.everything && !isSuitable(job.title, filters, company.extra_keywords || [])) return false;
  if (!ui.everything && !ui.airOcean && isAirOrOceanOnly(job.title, filters)) return false;
  if (ui.abroad && !mentionsAbroad(job)) return false;
  const assessment = job.match || null;
  const currentAssessment = assessmentIsCurrent(assessment);
  if ((ui.minScore || ui.tier || ui.language || ui.sponsor) && !currentAssessment) return false;
  if (ui.minScore && (!assessment || assessment.score < Number(ui.minScore))) return false;
  if (ui.tier && (!assessment || String(assessment.tier) !== ui.tier)) return false;
  if (ui.language) {
    const fit = assessment && assessment.language ? assessment.language.compatibility : null;
    if (ui.language === "compatible" && fit !== "compatible") return false;
    if (ui.language === "borderline" && fit !== "borderline") return false;
    if (ui.language === "gap" && fit !== "gap") return false;
    if (ui.language === "unknown" && fit !== "not_stated") return false;
    if (ui.language === "english"
        && !(assessment && assessment.language.requires
             && assessment.language.requires.english_workplace)) return false;
  }
  if (ui.sponsor === "mentioned" && !(assessment && ["visa", "relocation"].includes(assessment.sponsor.vacancy))) return false;
  if (ui.sponsor === "recognised" && !(assessment && assessment.sponsor.employer === "confirmed")) return false;
  if (ui.search) {
    const haystack = fold(`${job.title} ${company.name || ""} ${job.location || ""}`);
    if (!fold(ui.search).split(/\s+/).every((word) => haystack.includes(word))) return false;
  }
  return true;
}

// A posting she is not eliminated from on the first read. Two things decide
// it, both taken from the advertisement's own words: it does not ask for
// Dutch, and it is written in English, which is what an employer does when it
// expects to read applications from outside the country. An ad that names a
// permit, relocation or an English workplace counts whatever language it is in.
function assessmentIsCurrent(match) {
  // Old published records can remain visible until the next collection run.
  // The new schema must be present before the site trusts a score or verdict.
  return Boolean(match && match.rules && match.parts
    && Object.prototype.hasOwnProperty.call(match.parts, "direct")
    && match.language && typeof match.language.compatibility === "string"
    && typeof match.recommendation === "string");
}

function countryOf(job) {
  // Written on the record by the collector, from the vacancy's own location.
  return (job.match && job.match.country) || job.country || "UNKNOWN";
}

function feasibility(match) {
  // Professional fit and application feasibility are different questions, and
  // the card has to answer both without becoming a page. One line of verdicts,
  // then the evidence behind a disclosure for when she wants to check it.
  if (!match || !match.recommendation) return null;
  const feasible = match.feasibility || {};
  const chips = [];
  const add = (kind, text) => chips.push(el("span", { className: `chip chip-${kind}`, text }));

  add(match.recommendation === "strong" ? "good"
      : match.recommendation === "unsuitable" ? "bad"
      : match.recommendation === "clarify_first" ? "warn" : "plain",
      t(`advice_${match.recommendation}`));
  if (feasible.mandatory_total) {
    add((feasible.blockers || []).length ? "bad" : "good",
        t("mandatory_met", { met: feasible.met, total: feasible.mandatory_total }));
  }
  for (const blocker of feasible.blockers || []) add("bad", blocker.what);
  for (const gap of (feasible.gaps || []).slice(0, 3)) add("warn", gap.what);

  const rows = [];
  const requirements = match.requirements || {};
  for (const [where, label] of [["mandatory", "req_mandatory"],
                                ["preferred", "req_preferred"]]) {
    const items = requirements[where] || [];
    if (!items.length) continue;
    rows.push(el("h4", { className: "req-heading", text: t(label) }));
    for (const item of items) {
      rows.push(el("p", { className: `req req-${item.verdict}` }, [
        el("strong", { text: t(`verdict_${item.verdict}`) }),
        document.createTextNode(` ${item.what}. ${item.why}`),
      ]));
    }
  }
  if (match.systems_note) {
    rows.push(el("p", { className: "req req-note", text: t("systems_evidence",
                                                           { note: match.systems_note }) }));
  }
  if (match.recommendation_text) {
    rows.push(el("p", { className: "req req-note", text: match.recommendation_text }));
  }

  const line = el("div", { className: "feasibility" }, chips);
  if (!rows.length) return line;
  const details = el("details", { className: "evidence" }, [
    el("summary", { text: t("show_evidence") }),
    el("div", { className: "evidence-body" }, rows),
  ]);
  return el("div", {}, [line, details]);
}

function countryForView(job, company) {
  // The record's own country is the truth and is never rewritten here. But 66
  // vacancies at Dutch employers state no location at all, so their country
  // is not established, and choosing the Netherlands hid every one of them.
  // Where the vacancy says nothing, the employer's own country decides which
  // view it appears in. The card still says the location was not stated.
  const stated = countryOf(job);
  if (stated !== "UNKNOWN") return stated;
  return ((company && company.country) || "UNKNOWN").toUpperCase();
}

function openToHer(job) {
  // The language verdict decides it now: it reads what the advertisement asks
  // for rather than guessing from which language it happens to be written in.
  const assessment = job.match;
  if (!assessmentIsCurrent(assessment) || !assessment.read) return false;
  if (assessment.sponsor.vacancy === "refused") return false;
  const fit = assessment.language ? assessment.language.compatibility : null;
  // A confirmed gap in the country's own language rules her out. An unstated
  // requirement does not rule her in: it is unknown, so it needs some other
  // reason to believe the door is open.
  if (fit === "gap") return false;
  if (fit === "compatible") return true;
  return ["visa", "relocation"].includes(assessment.sponsor.vacancy);
}

function byScore(a, b) {
  const weight = (job) => !assessmentIsCurrent(job.match) ? -1 : job.match.score - (job.match.provisional ? 1000 : 0);
  return weight(b) - weight(a)
    || recencyDay(b).localeCompare(recencyDay(a));
}

function jobsForTab(tab) {
  // The tab is passed through, because the eligibility gate depends on it: the
  // review list is the records the other feeds keep out.
  const matching = state.jobs.filter((job) => passesFilters(job, tab));
  if (tab === "needs-review") {
    return matching.slice().sort((a, b) => recencyDay(b).localeCompare(recencyDay(a)));
  }
  if (state.ui.sortBy === "score" && tab !== "sources") {
    const chosen = tab === "new" ? matching.filter(isNew)
      : tab === "open-to-you" ? matching.filter(openToHer) : matching;
    return chosen.slice().sort(byScore);
  }
  if (tab === "open-to-you") {
    // Best first: what the employer said out loud, then the rest.
    const weight = (job) => {
      const sponsor = (job.match || {}).sponsor || {};
      return sponsor.vacancy === "visa" ? 0 : sponsor.vacancy === "relocation" ? 1 : 2;
    };
    return matching.filter(openToHer)
      .sort((a, b) => weight(a) - weight(b) || recencyDay(b).localeCompare(recencyDay(a)));
  }
  if (tab === "new") {
    return matching.filter(isNew).sort((a, b) =>
      (b.baseline ? b.posted_at : b.first_seen).localeCompare(a.baseline ? a.posted_at : a.first_seen)
      || recencyDay(b).localeCompare(recencyDay(a)));
  }
  if (state.ui.sort === "company") {
    const name = (job) => (state.companies.get(job.company_id) || {}).name || "";
    return matching.sort((a, b) => name(a).localeCompare(name(b)) || recencyDay(b).localeCompare(recencyDay(a)));
  }
  return matching.sort((a, b) => recencyDay(b).localeCompare(recencyDay(a)));
}

// ---------------------------------------------------------------- rendering

// The page is a static file, so it cannot start a collection itself. The link
// opens the run page, where one click starts it.
const COLLECT_RUN_URL =
  "https://github.com/ineedmorewine/nl-openings/actions/workflows/daily.yml";

function renderMasthead() {
  const refresh = $("refresh");
  refresh.href = COLLECT_RUN_URL;
  refresh.textContent = t("refresh");
  $("updated").textContent = state.generatedAt
    ? t("updated", {
      date: new Intl.DateTimeFormat("en-GB", { weekday: "long", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" })
        .format(new Date(state.generatedAt)),
    })
    : t("never_updated");

  const rail = $("track-rail");
  rail.replaceChildren(...state.sources.filter(sourceIsInScope).map((source) => {
    const kind = source.status === "ok" ? "ok" : (source.status === "read_failed" ? "failed" : "");
    return el("i", { className: kind, title: source.name });
  }));
  const inScope = state.sources.filter(sourceIsInScope);
  const ok = inScope.filter((s) => s.status === "ok").length;
  $("track-caption").replaceChildren(
    document.createTextNode(`${t("track_caption", { ok, total: inScope.length })}. `),
    el("strong", { text: t("track_link") }),
  );
}

function renderTabs() {
  const counts = { new: jobsForTab("new").length, all: jobsForTab("all").length,
                   "open-to-you": jobsForTab("open-to-you").length,
                   "needs-review": jobsForTab("needs-review").length,
                   board: state.board.length };
  for (const button of document.querySelectorAll(".tabs button")) {
    const tab = button.dataset.tab;
    const selected = tab === state.ui.tab;
    button.setAttribute("aria-selected", String(selected));
    const label = t(`tab_${tab}`);
    button.replaceChildren(document.createTextNode(label));
    if (tab in counts) button.append(el("span", { className: "tab-count", text: String(counts[tab]) }));
  }
  $("toolbar").hidden = ["sources", "board", "searches"].includes(state.ui.tab);
  $("sort").hidden = state.ui.tab !== "all";
}

function renderJob(job) {
  const company = state.companies.get(job.company_id) || { name: job.company_id };
  const mark = state.marks[job.id] || {};
  const url = safeUrl(job.url);
  const day = recencyDay(job);
  const [dayNumber, month] = formatDay(day).split(" ");
  const match = job.match || null;
  const currentAssessment = assessmentIsCurrent(match);

  const labels = [];
  // Every card says which country it is in and what kind of work it is, so a
  // vacancy can be placed at a glance without opening it.
  // Always shown, including when it is not known: omitting the badge left a
  // card that said nothing about where the job is, which reads as an
  // oversight rather than as an honest gap.
  const inCountry = countryForView(job, state.companies.get(job.company_id) || {});
  labels.push(el("span", {
    className: inCountry && inCountry !== "UNKNOWN" ? "label country" : "label country unknown",
    text: inCountry && inCountry !== "UNKNOWN" ? inCountry : t("country_not_stated"),
  }));
  for (const category of (((job.match || {}).categories) || []).slice(0, 2)) {
    labels.push(el("span", { className: "label category", text: category.label }));
  }
  if ((job.match || {}).relevance === "adjacent") {
    labels.push(el("span", { className: "label adjacent", text: t("relevance_adjacent") }));
  }
  labels.push(el("span", { className: "label platform",
                           text: job.platform_label || t("platform_unknown") }));
  if (arrivedOnLastRun(job)) labels.push(el("span", { className: "label arrived", text: t("arrived_last_run") }));
  if (mark.applied) labels.push(el("span", { className: "label applied", text: t("applied") }));
  const speech = currentAssessment ? match.language || {} : {};
  if (currentAssessment && speech.level && speech.level !== "dutch_unclear" && speech.level !== "german_unclear" && speech.level !== "unreadable") {
    labels.push(el("span", {
      className: `label ${["dutch_high", "dutch_mandatory", "german_high", "german_mandatory"].includes(speech.level) ? "dutch" : "abroad"}`,
      text: speech.level_text || speech.text,
    }));
  }
  if (currentAssessment && job.labels && job.labels.written_in_dutch && !speech.level) {
    labels.push(el("span", { className: "label", text: t("label_written_in_dutch") }));
  }
  // What the ad itself says about hiring someone who is not already in the
  // country. Nothing here is inferred: a job without these labels simply did
  // not raise the subject, which is the usual case.
  // Everything below comes from the same assessment as the score, so a
  // posting can no longer show a current score beside a stale verdict.
  const sponsor = currentAssessment ? match.sponsor || {} : {};
  if (sponsor.vacancy === "visa") labels.push(el("span", { className: "label abroad", text: t("label_sponsorship") }));
  if (sponsor.vacancy === "relocation") labels.push(el("span", { className: "label abroad", text: t("label_relocation") }));
  if (sponsor.vacancy === "refused") labels.push(el("span", { className: "label dutch", text: t("label_no_sponsorship") }));
  if (speech.english === "english_workplace") labels.push(el("span", { className: "label abroad", text: t("label_english_workplace") }));
  if (speech.other) labels.push(el("span", { className: "label dutch", text: t("label_other_language") }));
  if (currentAssessment && speech.additional_language && speech.additional_language.mandatory) {
    labels.push(el("span", {
      className: `label ${speech.additional_language_verdict === "gap" ? "dutch" : "abroad"}`,
      text: speech.additional_language_text || t("label_other_language"),
    }));
  }
  if (!job.location) labels.push(el("span", { className: "label", text: t("label_location_missing") }));

  if (currentAssessment && match.tier) {
    labels.unshift(el("span", { className: `label tier tier-${match.tier}`, text: t(`tier_${match.tier}`) }));
  }
  if (currentAssessment && match.provisional) {
    labels.push(el("span", { className: "label", text: t("label_provisional") }));
  }
  if (currentAssessment && match.language && match.language.english_friendly === true
      && speech.english !== "english_workplace"
      && speech.level !== "english_enough") {
    labels.push(el("span", { className: "label abroad", text: t("label_english_ok") }));
  }

  const where = el("p", { className: "where" }, [
    el("span", { className: "company", text: company.name }),
    job.location ? document.createTextNode(`, ${job.location}`) : null,
  ]);

  // Both dates always, so a company's posting date is never confused with the
  // day it reached this page.
  const datesNote = el("p", {
    className: "dates-note",
    text: job.posted_at
      ? t("dates_both", { posted: formatDay(job.posted_at), seen: formatDay(job.first_seen) })
      : t("dates_seen_only", { seen: formatDay(job.first_seen) }),
  });

  const title = url
    ? el("a", { href: url, target: "_blank", rel: "noopener noreferrer", text: job.title })
    : document.createTextNode(job.title);

  const actions = el("div", { className: "actions" }, [
    url ? el("a", { className: "primary", href: url, target: "_blank", rel: "noopener noreferrer", text: t("open_posting") }) : null,
    el("button", {
      type: "button", className: "quiet", text: mark.applied ? t("undo_applied") : t("mark_applied"),
      onclick: () => toggleMark(job.id, "applied"),
    }),
    el("button", {
      type: "button", className: "quiet", text: mark.hidden ? t("unhide") : t("hide"),
      onclick: () => toggleMark(job.id, "hidden"),
    }),
  ]);

  const why = currentAssessment && match.read ? el("details", { className: "why" }, [
    el("summary", { text: t("why_matched", { n: (match.responsibilities || []).length }) }),
    el("ul", { className: "reasons" }, (match.responsibilities || []).map((item) => el("li", {}, [
      el("strong", { text: item.label }),
      el("p", { className: "ad-says", text: t("ad_says", { text: item.ad }) }),
    ]))),
    el("p", { className: "note", text: t("confidence_note", { text: match.confidence_text }) }),
    el("p", { className: "note", text: t("seniority_note", { note: match.seniority_note }) }),
    match.language && match.language.evidence
      ? el("p", { className: "note", text: t("language_note", { text: match.language.evidence }) }) : null,
    match.sponsor && match.sponsor.evidence
      ? el("p", { className: "note", text: t("sponsor_note", { text: match.sponsor.evidence }) }) : null,
    el("p", { className: "note", text: t("employer_note", { text: match.sponsor ? match.sponsor.employer_text : "" }) }),
    el("p", { className: "note", text: t("score_parts", {
      a: match.parts.direct, b: match.parts.transferable, c: match.parts.experience,
      d: match.parts.systems, e: match.parts.industry, f: match.parts.education }) }),
    el("p", { className: "note", text: t("score_adjustments", {
      base: match.base_score,
      adjustments: (match.score_adjustments || []).length
        ? match.score_adjustments.map((item) =>
            `${item.reason} (${item.delta > 0 ? "+" : ""}${item.delta})`).join("; ")
        : "none",
      final: match.score,
    }) }),
  ]) : null;

  return el("article", { className: `job${mark.hidden ? " is-hidden" : ""}` }, [
    el("div", { className: "plate" }, [
      el("span", { className: "day", text: dayNumber }),
      el("span", { className: "month", text: month }),
      el("span", { className: "kind", text: job.posted_at ? t("posted") : t("seen") }),
    ]),
    el("div", {}, [
      el("h3", {}, [title]), where, datesNote,
      // A stale assessment hides the score and the language and sponsorship
      // verdicts, because those would be out of date. The country, the
      // profession and the recruitment system are not verdicts: they are facts
      // about the vacancy, and replacing the whole label row with the notice
      // stripped them from every card between a rules change and the next
      // collection.
      labels.length || (!currentAssessment && match)
        ? el("div", { className: "labels" },
             !currentAssessment && match
               ? [...labels, el("span", { className: "label",
                                          text: t("label_reassessment_pending") })]
               : labels)
        : null,
      why,
      currentAssessment ? feasibility(match) : null,
    ]),
    el("div", {}, [
      currentAssessment ? el("div", { className: `score score-${match.score >= 70 ? "high" : match.score >= 50 ? "mid" : "low"}` }, [
        el("span", { className: "score-number", text: String(match.score) }),
        el("span", { className: "score-of", text: t("out_of_100") }),
        // The number is how closely the work matches her experience, and
        // nothing else. A lone 100 read like a verdict on her candidacy.
        el("span", { className: "score-label", text: t("professional_match") }),
      ]) : null,
      actions,
    ]),
  ]);
}

function jobsWithoutUserFilters(tab) {
  // Same tab, without the choices made in this browser, so the page can say
  // how many its own filters are hiding.
  const saved = { ...state.ui };
  // Every toolbar filter, the two new ones included. Leaving the category and
  // the platform out meant that narrowing by them changed nothing in the
  // count, so the "filters are narrowing this list" line and the clear control
  // beside it never appeared.
  Object.assign(state.ui, {
    search: "", group: "", category: "", platform: "",
    minScore: "", tier: "", language: "", sponsor: "", showHidden: true,
  });
  const count = jobsForTab(tab).length;
  state.ui = saved;
  return count;
}

function clearFilters() {
  // Every toolbar filter, and the controls set to match. Resetting the state
  // without the controls left the page showing one thing and the dropdowns
  // saying another. The country is kept, because it is a standing choice
  // rather than a filter, and so are the applied and hidden marks: clearing
  // filters must not erase what she has done.
  Object.assign(state.ui, {
    search: "", group: "", category: "", platform: "",
    minScore: "", tier: "", language: "", sponsor: "",
    airOcean: false, abroad: false, everything: false,
  });
  for (const [id, value] of [["search", ""], ["group", ""], ["category", ""],
                             ["platform", ""], ["min-score", ""], ["tier", ""],
                             ["language", ""], ["sponsor", ""]]) {
    const control = $(id);
    if (control) control.value = value;
  }
  for (const id of ["air-ocean", "abroad", "everything"]) {
    const control = $(id);
    if (control && "checked" in control) control.checked = false;
  }
  // Keyword edits live in this browser only, so clearing them restores the
  // list everyone else would see.
  state.filters = structuredClone(state.defaultFilters);
  writeStorage(STORAGE_FILTERS, null);
  render();
}

function repairSavedFilters(saved, defaults) {
  // Keyword edits are kept in this browser, so a correction made in the
  // collector never reaches someone who has edited their keywords: the saved
  // copy keeps hiding what the default list no longer hides. Words that were
  // retired are dropped from the saved copy, and words added to the default
  // include list are added to it, because including more only widens what she
  // sees. Anything she typed herself is left exactly as it is.
  if (!saved) return structuredClone(defaults);
  if (saved.version === defaults.version) return saved;

  const retired = new Set((defaults.retired_exclude || []).map((word) => word.toLowerCase()));
  const repaired = {
    ...defaults,
    ...saved,
    exclude: (saved.exclude || []).filter((word) => !retired.has(String(word).toLowerCase())),
    include: Array.from(new Set([...(saved.include || []), ...(defaults.include || [])])),
    version: defaults.version,
  };
  writeStorage(STORAGE_FILTERS, repaired);
  return repaired;
}

function boardJobs() {
  // Newest first. The toolbar's keyword and company controls belong to the
  // sponsor-list jobs, so they are not offered here and not applied.
  // The country selector applies here too. A hand-submitted vacancy carries
  // the country she stated when she submitted it.
  return state.board
    .filter((job) => !state.ui.country || countryOf(job) === state.ui.country)
    .sort((a, b) => (b.first_seen || "").localeCompare(a.first_seen || ""));
}

function renderBoardJob(job) {
  const [dayNumber, month] = formatDay(job.first_seen).split(" ");
  return el("article", { className: "job" }, [
    el("div", { className: "plate" }, [
      el("span", { className: "day", text: dayNumber }),
      el("span", { className: "month", text: month }),
      el("span", { className: "kind", text: t("seen") }),
    ]),
    el("div", {}, [
      el("h3", {}, [el("a", { href: safeUrl(job.url), target: "_blank", rel: "noopener", text: job.title })]),
      el("p", { className: "where" }, [
        el("span", { className: "company", text: job.company }),
        job.location ? document.createTextNode(`, ${job.location}`) : null,
      ]),
    ]),
    el("div", { className: "actions" }, [
      el("a", { className: "primary", href: safeUrl(job.url), target: "_blank", rel: "noopener", text: t("open_posting") }),
    ]),
  ]);
}

function renderBoard() {
  const lede = $("lede");
  lede.textContent = t("lede_board");
  lede.hidden = false;
  const jobs = boardJobs();
  $("count").replaceChildren(document.createTextNode(
    jobs.length === 1 ? t("count_showing_one") : t("count_showing", { n: jobs.length })));
  $("list").replaceChildren(...(jobs.length ? jobs.map(renderBoardJob)
    : [el("p", { className: "empty", text: t("empty_board") })]));
}

function renderSearchLinks() {
  // The platforms we may not collect from. Each one opens its own search in
  // her browser, which reads nothing and stores nothing here.
  const lede = $("lede");
  lede.textContent = t("lede_searches");
  lede.hidden = false;
  const byCountry = new Map();
  // Each search link belongs to one country's board, so the selector narrows
  // this list as it narrows the others.
  const chosen = state.searches.filter(
    (source) => !state.ui.country || source.country === state.ui.country);
  for (const source of chosen) {
    if (!byCountry.has(source.country)) byCountry.set(source.country, []);
    byCountry.get(source.country).push(source);
  }
  const sections = [];
  for (const [country, sources] of byCountry) {
    sections.push(el("h2", { className: "country-heading", text: t(`country_${country}`) }));
    for (const source of sources) {
      sections.push(el("article", { className: "search-source" }, [
        el("h3", {}, [el("a", {
          href: safeUrl(source.website), target: "_blank", rel: "noopener",
          text: source.platform,
        })]),
        el("p", { className: "why", text: t(`permission_${source.status}`) }),
        el("div", { className: "search-terms" }, source.searches.map((search) =>
          el("a", {
            className: "search-term", href: safeUrl(search.url),
            target: "_blank", rel: "noopener", text: search.term,
          }))),
      ]));
    }
  }
  $("count").replaceChildren(document.createTextNode(
    t("count_search_sources", { n: chosen.length })));
  $("list").replaceChildren(...(sections.length ? sections
    : [el("p", { className: "empty", text: t("empty_searches") })]));
}

function showCountryChoice() {
  for (const button of document.querySelectorAll(".country-choice")) {
    const which = button.dataset.country;
    button.textContent = t(which === "NL" ? "country_nl"
                           : which === "DE" ? "country_de" : "country_all");
    const chosen = state.ui.country === which;
    button.setAttribute("aria-pressed", chosen ? "true" : "false");
    button.classList.toggle("chosen", chosen);
  }
}

function renderJobs() {
  showCountryChoice();
  if (state.ui.tab === "board") return renderBoard();
  if (state.ui.tab === "searches") return renderSearchLinks();
  const list = $("list");
  if (!state.generatedAt) {
    $("count").textContent = "";
    list.replaceChildren(el("p", { className: "empty", text: t("empty_no_data") }));
    return;
  }
  const jobs = jobsForTab(state.ui.tab);
  // This tab needs saying what it is, since its rule is not obvious from a list.
  const lede = $("lede");
  lede.textContent = state.ui.tab === "open-to-you" ? t("lede_open_to_you")
    : state.ui.tab === "needs-review" ? t("lede_needs_review") : "";
  lede.hidden = !["open-to-you", "needs-review"].includes(state.ui.tab);
  const unfiltered = jobsWithoutUserFilters(state.ui.tab);
  const hiddenByFilters = Math.max(0, unfiltered - jobs.length);
  const count = $("count");
  count.replaceChildren(document.createTextNode(
    jobs.length === 1 ? t("count_showing_one") : t("count_showing", { n: jobs.length })));
  if (hiddenByFilters > 0) {
    count.append(document.createTextNode(". " + t("filters_narrowing", { n: hiddenByFilters })));
    count.append(el("button", {
      type: "button", className: "linklike", text: t("clear_filters"), onclick: clearFilters,
    }));
  }
  if (!jobs.length) {
    const empty = state.ui.tab === "new" ? t("empty_new")
      : state.ui.tab === "open-to-you" ? t("empty_open_to_you") : t("empty_filtered");
    list.replaceChildren(el("p", { className: "empty", text: empty }));
    return;
  }
  // With a country chosen the list is that country's. With All Countries it is
  // grouped and counted per country, because one undifferentiated list of
  // Dutch and German vacancies is not something she can work from.
  if (state.ui.country) {
    list.replaceChildren(...jobs.map(renderJob));
    return;
  }
  const sections = new Map();
  for (const job of jobs) {
    const where = countryForView(job, state.companies.get(job.company_id) || {});
    if (!sections.has(where)) sections.set(where, []);
    sections.get(where).push(job);
  }
  const order = ["NL", "DE"];
  const known = [...sections.keys()].filter((c) => order.includes(c))
    .sort((a, b) => order.indexOf(a) - order.indexOf(b));
  const rest = [...sections.keys()].filter((c) => !order.includes(c)).sort();
  const blocks = [];
  for (const where of [...known, ...rest]) {
    const inThis = sections.get(where);
    blocks.push(el("div", { className: "country-section" }, [
      el("h2", { className: "country-heading" }, [
        el("span", { text: t(`country_section_${where.toLowerCase()}`) || where }),
        el("span", { className: "country-count",
                     text: t("country_section_count", { n: inThis.length }) }),
      ]),
      ...inThis.map(renderJob),
    ]));
  }
  list.replaceChildren(...blocks);
}

function sourceStatusText(source) {
  const base = source.status === "unsupported_vendor"
    ? t("status_unsupported_vendor", { vendor: source.vendor || "?" })
    : t(`status_${source.status || "not_checked_yet"}`);
  if (source.status !== "ok" && source.showing_old_data && source.last_success) {
    return `${base}. ${t("status_old_data", { date: formatDay(source.last_success) })}`;
  }
  return base;
}

function matchesPerCompany() {
  // Count, per company, the jobs that pass your keywords. This is what tells a
  // company that was read and has nothing for you apart from one that failed.
  const counts = new Map();
  for (const job of state.jobs) {
    const company = state.companies.get(job.company_id) || {};
    // Eligibility first, so an employer whose only vacancies are HR or finance
    // roles is reported as read with nothing for her rather than as a match.
    if (!isEligible(job, "all")) continue;
    if (!isSuitable(job.title, state.filters, company.extra_keywords || [])) continue;
    if (isAirOrOceanOnly(job.title, state.filters) && !state.ui.airOcean) continue;
    counts.set(job.company_id, (counts.get(job.company_id) || 0) + 1);
  }
  return counts;
}

function sourceBucket(source, matching) {
  if (source.status !== "ok") return "not_read";
  return matching > 0 ? "read_with_matches" : "read_no_matches";
}

function renderSourceRow(source, matching) {
  const kind = source.status === "ok" ? "ok" : (source.status === "read_failed" ? "failed" : "");
  const link = safeUrl(source.careers_link);
  return el("article", { className: "source" }, [
    el("span", { className: `dot ${kind}`, "aria-hidden": "true" }),
    el("div", {}, [
      el("h3", { text: source.name }),
      el("p", { className: "entities", text: [t(`groups.${source.group}`), ...(source.entities || [])].join(", ") }),
      el("p", { className: "status", text: sourceStatusText(source) }),
    ]),
    el("div", { className: "meta" }, [
      // The published field is vacancies_total. Reading the old name showed
      // zero for every source, L.I.T.'s hundred among them, while the data
      // beside it said otherwise. The old name is kept as a fallback only so
      // that an older published file still renders.
      el("div", { text: t("sources_jobs", { n: sourceVacancies(source) }) }),
      source.status === "ok"
        ? el("div", { text: matching > 0 ? t("sources_matching", { n: matching }) : t("sources_none_matching") })
        : null,
      el("div", { text: source.last_success ? t("sources_last_success", { date: formatDay(source.last_success) }) : t("sources_never") }),
      // Any company we could not read is still one click away.
      link && source.status !== "ok"
        ? el("a", { className: "quiet", href: link, target: "_blank",
                    rel: "noopener noreferrer", text: t("open_careers_page") })
        : null,
    ]),
  ]);
}

function hoursAgo(stamp) {
  if (!stamp) return Infinity;
  const when = Date.parse(stamp);
  return Number.isNaN(when) ? Infinity : (Date.now() - when) / 3600000;
}

function coverageSummary() {
  // Counted from the directory the collector writes: a company is monitored
  // when its careers page was read, whether or not it had anything open.
  const rows = state.directory;
  if (!rows.length) return null;
  const monitored = rows.filter((row) => ["monitored", "zero_open"].includes(row.state));
  const figures = [
    [t("cover_configured"), rows.length],
    [t("cover_24h"), monitored.filter((row) => hoursAgo(row.last_success) <= 24).length],
    [t("cover_7d"), monitored.filter((row) => hoursAgo(row.last_success) <= 168).length],
    [t("cover_zero"), rows.filter((row) => row.state === "zero_open").length],
    [t("cover_attention"), rows.filter((row) => !["monitored", "zero_open"].includes(row.state)).length],
    [t("cover_unconfigured"), rows.filter((row) => !row.careers_url).length],
  ];
  return el("dl", { className: "coverage" }, figures.flatMap(([label, value]) => [
    el("dt", { text: label }), el("dd", { text: String(value) }),
  ]));
}

function sourceVacancies(source) {
  return source.vacancies_total ?? source.vacancies ?? 0;
}

function sourceIsInScope(source) {
  // A source belongs to the chosen country when it has published a vacancy
  // there. An international careers page can belong to both.
  if (!state.ui.country) return true;
  const spread = source.vacancies_by_country || {};
  // UNKNOWN is a key in that spread, and it is not a country. A source whose
  // only vacancies state no location would otherwise belong to neither view
  // and disappear from both.
  const countries = Object.keys(spread).filter((key) => key !== "UNKNOWN");
  if (countries.length) return Boolean(spread[state.ui.country]);
  // No vacancies placed in any country: the employer's own country decides,
  // which is how a source with nothing open still appears under its country.
  // state.companies is the map the application builds; state.companyById has
  // never existed, so choosing a country threw here.
  const company = state.companies.get(source.id) || {};
  return (company.country || "NL") === state.ui.country;
}

function renderSources() {
  showCountryChoice();
  $("count").textContent = "";
  const matches = matchesPerCompany();
  const buckets = { not_read: [], read_no_matches: [], read_with_matches: [] };
  for (const source of state.sources.filter(sourceIsInScope)) {
    buckets[sourceBucket(source, matches.get(source.id) || 0)].push(source);
  }

  const order = (s) => {
    const index = SOURCE_PROBLEM_ORDER.indexOf(s.status);
    return index === -1 ? 0 : index;
  };
  const sections = [
    ["not_read", "group_not_read", (a, b) => order(a) - order(b) || a.name.localeCompare(b.name)],
    ["read_no_matches", "group_read_no_matches", (a, b) => a.name.localeCompare(b.name)],
    ["read_with_matches", "group_read_with_matches",
      (a, b) => (matches.get(b.id) || 0) - (matches.get(a.id) || 0) || a.name.localeCompare(b.name)],
  ];

  const children = [el("p", { className: "sources-intro", text: t("tab_sources_hint") }),
                    coverageSummary()];
  for (const [key, heading, sort] of sections) {
    const group = buckets[key];
    if (!group.length) continue;
    children.push(el("h2", { className: "sources-heading", text: `${t(heading)} (${group.length})` }));
    for (const source of [...group].sort(sort)) {
      children.push(renderSourceRow(source, matches.get(source.id) || 0));
      const record = state.directoryById.get(source.id);
      if (record) {
        children.push(el("p", { className: "source-record", text: t("source_record", {
          state: record.state_text,
          ats: record.ats || t("source_no_ats"),
          success: record.last_success ? formatDay(record.last_success) : t("source_never"),
          jobs: record.vacancies,
          why: record.why ? ` ${record.why}` : "",
        }) }));
        // The state names the outcome, this says what produced it. Four of the
        // German sources were indistinguishable without it.
        if (record.state_reason) {
          children.push(el("p", { className: "source-reason",
                                  text: t("source_reason", { reason: record.state_reason }) }));
        }
      }
    }
  }
  $("list").replaceChildren(...children);
}

function render() {
  // The facet options are rebuilt on every render, so their counts follow the
  // country, category and platform choices rather than claiming a fixed total.
  refreshDynamicFilters();
  renderTabs();
  if (state.ui.tab === "sources") renderSources();
  else renderJobs();
}

// ---------------------------------------------------------------- actions

function toggleMark(jobId, kind) {
  const mark = { ...(state.marks[jobId] || {}) };
  mark[kind] = !mark[kind];
  if (!mark.applied && !mark.hidden) delete state.marks[jobId];
  else state.marks[jobId] = mark;
  writeStorage(STORAGE_MARKS, state.marks);
  render();
}

function selectTab(tab) {
  state.ui.tab = tab;
  render();
  document.querySelector(`.tabs button[data-tab="${tab}"]`).focus();
}

function linesOf(textarea) {
  return textarea.value.split("\n").map((line) => line.trim()).filter(Boolean);
}

function openKeywords() {
  $("kw-include").value = (state.filters.include || []).join("\n");
  $("kw-exclude").value = (state.filters.exclude || []).join("\n");
  $("kw-air-ocean").value = (state.filters.air_ocean || []).join("\n");
  $("keywords").showModal();
}

function saveKeywords() {
  state.filters = {
    ...state.defaultFilters,
    include: linesOf($("kw-include")),
    exclude: linesOf($("kw-exclude")),
    air_ocean: linesOf($("kw-air-ocean")),
  };
  writeStorage(STORAGE_FILTERS, state.filters);
  $("keywords").close();
  render();
}

function resetKeywords() {
  state.filters = structuredClone(state.defaultFilters);
  writeStorage(STORAGE_FILTERS, null);
  $("keywords").close();
  render();
}

// ---------------------------------------------------------------- setup

function applyStaticText() {
  document.title = t("page_title");
  for (const node of document.querySelectorAll("[data-text]")) node.textContent = t(node.dataset.text);
  const search = $("search");
  search.placeholder = t("search_label");
  search.setAttribute("aria-label", t("search_label"));

  const group = $("group");
  group.setAttribute("aria-label", t("group_all"));
  group.replaceChildren(
    el("option", { value: "", text: t("group_all") }),
    ...Object.keys(state.strings.groups || {}).map((key) => el("option", { value: key, text: t(`groups.${key}`) })),
  );

  // The two data-driven selectors are built by refreshDynamicFilters, after
  // the dataset has loaded. Built here they were empty: applyStaticText runs
  // before the fetches, so both dropdowns offered nothing but "all" and the
  // filters were dead on the published site.

  const sort = $("sort");
  sort.setAttribute("aria-label", t("sort_label"));
  sort.replaceChildren(
    el("option", { value: "newest", text: t("sort_newest") }),
    el("option", { value: "company", text: t("sort_company") }),
  );
}

function bindEvents() {
  for (const button of document.querySelectorAll(".tabs button")) {
    button.addEventListener("click", () => selectTab(button.dataset.tab));
  }
  $("track").addEventListener("click", () => selectTab("sources"));
  $("search").addEventListener("input", (event) => { state.ui.search = event.target.value.trim(); render(); });
  $("group").addEventListener("change", (event) => { state.ui.group = event.target.value; render(); });
  $("sort").addEventListener("change", (event) => { state.ui.sort = event.target.value; render(); });
  $("air-ocean").addEventListener("change", (event) => { state.ui.airOcean = event.target.checked; render(); });
  for (const [id, key] of [["min-score", "minScore"], ["tier", "tier"],
                           ["language", "language"], ["sponsor", "sponsor"], ["sort-by", "sortBy"],
                           ["category", "category"], ["platform", "platform"]]) {
    const control = $(id);
    if (control) {
      control.value = state.ui[key] || (key === "sortBy" ? "date" : "");
      control.addEventListener("change", (event) => { state.ui[key] = event.target.value; render(); });
    }
  }
  $("abroad").addEventListener("change", (event) => { state.ui.abroad = event.target.checked; render(); });
  $("everything").addEventListener("change", (event) => { state.ui.everything = event.target.checked; render(); });
  $("show-hidden").addEventListener("change", (event) => { state.ui.showHidden = event.target.checked; render(); });
  for (const button of document.querySelectorAll(".country-choice")) {
    button.addEventListener("click", () => {
      state.ui.country = button.dataset.country;
      // Kept in this browser, so the choice survives a reload. Choosing a
      // country and finding the page back on both after a refresh made the
      // selector feel like it had not worked.
      writeStorage(COUNTRY_KEY, state.ui.country);
      render();
    });
  }
  $("edit-keywords").addEventListener("click", openKeywords);
  $("kw-save").addEventListener("click", saveKeywords);
  $("kw-reset").addEventListener("click", resetKeywords);
}

async function loadJson(path) {
  const response = await fetch(path, { cache: "no-cache" });
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  return response.json();
}

async function start() {
  state.strings = await loadJson("strings.json");
  applyStaticText();
  try {
    const [jobs, sources, filters] = await Promise.all([
      loadJson("data/jobs.json"), loadJson("data/sources.json"), loadJson("data/filters.json"),
    ]);
    // A second source, added later: an older collection has no file for it yet.
    const board = await loadJson("data/board_jobs.json").catch(() => ({ jobs: [] }));
    const directory = await loadJson("data/directory.json").catch(() => ({ companies: [] }));
    const searches = await loadJson("data/searches.json").catch(() => ({ sources: [] }));
    state.searches = searches.sources || [];
    state.directory = directory.companies || [];
    state.directoryById = new Map(state.directory.map((row) => [row.id, row]));
    state.board = board.jobs || [];
    state.jobs = jobs.jobs || [];
    state.generatedAt = jobs.generated_at;
    state.sources = sources.sources || [];
    state.companies = new Map(state.sources.map((s) => [s.id, s]));
    state.defaultFilters = filters;
    state.filters = repairSavedFilters(readStorage(STORAGE_FILTERS, null), filters);
    state.marks = readStorage(STORAGE_MARKS, {});
    // Only a country the page offers. Anything else in storage is ignored
    // rather than filtering every vacancy away.
    const remembered = readStorage(COUNTRY_KEY, "");
    state.ui.country = ["", "NL", "DE"].includes(remembered) ? remembered : "";
  } catch (error) {
    console.error(error);
    $("list").replaceChildren(el("p", { className: "empty", text: t("load_error") }));
    return;
  }
  bindEvents();
  renderMasthead();
  render();
}

start();
