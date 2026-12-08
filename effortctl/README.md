# effortctl

A localhost HTTP proxy for llama-server. It forwards every request to the server and
logs each request and response in full; in policy mode it additionally sets a reasoning
effort level and a per-request reasoning budget on selected request classes.

This is a working name. The tool is built inside the umbrella repository and is split
into its own repository at release (see `docs/design.md` and `CHANGELOG.md`).

## Use

```
effortctl serve --listen 127.0.0.1:9932 --upstream http://127.0.0.1:9931 \
    --mode passthrough --log run/proxy.jsonl [--policy FILE] [--reattach-reasoning] \
    [--enforce-effort LEVEL --effort-field NAME] [--strip-sampling]
```

- `passthrough` forwards bytes unchanged unless a D23/R30 flag is set.
- `policy` also sets the policy's effort and budget fields per request.

`GET /effortctl/health` answers `{"ok": true}`.

## Layout

- `src/effortctl/` — code
- `policies/` — policy TOML files
- `docs/design.md` — modes, flags, log schema, policy format
- `docs/dependencies.md` — locked dependencies and licences
- `scripts/rename.sh NEWNAME` — rename the project and package