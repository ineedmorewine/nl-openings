# What this repository publishes, and what was removed from it

This repository is public. Everything in `docs/` is served as a website, and
every commit ever pushed here stays readable unless it is rewritten away.

## What is published

The vacancy records in `docs/data/` carry, for each advertisement: its title,
employer, location, link, the score it was given, the duties the collector
recognised in it with the sentence from the advertisement that matched, the
language it demands, and what it says about hiring someone from outside the
EU. The advertisement's own text is kept only in `descriptions.json`, which
is the employer's published wording.

`collector/audit.py` runs before every publication. It checks each record
against a list of permitted fields and refuses to write the files at all if
a field appears that is not on it. A publication that would carry anything
else fails rather than ships.

## What was removed, and when

Until 2 December 2026 each matched duty also carried a `cv` field: the
sentence from the candidate's own CV that the duty was matched against.
Fourteen sentences from a private document were published this way, in
`docs/data/jobs.json` across 68 commits, and the same sentences were written
into `collector/profile.py` as the text to match against, across 54 commits.

The field was removed from the collector, and then from the history of all
three branches, in one pass over every ref:

- in the data files, each affected blob was parsed and the `cv` field dropped
  wherever it appeared, so the remaining JSON is valid and no other field was
  touched;
- in `collector/profile.py`, the fourteen sentences were replaced where they
  stood. The short duty labels beside them were left alone: those are the
  collector's own vocabulary, they are not the candidate's document, and they
  are still in use.

`main`, `diagnostics` and `fix/careers-coverage` were then force pushed. A
fresh clone of the public repository carries no `cv` field in any blob of any
branch and none of the fourteen sentences anywhere in its history. The
repository had no forks and no pull requests, so no `refs/pull/*` retained the
old objects.

A backup of every ref as it stood before the rewrite is held outside the
repository and was never pushed.

## What a rewrite cannot reach

Rewriting history replaces the commits this repository serves. It does not
reach:

- GitHub's own object store. The old commits are unreferenced, so they are no
  longer reachable by browsing or cloning, but an old commit SHA may still
  resolve in GitHub's web interface until GitHub's garbage collection runs.
  Only GitHub Support can force that, by request, and the old SHAs are
  recorded in the backup rather than here.
- any clone, fork or archive made by someone else while the data was public,
  including search engine and archive.org snapshots of the published JSON.
- the Actions logs of past runs, and any artifacts they retained.

Nothing here should be read as a claim that the data was never public. It was,
for the period above, and that cannot be undone. What has been done is to stop
serving it and to remove it from everything this repository controls.
