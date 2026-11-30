# Changelog

## 1.0.0 "Algarve" - 2026-11-30

First stable release. NameIt renames research-article PDFs to the NameIt standard,
`Authors (year). Title. Publication. Publisher.pdf`, from three independent sources.

### Highlights
- **Installable package** `nameit-pdf`: the `nameit` command, `python -m nameit`, a Python API
  (`plan_rename`, `rename_pdf`, `undo_renames`) and the old `./NameIt.py` launcher.
- **Three ways to find the name**: Crossref through the DOI in the PDF (`-c`), the PDF's embedded metadata (`-p`)
  and the layout of the first page (`-l`, offline, no DOI needed).
- **Default: suggest and choose.** All three methods suggest a name; in a terminal you choose (or type your own
  with `e`), in scripts and pipes a majority vote decides. `-i` / `-y` force either mode; naming methods with
  `-c -p -l` keeps "first answer wins" unless `--vote` is added.
- **Wrong-paper guard**: a Crossref answer must match the title in the first pages of the PDF, so a DOI taken
  from a reference list no longer renames the file after a cited paper.
- **Duplicates**: same paper in several files is flagged; `--skip-duplicates` leaves byte-identical copies alone.
- **BibTeX export** `--bib refs.bib`: appends entries (never overwrites, skips DOIs already present).
- **Safe by design**: `--dry-run`, an undo log for every run (`--undo`), no overwriting (clashes get ` (1)`),
  `--git` renames tracked files with `git mv`.
- **Configuration**: `.nameitrc` (TOML), `--format` filename templates, wildcards and several paths.
- **Quiet, readable output** with rich: `-s`, default, `-v`, `-vv`.
- **Reliable Crossref client**: retries with backoff, a one-year cache in the user cache directory.

### Quality
- 279 unit tests, 88% coverage (CI fails below 85%), mypy-clean, CI on Python 3.10-3.13.
- Golden tests for DOI extraction, `-p` names and `-l` names on the sample PDFs.

### Known limits
- Crossref lookups are tested against mocked responses; `tools/record_crossref_fixtures.py` records real ones
  (needs internet) so they can be replayed offline.
- The layout method is a heuristic tuned on a small sample of journals; check `--dry-run` output on new designs.
- Journal and publisher names are only known when Crossref, the PDF metadata or the page shows them.

### Removed
- The non-working LayoutLMv3 stub and the `[ai]` extra (see `-l` for the layout method that replaced it).

## 0.9.0

Initial public version: Crossref lookup by DOI, command-line renaming.
