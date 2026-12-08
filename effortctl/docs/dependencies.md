<!-- sources: uv.lock, effortctl/pyproject.toml -->
# Dependencies

effortctl is a uv workspace member of the umbrella repository (root `pyproject.toml`,
`[tool.uv.workspace]`). Its only runtime dependency is `aiohttp`; adding the member
gained no package in `uv.lock` — the project's whole runtime closure was already in
the lock (it is a transitive dependency of `harbor`). This page records the closure
that effortctl now draws on, with each version and upload date taken from the
matching `[[package]]` entry in `uv.lock`, and each licence from the package's PyPI
JSON metadata (`https://pypi.org/pypi/<name>/json`, read 2026-12-08).

| Package | Version | Upload date (UTC) | Licence |
| --- | --- | --- | --- |
| aiohttp | 3.14.5 | 2026-10-11 | Apache-2.0 AND MIT |
| aiohappyeyeballs | 2.7.1 | 2026-07-01 | PSF-2.0 |
| aiosignal | 1.4.0 | 2025-07-03 | Apache-2.0 |
| attrs | 26.1.0 | 2026-03-19 | MIT |
| frozenlist | 1.8.0 | 2025-10-06 | Apache-2.0 |
| multidict | 7.2.1 | 2026-10-24 | Apache-2.0 |
| propcache | 0.5.4 | 2026-09-16 | Apache-2.0 |
| yarl | 1.25.1 | 2026-09-15 | Apache-2.0 |

`typing-extensions` is required by aiohttp only below CPython 3.13
(`python_full_version < '3.13'` in `uv.lock`); the repo's interpreter is 3.14.10, so
it is not part of this environment's closure.

## Checks

- `aiohttp==3.14.5` is the newest aiohttp release at least 7 days old at
  2026-12-08T19:58Z (the 7-day cutoff is 2026-12-01T19:58Z); the next newer release
  does not exist at that date. Its `requires-python` is `>=3.10`, which the repo's
  requirement (`>=3.12`, interpreter 3.14.10) satisfies.
- Every package above was uploaded more than 7 days before 2026-12-08.
- Every licence is permissive (MIT, Apache-2.0 or PSF-2.0).