# Logistics Job Radar

A personal page that lists suitable job postings from the official careers sites of
logistics employers in the Netherlands and Germany. It refreshes itself every
morning at 07:00 Istanbul time.

The Dutch employers were drawn from the IND recognised sponsor list and then
verified one at a time. The German employers were built up separately and
verified the same way. Neither list is taken on trust from a register: an
employer counts as watched only when a collection has actually read its careers
page, and the Sources tab says which, in what state, and why.

## How it works

1. `collector/` runs every day on GitHub Actions (free for public repositories).
2. For each employer in `config/companies.json` it finds the careers system from
   the company website, reads the postings, judges each one, and writes
   `docs/data/`.
3. `docs/` is the web page, published with GitHub Pages.

Three judgements travel with every posting and never contaminate each other: how
well the work fits, what language the advertisement demands, and what it says
about hiring someone from outside the EU. A vacancy she could do well keeps its
score when it asks for Dutch C1. It is flagged, not discarded.

The country is settled once, from the vacancy's own stated location, and
everything downstream follows it. The Dutch language reading and the German one
are separate, and so are the Dutch work authorisation reading and the German one:
the IND register answers nothing about a job in Duisburg.

An employer whose site cannot be read on a given day keeps its previous postings,
so a bad day never empties the list.

## What is collected, and what is not

Only what an employer publishes for the public to read, by the method it offers:
its own careers page, its recruitment system, or a feed it publishes on purpose.
Nothing behind a login, nothing through a private or undocumented API, no
CAPTCHA or access control worked around, no identity or address rotated to defeat
a restriction.

`config/boards.json` records each large job board's own position separately, and
a permission in a robots.txt file is not treated as permission in a platform's
terms. Boards that may not be collected are present as tracked search links
only, and vacancies found there reach the list by hand, through a private inbox.

`collector/audit.py` runs before every publication and refuses to write the data
files at all if a record carries a field that is not on the permitted list.
`PRIVACY.md` says what is published and what was removed from this repository's
history.

## Everyday use

- **Country**: the whole page can be narrowed to the Netherlands or to Germany.
- **New**: postings that appeared in the last 7 days.
- **All open**: every current posting that matches the keywords.
- **Sources**: which careers sites were read, in what state, and why.
- Applied and hidden marks, and keyword edits, are saved in the browser you use.

## Changing things

- Run the collection now: Actions tab, "Daily job collection", "Run workflow".
  The `only` input runs it for one employer.
- Default keywords: `docs/data/filters.json`.
- Employers, website addresses and careers-system settings: `config/companies.json`.
- Interface wording: `docs/strings.json`. Nothing user-facing is written into the code.
- `setup/daily-workflow.yml` is a copy of `.github/workflows/daily.yml`, kept for
  first-time setup. Edit the file under `.github/` if the schedule ever changes.

## Hand-submitted vacancies

The inbox is a separate private repository, named in the `INBOX_REPO` secret and
read with `INBOX_TOKEN`. It has to be private: this repository is public, so an
issue filed here would publish which vacancies are being pursued and when. With
no secret set there is no manual import, and the reader refuses to read the
repository it is running in.

## Tests

    python -m pytest tests -q
    node --test tests/*.test.mjs
