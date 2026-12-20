# Changelog

## v0.1.0

Step 2 measured this code as version 0.1.0.dev0; E-088 set the version number to 0.1.0 after the measurement and changed nothing else.
After the measurement, E-092 fixed scripts/rename.sh, a release helper that is not part of the proxy, for new names that contain the old name.

First release of effortctl (working name), a localhost HTTP proxy for llama-server.

- Pass-through and policy proxy modes: in pass-through mode request and response bytes are
  forwarded unchanged; in policy mode the proxy sets only the per-request reasoning effort
  (when switching is cache-safe) and reasoning budget fields the policy allows.
- Streaming and non-streaming forwarding for every method and path, with a 10-second connect
  timeout and no read or total timeout upstream, and a local `GET /effortctl/health`.
- Full JSONL request/response logging: request id, mode, kind, turn class, the three D31
  delta times, `usage` and `timings`, the effort and budget fields as sent upstream, and the
  request and response bodies; request headers are never logged.
- D31 turn classifier (`first`, `compaction`, `error`, `repeat`, `success`, `other`) shared
  between both arms, with loader validation of policy TOML files.
- Flags: `--reattach-reasoning` (R30), `--enforce-effort LEVEL --effort-field NAME` and
  `--strip-sampling` (D23 fallbacks).
- Policies `passthrough.toml` and `v2.toml` from the Step 2 measurement, plus the rename
  script that moves the package, project and command names to a new repository at release.

Earlier development: 0.1.0.dev0 added the initial skeleton (pass-through and policy proxy
modes, full JSONL request/response logging, reasoning re-attachment, effort enforcement and
sampling stripping).