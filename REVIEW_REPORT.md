# Review T-225 (cycle 1)

## Model

Running as: deepseek-v4.1-flash-1214. The same model executed the task; every statement below
was re-derived from the card, `docs/decisions.md` (E-090, E-091, E-092), the committed
evidence, the diffs `729157c..HEAD`, and commands I re-ran — not from the executor's chat
reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-225` myself: run 2 appended to
`.workflow/acceptance/T-225.json` (commit `5b268c7`, 2026-12-20T13:38:02Z to 13:49:14Z),
**failures: 0**. Evidence hashes printed and matching the committed files:
`docs/recon/scrub-report-step2.md` `92ef6fcfbc67`, `docs/recon/step2/split-rehearsal.md`
`067cd1f3105b`, `scripts/release-check.sh` `60f7cf00d491`.

| item | verdict | note |
|---|---|---|
| A1 | PASS | Re-ran `bash scripts/release-check.sh && shellcheck scripts/release-check.sh`; exit 0, 316.7 s, output 3,939 bytes. Check `a` to `k` compared against the pre-task base (`729157c`): removals are only check f's old `os.walk` loop (E-090 rule 3); additions are only check b's allowlist entries (E-090 rule 1, E-091 rule 3), check f's `git ls-files` scope (E-090 rule 3) and new checks `l`–`q`. Checks `g`–`k` code is unchanged. |
| A2 | PASS | Re-ran the no-identity `BENCH_CI_CMD`; exit 0, 355.0 s, output 9,952 bytes. Independently re-ran `uv run ruff check effortctl` (`All checks passed!`) and `uv run ruff format --check effortctl` (`23 files already formatted`); 49 effortctl tests pass in the S4 log (the new rename regression test is parametrized for `effortctl-rehearsal` and `re-effortctl`). |
| A3 | PASS | Re-ran: report non-empty; tracked `f45e69333876…` equals `sha256sum data/bench/release/transcripts-v0.3.0.tar.zst`; archive size 172,075,882 bytes < 2,147,483,648. |
| A4 | PASS | Re-ran `grep -qE '^Result: split rehearsal PASS$' docs/recon/step2/split-rehearsal.md`; exit 0 (file ends with that line). |
| A5 | PASS | Manual claims re-derived: (1) earlier checks intact except the decision-authorized b/f changes above; (2) new checks cover the archive contents (l scans every member; f scans the v0.2.0 archive), archive size/allowlist (n), and 100.64.0.0/10 (l regex); (3) p's patterns are the card's, and 0 of 455 commits since `v0.2.0` match; (4) pattern scan of the scrub report, rehearsal doc and script found 0 secret/Tailscale matches, and check a's identity scan passes; (5) independent archive read: 1,240 files + 248 directory entries, 54 Tier A and 15 Tier B tasks, 23 `<redacted:SK_TOKEN:E-091>` markers in the 2 named members (21+2), all marked JSON lines parse, 0 `sk-` matches and 0 authorization/Tailscale matches, 668 `KEY_VALUE` matches all with the single allowlisted hash `3a3bfc52e175…` (236 in `nesquena…1818`, 432 in `…330_interface`), and that hash is present in each task's repository at its base commit (`a8de4e7c`, `9c44d0cf`); the 17 pinned versions match umbrella `uv.lock` with 0 differences; history count at `85169d9`/`edef0f9` is 11/13 commits as recorded; no split branch or rehearsal commit exists in the repo, origin is unchanged, and both `/tmp` rehearsal clones are gone. |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-DOC | `docs/recon/scrub-report-step2.md:75,76,86,90` vs current run 2 counts / `git rev-list --all` | The "Counts observed" table is a snapshot from a run before later T-225 commits: it says `a` 2,385 tracked files (now 2,386; `split-rehearsal.md` added after), `b` 986 commits (now 995), `l` 1,235 workspace files (now 1,236; the E-092 regression test added after), `p` 446 commits (now 455; even at the report's own commit `85169d9` the count is 447 because the run preceded the report commit). The passes are unaffected and checks `b`/`p` counts move with every commit. Add the commit at which the table's counts were observed (or refresh the table and name the snapshot commit) so the doc and acceptance output do not appear to contradict each other. |
| F-2 | NOTE | FIX-DOC | `docs/recon/scrub-report-step2.md:111-115`; `scripts/release-check.sh:89-90,106-109`; `git show 2512562 --stat` | E-091 rule 3 asked the `escalations/E-045.md` replacement to be committed on its own; `wfhandoff record` swept it into `2512562` ("workflow: record E-091 decision"), which also holds `docs/decisions.md` and kit state. The scrub report and check b comment both disclose this, and the allowlist pair is path-scoped, so no other content of that commit is exempted; check b passes. No change needed unless the planning chat wants the deviation noted in E-091's own record; history must not be rewritten. |
| F-3 | NOTE | FIX-CODE | `effortctl/scripts/rename.sh:36-46`; `effortctl/tests/test_rename_contains_old_name.py` | For a hyphenated new name, the special-case context rules only rewrite top-of-line `import effortctl`, `from effortctl `, `effortctl.` and `src/effortctl`; an indented `import effortctl` or `import effortctl as x` would fall through to the general project-name substitution and become hyphenated invalid syntax. No such import exists in `effortctl/` and both E-092 test names pass, so this is a latent edge only; add patterns if `rename.sh` is reused on code with those import forms. (Also, for hyphenated new names not containing the old name the fix now emits a hyphenated project name where the old two-pass script emitted underscores; the new output is the intended one and existing tests pass.) |

## Task verdict

accepted

## What I did not verify

- I did not re-run the S3 split rehearsal itself: both `/tmp` rehearsal clones are deleted, so
  I could not independently re-derive the `git remote -v` empty output or the exact split
  commit hashes. I verified the recorded history counts (`git rev-list --count <commit> --
  effortctl` gives 11 at `85169d9` and 13 at `edef0f9`), the 17 version pins against umbrella
  `uv.lock` (0 mismatches), and the rename/test behaviour through acceptance run 2; I did not
  re-run `git subtree split` or re-create a new repository.
- I did not verify external GitHub state or whether any push ever occurred; I checked only
  local refs, remotes and the absence of rehearsal commits/refs in this repository.
- I did not re-derive text 2's absence from the cached repository's history beyond the E-091
  record; I verified the archive contains 0 residual `sk-` pattern matches and exactly 23
  redaction markers whose JSON lines parse.
- I did not capture the full pytest log from acceptance run 2 (the kit stores output hashes and
  byte counts only); exit code 0 and 9,952 bytes matched the earlier S4 log size, and I re-ran
  the effortctl lint/format checks directly.
- I did not re-read every byte of the 172 MB archive by hand; I scanned all text members with
  the check-l regexes, tar metadata, member/task counts and the 2 redacted members' JSON lines.
- One earlier acceptance attempt (background job `bl1xkxiv4`) was killed by the tool's
  10-minute background limit during A2; I cleaned up its orphaned `mock_llama_server` fixture
  and re-ran the complete `wf.sh accept T-225` as run 2 (above). No tracked file other than
  `.workflow/acceptance/T-225.json` was changed by the re-runs.