# SWE-smith: adopt or build (T-208 S1, D25)

Date: 2026-12-08. Executor: see docs/recon/executor-model.txt (D27).

<!-- sources: data/bench/sets/dev.json, data/bench/sets/milestone.json -->

D25 asks whether SWE-smith's procedural bug generators can be used as an isolated tool:
permissive licence, a release at least 7 days old, runs offline on our images, and needs no
API key. Every fact below was read from the upstream repository or its APIs on 2026-12-08;
the URLs are named so the reading can be repeated. D25's rule is that any doubt means BUILD.

## 1. Repository, licence and releases

- Repository: `https://github.com/SWE-bench/SWE-smith`. The GitHub API
  (`/repos/SWE-bench/SWE-smith`) reports licence `mit` (SPDX `MIT`, "MIT License"),
  default branch `main`, last push 2026-11-23.
- Licence in the README: "MIT. Check `LICENSE` for more information." The PyPI metadata for
  the `swesmith` package also carries the MIT text. A permissive licence: **passes**.
- Releases. The GitHub releases API (`/repos/SWE-bench/SWE-smith/releases`) returns an empty
  list: the project has **no GitHub releases**. The tag list and the PyPI upload date read
  from the GitHub tags API and `https://pypi.org/pypi/swesmith/json` on 2026-12-08:

  ```
  tags (newest first): v0.0.6, v0.0.5, v0.0.2, v0.0.1
  v0.0.6 commit: 057f0478b691, 2025-07-22Z
  PyPI newest release: 0.0.9, uploaded 2026-02-27T01:06:11
  ```

  Either reading gives a release far older than 7 days before 2026-12-08: **passes**.

## 2. What the procedural generators actually require

The documented entry point is (README, "Procedural Modification"):

```bash
python -m swesmith.bug_gen.procedural.generate $repo \
  --max_bugs 10
```

`swesmith/bug_gen/procedural/generate.py` (read at `main` on 2026-12-08; see the tag
values quoted above) starts with

```python
rp = registry.get(repo)
rp.clone()
entities = rp.extract_entities()
```

- **The repository must be registered.** `swesmith/profiles/base.py` implements
  `Registry.get` as `cls = self.data.get(key)` followed by
  `raise KeyError(f"No profile registered for key: {key}")`. The registry is populated only
  by the hand-written profiles in `swesmith/profiles/python.py` and the other language
  modules (the "250+ Environments" of the README). It does not accept an arbitrary local
  checkout or an arbitrary repository name.
- **It clones from SWE-smith's own mirror, over the network.** `RepoProfile.clone` raises
  `ValueError("Mirror clone repo must be created first (call .create_mirror)")` when the
  mirror is absent, then runs `git clone {self.mirror_url} {dest}`; the push URL is reset to
  the mirror's SSH URL. The input is a SWE-smith mirror clone, not the task image's
  `/testbed` checkout at our admitted base commit.
- **Its validation environments are its own Docker images.** The README states "SWE-smith
  requires Docker to create execution environments" and points to "one Docker image per repo"
  in `SWE-bench/SWE-smith-envs`; the task-instance workflow loads those images. Tier B may
  not download a new image (D25), and ours are the SWE-rebench images the admission job
  already recorded.
- **The LM generators want an LLM provider.** `swesmith/bug_gen/llm/` drives `litellm` with
  model names such as `openai/gpt-4o` and `anthropic/claude-3-7-sonnet-20250219` (README
  commands); the package's `generate` extra also pulls `docker`, `ghapi`, `swebench` and the
  tree-sitter grammars. Only the procedural generators are in scope for D25, and they still
  fail the offline-repository requirement above.
- **Our repositories are not in its registry.** `dev.json` and `milestone.json` together
  name 52 distinct repositories. Reading `swesmith/profiles/python.py` at `main` and
  searching it for each repository name finds exactly one: `pandas-dev/pandas`. The other
  51 would raise the `KeyError` above before any mutation is generated. Running the same
  search for the whole set is recorded here as the check:
  <!-- derived: substring search of each repository string in swesmith/profiles/python.py at main, 2026-12-08 -->

## 3. Result

| D25 condition | Finding | Pass? |
|---|---|---|
| permissive licence | MIT | yes |
| a release at least 7 days old | the newest PyPI upload (quoted above) is far older than the rule; no GitHub release | yes |
| runs offline on our images | requires a registered SWE-smith profile and a network clone of its mirror; uses its own per-repo Docker images | no |
| needs no API key | procedural generators need none, but the package's generation path and the documented issue generation use `litellm` credentials; and the offline requirement already fails | n/a |

The generators cannot run against our admitted images and 51 of our 52 repositories have no
profile with which to run at all. This is not a doubt, it is a structural mismatch with D25's
"runs offline on our images". SWE-smith is therefore not adopted.

Result: BUILD

The built tool is a standard-library AST mutator in `src/smallbench/tierb/mutate.py` with
D25's change kinds (operator swap, off-by-one, removed condition, swapped arguments, wrong
default, removed statement), run against the repository checkout already inside each admitted
image. Nothing from SWE-smith is downloaded, installed or added to `pyproject.toml`.