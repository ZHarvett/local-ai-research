# T-225 S3 split rehearsal (2026-12-20)

Rehearsal of splitting `effortctl` out of the umbrella repository, in a fresh clone under
`/tmp`, never touching GitHub. Every command ran with the identity variables unset and
`GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1`; the only commits made used
`-c user.name=split-rehearsal -c user.email=split@example.invalid`. No remote was pushed or
configured for the new repository.

## Clone and subtree split

- Fresh clone:
  `git clone --no-hardlinks /mnt/data/local-ai-research /tmp/local-ai-research-t225-split-a/umbrella`
  at umbrella `HEAD` `85169d9` ("T-225: apply E-091 rules to sources line, archive redaction
  and check b").
- Subtree split:
  `git -c user.name=split-rehearsal -c user.email=split@example.invalid subtree split --prefix=effortctl -b split-effortctl`
  created branch `split-effortctl` at `6d82180ef850f0b112aa75ff78e48cf47595474b`.
- History length of the split branch: 11 commits (`git rev-list --count split-effortctl` = 11;
  newest `6d82180 T-224: set effortctl version to 0.1.0 (E-088)`).
- New repository from the branch:
  `git init -q -b main` in `/tmp/local-ai-research-t225-split-a/rehearsal`, then
  `git fetch -q /tmp/local-ai-research-t225-split-a/umbrella split-effortctl`, then
  `git checkout -q -b main FETCH_HEAD`. `git remote -v` printed nothing. History length 11.

## Rename

- Command: `bash scripts/rename.sh effortctl-rehearsal` (exit 0).
- **Rename result: FAIL.** The package directory moved to `src/effortctl_rehearsal/` (the
  import name), but the project name, package path, console script and Python imports were
  rewritten as `effortctl-rehearsal_rehearsal`:
  - `pyproject.toml`: `name = "effortctl-rehearsal_rehearsal"`,
    `effortctl-rehearsal_rehearsal = "effortctl-rehearsal_rehearsal.cli:main"`,
    `packages = ["src/effortctl-rehearsal_rehearsal"]` (the directory is
    `src/effortctl_rehearsal`);
  - Python imports became invalid syntax, for example
    `from effortctl-rehearsal_rehearsal.policy import load_policy` in `tests/support.py` and
    the other test modules.
- Cause: `scripts/rename.sh` runs `sed s/$old_import/$new_import/g` (`effortctl` ->
  `effortctl_rehearsal`) and then `sed s/$old/$new/g` (`effortctl` -> `effortctl-rehearsal`)
  in sequence. Because the new name starts with the old name, the second substitution also
  rewrites the `effortctl` inside the newly written `effortctl_rehearsal`, producing
  `effortctl-rehearsal_rehearsal`.
- Commit: `git -c user.name=split-rehearsal -c user.email=split@example.invalid add -A` and
  `git -c user.name=split-rehearsal -c user.email=split@example.invalid commit -m "Rename to effortctl-rehearsal"`
  -> `ef80717`, author and committer `split-rehearsal <split@example.invalid>`. Total history
  length after the rename commit: 12 commits.

## Constraints and version comparison

- Generated `constraints.txt` from the umbrella `uv.lock` with the exact version of every
  package in effortctl's dependency closure (runtime `aiohttp`, dev `pytest` and `ruff`, and
  their transitive dependencies): 17 packages.
  - `aiohappyeyeballs==2.7.1`, `aiohttp==3.14.5`, `aiosignal==1.4.0`, `attrs==26.1.0`,
    `colorama==0.4.6`, `frozenlist==1.8.0`, `idna==3.20`, `iniconfig==2.3.1`,
    `multidict==7.2.1`, `packaging==26.3`, `pluggy==1.7.0`, `propcache==0.5.4`,
    `pygments==2.21.0`, `pytest==9.2.0`, `ruff==0.17.4`, `typing-extensions==4.16.0`,
    `yarl==1.25.1`.
- `uv lock --constraint constraints.txt`: exit 2, `uv 0.13.13` has no `--constraint` option
  for `uv lock` (`error: unexpected argument '--constraint' found`).
- A `uv.toml` with `constraint-dependencies` was discovered as workspace configuration but
  not applied by `uv lock` (resolved 18 packages, 4 versions different from the umbrella:
  `idna` 3.22 vs 3.20, `multidict` 7.3.0 vs 7.2.1, `packaging` 26.4 vs 26.3, `ruff` 0.17.8
  vs 0.17.4).
- Applied the generated constraints in the umbrella's own mechanism, by appending
  `[tool.uv] constraint-dependencies` with the 17 lines to the rehearsal `pyproject.toml`,
  then ran `uv lock` (exit 0): `Resolved 18 packages in 2ms`.
- Version comparison against the umbrella `uv.lock`: 17 constrained packages, **0 version
  differences**; the only other package in the new lock is the project itself
  (`effortctl-rehearsal-rehearsal` 0.1.0). Every measured version matches.

## Tests, ruff and ruff format --check

All three ran in the rehearsal repository with the no-identity environment and
`UV_CACHE_DIR=/mnt/data/local-ai-research/data/bench/cache/uv`:

- `uv run pytest -q`: exit 2. 9 collection errors (`tests/test_flags.py`,
  `tests/test_forwarding.py`, `tests/test_logging.py`, `tests/test_policy.py`,
  `tests/test_policy_v1.py`, `tests/test_policy_v2.py`, `tests/test_proxy_disconnect.py`,
  `tests/test_timeout.py`, `tests/test_turns.py`), each a `SyntaxError: invalid syntax` on
  the hyphenated `from effortctl-rehearsal_rehearsal...` imports.
- `uv run ruff check`: exit 1, 21 errors (`invalid-syntax` on the same hyphenated imports
  plus three E501 line-length errors caused by the longer rewritten names).
- `uv run ruff format --check`: exit 2, 1 file would be reformatted
  (`tests/test_rename.py:36` line length after the rewrite).
- Test result: FAIL; the failures are consequences of the failed rename.

## Cleanup

- Rehearsal clone, split repository and scratch dirs under
  `/tmp/local-ai-research-t225-split-a` were deleted after recording these results (no
  remote, push or GitHub contact occurred).

Result: split rehearsal FAIL rename: scripts/rename.sh rewrote the new name as effortctl-rehearsal_rehearsal (hyphenated Python imports, wrong package path), so tests and ruff fail