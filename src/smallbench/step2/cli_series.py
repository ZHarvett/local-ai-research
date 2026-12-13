"""``smallbench step2 series plan|run|status|set-scope|verify`` (T-210 S1)."""

from __future__ import annotations

import sys
from pathlib import Path

from . import series


def register_step2(subparsers) -> None:
    p = subparsers.add_parser("series", help="Step 2 series runner (D30, D35)")
    sub = p.add_subparsers(dest="series_command", required=True)

    q = sub.add_parser("plan", help="write the series' campaign or dev plan")
    q.add_argument("series")
    q.set_defaults(func=_plan)

    q = sub.add_parser("run", help="run a series session (R25 to R27)")
    q.add_argument("series")
    q.add_argument("--check", choices=["identity", "ready"], help="run a start check and exit")
    q.add_argument("--quiet-mean", type=float, help="the start quiet check's CPU mean")
    q.add_argument("--uv", help="the uv path scripts/step2-campaign.sh found")
    q.add_argument("--log", help="the session log path (for the health check)")
    q.set_defaults(func=_run)

    q = sub.add_parser("status", help="print the one status line")
    q.add_argument("series")
    q.set_defaults(func=_status)

    q = sub.add_parser("derive", help="derive settled/excluded units from the records (E-078)")
    q.add_argument("series")
    q.set_defaults(func=_derive)

    q = sub.add_parser("set-scope", help="write scope.json or reduce the scope to done")
    q.add_argument("series")
    q.add_argument("--cap-minutes", type=float)
    q.add_argument("--tierb-runs-per-arm", type=int)
    q.add_argument("--rule")
    q.add_argument("--decision")
    q.add_argument("--reduce-to-done", action="store_true")
    q.set_defaults(func=_set_scope)

    q = sub.add_parser("verify", help="exit 0 only if COMPLETE and every unit is settled")
    q.add_argument("series")
    q.set_defaults(func=_verify)

    q = sub.add_parser("authorize-change", help="append an R24 segment under a decision")
    q.add_argument("series")
    q.add_argument("--decision", required=True)
    q.set_defaults(func=_authorize_change)

    q = sub.add_parser(
        "rebaseline-identity", help="record an R23 identity entry under a decision (E-079)"
    )
    q.add_argument("series")
    q.add_argument("--decision", required=True)
    q.add_argument("--dry-run", action="store_true")
    q.set_defaults(func=_rebaseline_identity)

    q = sub.add_parser("reset-stale", help="R27 crash recovery")
    q.add_argument("series")
    q.set_defaults(func=_reset_stale)


def _roots() -> tuple[Path, Path]:
    code_root = series.checkout_root()
    return code_root, series.main_checkout(code_root)


def _plan(args) -> int:
    code_root, data_root = _roots()
    try:
        paths = series.write_plan(args.series, code_root=code_root, data_root=data_root)
    except (KeyError, OSError, RuntimeError, ValueError) as e:
        print(f"plan: {e}", file=sys.stderr)
        return 1
    for path in paths:
        print(f"PLAN {path}")
    return 0


def _run(args) -> int:
    code_root, data_root = _roots()
    if args.check:
        return _check(args, code_root, data_root)
    deps = series.Deps(
        data_root=data_root,
        code_root=code_root,
        quiet_mean=args.quiet_mean,
        uv=args.uv,
        log_path=args.log,
    )
    try:
        return series.run_session(args.series, deps, uv=args.uv)
    except (KeyError, OSError, RuntimeError, ValueError) as e:
        print(f"run: {e}", file=sys.stderr)
        return 2


def _check(args, code_root: Path, data_root: Path) -> int:
    """The script's Python-side start checks, in the card's order."""
    cfg = series.load_series(code_root)
    if args.series not in cfg:
        print(f"unknown series {args.series!r}")
        return 1
    status = series.read_json(series.sessions.status_path(data_root, args.series))
    if args.check == "identity":
        first_commit = status.get("first_commit")
        if not first_commit:
            first_commit = series._git(data_root, ["rev-parse", "HEAD"])
        baseline = series.r24_baseline(status) or first_commit
        reason = series.r24_reason(data_root, baseline)
        if reason:
            print(reason)
            return 1
        ok, detail, _ = series.compare_identity(data_root, full=True, series=args.series)
        if detail == "absent" and "campaigns" in cfg[args.series]:
            print("R23: data/bench/env/step2-baseline.json is missing")
            return 1
        if not ok:
            print(f"R23 {detail}")
            return 1
        print("CHECK identity OK")
        return 0
    # ready: arms configured, then the status
    arms = cfg[args.series].get("arms") or ["B", "E"]
    arms_cfg = _load_arms(code_root)
    for arm in arms:
        entry = arms_cfg.get("arms", {}).get(arm)
        if not entry:
            print(f"arms.toml has no [{arm}] table")
            return 1
        server = Path(entry.get("server_config") or "")
        server = server if server.is_absolute() else code_root / server
        if not server.exists():
            print(f"arm {arm}: server config missing: {server}")
            return 1
        if entry.get("proxy_mode") not in ("passthrough", "policy"):
            print(f"arm {arm}: proxy_mode {entry.get('proxy_mode')!r} is not set")
            return 1
        policy = Path(entry.get("policy") or "")
        policy = policy if policy.is_absolute() else code_root / policy
        if not entry.get("policy") or not policy.exists():
            print(f"arm {arm}: policy file missing: {policy}")
            return 1
    allowed, reason = _status_allows(args.series, cfg[args.series], data_root)
    if not allowed:
        print(reason)
        return 1
    print("CHECK ready OK")
    return 0


def _load_arms(code_root: Path) -> dict:
    import tomllib

    return tomllib.loads((code_root / "configs/bench/step2/arms.toml").read_text())


def _status_allows(series_name: str, cfg: dict, data_root: Path) -> tuple[bool, str]:
    from . import sessions

    status = series.read_json(sessions.status_path(data_root, series_name))
    state = status.get("status", "NOT-STARTED")
    if state == "RUNNING":
        if sessions.runner_alive(data_root, series_name):
            return False, "the series is already RUNNING"
        return False, "STALE: the runner is gone; run reset-stale"
    if state == "COMPLETE":
        return False, "the series is COMPLETE"
    if (
        state == "INTERIM"
        and "campaigns" in cfg
        and not series.read_json(series.scope_path(data_root))
    ):
        return False, "INTERIM needs a scope decision (set-scope)"
    return True, "ok"


def _status(args) -> int:
    code_root, data_root = _roots()
    try:
        print(series.status_line(args.series, code_root=code_root, data_root=data_root))
    except KeyError:
        print(f"unknown series {args.series!r}", file=sys.stderr)
        return 1
    return 0


def _derive(args) -> int:
    code_root, data_root = _roots()
    try:
        print(series.derive_line(args.series, code_root=code_root, data_root=data_root))
    except KeyError:
        print(f"unknown series {args.series!r}", file=sys.stderr)
        return 1
    return 0


def _set_scope(args) -> int:
    code_root, data_root = _roots()
    try:
        series.set_scope(
            args.series,
            cap_minutes=args.cap_minutes,
            tierb_runs_per_arm=args.tierb_runs_per_arm,
            rule=args.rule,
            decision=args.decision,
            reduce_to_done=args.reduce_to_done,
            code_root=code_root,
            data_root=data_root,
        )
    except (KeyError, OSError, RuntimeError, ValueError) as e:
        print(f"set-scope: {e}", file=sys.stderr)
        return 2
    print(f"SCOPE {args.series} written")
    return 0


def _verify(args) -> int:
    code_root, data_root = _roots()
    try:
        code, problems = series.verify(args.series, code_root=code_root, data_root=data_root)
    except KeyError:
        print(f"unknown series {args.series!r}", file=sys.stderr)
        return 1
    for problem in problems:
        print(problem, file=sys.stderr)
    print(f"VERIFY {args.series} problems={len(problems)}")
    return code


def _authorize_change(args) -> int:
    code_root, data_root = _roots()
    try:
        segment = series.authorize_change(
            args.series,
            args.decision,
            code_root=code_root,
            data_root=data_root,
        )
    except (KeyError, OSError, RuntimeError, ValueError) as e:
        print(f"authorize-change: {e}", file=sys.stderr)
        return 2
    paths = ",".join(segment["paths"]) or "-"
    print(
        f"R24-SEGMENT {args.series} {segment['index']} "
        f"{segment['from_commit']}..{segment['to_commit']} "
        f"{segment['decision']} {paths}"
    )
    return 0


def _rebaseline_identity(args) -> int:
    code_root, data_root = _roots()
    try:
        line = series.rebaseline_identity(
            args.series,
            args.decision,
            code_root=code_root,
            data_root=data_root,
            dry_run=args.dry_run,
        )
    except (KeyError, OSError, RuntimeError, ValueError) as e:
        print(f"rebaseline-identity: {e}", file=sys.stderr)
        return 2
    print(line)
    return 0


def _reset_stale(args) -> int:
    code_root, data_root = _roots()
    try:
        result = series.reset_stale(args.series, code_root=code_root, data_root=data_root)
    except (KeyError, OSError, RuntimeError, ValueError) as e:
        print(f"reset-stale: {e}", file=sys.stderr)
        return 1
    print(f"RESET {args.series} status={result['status']} reason={result['reason']}")
    return 0
