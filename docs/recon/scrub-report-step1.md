# T-117 scrub, transcript archive and release checks (2026-11-30)

<!-- sources: scripts/release-check.sh, data/bench/release/transcripts-v0.2.0.sha256, data/bench/sets/milestone.json, configs/bench/sources.toml, docs/decisions.md -->

**Final result: run 2, exit 0 — all checks a to k PASS (see below).** Run 1 stopped at check a
on the two gitignored job logs; DECISION E-036 scopes check a to the published set and keeps
those logs untouched. Run 1 is the historical record.

Script: `scripts/release-check.sh` (read-only, shellcheck-clean; `shellcheck` exit 0). The
identity for the scrub patterns is read at run time (`smallpc.scrub.Identity.current()`); checks
a and f print locations only, never matched values. Every Step 0 check (b to e) is unchanged.
Run at commit `7c460d6` plus the uncommitted T-117 changes (this report, the new checks and the
tracked SHA-256 file).

## S1 — transcript archive

Built from `data/bench/transcripts/milestone/`, one top-level `transcripts-v0.2.0/milestone/`
tree. D17's two conditions, applied to the 43 tasks that have milestone transcripts:

| D17 condition | Source | Result |
|---|---|---|
| dataset licence permits redistribution of the task text with attribution | `configs/bench/sources.toml` `[result] licence = "cc-by-4.0"` (T-104; attribution in `docs/bench/ATTRIBUTION.md`) | passes |
| repository licence in the permissive list | `data/bench/sets/milestone.json` | 43 of 43: MIT 22, Apache-2.0 14, BSD-3-Clause 7; 0 excluded |

- Source files: 784 (612 text: debug.log, events.jsonl, patch; plus 172 dsh session logs).
- Dsh session logs were decompressed into the archive (`.zstd` extension removed); every file
  was copied, never edited in place.
- R19 authorization headers were removed from every member as it was written: 0 header lines
  and 0 JSON header fields were found in the source transcripts (the bridge stores no request
  headers, `src/smallbench/endpoint/bridge.py`).
- Tar metadata is normalised (sorted names, mtime 0, owner and group 0), so a rebuild from the
  same inputs gives the same bytes.
- Archive `data/bench/release/transcripts-v0.2.0.tar.zst`: 784 files, 43 tasks, 40,423,564
  bytes. It is gitignored (`.gitignore`: `data/bench/release/*.tar.zst`).
- `data/bench/release/transcripts-v0.2.0.sha256` (tracked) holds
  `a8b324ce8e807a1d9a12ff22c4d8b2cd4da82e385e652658fc7e73b008854bfc  transcripts-v0.2.0.tar.zst`.

## E-036 change to check a

**One line (E-036 rule 4): check a now scans the published set only — the git-tracked files
under `data reports docs configs README.md CHANGELOG.md CLAUDE.md` (staged files included) plus
the transcript archive's contents (its input files before the archive is built) — instead of
every file under `data/`.**

- The two run-1 findings are gitignored scratch (`data/logs/*/`), never published, and are left
  untouched per E-036 rule 3: `data/logs/jobs/spike-save-load-20261124T074822Z/job.log:3`
  (username) and `data/logs/jobs/t109-stub-docker-20261124T134651Z/job.log:5` (username).
- Check f also scrubs the archive's contents; check a keeps them too, so one check covers the
  whole published set (E-036 rule 1).
- Proof, rule 2(a): one staged scratch file under `docs/` containing the account name made
  release-check exit 1; check a FAILed and named `docs/t117-scrub-proof-scratch.txt:1`. The file
  was unstaged and deleted; `git status --porcelain -- docs` was empty afterwards.
- Proof, rule 2(b): the same line appended to a `/tmp` copy of
  `agronholm__anyio-1134__S__0__a1.events.jsonl` (never the real file) gave
  `smallpc.scrub --check` exit 1 with 1 finding at line 244; the scratch copy was removed.

## Run 2 — checks a to k

| Check | Result | Counts observed |
|---|---|---|
| a) published-set scrub | PASS | 1,591 tracked files plus the archive's 784 members; 0 findings |
| b) full-history scan | PASS | 516 commits; 6 known finding lines; 0 beyond the allowlist |
| c) doc numbers | PASS | README.md 146 numbers / 72 sources; reports/baseline-report.md 795 / 57; reports/writeup.md 68 / 7 (exit 0 each) |
| d) TODO-T010 placeholders | PASS | 0 in README.md, CHANGELOG.md, reports/baseline-report.md, reports/writeup.md |
| e) licences | PASS | LICENSE and LICENSE-DATA.md exist |
| f) scrub and R19 secrets | PASS | 7,545 files scanned (5 Step 1 roots plus 784 archive members); 0 findings |
| g) Step 1 doc numbers | PASS | reports/bench-report.md 53 / 56; reports/bench-writeup.md 16 / 10; docs/bench/methodology.md 9 / 17; docs/bench/README.md 3 / 13; README.md 146 / 72 (exit 0 each) |
| h) archive SHA-256 and D17 | PASS | SHA-256 matches the tracked file; 784 files, 43 tasks; dataset licence cc-by-4.0; 54 qualifying milestone tasks |
| i) attribution coverage | PASS | 64 set tasks (10 dev, 54 milestone); 0 missing from docs/bench/ATTRIBUTION.md |
| j) no Co-Authored-By | PASS | 0 commits since tag v0.1.0 |
| k) size and tracked artifacts | PASS | largest tracked file 2,103,874 bytes (`data/harness/isolation-check.txt`, below 95,000,000); 0 transcripts or patches tracked |

## Method notes

- Check a reads `git ls-files -z -- data reports docs configs README.md CHANGELOG.md
  CLAUDE.md`, so staged additions count, and calls `smallpc.scrub.check_paths` on that list. The
  archive is opened with `tarfile` (`r:zst`); its text members are scanned with
  `smallpc.scrub.find_in_text`; binary members are skipped by the module's NUL test. If the
  archive is absent, the archive's input directory is scanned instead (E-036 rule 1).
- Check f scans `data/bench`, `reports/bench`, `docs/bench`, `configs/bench` and
  `src/smallbench`, skips binary files, and adds R19's patterns: PEM private keys, GitHub /
  AWS / Slack / Hugging Face token shapes, bearer and `sk-` tokens, `KEY=value` assignments,
  and `Authorization:` header lines. Known fixture placeholders (marked dummy, example,
  placeholder, redacted, changeme, not-real or 12345678) and code expressions (containing
  `. { } $ < >` or starting `_`/`.`) are not credentials and are not reported. Check f also
  scans every text member of the archive.
- Check h derives the qualifying set from `data/bench/sets/milestone.json` (repository licence)
  and `configs/bench/sources.toml` (dataset licence; cc-by-4.0 is the only dataset used), then
  requires every task found in the archive to be in that set.
- Checks b to e are unchanged from T-013; b's allowlist is still by commit and path only.

## Matched values

None is written in this report. The only locations that ever held a finding are the two
gitignored job log lines above and the two temporary proof files, all listed by path and line.

---

## Run 1 — stopped at check a (historical, before E-036)

Run 1 at the same commit plus the T-117 changes (archive already built) exited 1: check a found
the two gitignored job log lines above (username, lines 3 and 5); checks b to k all passed with
the counts in the table above except that a reported 13,255 files (all of `data`). Per the card's
S3 the finding was escalated; DECISION E-036 scoped check a to the published set, kept the logs,
and widened T-117's files_write to `scripts/release-check.sh`. Run 1's archive build and check f
are unaffected.