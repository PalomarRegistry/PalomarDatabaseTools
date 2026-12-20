# Palomar Database Tools

Public, data-independent tooling for the [Palomar Registry](https://palomar-registry.org/):

- validators and public-data builders used by `PalomarDatabase`;
- synthetic contract tests shared with the submission and reviewer systems;
- the Cloudflare Worker serving `data.palomar-registry.org`; and
- the bounded source-availability monitor.

The registry listing/search API and its producer-first rollout are documented
in [docs/registry-query.md](docs/registry-query.md).

This repository contains no Palomar review scores, takedown records or reasons,
private moderation issues, unpublished registration state, or production
credentials. The boundary and its rationale are documented in
[`docs/privacy-boundary.md`](docs/privacy-boundary.md).

## Reproducing an entry

[`tools/reproduce-entry`](tools/reproduce-entry) re-runs the Comparator check
of a registered entry at its recorded versions. It needs Python 3, git and
elan, plus `bwrap` (or, for entries with a `comparator_commit`, `landrun`):

```console
tools/reproduce-entry PALOMAR-2026-08-08-000001-v1
```

It fetches the entry from `data.palomar-registry.org`, checks out the source
at the recorded commit (from PalomarArchive if upstream is gone, or always with
`--archive`), checks the Challenge, Solution and comparator config against the
recorded hashes, gets the Mathlib cache, and runs the comparator, which builds
the project in its sandbox. It prints `PASS` or `FAIL`. It checks with Lean's
kernel only; on newer entries, extra arguments such as `--paranoid` go to
`lake comparator`. The project's lakefile runs outside any sandbox, so use a
throwaway machine for code you do not trust.

## Reproducible runtime

Every commit on `main` builds a wheel and a hash-locked runtime bundle. Private
callers pin a commit and the bundle digest in their own `tooling.lock.json`;
they never execute the moving tip of this repository.

```console
python -m pip install --require-hashes --no-deps -r requirements-test.txt
python -m pytest -q
python -m palomar_database_tools validate --root /path/to/database
```

Worker development is independent:

```console
cd worker
npm ci
npm run check
npm test
npm run test:runtime
```

The software in this repository is licensed under the MIT License. The
database records remain governed by the license in `PalomarDatabase`; moving
code here does not relicense any record or linked work.
