#!/usr/bin/env bash
# T-013: read-only scrub and release checks. Exit 0 only if ALL checks pass:
#   a) scrub check over the publication paths (SCRUB_CMD, docs/recon/commands.env)
#   b) every commit and every path in the history, with the scrub module's own
#      patterns; findings allowlisted by commit and path only (D8; E-006 rule 4)
#   c) tools/check_doc_numbers.py on README.md, reports/baseline-report.md,
#      reports/writeup.md
#   d) no TODO-T010 placeholders in the publication paths
#   e) LICENSE and LICENSE-DATA.md exist
#   f) scrub (identity plus R19 secret patterns) over the Step 1 paths and
#      over the contents of the transcript archive
#   g) doc number checks on the Step 1 reports and docs
#   h) the transcript archive's SHA-256 and its tasks' D17 conditions
#   i) every dev and milestone task in docs/bench/ATTRIBUTION.md
#   j) no Co-Authored-By in commits since tag v0.1.0
#   k) no tracked file over 95,000,000 bytes and no transcript or patch tracked
# Prints locations only, never matched values. Writes nothing.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

fails=0
pass() { printf 'PASS: %s\n' "$*"; }
fail() { printf 'FAIL: %s\n' "$*"; fails=$((fails + 1)); }

# --- a) published-set scrub check -------------------------------------------
# E-036: check a) scans exactly what gets published — the git-tracked files under
# data reports docs configs README.md CHANGELOG.md CLAUDE.md (including staged
# files) plus the transcript archive's contents (or its inputs before it is
# built). gitignored scratch such as data/logs/ is never published and is not
# scanned. Check f) also scrubs the archive contents; it stays here so this one
# check covers the whole published set. The account, hostname and home paths;
# locations only.
if scrub_out="$(uv run python - <<'PY'
import os
import subprocess
import sys
import tarfile

from smallpc.scrub import Identity, check_paths, find_in_text

ident = Identity.current()
raw = subprocess.run(
    ["git", "ls-files", "-z", "--", "data", "reports", "docs", "configs",
     "README.md", "CHANGELOG.md", "CLAUDE.md"],
    capture_output=True, check=True,
).stdout
files = [p.decode("utf-8", "surrogateescape") for p in raw.split(b"\0") if p]
findings = check_paths(files, ident)
archive = "data/bench/release/transcripts-v0.2.0.tar.zst"
if os.path.exists(archive):
    with tarfile.open(archive, "r:zst") as tf:
        for member in tf:
            if not member.isfile():
                continue
            data = tf.extractfile(member).read()
            if b"\0" in data[:4096]:
                continue
            for line, kind in find_in_text(data.decode("utf-8", "replace"), ident):
                findings.append((f"archive:{member.name}", line, kind))
else:
    findings.extend(check_paths(["data/bench/transcripts/milestone"], ident))
for f, line, kind in findings:
    print(f"{f}:{line}: {kind}")
print(f"a) published set: {len(files)} tracked file(s) plus archive; "
      f"{len(findings)} finding(s)")
sys.exit(1 if findings else 0)
PY
)"; then
    printf '%s\n' "$scrub_out"
    pass "a) published-set scrub: nothing found"
else
    printf '%s\n' "$scrub_out"
    fail "a) published-set scrub found findings (locations above)"
fi

# --- b) full-history scan ---------------------------------------------------
# git log -p --cc --all: every non-merge commit's full diff plus every merge's
# dense combined diff (content differing from ALL parents), so every line of
# every path in every commit tree is covered; commit metadata (author and
# committer name/email, full message) is scanned via the custom format.
# Binary files show no content, matching the scrub module's binary skip.
# The allowlist is by commit and path, never by the matched string (D8):
#   174edac  WP0 occurrence in docs/decisions.md (D8)
#   326f866  removal side of the WP0 occurrence, same path (D8; E-014 option A)
#   88854e0, 40e8669  docs/recon/loop-states.md introduction and fix
#   (E-006 rule 4 follow-up, recorded in docs/decisions.md)
#   fe6832a  escalations/E-045.md (E-090 rule 1: same matched text as the
#   allowlisted lines in commits that are ancestors of tag v0.2.0)
#   2512562  removal side of the fe6832a occurrence, same path (E-090 rule 1;
#   E-091 rule 3; E-014 option A). The pair is path-scoped; that commit also
#   holds the E-091 decision record and kit state.
if hist_out="$(uv run python - <<'PY'
import re
import subprocess
import sys

from smallpc.scrub import Identity, _patterns

ALLOW = {
    ("174edac7563f2bd3e950a514640ca71ee466f28f", "docs/decisions.md"),
    # removal side of the WP0 occurrence (D8; DECISION E-014 option A)
    ("326f866c78f5b47ff796fefc96626c6e4931d92f", "docs/decisions.md"),
    ("88854e03aca554759ae66a32a8b5d7493d85c95f", "docs/recon/loop-states.md"),
    ("40e8669d5f3babf2f5386b310966c01f92109fba", "docs/recon/loop-states.md"),
    # E-090 rule 1: same matched text as the allowlisted earlier lines
    ("fe6832af1e2895affc33feca29a6bd467a2b1517", "escalations/E-045.md"),
    # removal side of the fe6832a occurrence (E-090 rule 1; E-091 rule 3;
    # E-014 option A); path-scoped, the commit also holds the decision and kit state
    ("2512562ca38392804e4959626aae06af3e1de4b2", "escalations/E-045.md"),
}

pats = _patterns(Identity.current())
commits = set(
    subprocess.run(["git", "rev-list", "--all"], capture_output=True, text=True, check=True).stdout.split()
)
fmt = "commit %H%nAuthor: %an <%ae>%nCommitter: %cn <%ce>%n%B"
proc = subprocess.run(
    ["git", "log", "-p", "--cc", "--all", "--no-color", f"--format={fmt}"],
    capture_output=True, text=True, check=True,
)
commit, path = None, "<commit-metadata>"
known, extra = {}, {}
for line in proc.stdout.splitlines():
    m = re.fullmatch(r"commit ([0-9a-f]{40})", line)
    if m and m.group(1) in commits:
        commit, path = m.group(1), "<commit-metadata>"
        continue
    if line.startswith("diff --git "):
        # no path in the history contains a space (checked 2026-11-15)
        path = line.split(" b/", 1)[-1]
        continue
    if line.startswith(("diff --cc ", "diff --combined ")):
        path = line.split(" ", 2)[-1]
        continue
    for kind, pat, _ in pats:
        if pat.search(line):
            key = (commit, path, kind)
            bucket = known if (commit, path) in ALLOW else extra
            bucket[key] = bucket.get(key, 0) + 1

print(f"history scan: {len(commits)} commits; known finding lines: {sum(known.values())}; "
      f"beyond allowlist: {sum(extra.values())}")
for (c, p, k), n in sorted(known.items()):
    print(f"known: {c[:7]} {p} kind={k} lines={n}")
for (c, p, k), n in sorted(extra.items()):
    print(f"EXTRA: {c[:7]} {p} kind={k} lines={n}")
sys.exit(1 if extra else 0)
PY
)"; then
    printf '%s\n' "$hist_out"
    pass "b) history scan: nothing beyond the allowlist"
else
    printf '%s\n' "$hist_out"
    fail "b) history scan found findings beyond the allowlist (locations above)"
fi

# --- c) doc number checks ----------------------------------------------------
for doc in README.md reports/baseline-report.md reports/writeup.md; do
    if uv run python tools/check_doc_numbers.py "$doc"; then
        pass "c) doc numbers: $doc"
    else
        fail "c) doc numbers: $doc"
    fi
done

# --- d) TODO-T010 placeholders ----------------------------------------------
# The publication docs only (T-010's acceptance scope, plus CHANGELOG.md):
# PLAN.md, .workflow/ and the append-only docs/progress-log.md mention
# TODO-T010 legitimately as plan text, recorded commands and history.
# git grep exit 1 = no match.
if git grep -nI "TODO-T010" -- README.md CHANGELOG.md reports/baseline-report.md reports/writeup.md; then
    fail "d) TODO-T010 placeholders remain (locations above)"
elif [ "$?" -eq 1 ]; then
    pass "d) no TODO-T010 placeholders in publication paths"
else
    fail "d) git grep errored"
fi

# --- e) licences --------------------------------------------------------------
for f in LICENSE LICENSE-DATA.md; do
    if [ -f "$f" ]; then
        pass "e) $f exists"
    else
        fail "e) $f missing"
    fi
done

# --- f) scrub and R19 secrets ------------------------------------------------
# The scrub module's identity patterns plus R19's secret patterns (private keys,
# tokens, KEY=value secrets) over the Step 1 publication paths, and over every
# text member of the transcript archive. Known fixture/placeholder values and
# code expressions are not credentials; locations are printed, never values.
if secrets_out="$(uv run python - <<'PY'
import os
import pathlib
import re
import subprocess
import sys
import tarfile

from smallpc.scrub import Identity, find_in_text

PLACEHOLDER = re.compile(r"(?i)(?:dummy|example|placeholder|redacted|changeme|not-real|12345678)")
CODEY = re.compile(r"[.{}$<>]|^[._]")
FIXED = {
    "private-key": re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"),
    "github-token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})\b"),
    "aws-access-key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "slack-token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b"),
    "hf-token": re.compile(r"\bhf_[A-Za-z0-9]{30,}\b"),
}
AUTH = re.compile(r"(?im)^[ \t]*authorization[ \t]*:[ \t]*(\S.*)$")
BEARER = re.compile(r"(?i)\bbearer[ \t]+([A-Za-z0-9._~+/=-]{20,})")
SK_TOKEN = re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")
KEY_VALUE = re.compile(
    r"(?i)\b(?:api[_-]?key|secret|token|passwd|password)[ \t]*=[ \t]*[\"']?([A-Za-z0-9._~+/=-]{16,})"
)
ROOTS = ["data/bench", "reports/bench", "docs/bench", "configs/bench", "src/smallbench"]
ARCHIVE = "data/bench/release/transcripts-v0.2.0.tar.zst"
ident = Identity.current()
findings = []
scanned = 0


def placeholder(value: str) -> bool:
    return bool(PLACEHOLDER.search(value) or CODEY.search(value))


def scan(name: str, data: bytes) -> None:
    global scanned
    if b"\0" in data[:4096]:
        return
    scanned += 1
    text = data.decode("utf-8", "replace")
    for kind, pat in FIXED.items():
        for m in pat.finditer(text):
            findings.append((name, text.count("\n", 0, m.start()) + 1, kind))
    for m in AUTH.finditer(text):
        if not placeholder(m.group(1)):
            findings.append((name, text.count("\n", 0, m.start()) + 1, "authorization-header"))
    for pat in (BEARER, SK_TOKEN, KEY_VALUE):
        for m in pat.finditer(text):
            value = m.group(1) if m.groups() else m.group(0)
            if not placeholder(value):
                findings.append((name, text.count("\n", 0, m.start()) + 1, "token"))
    for line, kind in find_in_text(text, ident):
        findings.append((name, line, kind))


raw = subprocess.run(
    ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *ROOTS],
    capture_output=True, check=True,
).stdout
files = [p.decode("utf-8", "surrogateescape") for p in raw.split(b"\0") if p]
for f in files:
    try:
        scan(f, pathlib.Path(f).read_bytes())
    except OSError:
        pass

if os.path.exists(ARCHIVE):
    with tarfile.open(ARCHIVE, "r:zst") as tf:
        for member in tf:
            if member.isfile():
                scan(f"archive:{member.name}", tf.extractfile(member).read())
else:
    findings.append((ARCHIVE, 0, "missing"))

for name, line, kind in findings:
    print(f"{name}:{line}: {kind}")
print(f"f) scanned {scanned} file(s); {len(findings)} finding(s)")
sys.exit(1 if findings else 0)
PY
)"; then
    printf '%s\n' "$secrets_out"
    pass "f) scrub and R19 secrets: nothing found"
else
    printf '%s\n' "$secrets_out"
    fail "f) scrub or R19 secret patterns found findings (locations above)"
fi

# --- g) Step 1 doc number checks --------------------------------------------
for doc in reports/bench-report.md reports/bench-writeup.md docs/bench/methodology.md \
    docs/bench/README.md README.md; do
    if uv run python tools/check_doc_numbers.py "$doc"; then
        pass "g) doc numbers: $doc"
    else
        fail "g) doc numbers: $doc"
    fi
done

# --- h) transcript archive SHA-256 and D17 conditions -----------------------
if archive_out="$(uv run python - <<'PY'
import hashlib
import json
import re
import sys
import tarfile
from pathlib import Path

PERMISSIVE = {
    "MIT", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0",
    "ISC", "Unlicense", "0BSD", "Zlib", "PSF-2.0",
}
DATASET_OK = {"cc-by-4.0", "cc-by-3.0", "cc-by-2.5", "cc0-1.0"}
ARCHIVE = Path("data/bench/release/transcripts-v0.2.0.tar.zst")
SHA_FILE = Path("data/bench/release/transcripts-v0.2.0.sha256")
problems = []
if not ARCHIVE.exists() or not SHA_FILE.exists():
    print("h) archive or sha256 file missing")
    sys.exit(1)
tracked = SHA_FILE.read_text().split()[0]
actual = hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()
if tracked != actual:
    problems.append(f"sha256 mismatch: tracked {tracked[:12]}, actual {actual[:12]}")
milestone = {
    t["id"]: t for t in json.loads(Path("data/bench/sets/milestone.json").read_text())["tasks"]
}
result = Path("configs/bench/sources.toml").read_text().split("[result]", 1)[1]
dataset_licence = re.search(r'(?m)^licence\s*=\s*"([^"]+)"', result).group(1).lower()
qualifying = (
    {tid for tid, t in milestone.items() if t.get("licence") in PERMISSIVE}
    if dataset_licence in DATASET_OK
    else set()
)
task_re = re.compile(r"^transcripts-v0\.2\.0/milestone/(?P<task>.+?)__(?:S|T)__\d+__a\d+(?:\.|/)")
files = 0
tasks = set()
with tarfile.open(ARCHIVE, "r:zst") as tf:
    for member in tf:
        if not member.isfile():
            continue
        files += 1
        m = task_re.match(member.name)
        if not m:
            problems.append(f"unexpected member: {member.name}")
            continue
        tasks.add(m.group("task"))
for tid in sorted(tasks - qualifying):
    problems.append(f"task fails a D17 condition: {tid}")
print(f"h) sha256 {actual[:12]} matches; {files} file(s), {len(tasks)} task(s); "
      f"dataset licence {dataset_licence}; {len(qualifying)} qualifying task(s)")
for p in problems:
    print(f"h) {p}")
sys.exit(1 if problems else 0)
PY
)"; then
    printf '%s\n' "$archive_out"
    pass "h) transcript archive: sha256 and D17 conditions"
else
    printf '%s\n' "$archive_out"
    fail "h) transcript archive check failed (details above)"
fi

# --- i) attribution coverage -------------------------------------------------
if attribution_out="$(uv run python - <<'PY'
import json
import sys
from pathlib import Path

text = Path("docs/bench/ATTRIBUTION.md").read_text()
missing = []
total = 0
for name in ("dev", "milestone"):
    for task in json.loads(Path(f"data/bench/sets/{name}.json").read_text())["tasks"]:
        total += 1
        if f"`{task['id']}`" not in text:
            missing.append(f"{name}:{task['id']}")
print(f"i) {total} task(s) in the sets; {len(missing)} missing from ATTRIBUTION.md")
for m in missing:
    print(f"i) missing {m}")
sys.exit(1 if missing else 0)
PY
)"; then
    printf '%s\n' "$attribution_out"
    pass "i) every dev and milestone task is in ATTRIBUTION.md"
else
    printf '%s\n' "$attribution_out"
    fail "i) attribution coverage failed (tasks above)"
fi

# --- j) no Co-Authored-By since v0.1.0 --------------------------------------
if ! git rev-parse -q --verify 'v0.1.0^{commit}' >/dev/null; then
    fail "j) tag v0.1.0 is missing"
else
    coauthor_out="$(git log 'v0.1.0..HEAD' -i --grep='Co-Authored-By' --format='%h %s')" || true
    if [ -z "$coauthor_out" ]; then
        pass "j) no Co-Authored-By in commits since v0.1.0"
    else
        printf '%s\n' "$coauthor_out"
        fail "j) Co-Authored-By found since v0.1.0 (commits above)"
    fi
fi

# --- k) file-size and tracked-artifact limits -------------------------------
if sizes_out="$(uv run python - <<'PY'
import os
import re
import subprocess
import sys

LIMIT = 95_000_000
paths = [p for p in subprocess.run(
    ["git", "ls-files", "-z"], capture_output=True, check=True
).stdout.split(b"\0") if p]
largest = ("", -1)
problems = []
artifacts = 0
artifact = re.compile(
    r"(?:^|/)data/bench/transcripts/|__(?:S|T)__\d+__a\d+\.(?:patch|events\.jsonl|debug\.log)$|/\.sessions/"
)
for raw in paths:
    path = raw.decode("utf-8", "surrogateescape")
    try:
        size = os.path.getsize(path)
    except OSError:
        continue
    if size > largest[1]:
        largest = (path, size)
    if size > LIMIT:
        problems.append(f"over 95,000,000 bytes: {path} ({size})")
    if artifact.search(path):
        artifacts += 1
        problems.append(f"transcript or patch tracked: {path}")
print(f"k) largest tracked file {largest[1]} byte(s): {largest[0]}; "
      f"{artifacts} transcript(s) or patch(es) tracked")
for p in problems:
    print(f"k) {p}")
sys.exit(1 if problems else 0)
PY
)"; then
    printf '%s\n' "$sizes_out"
    pass "k) tracked file sizes and transcript/patch tracking"
else
    printf '%s\n' "$sizes_out"
    fail "k) tracked file size or tracked-artifact check failed (details above)"
fi

# --- l) Step 2 scrub, R19 secrets and Tailscale addresses --------------------
# The scrub module's identity patterns plus R19's secret patterns and any address
# in 100.64.0.0/10 (Tailscale), over the Step 2 publication inputs and the
# contents of the v0.3.0 transcript archive. Locations only, never values.
if scrub2_out="$(uv run python - <<'PY'
import hashlib
import os
import pathlib
import re
import subprocess
import sys
import tarfile

from smallpc.scrub import Identity, _spellings, find_in_text

PLACEHOLDER = re.compile(r"(?i)(?:dummy|example|placeholder|redacted|changeme|not-real|12345678)")
CODEY = re.compile(r"[.{}$<>]|^[._]")
FIXED = {
    "private-key": re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"),
    "github-token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})\b"),
    "aws-access-key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "slack-token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b"),
    "hf-token": re.compile(r"\bhf_[A-Za-z0-9]{30,}\b"),
}
AUTH = re.compile(r"(?im)^[ \t]*authorization[ \t]*:[ \t]*(\S.*)$")
BEARER = re.compile(r"(?i)\bbearer[ \t]+([A-Za-z0-9._~+/=-]{20,})")
SK_TOKEN = re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")
KEY_VALUE = re.compile(
    r"(?i)\b(?:api[_-]?key|secret|token|passwd|password)[ \t]*=[ \t]*[\"']?([A-Za-z0-9._~+/=-]{16,})"
)
TAILSCALE = re.compile(r"\b100\.(?:6[4-9]|[7-9][0-9]|1[01][0-9]|12[0-7])\.\d{1,3}\.\d{1,3}\b")
ROOTS = ["data/bench", "reports", "docs/bench", "configs/bench", "src/smallbench", "effortctl"]
ARCHIVE = "data/bench/release/transcripts-v0.3.0.tar.zst"
# E-090 rule 4: exact matched-text SHA-256 allowlist for the archive, limited to
# the two hermes-webui tasks and only for text found in that task's repository
# at its base commit (cached checkout
# data/bench/cache/tierb-job/repos/nesquena__hermes-webui-1818: 1818 at a8de4e7
# in api/routes.py and api/streaming.py, 330_interface at 9c44d0cf in
# api/streaming.py). The SK_TOKEN text is not listed: not found at either base.
ARCHIVE_ALLOW = {
    ("nesquena__hermes-webui-1818", "KEY_VALUE"): {
        "3a3bfc52e175ae673dee3f1ef9c37947117f1f417a05c4ab661c8406487fc9f5",
    },
    ("nesquena__hermes-webui-330_interface", "KEY_VALUE"): {
        "3a3bfc52e175ae673dee3f1ef9c37947117f1f417a05c4ab661c8406487fc9f5",
    },
}
ARCHIVE_TASK = re.compile(
    r"^archive:transcripts-v0\.3\.0/(?:s2-milestone|s2-tierb)/"
    r"(?P<task>.+?)__(?:B|E)__\d+__a\d+(?:\.|/)"
)
ident = Identity.current()
needles = set()
if ident.home and ident.home.rstrip("/") not in ("", "/"):
    needles.update(_spellings(ident.home.rstrip("/")))
if len(ident.username) >= 2:
    needles.update(_spellings(ident.username))
    needles.update(_spellings("/home/" + ident.username))
for h in {ident.hostname, ident.hostname.split(".")[0]}:
    if len(h) >= 2:
        needles.update(_spellings(h))
findings = []
scanned = 0


def placeholder(value: str) -> bool:
    return bool(PLACEHOLDER.search(value) or CODEY.search(value))


def add_hits(name: str, text: str, hits: list) -> None:
    hits.sort()
    line, cursor = 1, 0
    for pos, kind in hits:
        line += text.count("\n", cursor, pos)
        cursor = pos
        findings.append((name, line, kind))


def allowed_match(name: str, pkind: str, value: str) -> bool:
    m = ARCHIVE_TASK.match(name)
    if not m:
        return False
    digest = hashlib.sha256(value.encode()).hexdigest()
    return digest in ARCHIVE_ALLOW.get((m.group("task"), pkind), ())


def scan(name: str, data: bytes) -> None:
    global scanned
    if b"\0" in data[:4096]:
        return
    scanned += 1
    text = data.decode("utf-8", "replace")
    low = text.lower()
    hits = []
    if "-----begin" in low:
        hits.extend((m.start(), "private-key", "private-key", m.group(0))
                    for m in FIXED["private-key"].finditer(text))
    if "github_pat_" in low or any(k in low for k in ("ghp_", "gho_", "ghu_", "ghs_", "ghr_")):
        hits.extend((m.start(), "github-token", "github-token", m.group(0))
                    for m in FIXED["github-token"].finditer(text))
    if "akia" in low:
        hits.extend((m.start(), "aws-access-key", "aws-access-key", m.group(0))
                    for m in FIXED["aws-access-key"].finditer(text))
    if "xox" in low:
        hits.extend((m.start(), "slack-token", "slack-token", m.group(0))
                    for m in FIXED["slack-token"].finditer(text))
    if "hf_" in low:
        hits.extend((m.start(), "hf-token", "hf-token", m.group(0))
                    for m in FIXED["hf-token"].finditer(text))
    if "authorization" in low:
        hits.extend((m.start(), "authorization-header", "AUTH", m.group(0))
                    for m in AUTH.finditer(text) if not placeholder(m.group(1)))
    if "bearer" in low:
        hits.extend((m.start(), "token", "BEARER", m.group(1))
                    for m in BEARER.finditer(text) if not placeholder(m.group(1)))
    if "sk-" in low:
        hits.extend((m.start(), "token", "SK_TOKEN", m.group(0))
                    for m in SK_TOKEN.finditer(text) if not placeholder(m.group(0)))
    if any(k in low for k in ("api", "secret", "token", "passwd", "password")):
        hits.extend((m.start(), "token", "KEY_VALUE", m.group(1))
                    for m in KEY_VALUE.finditer(text) if not placeholder(m.group(1)))
    if "100." in text:
        hits.extend((m.start(), "tailscale-address", "TAILSCALE", m.group(0))
                    for m in TAILSCALE.finditer(text))
    if any(needle in text for needle in needles):
        for line, kind in find_in_text(text, ident):
            findings.append((name, line, kind))
    kept = [(pos, kind) for pos, kind, pkind, value in hits
            if not allowed_match(name, pkind, value)]
    add_hits(name, text, kept)


raw = subprocess.run(
    ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *ROOTS],
    capture_output=True, check=True,
).stdout
files = [p.decode("utf-8", "surrogateescape") for p in raw.split(b"\0") if p]
for f in files:
    try:
        scan(f, pathlib.Path(f).read_bytes())
    except OSError:
        pass

members = 0
if os.path.exists(ARCHIVE):
    with tarfile.open(ARCHIVE, "r:zst") as tf:
        for member in tf:
            if member.isfile():
                members += 1
                scan(f"archive:{member.name}", tf.extractfile(member).read())
else:
    findings.append((ARCHIVE, 0, "missing"))

for name, line, kind in findings:
    print(f"{name}:{line}: {kind}")
print(f"l) scanned {scanned} file(s) plus {members} archive member(s); "
      f"{len(findings)} finding(s)")
sys.exit(1 if findings else 0)
PY
)"; then
    printf '%s\n' "$scrub2_out"
    pass "l) Step 2 scrub, R19 secrets and Tailscale addresses: nothing found"
else
    printf '%s\n' "$scrub2_out"
    fail "l) Step 2 scrub found findings (locations above)"
fi

# --- m) Step 2 doc number checks (every file T-224 checked) ------------------
for doc in README.md reports/step2-report.md reports/step2-writeup.md \
    docs/bench/step2/methodology.md effortctl/README.md reports/bench-addendum-months.md; do
    if uv run python tools/check_doc_numbers.py "$doc"; then
        pass "m) doc numbers: $doc"
    else
        fail "m) doc numbers: $doc"
    fi
done

# --- n) v0.3.0 transcript archive: SHA-256, size, allowed tasks ---------------
if archive2_out="$(uv run python - <<'PY'
import hashlib
import json
import re
import sys
import tarfile
from pathlib import Path

PERMISSIVE = {
    "MIT", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0",
    "ISC", "Unlicense", "0BSD", "Zlib", "PSF-2.0",
}
DATASET_OK = {"cc-by-4.0", "cc-by-3.0", "cc-by-2.5", "cc0-1.0"}
ARCHIVE = Path("data/bench/release/transcripts-v0.3.0.tar.zst")
SHA_FILE = Path("data/bench/release/transcripts-v0.3.0.sha256")
LIMIT = 2147483648
problems = []
if not ARCHIVE.exists() or not SHA_FILE.exists():
    print("n) archive or sha256 file missing")
    sys.exit(1)
tracked = SHA_FILE.read_text().split()[0]
digest = hashlib.sha256()
with open(ARCHIVE, "rb") as f:
    for chunk in iter(lambda: f.read(1 << 20), b""):
        digest.update(chunk)
actual = digest.hexdigest()
if tracked != actual:
    problems.append(f"sha256 mismatch: tracked {tracked[:12]}, actual {actual[:12]}")
size = ARCHIVE.stat().st_size
if size >= LIMIT:
    problems.append(f"archive size {size} is not under {LIMIT} bytes")
milestone = {
    t["id"]: t for t in json.loads(Path("data/bench/sets/milestone.json").read_text())["tasks"]
}
result = Path("configs/bench/sources.toml").read_text().split("[result]", 1)[1]
dataset_licence = re.search(r'(?m)^licence\s*=\s*"([^"]+)"', result).group(1).lower()
qualifying = (
    {tid for tid, t in milestone.items() if t.get("licence") in PERMISSIVE}
    if dataset_licence in DATASET_OK
    else set()
)
tierb = {t["id"]: t for t in json.loads(Path("data/bench/sets/tierb.json").read_text())["tasks"]}
allowed_b = {tid for tid, t in tierb.items() if t.get("licence") in PERMISSIVE}
task_re = re.compile(
    r"^transcripts-v0\.3\.0/(?P<campaign>s2-milestone|s2-tierb)/"
    r"(?P<task>.+?)__(?:B|E)__\d+__a\d+(?:\.|/|$)"
)
files = 0
tasks_a, tasks_b = set(), set()
with tarfile.open(ARCHIVE, "r:zst") as tf:
    for member in tf:
        name = member.name
        if name in ("transcripts-v0.3.0", "transcripts-v0.3.0/s2-milestone",
                    "transcripts-v0.3.0/s2-tierb"):
            continue
        m = task_re.match(name)
        if not m:
            problems.append(f"unexpected member: {name}")
            continue
        task = m.group("task")
        if m.group("campaign") == "s2-milestone":
            tasks_a.add(task)
            if task not in qualifying:
                problems.append(f"Tier A task fails a D17 condition: {task}")
        else:
            tasks_b.add(task)
            if task not in allowed_b:
                problems.append(f"Tier B task is not allowed: {task}")
        if member.isfile():
            files += 1
print(f"n) sha256 {actual[:12]} matches; {size} bytes (limit {LIMIT}); {files} file(s), "
      f"{len(tasks_a)} Tier A task(s), {len(tasks_b)} Tier B task(s); dataset licence "
      f"{dataset_licence}; {len(qualifying)} qualifying Tier A task(s)")
for p in problems:
    print(f"n) {p}")
sys.exit(1 if problems else 0)
PY
)"; then
    printf '%s\n' "$archive2_out"
    pass "n) v0.3.0 transcript archive: sha256, size and allowed tasks"
else
    printf '%s\n' "$archive2_out"
    fail "n) v0.3.0 transcript archive check failed (details above)"
fi

# --- o) Tier B attribution coverage ------------------------------------------
if tierb_attr_out="$(uv run python - <<'PY'
import json
import sys
from pathlib import Path

text = Path("docs/bench/ATTRIBUTION.md").read_text()
tasks = json.loads(Path("data/bench/sets/tierb.json").read_text())["tasks"]
missing = [t["id"] for t in tasks if f"`{t['id']}`" not in text]
print(f"o) {len(tasks)} Tier B task(s); {len(missing)} missing from ATTRIBUTION.md")
for tid in missing:
    print(f"o) missing {tid}")
sys.exit(1 if missing else 0)
PY
)"; then
    printf '%s\n' "$tierb_attr_out"
    pass "o) every Tier B task is in ATTRIBUTION.md"
else
    printf '%s\n' "$tierb_attr_out"
    fail "o) Tier B attribution coverage failed (tasks above)"
fi

# --- p) no AI attribution lines in commit messages since v0.2.0 --------------
if ! git rev-parse -q --verify 'v0.2.0^{commit}' >/dev/null; then
    fail "p) tag v0.2.0 is missing"
else
    attr_out="$(uv run python - <<'PY'
import re
import subprocess
import sys

PATTERNS = [
    ("co-authored-by", re.compile(r"(?i)^co-authored-by:")),
    ("claude-session", re.compile(r"(?i)^claude-session:")),
    ("anthropic-email", re.compile(r"(?i)noreply@anthropic\.com")),
    ("generated-with-claude-code", re.compile(r"(?i)generated with \[?claude code")),
]
out = subprocess.run(
    ["git", "log", "v0.2.0..HEAD", "--format=%H%n%B%x00"],
    capture_output=True, text=True, check=True,
).stdout
matches = []
commits = 0
for chunk in out.split("\0"):
    chunk = chunk.strip("\n")
    if not chunk:
        continue
    commits += 1
    header, _, body = chunk.partition("\n")
    for lineno, line in enumerate(body.splitlines(), 1):
        for kind, pat in PATTERNS:
            if pat.search(line):
                matches.append((header[:7], lineno, kind))
print(f"p) {commits} commit(s) since tag v0.2.0; {len(matches)} matching line(s)")
for short, lineno, kind in matches:
    print(f"p) {short} line {lineno} ({kind})")
sys.exit(1 if matches else 0)
PY
)" && attr_rc=0 || attr_rc=$?
    printf '%s\n' "$attr_out"
    if [ "$attr_rc" -eq 0 ]; then
        pass "p) no AI attribution lines since tag v0.2.0"
    else
        fail "p) AI attribution lines found since tag v0.2.0 (locations above)"
    fi
fi

# --- q) tracked file sizes; no transcript, proxy log or Tier A patch ---------
if tracked2_out="$(uv run python - <<'PY'
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

LIMIT = 95_000_000
# E-090 rule 5: the one tracked probe proxy log, exempt only while unchanged.
EXEMPT = "data/bench/probe/step2/overhead-20261211T025846Z/proxy.jsonl"
EXEMPT_SHA256 = "9ba9aa55febdf4653df171a5f497feecf3336e07c0405096120d2ac9bb6dc0ca"
milestone = {t["id"] for t in json.loads(Path("data/bench/sets/milestone.json").read_text())["tasks"]}
paths = [p.decode("utf-8", "surrogateescape") for p in subprocess.run(
    ["git", "ls-files", "-z"], capture_output=True, check=True
).stdout.split(b"\0") if p]
artifact = re.compile(
    r"(?:^|/)(?:.*\.)?proxy\.jsonl(?:\.zst)?$|\.events\.jsonl$|\.debug\.log$|"
    r"/\.sessions/|^data/bench/transcripts/"
)
patch = re.compile(r"^(?P<task>.+?)__(?:S|T|B|E)__\d+__a\d+\.patch$")
largest = ("", -1)
problems = []
artifacts = 0
for path in paths:
    try:
        size = os.path.getsize(path)
    except OSError:
        continue
    if size > largest[1]:
        largest = (path, size)
    if size > LIMIT:
        problems.append(f"over 95,000,000 bytes: {path} ({size})")
    if artifact.search(path):
        exempt = False
        if path == EXEMPT:
            try:
                exempt = (hashlib.sha256(Path(path).read_bytes()).hexdigest() == EXEMPT_SHA256)
            except OSError:
                exempt = False
        if not exempt:
            artifacts += 1
            problems.append(f"transcript or proxy log tracked: {path}")
        continue
    name = path.rsplit("/", 1)[-1]
    m = patch.match(name)
    if m and m.group("task") in milestone:
        artifacts += 1
        problems.append(f"Tier A patch tracked: {path}")
print(f"q) largest tracked file {largest[1]} byte(s): {largest[0]}; "
      f"{artifacts} transcript(s), proxy log(s) or Tier A patch(es) tracked")
for p in problems:
    print(f"q) {p}")
sys.exit(1 if problems else 0)
PY
)"; then
    printf '%s\n' "$tracked2_out"
    pass "q) tracked file sizes; no transcript, proxy log or Tier A patch tracked"
else
    printf '%s\n' "$tracked2_out"
    fail "q) tracked file size, transcript, proxy log or Tier A patch check failed (details above)"
fi

if [ "$fails" -eq 0 ]; then
    echo "release-check: all checks PASS"
    exit 0
fi
echo "release-check: $fails check(s) FAILED"
exit 1
