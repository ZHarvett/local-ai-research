# T-225 scrub report, release checks and archive (2026-12-20)

<!-- sources: scripts/release-check.sh, data/bench/release/transcripts-v0.3.0.sha256, data/bench/sets/milestone.json, data/bench/sets/tierb.json, configs/bench/sources.toml, docs/bench/ATTRIBUTION.md, docs/bench/design.md, data/bench/probe/step2/overhead-20261211T025846Z/proxy.jsonl, docs/decisions.md, data/bench/admission/records.jsonl -->

**Result of `bash scripts/release-check.sh`: exit 0 — 17 of 17 checks PASS.**
E-090 rules 1 to 6 and E-091 rules 1 to 3 have been applied. Under E-091 rule 1, the
check g failure was fixed by changing the sources-line entry `PLAN.md` to
`docs/plans/archive/step-1-PLAN-v2.2.md` in `reports/bench-report.md`; the derived marker
stays where it is. Under E-091 rule 2, the v0.3.0 archive was rebuilt with text 2
redacted from its 2 members and its tracked SHA-256 file was updated. Under E-091 rule 3,
the removal-side allowlist pair was added to check b. This report holds counts and
locations only, never any matched value. `shellcheck scripts/release-check.sh` exits 0.
Checks a to k are unchanged except check b's new allowlist pairs and check f's scope
(E-090 rules 1 and 3); l to q are new from T-225 S2 and changed by E-090 rules 3, 4
and 5 (l, q) and by the archive rebuild of E-091 rule 2 (l).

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
- Tar metadata is normalised (sorted names, GNU tar format, mtime 0, uid and gid 0, empty
  owner and group). Compression: `zstd --long=27 -T0`.

### E-091 rule 2 rebuild and redaction

Rebuilt the archive the way S1 built it, with one added step in the member-writing pass:

```text
python3 -I /tmp/build_v030.py /dev/shm/local-ai-research-t225/new.tar.zst --redact
```

The script walked the same 1,240 source files and 248 `.sessions` directory entries in
sorted member-name order, decompressed the `.zst`/`.zstd` inputs, wrote a GNU-format tar
stream to `zstd --long=27 -T0 -q -c` (the same script without `--redact` reproduced the
S1 archive byte-for-byte: 172,075,589 bytes, SHA-256 `863f3c28e7fea8aad435702f4d0a6454411b34a9277a09f8d44c0ae49891f494`).
Before each member was written, every occurrence of text 2 (the matched text whose
SHA-256 is `39e31dee992b69ff1f5f8776b5b4b778c6a56d55da1e6ea15e18c3d9db48c568`, the
`SK_TOKEN` match) was replaced with `<redacted:SK_TOKEN:E-091>`; nothing else was
replaced.

- Replacements: exactly 23, in 2 archive members:
  - `transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-330_interface__B__1__a1.proxy.jsonl`: 21 (lines 88-90, 92-109);
  - `transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-330_interface__B__1__a1.sessions/--testbed--__session-93d83689-ea60-433a-b007-c2ed9b5c97cd__session.v4.jsonl`: 2 (line 636).
- 22 changed lines, each still parsed as JSON (`json.loads`); no R19 pattern matches the
  marker.
- Only those 2 members differ from the S1 archive; the other 1,238 files and 248
  directory members are byte-identical in content and metadata.
- Reason: text 2 is not public repository text. The model wrote the key-shaped string
  into a test during one arm B attempt of
  `nesquena__hermes-webui-330_interface__B__1__a1`; it may be a placeholder or a real key
  memorised from training data, and the context cannot tell which. No measurement
  depends on the string, so redacting it from the published archive costs no evidence
  while publishing it risks exposing someone's credential. The kept proxy log and
  transcript are unchanged locally (gitignored and never published). Text 2 is not added
  to the check l allowlist.
- Archive `data/bench/release/transcripts-v0.3.0.tar.zst`: 172,075,882 bytes (below the
  2,147,483,648-byte limit; gitignored).
- `data/bench/release/transcripts-v0.3.0.sha256` (tracked) holds
  `f45e693338761d1524375d0c808f22c516dee719cc7ff3e754049e3aeab8f362  transcripts-v0.3.0.tar.zst`.

## Checks a to q

| Check | Result | Counts observed |
|---|---|---|
| a) published-set scrub | PASS | 2,385 tracked files plus archive; 0 findings |
| b) full-history scan | PASS | 986 commits; 8 known finding lines; 0 beyond the allowlist |
| c) doc numbers (Step 0) | PASS | README.md 169/101; reports/baseline-report.md 795/57; reports/writeup.md 68/7 |
| d) TODO-T010 placeholders | PASS | 0 in the four publication docs |
| e) licences | PASS | LICENSE and LICENSE-DATA.md exist |
| f) scrub and R19 secrets (Step 1) | PASS | 1,928 file(s) scanned (1,144 workspace files plus 784 archive members); 0 findings |
| g) Step 1 doc numbers | PASS | reports/bench-report.md 53/56; other 4 files pass |
| h) v0.2.0 archive SHA-256 and D17 | PASS | sha256 matches; 784 files, 43 tasks; 54 qualifying tasks |
| i) dev and milestone attribution | PASS | 64 task(s), 0 missing from ATTRIBUTION.md |
| j) no Co-Authored-By since v0.1.0 | PASS | none |
| k) size and tracked artifacts | PASS | largest tracked file 5,609,250 bytes; 0 transcripts or patches tracked |
| l) Step 2 scrub, R19 and Tailscale | PASS | 2,475 file(s) scanned (1,235 workspace files plus 1,240 archive members); 0 findings |
| m) Step 2 doc numbers (T-224 files) | PASS | README.md 169/101; reports/step2-report.md 257/113; reports/step2-writeup.md 44/30; docs/bench/step2/methodology.md 10/23; effortctl/README.md 7/11; reports/bench-addendum-months.md 2/4 |
| n) v0.3.0 archive SHA-256, size, tasks | PASS | sha256 matches; 172,075,882 bytes; 1,240 files; 54 Tier A and 15 Tier B tasks; 54 qualifying Tier A tasks |
| o) Tier B attribution | PASS | 15 task(s), 0 missing from ATTRIBUTION.md |
| p) AI attribution lines since v0.2.0 | PASS | 446 commits, 0 matching lines |
| q) tracked sizes; transcripts, proxy logs, Tier A patches | PASS | largest 5,609,250 bytes; 0 counted (one exempt path) |

## E-090 changes to the five findings (rules 1 to 6)

### b) full-history scan — rule 1 and E-091 rule 3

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

What E-091 rule 3 changed: the working-tree `escalations/E-045.md` replacement was swept
into commit `2512562ca38392804e4959626aae06af3e1de4b2` ("workflow: record E-091 decision")
by `wfhandoff record`, which also holds `docs/decisions.md` and kit state
(`.workflow/state.json`, `PROGRESS.md`); history is not rewritten. In one commit,
`("2512562ca38392804e4959626aae06af3e1de4b2", "escalations/E-045.md")` was added to
check b's allowlist in the existing style, with a comment naming E-090 rule 1, E-091 and
E-014. The removal-side pair is path-scoped, and that commit also holds the decision
record and kit state. Check b allowlists by commit and path only, never by matched string;
all 8 known finding lines are allowlisted and 0 remain beyond it.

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

### g) Step 1 doc numbers — rule 2 and E-091 rule 1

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
marker when that is the cause, so `reports/bench-report.md` was untouched and check g
still failed (1 of 53 numbers unverified).

What E-091 rule 1 changed: in each file check g checks, the list entry `PLAN.md` (whole
entry) on sources lines was replaced by `docs/plans/archive/step-1-PLAN-v2.2.md`, changing
nothing else. Only one checked file named `PLAN.md` on a sources line:
`reports/bench-report.md` line 68. The other four checked files
(`reports/bench-writeup.md`, `docs/bench/methodology.md`, `docs/bench/README.md`,
`README.md`) were unchanged. `git show v0.2.0:PLAN.md | cmp -
docs/plans/archive/step-1-PLAN-v2.2.md` exited 0 (byte-identical). `uv run python
tools/check_doc_numbers.py reports/bench-report.md` exited 0 (53 numbers verified, 56
sources), and check g passes on all 5 files. The derived marker stays on line 224, and no
rendered text, number or claim changed.

### l) Step 2 scrub, R19 and Tailscale — rules 3 and 4, and E-091 rule 2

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
repository at the base commit, so it is not listed; its 23 matches remained findings in two
members of `nesquena__hermes-webui-330_interface__B__1__a1`:
`proxy.jsonl` 21 matches (lines 88-90, 92-109) and
`sessions/--testbed--__session-93d83689-ea60-433a-b007-c2ed9b5c97cd__session.v4.jsonl`
2 matches (line 636). Total l findings: 1,536 before E-090, 23 after (845 dropped with
ignored files, 668 accepted by the allowlist).

What E-091 rule 2 changed: the archive was rebuilt with all 23 occurrences of text 2
replaced by `<redacted:SK_TOKEN:E-091>` in those 2 members (details under S1 above); text 2
is not added to the allowlist. Check l now scans 2,475 files plus 1,240 archive members
with 0 findings.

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

## Findings after E-091

None. Check g passes and check l passes; the two archive member locations that held text 2
before the E-091 rebuild were:

```text
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-330_interface__B__1__a1.proxy.jsonl: 21 (token) lines 88-90,92-109
archive:transcripts-v0.3.0/s2-milestone/nesquena__hermes-webui-330_interface__B__1__a1.sessions/--testbed--__session-93d83689-ea60-433a-b007-c2ed9b5c97cd__session.v4.jsonl: 2 (token) line 636
```