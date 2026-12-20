# T-225 scrub report, release checks and archive (2026-12-20)

<!-- sources: scripts/release-check.sh, data/bench/release/transcripts-v0.3.0.sha256, data/bench/sets/milestone.json, data/bench/sets/tierb.json, configs/bench/sources.toml, docs/bench/ATTRIBUTION.md, docs/bench/design.md, data/bench/probe/step2/overhead-20261211T025846Z/proxy.jsonl, docs/decisions.md, data/bench/admission/records.jsonl -->

**Result of `bash scripts/release-check.sh`: exit 1 — 2 of 17 checks FAILED (g, l).**
E-090 rules 1 to 6 have been applied. Under E-090 rule 2, the cause of g is that a source file
no longer holds something it held at v0.2.0, so the marker was not moved and the cause is
escalated instead. Under E-090 rule 4, one of the two distinct archive matched texts cannot
be shown in its task repository at its base commit, so it was not listed and that finding is
escalated with its counts and member paths. This report holds counts and locations only,
never any matched value. `shellcheck scripts/release-check.sh` exits 0. Checks a to k are
unchanged except check b's new allowlist pair (E-090 rule 1) and check f's scope (E-090
rule 3); l to q are new from T-225 S2 and changed by E-090 rules 3 and 4 (l) and rule 5 (q).

## S1 — v0.3.0 transcript archive

Built from `data/bench/transcripts/s2-milestone/` and `data/bench/transcripts/s2-tierb/`,
one top `transcripts-v0.3.0/` tree with `s2-milestone/` and `s2-tierb/` below it. D17's two
conditions for Tier A (`configs/bench/sources.toml` `[result] licence = "cc-by-4.0"` and
`data/bench/sets/milestone.json`): 54 of 54 tasks qualify (MIT 28, Apache-2.0 18,
BSD-3-Clause 8; 0 excluded). Tier B: 15 of 15 tasks qualify by D25 (MIT 11, Apache-2.0 2,
BSD-3-Clause 2; 0 excluded).

- Source entries: 1,240 files (218 Tier A runs and 30 Tier B runs; each run has debug.log,
  events.jsonl, patch, proxy log and dsh session log). Proxy logs (`.zst`) and session logs
  (`.zstd`) were decompressed into the archive with the compression suffix removed.
- R19 authorization headers removed as each member was written: 0 header lines and 0 JSON
  header fields were found (the proxy log format stores no request headers).
- Tar metadata is normalised (sorted names, mtime 0, owner and group 0). Compression:
  `zstd --long=27 -T0`.
- Archive `data/bench/release/transcripts-v0.3.0.tar.zst`: 172,075,589 bytes (below the
  2,147,483,648-byte limit; gitignored).
- `data/bench/release/transcripts-v0.3.0.sha256` (tracked) holds
  `863f3c28e7fea8aad435702f4d0a6454411b34a9277a09f8d44c0ae49891f494  transcripts-v0.3.0.tar.zst`.

## Checks a to q

| Check | Result | Counts observed |
|---|---|---|
| a) published-set scrub | PASS | 2,385 tracked files plus archive; 0 findings |
| b) full-history scan | PASS | 982 commits; 7 known finding lines; 0 beyond the allowlist |
| c) doc numbers (Step 0) | PASS | README.md 169/101; reports/baseline-report.md 795/57; reports/writeup.md 68/7 |
| d) TODO-T010 placeholders | PASS | 0 in the four publication docs |
| e) licences | PASS | LICENSE and LICENSE-DATA.md exist |
| f) scrub and R19 secrets (Step 1) | PASS | 1,928 file(s) scanned (1,144 workspace files plus 784 archive members); 0 findings |
| g) Step 1 doc numbers | FAIL | reports/bench-report.md 1 of 53 unverified; other 4 files pass |
| h) v0.2.0 archive SHA-256 and D17 | PASS | sha256 matches; 784 files, 43 tasks; 54 qualifying tasks |
| i) dev and milestone attribution | PASS | 64 task(s), 0 missing from ATTRIBUTION.md |
| j) no Co-Authored-By since v0.1.0 | PASS | none |
| k) size and tracked artifacts | PASS | largest tracked file 5,609,250 bytes; 0 transcripts or patches tracked |
| l) Step 2 scrub, R19 and Tailscale | FAIL | 2,475 file(s) scanned (1,235 workspace files plus 1,240 archive members); 23 findings |
| m) Step 2 doc numbers (T-224 files) | PASS | README.md 169/101; reports/step2-report.md 257/113; reports/step2-writeup.md 44/30; docs/bench/step2/methodology.md 10/23; effortctl/README.md 7/11; reports/bench-addendum-months.md 2/4 |
| n) v0.3.0 archive SHA-256, size, tasks | PASS | sha256 matches; 172,075,589 bytes; 1,240 files; 54 Tier A and 15 Tier B tasks; 54 qualifying Tier A tasks |
| o) Tier B attribution | PASS | 15 task(s), 0 missing from ATTRIBUTION.md |
| p) AI attribution lines since v0.2.0 | PASS | 442 commits, 0 matching lines |
| q) tracked sizes; transcripts, proxy logs, Tier A patches | PASS | largest 5,609,250 bytes; 0 counted (one exempt path) |

## E-090 changes to the five findings (rules 1 to 6)

### b) full-history scan — rule 1

The matched text in `escalations/E-045.md` at commit `fe6832af1e2895affc33feca29a6bd467a2b1517`
was compared in memory with the matched texts of the six already-allowlisted finding lines. It
is the same text as the `username` findings on four allowlisted lines: `174edac`
(`docs/decisions.md`), `326f866` (`docs/decisions.md`), `88854e0`
(`docs/recon/loop-states.md`) and `40e8669` (`docs/recon/loop-states.md`). All four commits are
ancestors of tag `v0.2.0` (`git merge-base --is-ancestor <commit> v0.2.0` exit 0).

What E-090 changed and why: added `("fe6832af1e2895affc33feca29a6bd467a2b1517",
"escalations/E-045.md")` to check b's allowlist in the existing style; and, because HEAD's
`escalations/E-045.md` still contained the text, replaced only that text with `<user>` on
line 22 of the file (both occurrences on that line; no other line changed). The text was
already public in history at or before tag `v0.2.0`, so adding the pair adds no new exposure;
history is not rewritten.

### f) Step 1 scrub and R19 secrets — rule 3

Found before E-090: 839 findings in 46,392 scanned files, all in gitignored files:
`data/bench/cache/` 810 findings in 175 files and `data/bench/transcripts/` 29 findings in
7 files.

What E-090 changed and why: check f now lists its files with `git ls-files --cached --others
--exclude-standard -- <roots>`; tracked files and untracked files git does not ignore are
scanned, gitignored files are not (and the v0.2.0 archive is still scanned member by member).
The old walk visited 49,372 paths under f's roots; 39,042 of them are gitignored and are now
skipped (`git ls-files --others --ignored --exclude-standard` lists 55,878 ignored files under
the roots, the rest under directories the old walk already skipped). All 839 findings drop
out (839 to 0); the new scope scans 1,144 workspace files (1,928 with the 784 archive
members). Ignored files are never published, and the published tree plus the archive stays
covered.

### g) Step 1 doc numbers — rule 2

Found: `reports/bench-report.md:223` has the decimal token `5.0` not found in its sources;
the line's `<!-- derived: ... -->` marker sits on line 224. `tools/check_doc_numbers.py`
exempts only the marked line.

Diff check between `v0.2.0` and HEAD: `reports/bench-report.md` and
`tools/check_doc_numbers.py` are unchanged. Of the 56 files named on the report's six sources
lines, three changed between `v0.2.0` and HEAD: `PLAN.md`, `docs/decisions.md` and
`docs/recon/bench-commands.env`. Only `PLAN.md` lost decimal tokens it held at `v0.2.0`:
it held the token `5.0` at `v0.2.0` (1 occurrence, in the Step 1 plan) and holds it 0 times
at HEAD (the Step 2 plan; 14 tokens in all were lost from it). Cause: a source file no
longer holds something it held at `v0.2.0`.

What E-090 changed and why: nothing. E-090 rule 2 says to escalate instead of moving the
marker when that is the cause, so `reports/bench-report.md` is untouched, the marker remains
on line 224, and check g still fails (1 of 53 numbers unverified).

### l) Step 2 scrub, R19 and Tailscale — rules 3 and 4

Found before E-090: 1,536 findings in 46,939 scanned files plus 1,240 archive members:
691 `token` findings in 21 archive members from two Tier A tasks
(`nesquena__hermes-webui-1818`, `nesquena__hermes-webui-330_interface`),
`data/bench/cache/` 816 findings in 175 files, and `data/bench/transcripts/` 29 findings in
7 files.

What E-090 rule 3 changed: l now lists its workspace files with `git ls-files --cached
--others --exclude-standard -- <roots>`; tracked and untracked non-ignored files are scanned,
gitignored files are not; every member of the v0.3.0 archive is still scanned. The old walk
visited 49,463 paths under l's roots; 39,042 of them are gitignored and are now skipped
(`git ls-files --others --ignored --exclude-standard` lists 55,905 ignored files under the
roots). The 845 findings outside the archive drop out (816 cache plus 29 transcripts); 691
archive findings remain and 1,235 workspace files (2,475 with the 1,240 archive members) are
scanned.

Archive distinct matched texts (two, one per pattern kind), verified against a local copy —
the cached checkout `data/bench/cache/tierb-job/repos/nesquena__hermes-webui-1818` at each
task's base commit from `data/bench/admission/records.jsonl`:

| Distinct text | Pattern kind | Matches | By task | Found at task base commit |
|---|---|---|---|---|
| 1 | `KEY_VALUE` (reported as `token`) | 668 | `nesquena__hermes-webui-1818` 236; `nesquena__hermes-webui-330_interface` 432 | Yes. `1818` at `a8de4e7c0a29750fc9a2e83e2ad8eed324b0467e`: `api/routes.py`, `api/streaming.py`; `330_interface` at `9c44d0cf3e7623937dc9c81f3f0562bafa668c6a`: `api/streaming.py` |
| 2 | `SK_TOKEN` (reported as `token`) | 23 | `nesquena__hermes-webui-1818` 0; `nesquena__hermes-webui-330_interface` 23 | No. Not found in any file at `9c44d0cf3e7623937dc9c81f3f0562bafa668c6a` or `a8de4e7c0a29750fc9a2e83e2ad8eed324b0467e` (0 files; it is also absent from the cached checkout's history) |

What E-090 rule 4 changed: check l now accepts an archive match only when its member belongs
to `nesquena__hermes-webui-1818` or `nesquena__hermes-webui-330_interface` and the SHA-256 of
the matched text is listed for that task and pattern kind. The allowlist is in
`scripts/release-check.sh` with a comment naming E-090. Only distinct text 1 is listed, for
both tasks under `KEY_VALUE` (the text was found in both repositories at their base commits).
Its 668 matches are accepted and drop out. Distinct text 2 could not be shown in its
repository at the base commit, so it is not listed; its 23 matches remain findings in two
members of `nesquena__hermes-webui-330_interface__B__1__a1`:
`proxy.jsonl` 21 matches (lines 88-90, 92-109) and
`sessions/--testbed--__session-93d83689-ea60-433a-b007-c2ed9b5c97cd__session.v4.jsonl`
2 matches (line 636). Total l findings: 1,536 before E-090, 23 after (845 dropped with
ignored files, 668 accepted by the allowlist).

### q) tracked files — rule 5

Found before E-090: one tracked proxy log,
`data/bench/probe/step2/overhead-20261211T025846Z/proxy.jsonl` (46,140 bytes).

What E-090 changed and why: check q exempts exactly that path, and only while its SHA-256
equals the committed file's hash
`9ba9aa55febdf4653df171a5f497feecf3336e07c0405096120d2ac9bb6dc0ca` (written into the check
with a comment naming E-090). The file stays in check f's and check l's scans, and it has no
finding there. The file is deliberate T-215 probe evidence with no credential; untracking it
would not remove it from history, so pinning the exemption to its path and hash keeps q
failing for any other file or for this one if it changes.

## Findings after E-090 (locations only)

- **g)** `reports/bench-report.md:223`: one number (`5.0`) not found in sources; no change
  made because E-090 rule 2 requires escalation when a source file no longer holds what it
  held at v0.2.0.
- **l)** 23 `token` findings in the v0.3.0 archive (distinct text 2, `SK_TOKEN`), all in
  `transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-330_interface__B__1__a1`:

```text
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-330_interface__B__1__a1.proxy.jsonl: 21 (token) lines 88-90,92-109
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-330_interface__B__1__a1.sessions/--testbed--__session-93d83689-ea60-433a-b007-c2ed9b5c97cd__session.v4.jsonl: 2 (token) line 636
```