# Changelog

## Unreleased

## 2026-12-10 (0.14.0)

### Changed
- A snoozed loop with `snooze_until: YYYY-MM-DD` reads as open from that date: `ledger loops`, `ledger briefing` and the boot context pick it up without editing the note.
- The boot context and context profiles leave out snoozed loops that have not woken yet.

## 2026-12-10 (0.13.2)

### Changed
- `memcore` is published on PyPI as `cogled-memcore` (the bare name is taken by an unrelated project). The import name is still `memcore`.
- The `cognitive-ledger` wheel no longer bundles `memcore`; it depends on `cogled-memcore>=0.1.1`.

### Added
- `memcore.rerank.get_reranker` and `rerank_pairs` take an optional `device` (cogled-memcore 0.1.1).

## 2026-12-08 (0.13.1)

### Fixed
- The `web` extra installs `python-multipart`. Removing the `mcp` extra in 0.13.0 also removed the only thing that pulled it in, so the review UI's form actions failed on a fresh `pip install 'cognitive-ledger[web]'`.
- The `test` extra installs `jsonschema` and the `obsidian` extra, so the suite (and the release workflow that runs it) passes in a clean environment again.

## 2026-12-08 (0.13.0)

### Added
- **Context on every note.** New optional frontmatter `sphere` (one slug from a `spheres:` registry in the user config), `projects` and `people` (hub slugs), plus `orgs` / `repos` when no hub covers them. `ledger notes add` takes `--sphere`, `--project`, `--person`, `--org`, `--repo`, `--via` and `--origin`, and derives the project hub (or the git repo) from the working directory and the sphere from the project hub's `profile` (`--no-cwd` turns that off). A working directory inside the repo that holds the notes themselves (`ledger_notes_dir` or `source_notes_dir`) adds no repo. With a registry configured, an unknown sphere is refused, and so is a `--no-inbox` note without one.
- `ledger migrate context --check|--apply` back-fills those fields on existing notes from tags, hub wikilinks and hub names in the body, without touching `updated` or `tags`. `--llm` asks codex (read-only sandbox, private sections stripped) about notes still without a sphere; `--min-confidence` sets the write bar and `--report` dumps every proposal.
- `ledger query --sphere/--project/--person` keeps only matching notes; names resolve through registry aliases and hub aliases.
- `ledger inbox triage` shows each candidate's context, sorts by sphere and project, and sets them with `s` (sphere), `p` (projects) and `e` (people). With a registry, a note without a sphere stays in the inbox instead of being accepted.
- `index.json` carries the context fields and the URLs found in each note body; the boot summary groups open loops by sphere.
- `ledger notes add --next-action` writes a real loop next action instead of the template checkbox, which lint now flags.
- `ledger projects for-path` resolves a working directory to its project hub and can print recent decisions.
- `ledger projects decide` records evidence-backed project decisions and can supersede near-duplicates.
- Optional Ollama embeddings reuse the local BGE-M3 index and fall back to sentence-transformers when unavailable. Requests use the local encoder's 8192-token window so long notes embed identically.
- **Usage log:** `query_log_enabled: true` (or `LEDGER_QUERY_LOG=1`) appends one line per `ledger query`, `ledger answer` and web search to `08_indices/query_log.jsonl`, with the calling surface in `source`. It now covers every retrieval mode (the old env-only hook fired in lexical modes only) and no longer records eval or A/B runs. Off by default.
- `docs/retrieval.md`, `docs/maintenance.md` and `docs/setup.md` hold the reference detail that used to live in AGENTS.md.
- `ledger timeline append ACTION PATH [DESC]` logs a change to a note under `ledger_notes_dir` from outside the package, so `sheep sync` sees it as logged rather than drift. It refuses paths outside the corpus, and a missing file unless the action is `archived` or `deleted`. yaams logs its ingest digests through it.

### Changed
- The `via` enum accepts `nudge` (captures from the ledger-nudge hook).
- **Embedding model loads cache-first.** The local encoder reads the Hugging Face cache and goes to the Hub only when the model is not cached, which removes a metadata round trip of several seconds from every `ledger query`. `LEDGER_EMBEDDINGS_OFFLINE` now means "never fall back to the Hub".
- AGENTS.md is a third of its former size: rules and conventions stay, tuning detail moved to `docs/` behind pointers.
- The test suite points `XDG_CONFIG_HOME` at a temp dir, so a developer's own `config.yaml` no longer changes what the tests exercise.
- `ledger loops` and `ledger notes` print each note's full text by default; `--width N` still truncates. A title that is just a cut-off copy of the statement is no longer printed twice.
- Split Electric Sheep maintenance into a package organized by responsibility.

### Removed
- **MCP server:** `ledger mcp`, the `ledger/mcp/` package, the `mcp` extra and the `mcp` value of the `via` enum. The ledger has no server process; agents use the CLI (`ledger query`, `ledger signal add`, `ledger people|projects add|log|set`).
- **Things3 ⇄ open-loops sync:** `ledger loops sync` (and `loops --dry-run`), the `ledger/integrations/` package, the `things3_*` config keys with their `LEDGER_THINGS3_*` env overrides, and the `things_uuid` / `things_list_id` schema fields. Leftover config keys are ignored; notes that still carry the frontmatter keys parse and lint as before.
- Unused config fields and migration shims; obsolete config keys are ignored and only the canonical XDG config is read.
- Unreferenced private helpers, unused eval state and the unused scikit-learn dependency. Watch mode now uses the `obsidian` extra.

### Fixed
- **Triage filed open loops as facts.** The default target type ignored the type the capture declared (filename prefix, `status:`) whenever no loop keyword matched, so `loop__` captures defaulted to `facts`. One rule (`default_target_type`) now serves the TUI, the web review and batch accept: declared type first, content keywords only for untyped `note__` captures.
- `promote()` reconciles type-specific fields: a note promoted into loops gets `status: open` and a `## Next action`; one promoted out of loops loses `status` and the template checkbox, and a real next action is kept as `## Follow-up`.
- `ledger notes add` no longer stamps every note `scope: work`: the scope follows the sphere unless `--scope` is given. Titles cut from a long first line end on a word boundary.
- Require token authentication for all web UI routes and explicit opt-in for remote binding. Limit retrieval-gate workflow permissions to read-only contents.
- Candidate-to-result copies preserve all metadata, including provenance, ingest channel and validation count for trust annotation.

### Added
- **Inbox dedupe gate:** `promote()` (and so triage accept and `/review`)
  refuses an inbox candidate that duplicates an existing ledger note (exact
  content, title overlap or content overlap, via `find_duplicate_of`). The row
  fails with the existing note's path and stays in the inbox for merge or
  reject; `force=True` overrides.
- **Learning workflows:** `ledger improvements` gives recurring signal
  failures a durable resolve/dismiss/defer lifecycle, with new matching
  evidence reopening issues and a compact briefing summary.
- **`ledger audit instructions`** builds bounded, redacted evidence from an
  explicit source manifest. Optional semantic reviews must cite exposed
  source lines and match the bundle version; reviewed findings can enter
  the improvement queue. Direct model output is report-only.
- **`ledger eval behaviour`** checks disposable command fixtures and paired
  agent decisions with/without explicit memory. Reports record context
  hashes, model/command, latency and failures; they do not claim tool-use
  compliance. `scripts/benchmark_learning.py` measures these workflows
  against a live corpus while checking its content remains unchanged.

### Changed
- Note folders, prefixes and type metadata now derive from `ledger.layout` across runtime code and scripts, preserving existing behavior.
- Maintenance setup in AGENTS.md follows the owner's scheduler preference
  rather than prescribing a raw crontab entry.
- **`ledger eval` breaks hit@k down by case `lang`.** It prints the breakdown
  when cases span more than one language. The fixture corpus gains three
  Norwegian notes, three Norwegian cases and a Norwegian negative, so a
  regression on Norwegian text shows in CI. The two archive history cases now
  carry `as_of`. Fixture hit@3 is 0.977 over 43 cases (was 0.925 over 40).
- **Lint enforces what `schema.yaml` declares.** All the new rules are
  warnings:
  - identity notes need a valid `identity_type`;
  - more than 6 identity notes warns (a cap; types may repeat, decided 2026-10-14);
  - `status` on a non-loop note warns;
  - `provenance` must be in its enum;
  - more than 10 tags warns.

  A test now keeps `ledger/schema_values.py` equal to the `schema.yaml` enums and limits. `note__` captures no longer get the large-file warning; on the live corpus that is 60 of the old 92 warnings.

  Spec and doc drift fixed alongside:
  - the timeline path now names `timeline.jsonl`;
  - `things_list_id` and the `note__` capture type are documented;
  - phantom `07_reflections` and `08_people` folders are removed from type inference;
  - AGENTS.md gains the full frontmatter table, the identity rule and the complete signal-type list;
  - the generic template's frontmatter is no longer shadowed by its comment block.
- **Negative eval cases can fail the A/B gate.** `ledger ab run` compared
  only hit@1, hit@k and MRR, so a change that started returning confident
  junk for unanswerable (`expected_none`) queries still passed. A rise in
  `false_positive_rate` is now a regression, and a drop counts as an
  improvement. The comparison only happens when both refs measured negatives,
  and the rate gets its own row in the report.
- **MCP ranking tools reply compactly by default.** `ledger_query`,
  `ledger_recall_as_of` and `ledger_changed_since` return `query`, `scope`,
  `effective_retrieval_mode` and `results`.
  - Per-result score `reasons` are dropped, as is a snippet that only repeats the statement.
  - Pool sizes, timing and semantic stats come back with `verbose: true`.
  - All three tools take `view` (`index` | `context` | `detail`).
  - A 3-result reply on the live corpus went from 4.9 KB to 3.0 KB.
  - The CLI's `query --json` is unchanged.

### Added
- **MCP `ledger_signal` (with `--allow-write`).** Agents can log retrieval
  feedback directly: `retrieval_hit` when a returned note was used, plus
  `retrieval_miss`, `correction`, `affirmation`, `stale_flag`,
  `preference_applied` and `rating`.
  - Each type must carry what it needs, and a referenced note must exist.
  - Ledger-internal types (`supersession`, `contradiction_flagged`, `llm_judged`) are refused.
  - Entries are tagged `channel: mcp`.
  - Recall had run through yaams, so hit signals barely accrued. This is the route that feeds signal-aware ranking.
- **Eval cases take `as_of: YYYY-MM-DD`.** A history case that expects a note
  in `09_archive` ranks as of that date (archive included, valid-time
  filtered) instead of failing by design. A malformed date fails validation,
  and a ranker that cannot take `as_of` raises instead of quietly scoring the
  case against today.
- **`ledger sleep links`** proposes `[[links]]` between related notes, using
  the vectors already in the semantic index (no model load): top 5 neighbours
  at cosine 0.80–0.97, both directions, skipping links that exist and
  near-duplicates. Dry run by default; `--apply` writes them under `## Links`.
  Floor calibrated on the live corpus: 74 proposals across 67 of 554 notes.
  Added to the sleep checklist as step 5d.
- **`attribute` frontmatter slot, and the contradiction scan adjudicates it.**
  An optional lowercase slug naming the state a note fills (`employer`,
  `kim.residence`, `jan.employer`). Two live notes with the same slot cannot
  both be current, so the scan files them as a conflict note even when NLI
  sees no clash in the wording — the "signed a lease in Portland" vs "lives in
  Seattle" case. Needs no model or index, never auto-resolves, idempotent like
  the NLI path. `ledger sleep lint` rejects a slot that is not a slug.
- **`python -m ledger.contradiction --eval <t2.yaml>`** scores the labelled T2
  contradiction pairs and reports precision/recall per language and threshold.
  First result (2026-09-23, default model): `lang:en` precision 0.862 / recall
  1.0 at both 0.60 and 0.85; `lang:no` 1.0 / 0.875 over only 14 pairs.
- **A past year in the query reads the ledger as of that year.** "Where did I
  live in 2023?" now engages `--as-of 2023-07-01` by itself (announced on
  stderr; an explicit `--as-of` still wins). Deliberately strict: only a year
  after "in"/"during"/"i"/"under", and only a past one. Relative cues ("before
  I moved") are left alone.

### Changed
- **The contradiction scan no longer archives notes by itself.** Auto-supersede
  is now its own opt-in, `contradiction_auto_supersede` (default `false`); with
  it off every contradiction becomes a conflict note in `00_inbox`. The T2
  measurement above is why: at 0.862 precision about one auto-supersession in
  seven would have retired a note that was still true, and until now enabling
  the scan switched that on. A pair involving a `lang:no` note never
  auto-resolves, even opted in, so `contradiction_auto_threshold_lang_no` is
  gone (unknown config keys are ignored on load).
- **`ledger inbox triage` refreshes the semantic index when it promotes notes.**
  In semantic modes a promoted note is unreachable until embedded, and the
  closing "Run `ledger sleep index`" hint left that window open until someone
  acted on it. It now runs the same build `sleep index` does. The triage is
  already applied at that point, so a failed build (missing deps, MPS OOM) only
  warns.

### Fixed
- **The CI retrieval gate actually runs.** It triggered only on pull
  requests, and work lands on `main` by push, so it had never run. It now also
  runs on push to `main`, comparing against the previous commit, and on
  manual dispatch. It compares against `origin/main` on a PR, because a PR
  checkout has no local `main`. The path filter now covers `ab.py`, `eval.py`,
  `embeddings.py`, `semantic.py` and the fixture corpus, and lexical mode is
  pinned explicitly, since CI installs no embedding model.
  - `scripts/ab_gate.sh` takes `BASELINE_REF` and `MODE`.
  - `tests/fixtures/run_gate.sh` exits with the eval's status (it always exited 0) and is part of the release workflow.
  - Both scripts run on a temporary copy of the fixture corpus instead of rewriting its tracked `note_index.json`.
- **`FileLock` cannot be shared through a reaped lock file.** A writer that
  had opened a lock file before maintenance unlinked it would then lock the
  orphaned inode, while a newcomer locked a fresh file at the same path, and
  both believed they held the lock. After acquiring, `FileLock` now checks
  that the path still names its inode and retries if not.
- **Private fences: CRLF, `~~~private`, indented examples.** A CRLF closing
  fence was not recognised, so stripping ran to the end of the note; derived
  indexes lost the public text, though nothing leaked. `~~~private` fences
  are now stripped. A fence indented 4+ spaces is a Markdown code example and
  is kept.
- **Timeline checks reject a malformed `ts`**, which readers silently drop.
  `ledger --doctor` now reports out-of-order events instead of discarding the
  warning. A failed MCP capture no longer leaves an empty `note__*.md` behind.
- **`ledger migrate bitemporal` no longer bumps `updated`.** Back-filling
  `valid_from`/`valid_to` is metadata, but the bump re-dated every touched
  note for the recency prior. On a copy of the live corpus (591 notes pending)
  it moved hit@1 from 0.783 to 0.761; without the bump every case ranked
  unchanged.
- **`ledger sleep lint` checks what the spec says.** An inferred note now
  warns at confidence ≥ 0.7 (the hypothesis line) instead of > 0.8. A typed
  archive note without `valid_to` now warns, since it reads as valid forever
  in `--as-of`. On the live corpus that surfaces 101 and 56 notes respectively.
- **Doctor and lint validate `timeline.jsonl`, the source of truth.** A
  malformed line is an error naming its line number; until now every reader
  skipped it silently. A missing or stale `timeline.md` is a warning, and
  `ledger --doctor --fix` regenerates it. A markdown-only timeline is migrated.
  Also, the markdown parser now accepts `linked` events, so a migration no
  longer drops `sleep links` history.
- **`ledger --doctor` finds the semantic index where `embed build` writes it.**
  It looked in `08_indices/embeddings/` and reported a built index as missing.
- **MCP tools validate their input.** An empty query is an error. `limit` is
  clamped to 1–50: `limit=-1` or `limit=100000` used to return the whole
  corpus (~650 KB). A malformed date names the expected format.
- **MCP `ledger_answer` is listed only when a synthesis backend is
  configured.** With the default `dummy` backend it returned a placeholder
  with no citations, while advertising a cited answer.
- **MCP `ledger_remember` captures pass lint.** They were written with
  `scope: all` (not a scope), no `lang`, and an unknown `via: mcp`. Scope now
  defaults to `meta` and `all` is rejected, `lang` is inferred, and `mcp` is a
  valid `via`. Files are named `note__<slug>.md` and claimed with `O_EXCL`, so
  concurrent captures cannot collide. Each capture appends a timeline entry.
- **`ledger --doctor --fix` and `ledger inbox cleanup` no longer delete held
  locks.** Doctor unlinked every `*.lock` under the notes tree. Inbox cleanup
  unlinked orphan inbox locks, and the locks of the stale items it removed,
  without checking for a holder. Deleting a held lock lets a waiter and a
  newcomer both think they own it. All three paths now go through
  `reap_unheld_locks`, which removes a lock only after a non-blocking flock
  succeeds. `orphaned_locks` is still reported.
- **```` ```private ```` fences are stripped, as the docs promised.**
  `docs/privacy.md` and `docs/trust-boundaries.md` told users to hide content
  in a ```` ```private ```` code fence, but the stripper only removed
  `<private>` tags. A note written per the docs would have reached
  embeddings, MCP output and judge prompts. No live note used the fence
  form. Both syntaxes are now stripped by the one function every egress path
  uses; an unclosed fence hides the rest of the note. `ledger --doctor` now
  also flags `<private>` text found in the index.
- **`ledger ab run` no longer reports a quality tie as `beneficial`.** A tie
  within latency tolerance was exit 0, so an A/A run, or any off-by-default
  change, passed as a win. Every quality tie is now `neutral` (exit 3), as
  AGENTS.md and `scripts/ab_gate.sh` already said; only a quality change can
  give 0 or 2. Latency is advisory: a slow tie names the metric in its
  reason. Identical code failed the latency band twice in a row (eval p95
  33 → 42 ms), so latency cannot carry a hard gate yet.
- **`ledger eval` warns about expected paths that no longer exist.** Without
  `--strict-cases`, a case pointing at a deleted note scored as a silent miss.
  It is now named on stderr; `--json` output is unchanged.
- **Each corpus owns its embedding index; eval and A/B runs no longer overwrite
  the live one.** The index files lived under `ledger_root/.smart-env` — the
  code tree once the store moved out — while the manifest lived with the notes.
  So every notes dir run from one checkout shared one set of index files, and
  running the A/B harness against the fixture corpus rebuilt over the live
  index in place (observed 2026-09-23: 615 items → 25 until rebuilt; the test
  suite also wrote stray indexes there). The index now lives at
  `<ledger_notes_dir>/.smart-env/`. An existing index is moved there on first
  use, but only if its recorded `source_root` is this notes dir — the old
  location was shared, so it may hold another corpus's files. `ledger init`
  now gitignores `.smart-env/`; **existing stores need `.smart-env/` in their
  `.gitignore`** or the vectors show up as untracked files.
- **NLI scoring works on transformers 5.** The pipeline was built with
  `return_all_scores=True`, which transformers 5 silently ignores, returning
  only the top label as a dict; `score_pair` then indexed it as a list and
  crashed. The contradiction scan could not have run at all on this stack. It
  now asks for `top_k=None` and accepts every output shape.
- **`--as-of` can return archived notes in `semantic_hybrid`.** The default
  mode draws its semantic scores from the embedding index, which never covered
  `09_archive/`, so a superseded note scored 0 on the semantic arm and an as-of
  read could not surface the very note it exists for. Typed archive notes are
  now embedded (+61 on the live corpus). `semantic_score_map` drops them unless
  an as-of read asks, so `embed search` — YAAMS promotion dedup — and the
  contradiction scan see exactly what they saw before. Untyped archive entries
  (retired ingest summaries) stay out of both the index and the as-of pool.

- **The mandatory retrieval gate actually runs.** `scripts/ab_gate.sh` (and so
  `.github/workflows/retrieval-gate.yml`) named no corpus. With no user config
  — always the case in CI — the notes-dir guard refused to start, and the
  script reported the resulting exit 1 as "UNKNOWN exit code". The gate never
  measured anything. It now runs against the fixture corpus with the
  corpus-relative cases file; `CORPUS`/`CASES` still override.
- **A lone concept word in a memory's title no longer outranks the body.**
  `claude_memory.classify` returned on first match with the title check first,
  so one marker in a kebab-case slug beat every other signal — the same shape
  that once filed a naming-disambiguation fact as a concept. A title marker now
  wins over open-work language only when the body also uses concept language;
  with no competing signal it still decides. Reclassifies 0 of 136 live memory
  files: a guard, not a behaviour change.
- **The stale-index warning no longer fires on notes the index never embeds.**
  It scanned every folder, but the index covers only facts, preferences, goals,
  loops and concepts — so every inbox or archive note, including each cron
  ingest summary, kept the warning on permanently and trained people to ignore
  it. It now checks exactly the notes `embed build` collects.
- **`ledger import obsidian doctor` no longer writes to the vault.** It probed
  writability by creating `<vault>/cognitive-ledger/` and a probe file, so
  merely diagnosing a vault that was never initialized left an empty folder
  behind in it. It now checks the nearest existing ancestor with `os.access`
  and reports an absent ledger root as not yet initialized.

## 2026-09-17 (0.12.0)

### Removed
- **`memcore.rerank.rerank_timer_ms` and `reset_reranker_cache`** (and their
  `ledger.rerank` re-exports) — dead code with no production callers.
  Tests that reset reranker state now clear `_RERANKER_CACHE` directly.

### Changed
- **`things3_orphan_action` now defaults to `ignore` instead of `flag`.** The
  `flag` path prefixes the Things task title with `[orphan] ` and there is no
  un-flag — a one-way mutation of the user's own task system, applied by a
  default. It was also aimed at the wrong target: most tasks it flagged were
  loops that had been *closed*, which `forward_complete` now completes properly.
  `flag` and `cancel` remain available as opt-in.

### Fixed
- **Briefing staleness is computed from `timeline.jsonl`, not `updated:`.**
  `updated:` is bulk-stamped by maintenance operations — 273 notes shared a
  single timestamp as of 2026-09-16 — so "days since last update" reported when
  a script last ran, not when the loop last moved. Sorting, the `[stale >14d]`
  tags, and nudges in `daily_briefing`, `daily_briefing_data` and
  `weekly_review` now read the latest timeline event per note, built once per
  briefing. A note with no timeline event at all still falls back to `updated:`;
  overstating staleness produces a nudge you can dismiss, understating it drops
  the loop off the list silently.
- **Three sleep-gate tests had rotted into always-failing.** The timeline
  fixtures in `tests/test_maintenance.py` hardcoded `2026-08-27` as "last
  sleep", but `days_since` is measured against the wall clock — so once the
  calendar passed the 7-day threshold (~2026-09-03) the age gate started firing
  in tests that were asserting the *volume* gate, and they failed for a reason
  unrelated to what they check. Timestamps are now relative to now via a `_ts()`
  helper.
- **`ledger eval --write-baseline` works again, from any directory and in any
  output mode.** Four bugs stacked on one flag:

  1. The containment guard checked `ledger_root`, but `08_indices/` lives under
     `ledger_notes_dir`. Since the store moved out of the repo, the path in the
     guard's own hint (`notes/08_indices/baseline.json`) was rejected, and no
     valid path existed for a split install.
  2. The path was `resolve()`d for the check and then written **unresolved**,
     so the location validated and the location written could differ.
  3. The write in the `--json` branch was the only one that used the checked
     path; the human-output branch wrote separately, cwd-relative, after the
     regression exit — so where the file landed depended on output mode and cwd.
  4. `--emit-ranks` returned before either write, so it silently wrote nothing.

  The root cause is narrower than the naming suggests. `ledger_root` is the
  code tree, and `ledger_notes_dir` **defaults to `ledger_root / "notes"`** — so
  the two are the same directory in an unsplit install, and code written against
  the wrong one works locally and only breaks once the store moves out. This
  codebase had already disambiguated that with `layout.resolve_path`, which
  takes both roots and treats a logical `notes/...` prefix as the store. The
  eval command simply never called it.

  `--baseline`, the read side, had the same defect and is fixed with it: it
  read the path straight off the command line, so the file `--write-baseline
  notes/08_indices/x.json` had just written was reported "not found" unless you
  ran from the store. Fixing one flag and leaving its twin is how this survived
  as long as it did.

  Now both resolve through `layout.resolve_path`, so
  `notes/08_indices/baseline.json` (the path the old hint already documented)
  lands in the store, a bare relative path is repo-relative like everywhere
  else, the containment check accepts either root, parents are created, and the
  write happens once before any output branching.

### Changed
- **`import-claude-memory` dry-run report is now a triage surface, not a dump.**
  The mapping table gained the two columns that made it reviewable, `updated`
  date and the note's actual title, and lost `target`, whose
  `00_inbox/pref__` prefix repeated the write mode and the type column on
  every row, and `reason`, which was a pure function of `claude_type` restated
  once per row. Rows now group by **origin project**, newest first: the one
  dimension the table omitted entirely, and the axis triage actually runs on.
  Table width follows the terminal (generous fallback when piped).
- **`--preview` defaults to `0`.** The `EXAMPLE HITS` section rendered four
  notes in full, frontmatter and body, below the mapping it was meant to
  illustrate; at dozens of planned notes it buried the report. Still available
  as `--preview N`.

### Fixed
- **`preferences` no longer renders as `prefe` in the import report.** The
  ledger type was truncated with a blind `[:5]` slice; it now derives the
  abbreviation from the layout prefix, so new note types need no lookup table.

### Removed
- **The semantic embedding manifest no longer writes timeline entries.**
  `embed build` and `embed clean` logged every manifest write to
  `timeline.jsonl`; the manifest is a derived build artifact, not a knowledge
  event, and these accounted for 28% of timeline volume with no signal. The
  now-unused `append_timeline` keyword was dropped from
  `embeddings.build_indices()` and `embeddings.clean_indices()`. Existing
  manifest entries can be purged with
  `grep -v 'semantic_manifest\.json' timeline.jsonl`, followed by
  `regenerate_timeline_markdown()` and `sheep sync --apply --accept-drift`.

### Fixed
- **Things3 sync no longer treats a discarded task as a missing one.**
  `read_tasks` unioned `tasks`, `logbook` and `canceled` but not `trash`, so a
  todo thrown away in Things was invisible to the next run, which recreated it
  as a duplicate. Trash is now read too, and `trashed: true` overrides the
  numeric status (Things reports a trashed todo as `status: 0`, so the code
  alone read it back as open). Trashed maps to `closed` outright rather than
  following `things3_completed_maps_to`: throwing a task away is a decision,
  not an absence. A live task always wins over a trashed duplicate of the same
  loop, so a loop with no `things_uuid` cannot bind to its own discarded copy.
- **A closed loop's task is completed instead of flagged `[orphan]`.** Closing
  a loop moves it to `09_archive`, and `get_notes("loops")` only scans
  `05_open_loops`, so `closed_slugs` missed exactly the loops that were
  finished properly. Archived `loop__*.md` files now count as closed.
- **Snoozed loops have a forward path.** They are neither active nor closed, so
  they fell through to the orphan branch and their tasks were flagged as if the
  loop had been deleted. A snoozed loop now cancels its task, the forward half
  of `things3_canceled_maps_to`. Leaving it open let a deliberately deferred
  loop keep nagging, which is the one thing snoozing is for.

### Added
- **`/review` in the web UI**: keyboard-first moderation of inbox promotion
  candidates. Approve, reject, inline rewrite, merge, yes/no and simple-choice
  questions, with the note count in the status bar. Approved candidates pass
  the existing lint gate before promotion, mutations require a loopback client
  plus a CSRF token, and contradiction candidates need an explicit
  confirmation. Inbox frontmatter gains `review_question`, `review_options`
  and `review_requires_rewrite`. Raw captures (`note__ingest_summary_*`,
  `session__*`) are source material, not proposals, and are counted separately
  rather than queued.
### Added
- **memcore: the shared retrieval contract as its own package.** `memcore/`
  at the repo root is separately installable (`pip install -e ./memcore`),
  stdlib-only, and holds the seam yaams used to carry ported copies of: the
  `ScoredResult` schema (`memcore.schema`), reciprocal rank fusion incl. a
  generalized `fuse_ranked_lists` (`memcore.rrf`), the cross-encoder reranker
  (`memcore.rerank`, sentence-transformers imported lazily at call time), and
  trust verdicts plus a generalized `attach_trust_verdicts` (`memcore.trust`).
  The ledger re-exports everything at the old import paths
  (`ledger.retrieval_types`, `ledger.rerank`, `ledger.query.
  reciprocal_rank_fusion`, `ledger.scoring.trust_verdict`,
  `ledger.retrieval.attach_trust_verdicts`) so no caller changes; the
  `cognitive-ledger` wheel bundles memcore so standalone installs keep
  working.
- **`ledger embed search --batch`.** Reads JSONL requests from stdin
  (`{"query": str, "limit": int?, "target": str?}`), loads the embedding
  encoder once, and writes one JSON result per line to stdout in input order
  (same schema as `--json`). A bad line emits `{"error": "..."}` on its line
  and the batch continues. Lets yaams's promote dedup stop spawning one
  subprocess (and one cold SentenceTransformer load) per candidate statement.
- **Seam golden test** (`tests/test_seam_golden.py`) locking the exact JSON
  shapes of `ledger embed search --json`, one `--batch` output line, and
  `ledger paths --json` — the payloads yaams parses (`yaams/promote/dedup.py`,
  `yaams/synthesize/summarize.py`). Shape drift now fails a test here instead
  of failing silently in the other repo.
- **WikiSkill-style persistent wiki for the A/B loop** (`ledger/ab_wiki.py`,
  after arXiv:2608.27454). `ledger ab loop` now maintains a knowledge layer
  under `<out-dir>/wiki/`: a per-param impact tracker with verdicts
  (`prioritize` / `explore` / `struggling` / `avoid`) rebuilt from the raw
  trial log, and an append-only `evolution.md`. Rejected candidates still
  update the wiki — only the champion rolls back — and the proposer consults
  it to rank which param to mutate next, so the loop stops re-exploring
  directions with a consistent record of regression. `--no-wiki` restores
  blind coordinate descent.
- **Signal pattern mining** (`ledger signal patterns`, `ledger/patterns.py`).
  A wiki-maintainer pass over `signals.jsonl` that writes a pattern directory
  to `08_indices/patterns.{json,md}`: failure modes (repeatedly missed
  queries, correction-prone / stale / contradicted notes) and strategies
  (high-value notes), each with evidence counts, first/last-seen timestamps,
  and a suggested action. Thresholds use weighted counts, so synthetic
  signals stay down-weighted. Concept mapping documented in
  `docs/wikiskill.md`.

## 2026-08-27 (0.11.3)

### Fixed
- Release CI now points `LEDGER_NOTES_DIR` at the fixture corpus. Fresh GitHub
  runners have no user config, and the code-tree guard correctly rejected the
  checkout as a notes directory during test collection.
- **Timeline now has one authoritative write path.** `timeline.jsonl` is the
  machine source of truth, `timeline.md` is a generated read-only view, and all
  canonical appends regenerate that view under a lock. A missing JSONL file is
  migrated once from legacy Markdown without allowing later hand-edits to
  become machine events.
- **Sleep status reads the authoritative timeline and gates on sync drift.**
  Fifty unlogged note changes, an invalid sync state, or a rewritten timeline
  now recommends consolidation without missing-key failures.
- **Logged note changes are tied to their exact content.** Timeline events
  record the current note SHA-256, so an older event for the same path cannot
  hide a later unlogged edit. Sync state also hashes its timeline prefix to
  detect same-length rewrites.
- **Replacing a drifted sync baseline requires explicit acceptance.**
  `sheep sync --apply` refuses unresolved drift; `--accept-drift` records a
  compact audit event before the discrepancy is acknowledged.

### Changed
- `sheep status` reports every sleep-gate predicate and its observed value in
  both human and JSON output.
- The seven-day gate requires at least one changed note, and the 25-change
  volume gate counts unique note paths rather than repeated events for one
  note. Raw `changes_since` remains available for compatibility.

## 2026-08-25 (0.11.2)

`0.11.1` was documented in source but never tagged or published. This patch
ships that work together with the hardening completed since then.

### Fixed
- **Direct loop creation now produces a valid loop.** `ledger notes add --type
  loop --no-inbox` writes `status: open` plus a checked-by-lint `## Next action`
  section. Existing next-action sections are preserved. Bare `--link` values are
  emitted as `[[wikilinks]]`; URLs and explicit Markdown links stay unchanged.
- **Lock cleanup now reaches the whole notes tree.** `ledger inbox cleanup`
  finds nested locks and non-Markdown locks such as
  `08_indices/importers/claude_memory/state.json.lock`. The non-blocking flock
  check remains the deletion gate, so locks held by a running process survive.
- **Norwegian language metadata survives YAML fixtures and inference.** Quoted
  `lang: "no"` values no longer become boolean `false`, package language
  detection includes Norwegian, and tests guard the schema mirror.
- **MCP inputs fail cleanly and consistently.** Full ISO timestamps now parse,
  naive timestamps assume UTC, scope aliases are canonicalized on both sides,
  and invalid scopes raise a validation error.
- **Contradiction scans are idempotent within a run.** Reverse pairs are
  evaluated once, superseded candidates are rechecked before reuse, fallback
  conflict notes don't duplicate, and partial state survives a later NLI
  failure.
- **Private content stays out of contradiction neighbors.** MCP capture also
  writes parseable frontmatter, and trust verdicts no longer call an affirmed
  medium-confidence note "unaffirmed".
- **Promoted Claude-memory skips are covered at the CLI boundary.** Text and
  JSON tests now prove that dropped updates remain separate from unchanged
  files.

### Changed
- Concept-title classification now uses a title-only marker set. Multi-word
  prose markers such as `mental model` and `design pattern` stay available in
  bodies without leaving a dead kebab-case title path or widening the
  classifier.
- Removed unused scorer and virtualenv abstractions plus a machine-local npm
  shim. The hand-rolled frontmatter parser stays because it preserves values
  such as `lang: no` that generic YAML parsing can coerce.
- Completed AI-memory plans 01 through 05 and 12 are archived. The live roadmap
  now records the commits and A/B evidence that closed them. Its runner only
  dispatches active plans and works with macOS Bash 3.2.

## 2026-08-21 (0.11.1)

Five fixes found by auditing the live tree (`~/brain/ledger`) rather than the
code. Each one let the curated tree drift from what the tooling reported: the
directory held 58 loop files while only 37 were open, and 7 of those 37 were
artifacts of the importer.

### Fixed
- **`import-claude-memory` filed naming *facts* as concepts.** `convention` was
  in `_CONCEPT_MARKERS`, and concept-in-title is the highest-precedence rule, so
  it overrode every other signal — `acme-alex-naming-convention` (a
  disambiguation fact) became a concept. Dropped from the marker set; the
  remaining markers are unaffected and no existing concept note is titled with
  it. The kebab-case limitation of the multi-word markers is now documented and
  deliberately *not* widened, since the observed bug was over-classification.
- **`import-claude-memory` re-imported notes triage had already promoted.** The
  importer had no view of the typed folders, so a changed memory file forked a
  second copy of an already-promoted note. Live damage:
  `yaams-owa-ingestion-roadmap` existed as both a fact and a loop, and
  `three-gaps-branches-rollout` came back as an *open* loop after the
  hand-written original was closed with every step ticked. New
  `existing_external_ids()` indexes `external_id` across typed folders
  (`00_inbox/` excluded — staging is not promotion) and `build_plan` skips a
  collision. Skips are reported in their own bucket and exposed as
  `skipped_already_promoted` in `--json`, never folded into "unchanged": the skip
  drops a genuine *update*, so it must be loud.
- **A closed loop's Things3 task was flagged `[orphan]` instead of completed.**
  The sync had a reverse path (complete in Things → close the loop) but no
  forward one. `reconcile()` receives only open/blocked loops, so a closed loop
  was indistinguishable from a deleted one. It now also takes `closed_slugs` and
  emits a `forward_complete` action; genuinely deleted loops still orphan as
  before, and tasks already in the logbook are skipped so history does not churn.
  Measured on the live tree: 8 orphan flags → 8 correct completions.
- **Every Things3 complete/cancel reported a false error.** Confirmation
  re-read the task via `get_task_by_uuid`, which scans `things tasks --json` —
  the *active* list. A completed task has by definition left it, so the check
  could never pass. New `_confirm_gone_from_active` confirms by absence. This
  also mattered for correctness, not just noise: a genuinely failed write was
  indistinguishable from this false one.
- **Accumulated `.md.lock` files were never reaped.** `cleanup_inbox` looked only
  in `00_inbox/`, and only at locks whose `.md` sibling was *missing* — but a
  batch import leaves one lock per note next to a note that exists, in whatever
  typed folder it landed in. 99 were sitting in the live tree, 57 of them under
  `02_facts/`. New `reap_unheld_locks()` sweeps the notes tree and removes a lock
  only when a non-blocking flock proves nobody holds it, unlinking while holding
  it. `FileLock` itself is unchanged — its no-unlink-on-release is deliberate
  (unlink after dropping the flock lets a waiter and a newcomer both think they
  hold it) and is now documented as such.

### Added
- **Stale-index warning on `ledger query`.** In a semantic mode the candidate
  pool comes from the embedding index, so an unembedded note is unreachable and
  an edited one ranks on its old content — a silent, bimodal failure that makes
  a stale index look like bad retrieval. `ledger query` now compares note mtimes
  against the index build time and warns on stderr (keeping `--json` clean),
  naming `ledger sleep index`. Placed at query time rather than after each write
  so one check covers import, triage, `notes add`, and hand edits alike.
  New helper `embeddings.notes_newer_than_index()`.
- `cleanup_inbox()` returns an `unheld_locks` key; `ledger inbox cleanup` lists
  them and `--apply` reaps them.

### Changed
- `reconcile()` signature gains `closed_slugs`; new action kind
  `forward_complete` and a `complete` counter in the sync summary.

### Docs
- `docs/claude-memory-import.md` — concept-marker precedence and why the set is
  narrow; new "Re-import safety" section.
- `docs/yaams-cogled-interface.md` — drift item 4 (inbox timestamp format)
  recorded and resolved; §2c already required `Z`, so this was a producer
  violating an existing contract. Notes that `ledger sleep lint` is the contract
  test for anything writing into `00_inbox/`.
- `AGENTS.md` — forward/reverse sync directions and closed-vs-deleted; lock-file
  lifecycle and reaping; stale-index warning.


## 2026-06-21 (0.11.0)

### Added
- **`ledger ab loop` — autonomous A/B optimization loop.** Ports the
  autoresearch propose→screen→holdout→accept pattern onto the existing `ab`
  probe infrastructure. Each trial proposes one bounded single-key mutation
  (coordinate descent over a `--space` YAML), screens it against the screen
  shard, and only advances the champion if it also survives a holdout re-probe
  (overfit guard). Champion persists to `champion.json`; every trial appends to
  `ab_loop_results.jsonl`. Supports `--resume`, SIGINT-safe shutdown, and a
  final benchmark measurement. New scalar objective `ab.compute_objective`
  (`0.6*mrr + 0.4*hitk`, weights via the `ab_objective_weights` config knob).
  Example search space at `scripts/ab_loop_space.yaml`.
- **Web UI Phase 4 — graph view (+ Phase 5 polish).** `ledger web` now serves
  `/graph`: a client-side force-directed graph (vendored d3 7.9.0, canvas
  render) of the whole corpus — nodes are notes, edges are resolved wikilinks,
  node size scales with incoming links. Type-filter chips and an "open loops
  only" mode are pure client-side filtering; clicking a node opens the note.
  `/graph/data.json` serves the `{nodes, links}` payload (built from `Corpus`
  link maps — no parallel parsing). Wikilinks inside `<private>...</private>`
  fences are stripped from both the graph and the backlinks panel. Phase 5
  polish: data-driven status bar with a reload button, and keyboard shortcuts
  (`/` search, `g` graph, `j`/`k` list navigation, `Esc` blur).

## 2026-06-18 (0.10.0)

Inbox triage overhaul.

### Added
- **Subtraction-model triage TUI** (`ledger inbox triage`): a Textual two-pane
  UI — candidate table on the left, full note preview on the right, so you read
  each note rather than just filenames. Accept-all by default; `space` excludes a
  note, `t` cycles its target type, `A` commits behind a confirmation summary
  (excluded notes are rejected/deleted), `q`/Esc quits with no changes. A banner
  pins the subtraction model to the top of the screen. `--plain` prints the old
  suggestion list; non-TTY invocations fall back to it automatically.

### Changed
- Triage type inference now scopes to a note's title + `## Statement` and matches
  whole words, so incidental words in detail bullets (e.g. "Modell", "pattern")
  no longer misroute facts into other types.

### Removed
- The previous `--interactive` and `--fzf` triage modes. Both were unusable:
  `--interactive` exposed no affordances, and `--fzf` auto-accepted every
  unselected item with no confirmation — a data-loss footgun.

### Dependencies
- Added `textual>=0.60` (triage TUI).

## 2026-06-11 (0.9.0)

Six Memanto-inspired improvements (see `.plans/memanto-inspired-index.md`). The
two ranking-affecting features ship **off by default** and were A/B-validated for
no regression (`.plans/memanto-inspired-performance.md`); the rest are new
surfaces or display-only.

### Added
- **`ledger answer "<question>"`** (plan 45): grounded RAG synthesis over your
  notes with `[n]` citations mapped to note paths, an ANSWER/CONFIDENCE/GAPS
  structure, and Voice DNA injection. Pluggable backend (`dummy` default, plus
  `claude`/`ollama`/`subprocess`); source bodies are private-scrubbed before the
  prompt. New `synth_*` config keys. `answer`/`AnswerResult` exported from the
  package.
- **`ledger mcp`** (plan 44): a Model Context Protocol server (stdio) exposing
  `ledger_query`, `ledger_recall_as_of`, `ledger_changed_since`,
  `ledger_context`, and `ledger_answer`. Optional `ledger_remember` (write to
  inbox, `--allow-write`) and `yaams_query` (`--with-yaams`). Every response
  passes a private-content egress gate. Optional dependency: `pip install
  'cognitive-ledger[mcp]'`.
- **`ledger query --changed-since DATE`** (plan 47): filter results to notes
  created/updated on or after DATE; composes with `--as-of`. Plus **`ledger
  changed --since DATE [--type T]`**, a timeline-driven digest of what changed.
- **Trust verdict** (plan 46): each result gets a high/medium/low trust verdict
  with a reason, shown in `ledger query --view detail` and the JSON envelope.
  Display-only — never changes result order. Config: `show_trust_verdict`
  (default true). Per-note contradiction counts added to the signal summary.
- **Provenance-weighted confidence** (plan 42, **off by default**): an optional
  `provenance` frontmatter field (`explicit_statement`/`validated`/`corrected`/
  `observed`/`imported`/`inferred`) weights the confidence used in ranking,
  plus an affirmation-count boost. Config: `provenance_weighting_enabled`,
  `validation_boost_per_signal`, `validation_boost_cap`. Absent provenance is
  derived from `source`/`via`, so legacy notes are unaffected. New
  **`ledger sleep provenance --check/--apply`** stamps `provenance: corrected`
  on notes with correction signals (sleep checklist step 5c).
- **Per-type recency half-life** (plan 43, **off by default**): optional
  `recency_half_life_by_type` config so preferences/loops can decay faster than
  facts/concepts/identity. Env: `LEDGER_HALF_LIFE_BY_TYPE="preferences:90,facts:365"`.
- **`ledger briefing`** "Recent Changes" now spans since the last briefing run
  (persisted in `08_indices/briefing_state.json`), with a 24h fallback.

### Fixed
- `rank_query`'s default embed-model resolver referenced a stale
  `ledger.semantic.resolve_model` symbol; now uses `resolve_embed_model`,
  unblocking direct `rank_query` callers (the answer verb, the MCP server).
- Package `__version__` now matches the pyproject version.

## 2026-06-10 (0.8.0)

### Added
- **`ledger init --demo`**: writes 5 sample notes (fact, preference, goal, open loop, concept)
  to illustrate ledger structure. Idempotent: skips files that already exist.
- **`ledger --doctor --fix`**: auto-repairs safe issues: creates missing notes directory,
  creates missing `timeline.md`, removes stale `.lock` files.
- **7 new doctor checks**: `notes_subdir_missing`, `timeline_missing`, `note_index_missing`,
  `semantic_index_missing`, `sentence_transformers_missing`, `stale_lock_files`,
  `private_fence_in_index`. `DoctorFinding` gains `fixable`, `fixed`, and `fix_detail` fields.
- **Negative eval cases** (`expected_none: true`): eval cases can now assert that a query
  returns no high-scoring result. New output fields: `negative_cases`, `negative_pass_count`,
  `false_positive_rate`, `abstain_accuracy`. New config key: `negative_eval_max_score` (default 0.5).
- **`ledger sleep duplicates`**: scans for exact-content, title-overlap, and near-duplicate
  notes using word-bag Jaccard similarity. New `ledger/duplicates.py` module with
  `DuplicateFinding` dataclass and `scan_duplicates()`.
- **`LedgerConfig.profiles`**: named scope presets (`work`, `personal`, `dev`) with per-profile
  `scope`, `retrieval_mode`, and `limit`. `resolve_profile()` helper returns a copy.
  `--profile <name>` flag added to `ledger query` and `ledger context`.
- **`LedgerConfig.write_policy`**: `mode` and `report_level` fields appended to
  `ledger context --format boot` payload so agents have the policy at startup.
  Mode/report-level definitions added to `AGENTS.md`.
- **`docs/privacy.md`**: documents what is stored, redaction model, private fences,
  index file privacy, and deletion semantics.
- **`docs/trust-boundaries.md`**: documents principal tiers, write/read policy, index
  trust, external service boundaries, and threat model.
- **`scripts/check-doc-links.py`**: validates Markdown links in `docs/` and `README.md`.
- **`ledger briefing --json`**: machine-readable JSON output for the briefing command, enabling programmatic consumption.
- **`sheep lint --json` / `sheep sleep --json`**: structured JSON fields (`issues` list and `items` checklist) consistent with the existing `sheep status --json` payload.
- **Things3 ↔ open-loops bidirectional sync**: ledger open-loop notes can be synced to and from Things 3 tasks via the new sync command.
- **`LEDGER_DEBUG=1` full traceback**: CLI top-level except handlers and `emit_action` now print the full Python traceback to stderr when `LEDGER_DEBUG=1` is set, replacing the swallowed-exception behaviour.

### Changed
- **Shared adapter-state root for import backends (plan 42, phase 4).** All import-backend state now lives under `<notes_dir>/08_indices/importers/<backend>/` instead of loose prefixed files in `08_indices`. The Obsidian adapter's `obsidian_import_state.json` / `obsidian_import_log.md` / `obsidian_scan.md` become `importers/obsidian/{state.json,import_log.md,scan.md}`; existing files are relocated automatically on the next import, queue sync, or init (one-time, no data loss). The folder backend records a run summary in `importers/folder/state.json`. Shared helpers (`backend_state_dir`, `load_json_state`, `save_json_state`, `relocate_legacy_file`) live in the new `ledger/importers/state.py`.
- **`ledger/scoring.py` — composable scoring primitives**: lexical overlap, tag overlap, scope match, recency, confidence, and intent boost/penalty components have been extracted from duplicate implementations across `retrieval.py` and `query.py` into a shared, independently-testable module. Scores are identical before/after.
- **Signal activation unified in `signals.py`**: `review.py` now delegates activation decisions to `signals.py` instead of duplicating the activation logic; single implementation, consistent behaviour.
- **`_note_index_path` moved to `ledger/layout.py`**: index path construction consolidated in the canonical path-layout module; `retrieval.py` imports from `layout`.
- **`_lint_note` heuristics extracted to `ledger/validation.py`**: frontmatter type-inference and field-validation logic are now standalone pure functions reusable outside the maintenance context (e.g. the web `/admin` endpoint).
- **`claude-memory` importer state path normalized**: `claude_memory_import_state.json` now lives at `08_indices/importers/claude_memory/state.json` via `importer_state_dir()`, consistent with all other backends.
- **`ObsidianBackend` CLI I/O partially decoupled**: `init` and `bootstrap` methods return typed results; rendering delegated to `ledger/importers/cli.py`. Remaining methods tracked for future passes.
- **Test-compat re-exports removed from `ledger/cli.py`**: the `# Re-exports for test compatibility` block (lines 63–81) is gone; callers import directly from `ledger.retrieval`, `ledger.eval`, and `ledger.query`.
- **Codebase review R1–R8**: batch of correctness, efficiency, and style fixes surfaced by the 2026-06-10 review pass.

## 2026-06-05 (0.7.0)

### Added
- **`ledger.text` — shared text helpers.** `sha1_text`, `sha1_file`, `slugify`, `normalize_statement`, `count_words`, `infer_lang`, `frontmatter_to_text`, and `write_markdown` now live in a provider-agnostic core module. `ledger.claude_memory` and `ledger.embeddings` use the shared copies (removing a core→backend dependency and a duplicated `sha1_text`); the Obsidian backend's `utils` re-exports them for intra-backend callers.

### Changed
- **`ledger.importers.backends.obsidian` is now the canonical home for all Obsidian adapter logic.** The twelve implementation modules (`config`, `models`, `state`, `layout`, `bases`, `importer`, `doctor`, `queue`, `watch`, `daemon`, `utils`, `extraction`) have been moved from `ledger/obsidian/` into `ledger/importers/backends/obsidian/`. `ObsidianBackend` imports its implementation modules at module level (package-relative); only the heavy `ledger.retrieval` import stays lazy (used by `related`). All tests target the new paths.

### Removed
- **`ledger.obsidian` package deleted.** No compatibility stub remains — no internal or external consumers were found. Import `ledger.importers.backends.obsidian` (backend + submodules) or `ledger.text` (generic helpers) instead.

## 2026-06-05 (0.6.0)

### Added
- **`ledger --version` / `ledger -v`** — prints the installed package version and exits.
- **`ledger import` — unified import adapter CLI.** New `ledger import {folder|obsidian} {subcommand}` command family replaces the separate `ledger-obsidian` binary for import workflows. `ledger import obsidian` is a full-parity wrapper over the Obsidian adapter (init, import, bootstrap, watch, daemon start/stop/status, doctor, queue sync, related). `ledger import folder` is a new generic backend for plain markdown trees (import, doctor). Adapter logic lives in `ledger/importers/`; backends are argparse-free for direct testability.

### Removed
- **`ledger-obsidian` binary removed.** All functionality is available via `ledger import obsidian {subcommand}`. Update any scripts or tools that call `ledger-obsidian` directly.
- **`ledger/obsidian/cli.py` shim removed.** The thin shim that delegated from the old CLI to `ObsidianBackend` has been deleted. Direct imports of `ledger.obsidian.cli` will fail — use `ledger.importers.backends.obsidian.ObsidianBackend` or `ledger.cli.main` instead.

## 2026-06-04 (0.5.0)

### Added
- **Prior score (cold-start ranking, Mechanism 1) — applied as a TIE-BREAKER.** A prior term blends note confidence (importance), half-life recency decay, and query relevance, and is folded into the final score *only as a tie-breaker*: its contribution scales continuously to zero as a candidate's base (pre-prior) score gap to the local leader exceeds `prior_tie_band` (default 0.02, a 2% relative gap). A candidate with a clear base-score lead keeps its rank regardless of prior, so a strong semantic/lexical winner is never displaced — fixing the cold-start regression where a flat-additive prior reordered clear winners (real-corpus `semantic_hybrid` eval: restored hit@1 0.733 / hit@3 0.889 / mrr 0.804, up from 0.689 / 0.889 / 0.778 with the flat prior). On by default (`prior_enabled: true`). Controlled by `prior_weight` (0.10), `prior_tie_band` (0.02), `prior_w_importance` (0.30), `prior_w_recency` (0.30), `prior_w_relevance` (0.40), and `prior_recency_half_life_days` (180). Set `prior_enabled: false` to reproduce pre-prior scores exactly. Env overrides: `LEDGER_PRIOR_ENABLED`, `LEDGER_PRIOR_WEIGHT`, `LEDGER_PRIOR_TIE_BAND`, `LEDGER_PRIOR_W_IMPORTANCE`, `LEDGER_PRIOR_W_RECENCY`, `LEDGER_PRIOR_W_RELEVANCE`, `LEDGER_PRIOR_HALF_LIFE`. The blend lives in one shared place (`apply_prior_tiebreak`) used by both the lexical and `semantic_hybrid` paths.
- **Pseudo-Relevance Feedback / PRF (Mechanism 2, dense path).** Rocchio-style query-vector expansion using top-m pseudo-positive and bottom-n pseudo-negative results. Off by default (`prf_enabled: false`). Config keys: `prf_top_m` (3), `prf_bottom_n` (5), `prf_alpha` (1.0), `prf_beta` (0.75), `prf_gamma` (0.15). Per-query override: `ledger query --prf`. Env overrides: `LEDGER_PRF_ENABLED`, `LEDGER_PRF_ALPHA/BETA/GAMMA`. Enable only after `ledger ab run` confirms improvement.
- **RRF fusion mode (Mechanism 3, `semantic_hybrid`).** `fusion: rrf` generates independent lexical and semantic rank lists then merges them with Reciprocal Rank Fusion (smoothing constant `rrf_k`, default 60). Default is `fusion: weighted_sum` (byte-identical to previous behaviour). Env override: `LEDGER_FUSION`. Enable only after A/B eval. **Measured on the real corpus, RRF still underperforms `weighted_sum` (hit@1 0.467 vs 0.733, mrr 0.654 vs 0.804) even after the fix below — the literature `k=60` flattens rank differences on tiny candidate pools — so `weighted_sum` remains the default.**

### Fixed
- **RRF fusion no longer demotes pure-semantic winners.** The lexical rank list previously included only candidates with lexical overlap > 0, so a strong-semantic / zero-lexical note appeared in just one of the two fused lists while a weak-semantic but lexically-matched note appeared in both and accumulated roughly double the RRF score — systematically burying the true semantic winner (real-corpus `semantic_hybrid` hit@1 collapsed to 0.333). Both rank lists now cover the full candidate pool (zero-overlap candidates fall to the bottom of the lexical list deterministically), and the RRF score is normalised against the observed pool maximum instead of the theoretical rank-1-in-both maximum so scores use the full [0, 1] range rather than compressing into a tiny band where minor recency/scope terms dominated ordering. This lifts RRF to hit@1 0.467 / mrr 0.654, but it still trails `weighted_sum`; RRF stays opt-in.
- **`ledger signal seed` — LLM-judged synthetic signal bootstrapping.** Reads queries from `query_log.jsonl` (`--from-history`) or a plain-text file (`--queries-file`), retrieves top-k notes per query via the configured retrieval stack, and has an LLM judge score each (query, note) pair. Writes synthetic `llm_judged` signal events tagged `synthetic: true`. Judge backends: `dummy` (deterministic lexical heuristic, no network) and `subprocess` (configurable shell command, e.g. `claude -p`). Config: `judge_backend`, `judge_subprocess_command`, `judge_seed_top_k` (5). Env: `LEDGER_JUDGE_BACKEND`, `LEDGER_JUDGE_COMMAND`, `LEDGER_JUDGE_SEED_TOP_K`.
- **`ledger signal purge --synthetic` — rollback seeded signals.** Rewrites `signals.jsonl` in place, removing all entries where `synthetic: true`. Run `ledger signal summarize` afterwards to refresh `signal_summary.json`.
- **Synthetic signal down-weighting.** Synthetic events count as `synthetic_weight` (default 0.5) of a real signal in `summarize_signals`. The 20-signal gate (`signal_min_entries`) counts only real (non-synthetic) events so seeded signals cannot artificially activate scoring. Config: `synthetic_weight`. Env: `LEDGER_SYNTHETIC_WEIGHT`. New `real_signals` counter in `_meta` and `real_total` in `signal stats` output.
- **`llm_judged` signal type** added to `SIGNAL_TYPES`.
- **A/B harness applied env overrides to nothing.** `ledger ab run --baseline-env/--candidate-env LEDGER_WEIGHT_SIGNAL=0.1` (and the documented signal-weight recipe) reported metrics identical to the un-overridden side because the isolated probe matched override keys against config *field* names only — the documented `LEDGER_*` env-var form (`LEDGER_WEIGHT_SIGNAL`, `LEDGER_PRIOR_ENABLED`, …) never matched, so it was silently dropped. `LEDGER_*` keys are now pushed into the probe's environment before the config loads (so they reach **both** the eval and query probes), raw config-field keys still work as a fallback, and the values the probe actually applied are surfaced in the JSON report (`applied_env_overrides`) and the markdown "Config Overrides" table (requested vs. applied) so a run can prove the override took effect.
- **Same-ref A/B runs executed the wrong code.** When `--baseline-ref` and `--candidate-ref` resolved to the same commit, the harness probed `repo_root` directly — i.e. whatever branch was checked out — instead of the named ref, so `ab run --baseline-ref feat/X --candidate-ref feat/X` with `main` checked out benchmarked `main`. The harness now builds a worktree at the resolved commit when it differs from the current `HEAD`, and the report records the resolved commit instead of the literal ref string.
- **A/B refused-but-ran on missing refs.** A `--baseline-ref`/`--candidate-ref` that did not resolve fell through to a silent direct-probe of the current working tree. Unresolvable refs now fail loudly with `invalid_setup` (exit 4) naming the offending ref. `_resolve_repo_root` also rejects a `LEDGER_ROOT` that points at the note corpus instead of the cognitive-ledger source clone (it now requires `ledger/ab.py` to be present).
- **A/B defaulted to the `legacy` retrieval mode.** `--baseline-mode`/`--candidate-mode` hard-defaulted to `legacy`, so an A/B without explicit mode flags silently benchmarked a mode the ledger doesn't use. Both now default to the resolved configured `retrieval_mode` (e.g. `semantic_hybrid`), with the explicit flags still overriding; the resolved modes are printed in the run header and shown in the report.
- **PRF now runs against the real semantic index.** The PRF path previously depended on `item_vectors` in the semantic score payload, which the real embedding module did not return, so `prf_enabled`/`--prf` silently fell back to original cosine scores outside tests. It now loads the index vectors directly and re-embeds the query with the index's stored text template (e.g. `e5_prefix`) before Rocchio re-scoring.
- **Seeded judge events now match the `llm_judged` contract.** `ledger signal seed` now writes one synthetic `llm_judged` audit event per judged query/note pair. Relevant judged pairs count as down-weighted retrieval hits; irrelevant pairs do not create per-note stats or global demotions. If no top-k candidate is relevant, seeding writes one query-level synthetic `retrieval_miss` instead of one miss per rejected candidate.
- **Prior audit data is preserved in query output.** `prior_score` is now included in serialized score components, and scored result wrappers preserve `created_ts` so creation-age prior behavior remains inspectable through result transformations.
- **Invalid `fusion` values fall back consistently.** A mistyped `fusion` config/env value now uses and reports `weighted_sum` instead of running weighted-sum logic while surfacing the invalid string in metadata.

### Added
- **NLI-based contradiction scan (`ledger sleep contradictions`).** Detects when a note contradicts an existing note using a local transformer classifier (`MoritzLaurer/mDeBERTa-v3-base-mnli-xnli`, multilingual mDeBERTa). Off by default (`contradiction_enabled: false`); enable once the model is downloaded and the feature is validated on your corpus. Three outcomes per detected pair: auto-supersede (score ≥ `contradiction_auto_threshold`, unambiguous temporal ordering, no confidence inversion), route to `00_inbox` as a conflict note (score ≥ `contradiction_review_threshold`), or ignore. Identity notes (`01_identity/`) are never auto-superseded — always routed to review. State file at `notes/08_indices/contradiction_state.json` makes the scan idempotent.
- **Norwegian NLI caveat.** XNLI has no Norwegian training data; accuracy on `lang:no` notes is unvalidated. A stricter per-language threshold (`contradiction_auto_threshold_lang_no`, default 0.95 vs 0.85) gates auto-supersession on Norwegian-language content. Recommendation: hand-check ~20 real Norwegian pairs before trusting auto-resolution on a `lang:no` corpus; rely on the review path until validated.
- **Conflict inbox record convention.** When a contradiction pair is routed to review, a file named `conflict__{timestamp}__{stem_a}__{stem_b}.md` is written to `notes/00_inbox/` with frontmatter (`tags: [conflict, nli, review]`, `confidence` = NLI score, `source: inferred`) and a checklist for the human resolver (A supersedes B / B supersedes A / different contexts / both outdated). Duplicate records for the same pair are not created.
- **Seven new config keys** for contradiction detection: `contradiction_enabled` (bool, default false), `contradiction_model` (str), `contradiction_neighbors_k` (int, default 8), `contradiction_auto_threshold` (float, default 0.85), `contradiction_review_threshold` (float, default 0.60), `contradiction_auto_threshold_lang_no` (float, default 0.95), `contradiction_protect_higher_confidence` (bool, default true). All keys are documented in `config.sample.yaml` and have `LEDGER_CONTRADICTION_*` env overrides.
- **NLI wrapper (`ledger/nli.py`).** Lazy-loads a transformers zero-shot pipeline once per process (same singleton pattern as the cross-encoder reranker). `contradiction_score(a, b)` returns the bidirectional max of both NLI directions. Test seam via `_pipeline_fn` injection avoids model downloads in tests.
- **`sheep-auto.sh` contradiction probe.** The automated maintenance script runs `ledger sleep contradictions --check` (dry run only) when `contradiction_enabled=true` and appends the report to the run log. `--apply` requires agent judgment and must be run manually.
- **Bitemporal (valid-time) axis on notes.** Four optional frontmatter fields track when a fact was true in the world, independent of transaction time (`created`/`updated`): `valid_from`, `valid_to`, `superseded_by`, and `supersedes`. Applicable to fact-like note types (`01_identity`, `02_facts`, `03_preferences`, `04_goals`, `06_concepts`); `00_inbox` is exempt. All fields are optional — legacy notes without them lint clean and retrieve byte-identically.
- **`ledger query --as-of DATE`** temporal filter. Accepts `YYYY-MM-DD` or `YYYY-MM-DDTHH:MM:SSZ`. Widens the candidate pool to include `09_archive` notes and returns only notes whose valid-time interval contains the given instant. Without `--as-of`, expired notes (non-null `valid_to` in the past) are hidden from default retrieval; notes with no validity fields are passed through unchanged.
- **`ledger migrate bitemporal --check / --apply`** back-fill command. `--check` (default) reports which notes are candidates for back-fill without modifying anything; `--apply` writes `valid_from` (derived from `created`) and, for archive notes, `valid_to` (derived from `updated`), then appends a timeline entry. Idempotent — already-set fields are not overwritten.
- **Bitemporal lint rules** in `ledger sleep lint`. Validates timestamp format, `valid_from <= valid_to` ordering, `superseded_by` requires a non-null `valid_to`, and dangling `superseded_by` references. Emits a `warn_bitemporal_null_valid_from` warning (not an error) on eligible notes that carry other validity fields but lack `valid_from`, suggesting `ledger migrate bitemporal --apply`.
- **`supersede()` primitive** in `ledger/bitemporal.py`. Sets `valid_to` on the old note, writes `superseded_by` pointing to the replacement, copies `supersedes` onto the new note, and moves the old file to `09_archive/`. Returns a `SupersessionResult` dataclass. Idempotent when called twice on the same pair.
- **Bitemporal fields on `RetrievalCandidate`** (`valid_from`, `valid_to`, `superseded_by`). Persisted in the note index only when set, keeping the index lean for legacy notes.
- **Schema entries** for all four bitemporal frontmatter fields in `schema.yaml` (optional, with type, pattern, and constraint notes).

## 2026-05-27 (0.4.3)

### Added
- **Signal-loop activation scaffolding.** The feedback loop shipped in 0.4.2 produced signals but left them inert for ranking (`score_weight_signal = 0.0`). This adds the means to validate and turn it on:
  - **Activation status** — `signal stats`, `review --stats`, and the web dashboard now report whether signal feedback influences ranking: `accruing` (below `signal_min_entries`), `ready` (enough signals but weight still 0, so ignored), or `active` (weight > 0). The `ready` state nudges you to validate and raise the weight.
  - **Web `/signals` dashboard** — a read-only page (sidebar link + colour-coded activation banner) showing coverage, score distribution, correction backlog, and top retrieval-miss gaps. Mirrors `ledger review --stats`.
  - **`LEDGER_WEIGHT_SIGNAL` env override** — wired into the config env mappings so `ledger ab run --candidate-env LEDGER_WEIGHT_SIGNAL=0.1` can A/B the signal weight against eval cases before you commit to raising `score_weight_signal` in `config.yaml`. Recipe documented in AGENTS.md.

## 2026-05-27 (0.4.2)

### Added
- **`ledger review` — scan-and-judge signal interface.** A keyboard-driven curses TUI that walks a *prioritized* review queue and lets you cast a one-keystroke verdict per note (`k` keep → affirmation, `w` wrong → correction, `s` stale → stale_flag, `1`–`9` rate, space/enter skip, `u` undo, `q` quit & save). The queue ordering is the insight: corrections-pending → high-traffic-but-never-affirmed → never-reviewed → stale-by-age → low-confidence/inferred surface first. Verdicts buffer and flush (rebuilding `signal_summary.json`) on exit. `--queue` prints the prioritized list and `--stats` prints a dashboard (coverage, score distribution, correction backlog, top retrieval-miss gaps) without launching the TUI. Closes the feedback loop that was previously open — nothing produced signals, so `signal stats` always read 0.
- **Use-time signal capture (opt-in).** With `signals_auto_capture: true` (config.yaml or `LEDGER_SIGNALS_AUTO_CAPTURE=1`), queries auto-log `retrieval_miss` when no result scores above `signals_miss_score_floor` (both CLI `ledger query` and the web `/search`). `ledger query "<topic>" --pick` prompts for the result that helped and logs a `retrieval_hit`; opening a note from a web search result does the same. Off by default to avoid noise; signal feedback stays inert for ranking until `signal_min_entries` accrue and `score_weight_signal` is raised above 0.

### Fixed
- **`ledger review` no longer crashes on terminal resize.** Resizing or splitting the pane makes curses `getch()` return `KEY_RESIZE`; that mapped to an empty key that was mistaken for a rating (`"" in "123456789"` is `True`), raising `ValueError` on `int("")`. Resize events are now handled explicitly (silent redraw) and the rating branch is guarded with `len(key) == 1`.

## 2026-05-27 (0.4.1)

### Fixed
- **`ledger init --json` now emits valid JSON.** `init_ledger()` runs `sheep index`, which prints progress to stdout; in `--json` mode that corrupted the envelope. The index output is now captured so only the JSON envelope reaches stdout.
- **`ledger notes --json` / `ledger loops --json` no longer drop fields.** An operator-precedence bug made `type` always `null` for the `BrowseItem` dataclass, and `status` was read as an attribute even though it lives in frontmatter (so loop `status` was always `null`). Both are now resolved correctly.

### Changed
- **Full test suite runs on the default dev setup.** Optional-dependency tests now skip cleanly when their deps are absent: `tests/web` skips without `fastapi`, the chart test skips without `matplotlib`. The context-profiles test invokes the venv interpreter (`sys.executable`) instead of a bare `python3`, and isolates `XDG_CONFIG_HOME`. Added a `test` extra (`pip install -e '.[test]'`) and a `--test` flag to `scripts/setup-venv.sh` for a no-skips run.

## 2026-05-27 (0.4.0)

### Changed
- **Config now lives with the installation, not the codebase.** The canonical user config moved to `$XDG_CONFIG_HOME/ledger/config.yaml` (i.e. `~/.config/ledger/config.yaml`). A `config.yaml` inside the source checkout (`<ledger_root>/config.yaml`) is **no longer read** — this keeps the line clean between the package, the config, and the ledger folder, so the source tree isn't needed at runtime. The pre-rename `$XDG_CONFIG_HOME/cognitive-ledger/config.yaml` is still read as a deprecated low-priority fallback. Resolution order is now: legacy XDG → canonical XDG → environment variables. `ledger init` writes to the XDG location (creating it, never clobbering), and the session-start hook reads the first-run flag from there.
- **`config.embed_model` is authoritative for the embedding model.** A new `configured_model_for_backend()` resolver (explicit arg → `config.embed_model` when the backend matches `config.embed_backend` → static default) is used by `embed build`, the query/semantic path, A/B builds, and `sheep index`. Previously these fell back to a hardcoded `TaylorAI/bge-micro-v2` whenever `--model` was omitted, ignoring config.

### Removed
- **`notes/` is untracked and gitignored.** The repo-local `notes/` folder was scratch space tooling could write into (e.g. a misfiring `sheep` run indexing the wrong corpus). It's removed from version control and `notes/*` is ignored so accidental writes never get committed.

### Fixed
- **`sheep index` no longer resurrects the default embedding model.** `_generate_semantic_index` hardcoded `TaylorAI/bge-micro-v2`, so every index run rebuilt and re-registered it — undoing `embed clean` and ignoring `config.embed_model`. It now builds the configured model.
- **`ledger embed clean` now prunes the manifest.** Previously it only `rmtree`'d the on-disk vectors under `.smart-env/semantic/<target>/`, leaving the `semantic_manifest.json` target entry pointing at directories that no longer existed (so `embed status` kept reporting stale models). Clean now removes the cleaned target's entry from the manifest, bumps `updated`, and appends a timeline entry — keeping the manifest consistent with what's actually on disk. Human output reports pruned entries.

## 2026-05-17 (0.3.1)

### Added
- **Web UI (Phase 3) - backlinks.** Note detail pages now render two new panels: "Linked from" (incoming wikilinks, with target titles) and "Links out" (outgoing wikilinks). Empty incoming state renders a hint. Broken links panel preserved.
- **`Corpus` link maps.** New `outgoing_stems()`, `incoming_stems()`, `broken_outgoing()`, and `link_titles()` methods. Built in a single pass over note bodies using the shared `extract_links` parser; rebuilt on `reload()`.
- **`GET /healthz`** - JSON status probe (`ok`, `notes_loaded`, `embeddings_enabled`, `index_built_at`). Cheap; does not import the embeddings module.
- **`POST /admin/reload`** - rescans the corpus from disk and invalidates the search cache. Use after `ledger sleep index` to pick up new notes without restarting the server.
- **`type_label` Jinja filter** - normalizes plural type keys (`facts`, `loops`) to singular labels (`fact`, `loop`) for the note-type pills in search results, browse, and note detail.
- **Vendored static asset README** (`ledger/web/static/README.md`) documenting htmx version + provenance.

## 2026-05-15 (0.3.0)

### Added
- **Web UI (Phase 1).** New `ledger web` subcommand launches a local FastAPI server (default `http://127.0.0.1:8765`) for read-only browsing of the ledger. Phase 1 covers: sidebar by note type with counts, recent-activity index, per-type listings (`/browse/{type}`), loop status filtering, and single-note detail pages (`/note/{stem}`) with rendered markdown, frontmatter meta, and clickable wikilinks. Broken `[[...]]` targets are surfaced inline (dashed underline) and in a side panel. Server-rendered Jinja templates, no JS framework, dark-mode via `prefers-color-scheme`. Search, backlinks, and graph view land in later phases (see `.plans/41-web-interface-v1.md`).
- **`[project.optional-dependencies].web` extra** in `pyproject.toml` for `fastapi`, `uvicorn[standard]`, `jinja2`, `markdown-it-py`. The web UI prints an install hint if the extras are missing.

### Removed
- **TUI deleted.** The Textual-based `tui/` package (~1,900 lines) is gone, along with `tests/tui/` and `tests/tui_tests/` and the `textual` runtime dependency. The TUI duplicated retrieval logic from `ledger/` without adding value; the new web UI replaces it without introducing parallel parsing or store code.

## 2026-05-12 (0.2.5)

### Fixed
- **`_version()` in `ledger/conventions.py`** now reads `ledger.__version__` first and only falls back to `importlib.metadata.version("cognitive-ledger")`. The metadata path returns whatever wheel pip installed, which can drift behind the in-tree source (e.g. an editable install whose wheel metadata is stale), causing `--doctor` envelopes to mis-report the running version. Source-of-truth is now the code that's actually executing.

### Changed
- Version bumped to `0.2.5`.

## 2026-05-12 (0.2.4)

### Added
- **`ledger --doctor` + `sheep --doctor` + `ledger-obsidian --doctor`** for the CLI parity contract. Each binary emits a standard health-check JSON envelope (`tool`, `version`, `ok`, `checks`, `installed`).
- **`ledger init --json`** action envelope so `ledger init` returns a structured ok/error payload instead of human text.
- **`--json` on `ledger loops`, `ledger notes`, and the `sheep` subcommands** (`status`, `lint`, `index`, `sleep`, `sync`). Data-class commands now emit machine-readable output uniformly across the CLI.
- **Action envelopes on `ledger ingest`, `ledger embed`, and `ledger context build/profiles`** so action commands carry a terminal `{type:"result", ok, ...}` envelope when invoked with `--json`.
- **`ledger/conventions.py`** - shared helpers for the CLI contract (envelope shapes, exit codes, stream routing). Lets `ledger` and `sheep` import the same contract module instead of re-implementing it.
- **Reserved-key contract test** pinning `ledger query --json` output (no top-level `ok` on success; reserved keys stay reserved).

### Changed
- README now documents the CLI contract shared by the `ledger` and `sheep` binaries.
- Version bumped to `0.2.4`.

## 2026-05-08

### Changed
- **Tag pattern now allows Norwegian letters `æ`, `ø`, `å`.** `TAG_PATTERN` (`ledger/maintenance.py`) and `frontmatter.rules.tags.item_pattern` in `schema.yaml` updated from `^[a-z][a-z0-9_-]*$` to `^[a-zæøå][a-zæøå0-9_-]*$`. Allows tags like `røde-kors` and `østfold` without ASCII-mangling. Slug pattern unchanged (filenames stay ASCII to keep filesystem/URL portability).
- Version bumped to `0.2.3`.

## 2026-04-30

### Changed
- **Refactor: scripts to package modules.** The monolithic `scripts/ledger` (~1050 lines) and `scripts/ledger_ab` (~570 lines) are now thin entry points exposed by the installed `ledger` CLI (`pyproject.toml` declares `ledger = ledger.cli:main`). Logic lives in `ledger/cli.py`, `ledger/ab.py`, `ledger/ab_charts.py`, `ledger/embeddings.py`, and `ledger/__main__.py`.
- Compatibility shims `scripts/ledger`, `scripts/ledger_ab`, `scripts/sheep`, and the duplicate `scripts/ledger_embeddings.py` removed. Use `ledger ...`, `ledger ab run ...`, and `ledger sleep ...` instead.
- Hooks (`scripts/hooks/*.sh`) and `scripts/sheep-auto.sh` now require `ledger` on `$PATH`. Run `./scripts/add-to-path.sh` (pipx editable install) after cloning.
- `ledger ab run` and `ledger sleep` are pre-routed in `cli.main()` to work around argparse.REMAINDER misbehaving inside nested subparsers (bpo-9334).

### Fixed
- `ledger.__version__` now matches `pyproject.toml` (`0.2.2`).

### Added
- `tests/test_cli.py` covers the CLI dispatch surface: argument validation, subcommand routing, exit codes, JSON-vs-human output, and a regression guard for `__version__` consistency.

## 2026-04-28

### Added
- **`ledger init --root`** flag exposing the `init_ledger(root=...)` parameter on the CLI. Lets a brew-installed `ledger` scaffold a writable ledger root (e.g. `~/.config/cognitive-ledger`) without needing to set `LEDGER_ROOT` first.
- Consolidated A/B test plan archive under `.plans/done/19-*.md` through `.plans/done/32-*.md`, covering retrieval modes, semantic defaulting, external corpus validation, capture/privacy experiments, and future derived-context tests.
- A/B performance chart artifacts under `docs/ab/charts/` plus `docs/ab/performance_series.json` for MRR, hit@k, and p95 query latency per run (paired baseline-vs-candidate bars). Regenerate with `python scripts/build_ab_charts.py`.

### Changed
- README now embeds the three A/B performance-over-time charts and clarifies that `semantic_hybrid` is the default with `precomputed_index` fallback.
- A/B performance charts switched from delta plots to paired baseline-vs-candidate bars per run so the absolute metric reached is visible, not just the change.

## 2026-04-22

### Fixed
- `retrieval_mode`, `embed_backend`, and `embed_model` in `config.yaml` now act as CLI defaults, with environment variables still taking precedence.
- Obsidian import and queue promotion timeline writes now update both `timeline.jsonl` and `timeline.md` through the canonical append path.
- Session-end inbox capture now handles duplicate note titles and ignores `.lock` artifacts when reporting dirty note paths.
- Generated `note_index.json` now serializes logical `notes/...` paths instead of machine-local absolute paths.
- Obsidian daemon tests can redirect LaunchAgents plist writes with `LEDGER_LAUNCH_AGENTS_DIR`.
- `ledger init` now seeds notes-corpus `.gitignore` entries for lock files and ephemeral/generated index artifacts.

## 2026-04-18

### Fixed
- **`related_to_text()` crash** - function called `build_candidate_index()` and `score_candidate()` with wrong signatures, causing TypeError on any call. Source ingest pipeline and Obsidian `related` command were non-functional.
- **Semantic hybrid weights ignored config** - `rank_query_semantic_hybrid()` hardcoded weights (0.55, 0.30, 0.10, 0.05) instead of reading `config.semantic_weight_*` fields. Tuning via config.yaml or A/B harness env overrides now takes effect.
- **`reset_embeddings_cache()`** - added missing cache reset function for `_EMBEDDINGS_MODULE_CACHE` in `semantic.py`, matching the pattern of `clear_candidate_cache()` for test isolation.

### Changed
- **Deduplicated `canonical_scope()`** - removed identical copy in `context.py`, now imports from `retrieval.py` (the canonical location).
- **Consolidated recency score** - three identical 90-day linear decay implementations (in `retrieval.py`, `context.py`, `notes/__init__.py`) consolidated to single source in `retrieval.py`.
- **Removed dead `compressed_attention` code** - ~105 lines of unreachable code removed from `retrieval.py` after mode was already removed from `retrieval_modes`. AGENTS.md modes list updated to match.
- **Removed redundant local `import os`** in `retrieval.py` (already imported at module level).

### Added
- **Tests for `related_to_text()` and ingest pipeline** - 19 new tests covering the previously untested source ingest pipeline and related-text retrieval function.

## 2026-04-17

### Changed
- **Default retrieval mode is now `semantic_hybrid`** - A/B tested all modes. `semantic_hybrid` dominates: MRR 0.830 (+10.8%), hit@1 0.733 (+15.6%), hit@k 0.933 (+6.7%) vs legacy, and fastest at 2.4ms p95 (precomputed embeddings). Falls back gracefully to `precomputed_index` (best lexical mode, MRR 0.726) when no embedding index is built.
- **Removed `compressed_attention` mode** - Only mode that regressed on hit@k (-0.022). Code left in place for research but removed from available modes list.
- README updated with complete A/B results table, three-layer query docs, and privacy fences section

### Fixed
- **Semantic hybrid dependency blocker** - The venv was using x86_64 Python (Rosetta), which only has torch 2.2.x wheels. PyTorch stopped publishing macOS x86_64 wheels after 2.2.x, and sentence-transformers requires torch>=2.4. Fix: recreate venv with arm64 Python (`/opt/homebrew/bin/python3.12`). Installed: torch 2.11.0, numpy 2.4.4, sentence-transformers 5.4.1, transformers 5.5.4.

## 2026-04-16

### Added
- **Privacy fences** - `<private>...</private>` tag stripping in all ingestion paths (retrieval candidates, Obsidian import, extraction, session-end capture). Balanced-tag parser handles nested fences safely by over-redacting when unclosed.
- **Cost hints** - `word_count` field on `RetrievalCandidate` flows through scoring, serialization, and query output. Human-readable results show `~Nw` per result. Note index bumped to v3.
- **Activity type on timeline** - optional `activity_type` field on timeline JSONL entries (decision, bugfix, feature, refactor, discovery, change). Backward compatible - omitted when empty, not in markdown format.
- **Three-layer retrieval UX** - `--view index|context|detail` flag on `ledger query`. Index (~20-30 tokens/result) for scanning, context (default, ~80-120 tokens) for reasoning, detail (~200-1000 tokens) for full bodies. Agents start compact and drill into what they need.
- **Session wrap-up template** - structured 5-question prompt in `/notes` skill for surfacing durable artifacts at session end (task, explored, discovered, completed, still open).
- A/B baseline results for retrieval modes: full pairwise matrix across 10 experiments.

### Changed
- `schema.yaml` - added `activity_types` enum for timeline entries
- `SKILL.md` - query section rewritten with three-layer workflow, session wrap-up expanded
- `NOTE_INDEX_VERSION` bumped from 2 to 3 (forces rebuild to populate `word_count`)

## 2026-04-15

### Changed
- `ledger init` now writes `first_run: true` plus active `ledger_notes_dir` / `source_notes_dir` values into `config.yaml` when provided, and its initial index build now targets the configured external corpus instead of the in-memory default config.
- Session hooks and `sheep-auto.sh` now resolve `ledger_notes_dir` from config via `./scripts/ledger paths`, so config-only split-repo setups work without exporting `LEDGER_NOTES_DIR`.
- `scripts/ledger_ab` now uses the configured `ledger_notes_dir` as its default corpus and accepts direct external corpus roots (for example `~/Code/ledger-notes`) instead of assuming a bundled repo-local `notes/` sample tree.

### Added
- `ledger paths` CLI subcommand for printing resolved `ledger_root`, `ledger_notes_dir`, `source_notes_dir`, and `timeline_path`.

### Removed
- Bundled public `notes/` seed corpus from the repository; retrieval eval fixture comments now live under `tests/fixtures/`.

## 2026-04-08

### Changed
- Canonical ledger path naming is now `ledger_root`, `ledger_notes_dir`, and `source_notes_dir` across config, CLI, TUI, docs, and the `/notes` skill. Removed config/env names now fail fast with explicit migration errors, and ledger note references persist as logical `notes/...` paths even when the corpus lives outside the repo root.
- `/notes` skill now performs an environment preflight for `LEDGER_SOURCE_NOTES_DIR`, `LEDGER_ROOT`, and `LEDGER_NOTES_DIR`: if any are unset, the agent should prompt for the missing path(s) and advise adding the exports to `~/.zshrc` followed by `source ~/.zshrc`.

### Added
- **Voice DNA integration** - new `ledger/voice.py` module for importing, exporting, and retrieving voice-dna-creator profiles as identity notes. New `voice-dna` CLI subcommand (`import`, `show`). Added `voice` to `identity_type` enum, bumped `max_identity_notes` to 6.
- **Content index** - `sheep index` now generates `notes/08_indices/index.md` (human-readable) and `index.json` (machine-consumable) as a browseable catalog grouped by note type.
- **Obsidian retrieval API** - new `related_to_text()` function in `ledger/retrieval.py` for querying the ledger with arbitrary text. Exposed via `ledger-obsidian related --path <note> | --query <text>`.
- **Passive second-brain capture** - session hooks for automatic baseline tracking and end-of-session capture. New `ledger/inbox.py` for inbox triage. SKILL.md updated with passive capture policy.
- **Proactive assistant** - new `ledger/briefing.py` with daily/weekly briefings, loop nudging with staleness tracking. New `ledger briefing` CLI subcommand. New `scripts/sheep-auto.sh` for safe automated maintenance.
- **Ingest pipeline** - new `ledger/ingest.py` for source scanning, manifest diffing, and provenance tracking. New `ledger ingest` CLI subcommand. Cross-reference maintenance with `links.json` generation and orphan/broken link detection.
- **Batteries-included setup** - new `ledger/init.py` for one-command initialization. New `ledger init` CLI subcommand. Safer `install-skill.sh` that respects existing customizations.
- Voice DNA template (`templates/voice_dna_template.md`), inbox template (`templates/inbox_template.md`), ingest prompt template (`templates/ingest_prompt_template.md`)

### Changed
- `schema.yaml` - added `voice` identity type, `synthesized` recommended tag, bumped `max_identity_notes` to 6
- `AGENTS.md` - two-tier lookup strategy (context.md for boot, index.md for lookup), voice DNA, hook config docs, recommended setup section
- `SKILL.md` - boot sequence updated with voice DNA and content index, passive capture policy, ingest section, answer filing policy, session wrap-up section
- `install-skill.sh` - now checks for existing symlinks/directories before overwriting

## 2026-04-07

### Added
- **Identity layer** (PAI/TELOS-inspired) — new `identity` note type with `id__` prefix in `notes/01_identity/`. Captures mission, beliefs, mental models, strategies, and narratives. Identity notes receive a retrieval score boost and are included in boot context profiles. New `identity_type` frontmatter field.
- **Signal feedback loop** — new `ledger/signals.py` module with append-only JSONL storage (`signals.jsonl`) for retrieval hits/misses, corrections, affirmations, and ratings. Signal scores feed back into retrieval ranking when enabled. New `ledger signal` CLI subcommand (`add`, `summarize`, `stats`).
- **Session lifecycle hooks** — three hook scripts in `scripts/hooks/`: `session_start.sh` (boot context loader), `post_write.sh` (auto timeline append), `session_end.sh` (signal flush and session summary).
- `ledger context` CLI subcommand — generates boot payloads in three formats (`boot`, `identity`, `json`) for session-start automation.
- `score_weight_signal`, `signal_min_entries`, `identity_score_boost`, `boot_min_confidence` config parameters.

### Changed
- `AGENTS.md` — updated operating loop to 5 steps (added Signal step), added Identity Layer and Hooks sections, expanded folder map and file naming table, added signal capture guidelines.
- `SKILL.md` — routing table moved to top of intent mapping, added identity and signal capture entries.
- `schema.yaml` — added `identity` type, `identity_type` enum, signal system spec.
- `context.py` — boot context now includes Identity section, identity notes included in context profiles.
- `retrieval.py` — `score_candidate()` applies identity boost and optional signal score.
- Core note types expanded from 5 to 6 (added `identity`).

## 2026-03-31

### Added
- `config.yaml` - user-facing configuration file at repo root. Supports paths, retrieval tuning, scoring weights, and shortlisting params. Env vars override file values.
- `--corpus <path>` flag on `scripts/ledger_ab` for A/B testing against an external ledger instance instead of bundled sample notes
- `LEDGER_NOTES_DIR` env var to decouple note corpus from code root

## 2026-03-30

### Fixed
- Consolidated duplicate `EvalCaseValidationError` — was defined in both `ledger/eval.py` and `ledger/errors.py` with incompatible interfaces; now single definition in `errors.py` supporting both batch and single-case usage
- Semantic retrieval and embedding paths now respect `LEDGER_ROOT_DIR` instead of deriving from script location — fixes silent correctness issues for bootstrapped external ledgers
- TUI auto-discovery checks `LEDGER_ROOT_DIR` env var before falling back to cwd or `~/cognitive-ledger`
- Test suite: removed debug print statements from conftest, fixed ambiguous capsys assertion, cleared stale candidate cache in semantic hybrid test — **all 317 tests now pass** (was 316/317)

### Added
- Opt-in query telemetry log (`LEDGER_QUERY_LOG=1`) — appends JSONL to `notes/08_indices/query_log.jsonl` with query, scope, mode, top results, latency, and candidate count

### Changed
- `scripts/ledger` slimmed from 666 to 595 lines — removed redundant delegation layer and inline constant aliases, telemetry now handled by library
- Updated dependencies: textual 0.89→8.2, watchdog 4→6, sentence-transformers 2.7→5.3, removed numpy/transformers version pins
- Consolidated 7 doc files into single improvement plan, then split remaining TODO items into individual plans in `.doc/plans/`

## 2026-03-27

### Changed
- Reorganized README to focus on getting started, `/notes` skill, and plugging into existing repos
- Consolidated `.doc/` from 8 files into 1 (refactoring_2.md)
- Created `CLAUDE.md` pointing to `AGENTS.md`
