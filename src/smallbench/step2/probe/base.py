"""Shared plumbing for the Step 2 probe tools (T-212 S1).

Every tool starts its own server through ``scripts/launch-server-step2.sh`` (the
``STEP2_LAUNCH_CMD`` script), under the shared GPU pre-flight of every GPU session, and writes
one ledger start/end pair per server start with the kind it is given and R25's reservation
(1.5 x the tool's expected server lifetime, at most 30 minutes; the lifetimes are stated in
docs/bench/step2/probe-tools.md). Raw request and response data is kept under
data/bench/probe/step2/<tool>-<UTC>/.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import time
import tomllib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import httpx

from ... import ledger
from .. import budget as budget_mod
from .. import configs, series
from ..preflight import preflight as default_preflight
from ..proxy import Proxy
from ..server import Step2Server

REPO_ROOT = Path(__file__).resolve().parents[4]
HEALTH_TIMEOUT_S = 900
MAX_RESERVE_MINUTES = 30.0
DEFAULT_SPEED_PROMPT = REPO_ROOT / "docs/recon/step2/speed-prompt.json"
DEFAULT_MTP_PROMPTS = REPO_ROOT / "docs/recon/step2/mtp-prompts.jsonl"
DEFAULT_SERVER_CONFIG = REPO_ROOT / "configs/bench/step2/server/qwen4-64k.toml"
SECTION_RE = re.compile(r"^\s*\[")
KEY_RE = re.compile(r"^([A-Za-z0-9_-]+)\s*=")


class Refusal(Exception):
    """A refused probe (usage, cap or missing input); ``escalate`` asks for wf escalation."""

    def __init__(self, message: str, *, escalate: bool = False):
        super().__init__(message)
        self.escalate = escalate


@dataclass
class Session:
    base_url: str
    host: str
    port: int
    run_dir: Path
    pid: int
    config_path: Path


@dataclass
class Deps:
    root: Path = REPO_ROOT
    server: object = None
    proxy: object = None
    preflight_fn: object = None
    ledger_path: Path = REPO_ROOT / "data/bench/gpu-ledger-step2.jsonl"
    raw_root: Path = REPO_ROOT / "data/bench/probe/step2"
    budget: dict = field(default_factory=dict)
    arms: dict = field(default_factory=dict)
    model: dict = field(default_factory=dict)
    now: object = None
    sleep: object = time.sleep
    vram: object = None
    paging: object = None

    def __post_init__(self):
        if self.server is None:
            self.server = Step2Server(self.root)
        if self.proxy is None:
            self.proxy = Proxy(self.root)
        if self.preflight_fn is None:
            self.preflight_fn = default_preflight
        if not self.budget:
            self.budget = budget_mod.load_budget(self.root / "configs/bench/step2/budget.toml")
        if not self.arms:
            self.arms = configs.load_arms(self.root / "configs/bench/step2/arms.toml")
        if not self.model:
            path = self.root / "configs/bench/step2/model.toml"
            self.model = tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        if self.now is None:
            self.now = lambda: datetime.now(UTC)
        if self.vram is None:
            self.vram = VramSampler()
        if self.paging is None:
            self.paging = default_paging


def utc_stamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")


def reserve_minutes(expected_minutes: float) -> float:
    """R25: 1.5 x the expected server lifetime, at most 30 minutes."""
    return min(MAX_RESERVE_MINUTES, 1.5 * expected_minutes)


def run_token() -> str:
    """A filesystem-safe token unique per call, so a repeated candidate starts a fresh run."""
    return f"{utc_stamp()}-{time.time_ns() % 1_000_000_000:09d}"


def safe_label(label: str) -> str:
    """A run id / filename part: candidate names may contain '/' (batch/ubatch)."""
    return re.sub(r"[^A-Za-z0-9._-]+", "-", label).strip("-") or "probe"


@contextlib.contextmanager
def server_session(
    deps: Deps,
    *,
    tool: str,
    config_path: Path,
    kind: str,
    raw_dir: Path,
    expected_minutes: float,
    overrides: dict | None = None,
    extra_env: dict | None = None,
    run_id: str | None = None,
):
    """Pre-flight, ledger start, launch, yield the session, stop and ledger end."""
    counted = deps.budget.get("counted", [])
    uncounted = deps.budget.get("uncounted", {})
    if kind not in counted and kind not in uncounted:
        raise Refusal(f"unknown D26 ledger kind {kind!r}")
    reserve = reserve_minutes(expected_minutes)
    if kind not in counted:
        used = ledger.total_seconds(deps.ledger_path, kind=kind)
        ok, reason = budget_mod.check_uncounted(kind, used, reserve, deps.budget)
        if not ok:
            raise Refusal(reason, escalate=True)
    raw_dir.mkdir(parents=True, exist_ok=True)
    prepared = prepare_config(config_path, overrides or {}, raw_dir / "configs" / f"{tool}.toml")
    run_id = run_id or f"probe-{safe_label(tool)}-{run_token()}"
    with deps.preflight_fn() as holder:
        start_id = ledger.start(f"probe {tool}", reserve, kind=kind, path=deps.ledger_path)
        started = deps.now()
        launch = None
        try:
            with _env(extra_env or {}):
                launch = deps.server.launch(prepared, run_id, HEALTH_TIMEOUT_S, holder)
            yield Session(
                base_url=f"http://{launch['host']}:{launch['port']}",
                host=launch["host"],
                port=int(launch["port"]),
                run_dir=Path(launch["run_dir"]),
                pid=int(launch["pid"]),
                config_path=prepared,
            )
        finally:
            if launch is not None:
                with contextlib.suppress(Exception):
                    deps.server.stop(launch["run_dir"])
            elapsed = max(0.0, (deps.now() - started).total_seconds())
            ledger.end(start_id, elapsed, path=deps.ledger_path)


@contextlib.contextmanager
def _env(values: dict):
    saved = {key: os.environ.get(key) for key in values}
    try:
        for key, value in values.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = str(value)
        yield
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def _toml_value(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        return json.dumps(value)
    if isinstance(value, list):
        return "[" + ", ".join(_toml_value(item) for item in value) + "]"
    raise TypeError(f"cannot write {type(value).__name__} into a server config")


def _key_index(lines: list[str], key: str) -> int | None:
    in_section = False
    for i, line in enumerate(lines):
        if SECTION_RE.match(line):
            in_section = True
        elif not in_section:
            m = KEY_RE.match(line)
            if m and m.group(1) == key:
                return i
    return None


def _section_start(lines: list[str]) -> int:
    for i, line in enumerate(lines):
        if SECTION_RE.match(line):
            return i
    return len(lines)


def prepare_config(config_path: Path, overrides: dict, dest: Path) -> Path:
    """Write a copy of the server config with top-level overrides; None removes a key."""
    lines = Path(config_path).read_text(encoding="utf-8").splitlines()
    for key, value in overrides.items():
        index = _key_index(lines, key)
        if value is None:
            if index is not None:
                del lines[index]
            continue
        new_line = f"{key} = {_toml_value(value)}"
        if index is None:
            lines.insert(_section_start(lines), new_line)
        else:
            lines[index] = new_line
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return dest


def _server_section(path: Path) -> dict:
    return tomllib.loads(Path(path).read_text(encoding="utf-8"))


def read_config(path: Path) -> dict:
    return _server_section(path)


def client(base_url: str) -> httpx.Client:
    """No read timeout: probe requests generate up to 2,048 tokens (D31's proxy rule)."""
    return httpx.Client(base_url=base_url, timeout=httpx.Timeout(None, connect=10.0))


def chat(http: httpx.Client, body: dict) -> dict:
    response = http.post("/v1/chat/completions", json=body)
    response.raise_for_status()
    return response.json()


def apply_template(http: httpx.Client, body: dict) -> str:
    response = http.post("/apply-template", json=body)
    response.raise_for_status()
    return str(response.json().get("prompt", ""))


def tokenize(http: httpx.Client, text: str) -> int:
    response = http.post("/tokenize", json={"content": text})
    response.raise_for_status()
    data = response.json()
    tokens = data.get("tokens")
    return len(tokens) if isinstance(tokens, list) else int(data.get("n_tokens") or 0)


def chat_body(
    messages: list[dict],
    *,
    sampling: dict,
    effort_field: str,
    level: str | None = "high",
    max_tokens: int,
    cache_prompt: bool = False,
    temperature: float | None = None,
    top_k: int | None = None,
    budget_field: str | None = None,
    budget: int | None = None,
    logprobs: bool = False,
) -> dict:
    body = {
        **sampling,
        "messages": messages,
        "max_tokens": max_tokens,
        "stream": False,
        "cache_prompt": cache_prompt,
    }
    if temperature is not None:
        body["temperature"] = temperature
    if top_k is not None:
        body["top_k"] = top_k
    if level:
        body[effort_field] = level
    if budget_field and budget is not None:
        body[budget_field] = budget
    if logprobs:
        body["logprobs"] = True
        body["top_logprobs"] = 2
    return body


def timings(response: dict) -> dict:
    value = response.get("timings")
    return value if isinstance(value, dict) else {}


def cache_n(response: dict) -> int:
    value = timings(response).get("cache_n")
    if value is None:
        value = (response.get("usage") or {}).get("prompt_tokens_details", {}).get("cached_tokens")
    return int(value or 0)


def message(response: dict) -> dict:
    choices = response.get("choices") or []
    return (choices[0] if choices else {}).get("message") or {}


def content(response: dict) -> str:
    return str(message(response).get("content") or "")


def token_logprobs(response: dict) -> list[dict]:
    """llama-server's OpenAI-style logprobs.content, or [] when not requested."""
    choices = response.get("choices") or []
    logprobs = (choices[0] if choices else {}).get("logprobs") or {}
    entries = logprobs.get("content") or []
    return [entry for entry in entries if isinstance(entry, dict)]


def d21_sampling(deps: Deps) -> dict:
    """D21's thinking-mode sampling from configs/bench/step2/model.toml."""
    values = (deps.model.get("sampling") or {}).get("thinking") or {}
    keys = ("temperature", "top_p", "top_k", "min_p", "presence_penalty", "repetition_penalty")
    return {key: values[key] for key in keys if key in values}


def effort_field(deps: Deps) -> str:
    return str(deps.arms.get("effort_field") or "reasoning_effort")


def budget_field(deps: Deps) -> str:
    return str(deps.arms.get("budget_field") or "none")


def load_speed_prompt(path: Path) -> str:
    """R32's fixed prompt: a JSON object with a ``prompt`` string (built by T-215)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    text = data.get("prompt") if isinstance(data, dict) else None
    if not isinstance(text, str) or not text:
        raise Refusal(f"{path}: expected a JSON object with a non-empty 'prompt'")
    return text


def load_prompts(path: Path) -> list[str]:
    """R33's 20 fixed prompts: one JSON object per line with a ``prompt`` string."""
    prompts = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        data = json.loads(line)
        text = data.get("prompt") if isinstance(data, dict) else None
        if not isinstance(text, str) or not text:
            raise Refusal(f"{path}: every line needs a non-empty 'prompt'")
        prompts.append(text)
    return prompts


def write_raw(raw_dir: Path, name: str, data: dict) -> Path:
    raw_dir.mkdir(parents=True, exist_ok=True)
    path = raw_dir / name
    path.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    return path


def median(values: list[float]) -> float:
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def percentile(values: list[float], share: float) -> float:
    """Nearest-rank percentile."""
    ordered = sorted(values)
    if not ordered:
        raise ValueError("percentile of no values")
    rank = max(1, int(round(share * len(ordered))))
    return ordered[min(len(ordered) - 1, rank - 1)]


def main_checkout(root: Path = REPO_ROOT) -> Path:
    return series.main_checkout(root)


def mtp_head_path(deps: Deps) -> Path:
    entry = deps.model.get("mtp_head") or {}
    path = entry.get("path")
    if not path:
        raise Refusal("model.toml has no [mtp_head].path for --head q8")
    return main_checkout(deps.root) / path


class VramSampler:
    """Peak used VRAM while a request runs (nvidia-smi, query only)."""

    def __init__(self, interval_s: float = 0.5):
        self.interval_s = interval_s

    def _used_total(self) -> tuple[int, int]:
        import subprocess

        p = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=memory.used,memory.total",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
        )
        used, total = p.stdout.strip().splitlines()[0].split(",")
        return int(used), int(total)

    def run(self, action):
        """Call ``action()`` while sampling; return (peak_used_mib, min_free_mib, action_result)."""
        import threading

        peak = [0]
        total = [0]
        stop = threading.Event()

        def loop():
            while not stop.is_set():
                with contextlib.suppress(Exception):
                    used, whole = self._used_total()
                    peak[0] = max(peak[0], used)
                    total[0] = whole
                stop.wait(self.interval_s)

        thread = threading.Thread(target=loop, daemon=True)
        thread.start()
        try:
            result = action()
        finally:
            stop.set()
            thread.join(timeout=5)
        min_free = total[0] - peak[0] if total[0] else 0
        return peak[0], min_free, result


def major_faults(pid: int) -> int:
    try:
        fields = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8").rsplit(")", 1)[1].split()
        return int(fields[9])  # majflt (field 12 counting from 1; fields[9] after comm)
    except (OSError, IndexError, ValueError):
        return 0


def swap_used_mib() -> float:
    try:
        values = {}
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            key, _, rest = line.partition(":")
            values[key] = float(rest.strip().split()[0])
        return (values.get("SwapTotal", 0.0) - values.get("SwapFree", 0.0)) / 1024.0
    except (OSError, IndexError, ValueError):
        return 0.0


def cached_hub(task_id: str, cache_root: Path) -> Path:
    """A dev task's hub directory that must already be cached: the probe never downloads."""
    dest = Path(cache_root) / task_id
    if not (dest / "tests" / "test.sh").exists():
        raise Refusal(
            f"paging check: {task_id} is not in {cache_root}; download it before the probe"
        )
    return dest


def default_paging(deps: Deps, session: Session, sampling: dict, effort: str) -> dict:
    """Decode speed, swap growth and major faults while two dev tasks' test suites run."""
    from ...admit.checks import ContainerRunner, eval_run
    from ..loader import load_campaign_task

    tasks = []
    manifest = json.loads((deps.root / "data/bench/sets/dev.json").read_text(encoding="utf-8"))
    for entry in manifest.get("tasks", [])[:2]:
        tasks.append(load_campaign_task("s2-dev", entry["id"], deps.root, hub=cached_hub))
    runner = ContainerRunner()
    results = []

    def suite(task):
        results.append(eval_run(runner, task.image, task.hub_dir, solve=False, timeout_sec=600))

    import threading

    threads = [threading.Thread(target=suite, args=(task,), daemon=True) for task in tasks]
    for thread in threads:
        thread.start()
    deps.sleep(90)  # let both suites start
    swap_before = swap_used_mib()
    faults_before = major_faults(session.pid)
    http = client(session.base_url)
    try:
        body = chat_body(
            [{"role": "user", "content": "Write a short paragraph about testing."}],
            sampling=sampling,
            effort_field=effort,
            max_tokens=128,
        )
        response = chat(http, body)
    finally:
        http.close()
    swap_growth = max(0.0, swap_used_mib() - swap_before)
    faults = max(0, major_faults(session.pid) - faults_before)
    for thread in threads:
        thread.join(timeout=1800)
    return {
        "decode_paging": float(timings(response).get("predicted_per_second") or 0.0),
        "swap_growth_mib": swap_growth,
        "major_faults": faults,
        "containers": len(results),
    }
