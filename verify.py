"""Replay the grading of one released case in offline containers.

usage: python verify.py <case-folder> [--approve DIGEST] [--out DIR]

The inputs are checked and listed first. Nothing runs until their digest is approved.
Exit 0: every expected automatic check matched; human review is still pending.
Exit 1: the submitted attempt is rejected or did not fix the defect.
Exit 3: verification is incomplete.
"""
import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import uuid
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from check_trx import check, messages, outcomes

PASSED, REJECTED, INCOMPLETE = 0, 1, 3
SHA256, COMMIT = "[0-9a-f]{64}", "[0-9a-f]{40}"
NAME = r"[A-Za-z0-9_][A-Za-z0-9._-]*"
PATH = r"[A-Za-z0-9_.+@()\[\]-]+(/[A-Za-z0-9_.+@()\[\]-]+)*"
CONTROL_INPUTS = ("Dockerfile", "base.tar", "head.tar", "tests.patch", "reference.patch")
NO_PATCH_OUTCOMES = ("fail", "timeout", "blocked", "no_fit", "infra")
PRIVATE_DIRS = {".git", "bin", "obj", "testresults"}
LIMIT_BYTES = 64 * 1024 * 1024

# Runs inside the container. Inputs arrive as a tar on stdin, results leave as a tar on
# stdout. Project code never gets descriptor 3. Its reports are still untrusted.
SCRIPT = r"""exec 3>&1 1>/tmp/run.log 2>&1
mkdir -p /tmp/in /tmp/out/trx /tmp/home && tar -xf - -C /tmp/in || exit 90
cd /work && tar -xf /tmp/in/source.tar || exit 91
for p in /tmp/in/patches/*.patch; do
  [ -e "$p" ] || continue
  git apply --whitespace=nowarn "$p" || exit 92
done
if [ -x /opt/fixture/start.sh ]; then /opt/fixture/start.sh >/dev/null 2>&1 3>&- & fi
echo "started=$(date +%s)" > /tmp/out/exits
step() { name=$1; shift; "$@" 3>&-; code=$?; echo "$name=$code" >> /tmp/out/exits; return $code; }
step restore dotnet restore "$1" &&
  step build dotnet build "$1" -f "$2" --no-restore --disable-build-servers &&
  step test dotnet test "$1" -f "$2" --no-build --no-restore --logger "trx;LogFileName=$3" --results-directory /tmp/out/trx
echo "finished=$(date +%s)" >> /tmp/out/exits
cp /tmp/run.log /tmp/out/log.txt
tar -cf - -C /tmp/out . >&3
"""


class CaseError(ValueError):
    """The package or a run cannot support a verdict."""


class PatchError(ValueError):
    """A patch does something outside its allowed scope."""


def check_manifest(case):
    def need(ok, field):
        if not ok:
            raise CaseError(f"case.json: invalid {field}")

    def text(key, pattern):
        need(isinstance(case.get(key), str) and re.fullmatch(pattern, case[key]), key)

    need(isinstance(case, dict) and case.get("schema") == 1, "schema")
    text("case_id", r"[a-z0-9][a-z0-9._-]*")
    text("repository", r".+")
    text("base", COMMIT)
    text("head", COMMIT)
    text("image", r"[a-z0-9][a-z0-9._/:-]*")
    text("project", rf"(?!.*\.\.){NAME}(/{NAME})*\.(cs|fs|vb)proj")
    text("framework", r"net[0-9.]+(-[a-z0-9.]+)?")
    for key in ("allowed", "test_paths"):
        need(isinstance(case.get(key), str) and case[key], key)
        try:
            re.compile(case[key])
        except re.error:
            need(False, key)
    names = case.get("new_tests")
    need(isinstance(names, list) and names and all(isinstance(n, str) and n for n in names)
         and len(set(names)) == len(names), "new_tests")
    reasons = case.get("expected_failures")
    need(isinstance(reasons, dict) and reasons and set(reasons) <= set(names)
         and all(isinstance(r, str) and r.strip() for r in reasons.values()), "expected_failures")
    hosts = case.get("add_hosts")
    need(isinstance(hosts, list) and all(isinstance(h, str) and re.fullmatch(r"[a-z0-9.-]+:127\.0\.0\.1", h)
                                         for h in hosts), "add_hosts (loopback only)")
    limits = case.get("limits")
    need(isinstance(limits, dict), "limits")
    for key, top in (("timeout_s", 3600), ("cpus", 64), ("pids", 4096)):
        need(type(limits.get(key)) is int and 0 < limits[key] <= top, f"limits.{key}")
    for key in ("memory", "work"):
        need(isinstance(limits.get(key), str) and re.fullmatch(r"[1-9][0-9]*[mg]", limits[key]),
             f"limits.{key}")
    files = case.get("files")
    need(isinstance(files, dict) and all(re.fullmatch(NAME, n) and re.fullmatch(SHA256, str(h))
                                         for n, h in files.items()), "files")
    need(set(CONTROL_INPUTS) <= set(files), f"files (required: {', '.join(CONTROL_INPUTS)})")
    attempt = case.get("attempt")
    if attempt is None:
        need("candidate.patch" in files, "files (candidate.patch or an attempt record)")
    else:
        need("candidate.patch" not in files and isinstance(attempt, dict)
             and attempt.get("outcome") in NO_PATCH_OUTCOMES and attempt.get("reason")
             and attempt.get("evidence") in files, "attempt")


def digest(case):
    return hashlib.sha256(json.dumps(case, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def patch_files(data):
    """Parse a plain `git diff`. Anything else is refused, so nothing hides from review."""
    lines = data.split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    files, i = [], 0

    def refuse(why):
        raise PatchError(f"line {i + 1}: {why}")

    def take(pattern):
        nonlocal i
        match = re.fullmatch(pattern, lines[i]) if i < len(lines) else None
        if match:
            i += 1
        return match

    while i < len(lines):
        head = take(rb"diff --git a/(\S+) b/(\S+)")
        if not head or head[1] != head[2]:
            refuse("expected a same-path git diff header")
        path = head[1].decode("ascii", "replace")
        if not re.fullmatch(PATH, path) or {".", ".."} & set(path.split("/")):
            refuse(f"unsafe path {path!r}")
        new = bool(take(rb"new file mode 100644"))
        if not take(rb"index [0-9a-f]+\.\.[0-9a-f]+" + (b"" if new else rb"( 100644| 100755)?")):
            refuse("unsupported header (rename, deletion, mode change, link or binary)")
        old = b"--- /dev/null" if new else b"--- a/" + head[1]
        if lines[i:i + 2] != [old, b"+++ b/" + head[2]]:
            refuse("file headers do not match")
        i += 2
        hunks = 0
        while hunk := take(rb"@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@.*"):
            removed, added = (1 if n is None else int(n) for n in (hunk[1], hunk[2]))
            while removed > 0 or added > 0:
                kind = lines[i][:1] if i < len(lines) else b""
                if kind not in (b" ", b"-", b"+", b"\\"):
                    refuse("truncated hunk")
                removed -= kind in (b" ", b"-")
                added -= kind in (b" ", b"+")
                i += 1
            take(rb"\\ .*")
            hunks += 1
        if not hunks or path in (p for p, _ in files):
            refuse("missing hunk or repeated file")
        files.append((path, "added" if new else "modified"))
    if not files:
        raise PatchError("empty patch")
    return files


def check_patch(data, allowed, test_paths, tests=False):
    """Production patches touch allowed C# sources; test patches touch test paths only."""
    found = patch_files(data)
    for path, _ in found:
        if PRIVATE_DIRS & set(path.lower().split("/")):
            raise PatchError(f"{path}: build output or repository metadata")
        is_test = re.fullmatch(test_paths, path)
        if tests and not is_test:
            raise PatchError(f"{path}: test patch changes a file outside the test paths")
        if not tests and (is_test or not path.endswith(".cs") or not re.fullmatch(allowed, path)):
            raise PatchError(f"{path}: not an allowed production source file")
    return found


def split_submission(data, allowed, test_paths, project):
    """Partition a complete controller-generated diff. Grading still takes production only."""
    files = patch_files(data)  # Reject duplicates, deletions and unsupported headers across the whole diff.
    chunks = re.split(rb"(?m)^(?=diff --git )", data)[1:]
    production, additions = [], []
    root = project.rpartition("/")[0]
    for (path, kind), chunk in zip(files, chunks, strict=True):
        if re.fullmatch(test_paths, path):
            if not (root and path.startswith(root + "/") and path.endswith(".cs") and kind == "added"):
                raise PatchError(f"{path}: only new C# tests under {root}/ are allowed")
            additions.append(chunk)
        else:
            production.append(chunk)
    fix, tests = b"".join(production), b"".join(additions)
    if fix:
        check_patch(fix, allowed, test_paths)
    if tests:
        check_patch(tests, allowed, test_paths, tests=True)
    return fix, tests


def check_archive(name, data, commit):
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as tar:
            members = tar.getmembers()
            recorded = tar.pax_headers.get("comment")
    except tarfile.TarError as exc:
        raise CaseError(f"{name}: unreadable archive") from exc
    if recorded != commit:
        raise CaseError(f"{name}: not a `git archive` of commit {commit}")
    for m in members:
        parts = m.name.split("/")
        if not (m.isreg() or m.isdir()) or m.name.startswith("/") or "\\" in m.name \
                or ".." in parts or ".git" in parts:
            raise CaseError(f"{name}: link, special file or unsafe path {m.name!r}")


def check_recipe(data):
    stages, seen = set(), False
    for line in data.decode("utf-8", "replace").splitlines():
        words = line.split()
        if not words or words[0].upper() != "FROM":
            continue
        rest = [w for w in words[1:] if not w.startswith("--")]
        if not rest or (rest[0] not in stages and not re.fullmatch(rf".+@sha256:{SHA256}", rest[0])):
            raise CaseError("Dockerfile: pin every base image by digest")
        seen = True
        if len(rest) == 3 and rest[1].upper() == "AS":
            stages.add(rest[2])
    if not seen:
        raise CaseError("Dockerfile: no base image")


def load(folder):
    """Read the package once. The reviewed bytes are the bytes that run."""
    case = json.loads((folder / "case.json").read_text(encoding="utf-8"))
    check_manifest(case)
    data = {}
    for name, expected in case["files"].items():
        path = folder / name
        if path.is_symlink() or not path.is_file():
            raise CaseError(f"{name}: missing or not a regular file")
        data[name] = path.read_bytes()
        if hashlib.sha256(data[name]).hexdigest() != expected:
            raise CaseError(f"{name}: SHA-256 differs from case.json")
    check_recipe(data["Dockerfile"])
    check_archive("base.tar", data["base.tar"], case["base"])
    check_archive("head.tar", data["head.tar"], case["head"])
    check_patch(data["tests.patch"], case["allowed"], case["test_paths"], tests=True)
    check_patch(data["reference.patch"], case["allowed"], case["test_paths"])
    return case, data


def show(folder, case, data):
    print(f"Case {case['case_id']} from {folder}")
    for key in ("repository", "base", "head", "image", "project", "framework",
                "allowed", "test_paths", "add_hosts", "limits", "new_tests", "expected_failures"):
        print(f"  {key}: {case[key]}")
    for name, value in case["files"].items():
        print(f"  {value}  {name}")
    for name in ("tests.patch", "reference.patch", "candidate.patch"):
        if name in data:
            try:
                print(f"  {name} changes: " + ", ".join(f"{p} ({s})" for p, s in patch_files(data[name])))
            except PatchError as exc:
                print(f"  {name} is refused: {exc}")
    if "candidate.patch" in data:
        text = data["candidate.patch"].decode("utf-8", "replace")
        print("--- candidate.patch ---")
        print("".join(c if c.isprintable() or c in "\n\t" else "?" for c in text), end="")
        print("--- end ---")
    else:
        print(f"  no patch: {case['attempt']['outcome']}, {case['attempt']['reason']}")


def local_endpoint(run):
    host = os.environ.get("DOCKER_HOST") or run(
        ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
        capture_output=True, text=True, timeout=30, check=True).stdout.strip()
    if not host.startswith(("unix:///", "npipe:////./pipe/")):
        raise CaseError(f"refusing a non-local Docker endpoint: {host}")
    return host


def sandbox_flags(limits):
    """Offline, unprivileged, no host mounts. Shared with the operator's own checks."""
    return ["--pull=never", "--network=none", "--read-only", "--user=10001:10001",
            "--cap-drop=ALL", "--security-opt=no-new-privileges",
            f"--pids-limit={limits['pids']}", f"--cpus={limits['cpus']}",
            f"--memory={limits['memory']}", f"--memory-swap={limits['memory']}",
            "--tmpfs=/tmp:rw,size=1g,mode=1777",
            f"--tmpfs=/work:rw,uid=10001,gid=10001,size={limits['work']}", "--workdir=/work"]


def docker_command(host, name, image, case, report):
    limits = case["limits"]
    return ["docker", "--host", host, "run", "--rm", "-i", "--init", "--name", name,
            *sandbox_flags(limits),
            "-e", "HOME=/tmp/home", "-e", "DOTNET_CLI_HOME=/tmp/home",
            "-e", "DOTNET_CLI_TELEMETRY_OPTOUT=1", "-e", "DOTNET_NOLOGO=1",
            "-e", "DOTNET_GENERATE_ASPNET_CERTIFICATE=false", "-e", "MSBUILDDISABLENODEREUSE=1",
            *[f"--add-host={h}" for h in case["add_hosts"]], image,
            "timeout", "--kill-after=10", str(limits["timeout_s"]),
            "sh", "-c", SCRIPT, "sh", case["project"], case["framework"], report]


def pack(files):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for name, content in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(content)
            tar.addfile(info, io.BytesIO(content))
    return buf.getvalue()


def collect(stream, folder, report):
    """Read only the three expected members; never extract an untrusted archive."""
    wanted = {"exits": "exits", "log.txt": "log.txt", f"trx/{report}": "run.trx"}
    result = {"exits": {}, "report": None, "extra_reports": []}
    with tarfile.open(fileobj=io.BytesIO(stream), mode="r:") as tar:
        for member in tar:
            name = member.name.removeprefix("./")
            if not member.isreg() or member.size > LIMIT_BYTES:
                continue
            if name not in wanted:
                if name.startswith("trx/"):
                    result["extra_reports"].append(name)
                continue
            content = tar.extractfile(member).read()
            (folder / wanted[name]).write_bytes(content)
            if name == "exits":
                for line in content.decode("ascii", "replace").split():
                    key, _, value = line.partition("=")
                    if value.isdigit():
                        result["exits"][key] = int(value)
            elif name != "log.txt":
                result["report"] = folder / "run.trx"
    return result


def run_stage(run, host, image, case, stage, payload, out, problems):
    name = f"tcb-verify-{stage}-{uuid.uuid4().hex}"
    report = name + ".trx"
    folder = out / stage
    folder.mkdir()

    def remove():
        try:
            done = run(["docker", "--host", host, "rm", "-f", name], capture_output=True, timeout=30)
            if done.returncode:
                problems.append(f"{stage}: cleanup unconfirmed for container {name}")
        except (OSError, subprocess.SubprocessError):
            problems.append(f"{stage}: cleanup unconfirmed for container {name}")

    result = {"status": "completed", "exits": {}, "report": None, "extra_reports": []}
    try:
        done = run(docker_command(host, name, image, case, report), input=payload,
                   capture_output=True, timeout=case["limits"]["timeout_s"] + 60)
    except subprocess.TimeoutExpired:
        remove()
        return dict(result, status="timeout")
    except KeyboardInterrupt:
        remove()
        raise
    except OSError as exc:
        return dict(result, status=f"infra ({type(exc).__name__})")
    (folder / "stderr.txt").write_bytes(done.stderr[-LIMIT_BYTES:])
    if done.returncode in (124, 137):
        return dict(result, status="timeout")
    if done.returncode == 92:
        return dict(result, status="patch_failed")
    if done.returncode:
        return dict(result, status=f"infra (container exit {done.returncode})")
    try:
        result.update(collect(done.stdout, folder, report))
    except (tarfile.TarError, OSError):
        result["status"] = "infra (unreadable results)"
    return result


def check_fresh(path, exits):
    """The report must have been written between the container's own start and end marks."""
    times = ET.parse(path).getroot().find("./{*}Times")
    if times is None or not {"started", "finished"} <= set(exits):
        raise CaseError("stale or undated report")
    seconds = [datetime.fromisoformat(re.sub(r"(\.\d{6})\d+", r"\1", times.attrib[k])).timestamp()
               for k in ("start", "finish")]
    if not exits["started"] - 2 <= seconds[0] <= seconds[1] <= exits["finished"] + 2:
        raise CaseError("stale report: written outside this run")


def report_of(result):
    if result["status"] != "completed":
        raise CaseError(result["status"])
    exits = result["exits"]
    for step in ("restore", "build"):
        if exits.get(step) != 0:
            raise CaseError(f"{step} failed or was not recorded")
    if result["extra_reports"]:
        raise CaseError("unexpected additional report")
    if "test" not in exits or not result["report"]:
        raise CaseError("missing report for this run")
    check_fresh(result["report"], exits)
    found = outcomes(result["report"])
    if exits["test"] != int(any(status == "Failed" for _, status in found)):
        raise CaseError("test exit code contradicts the report")
    return found


def check_red(case, report, found):
    """The new tests fail on the unfixed base, and for the stated reason."""
    problems = []
    broken = messages(report)
    failures = {name for name, status in found if status == "Failed"}
    if failures != set(case["expected_failures"]):
        problems.append(f"red: failed {sorted(failures)}, expected {sorted(case['expected_failures'])}")
    for name, reason in case["expected_failures"].items():
        if name in failures and " ".join(reason.split()) not in " ".join(broken.get(name, "").split()):
            problems.append(f"red: {name} failed for an unexpected reason")
    return problems


def check_controls(case, runs):
    """Base is stable, red fails for the stated reason, head and reference fix pass."""
    problems, reports = [], {}
    for stage in ("base-1", "base-2", "red", "head", "reference"):
        try:
            reports[stage] = report_of(runs[stage])
        except (ValueError, KeyError, OSError, ET.ParseError) as exc:
            problems.append(f"{stage}: {exc}")
    if problems:
        return problems, []
    if reports["base-1"] != reports["base-2"]:
        problems.append("base: the two clean base runs differ")
    problems += check_red(case, runs["red"]["report"], reports["red"])
    for stage in ("head", "reference"):
        try:
            check(runs["base-1"]["report"], runs["red"]["report"], runs[stage]["report"], case["new_tests"])
        except ValueError as exc:
            problems.append(f"{stage}: {exc}")
    passing = sorted(n for n, s in reports["red"] if s == "Passed" and n in case["new_tests"])
    return problems, passing


def judge(case, runs):
    """Return (tests verdict, problems) for the candidate once the controls hold."""
    result = runs["candidate"]
    if result["status"] == "patch_failed":
        return "fail", ["candidate: the reviewed patch does not apply to the base"]
    if result["status"] == "completed" and result["exits"].get("restore") == 0 \
            and result["exits"].get("build", 0) != 0:
        return "fail", ["candidate: build failed"]
    try:
        found = report_of(result)
    except (ValueError, KeyError, OSError, ET.ParseError) as exc:
        return "unknown", [f"candidate: {exc}"]
    failures = sorted(name for name, status in found if status == "Failed")
    if failures:
        return "fail", [f"candidate: failed {', '.join(failures)}"]
    try:
        check(runs["base-1"]["report"], runs["red"]["report"], result["report"], case["new_tests"])
    except ValueError as exc:
        return "fail", [f"candidate: {exc}"]
    return "pass", []


def summary(result):
    entry = {"status": result["status"], "exits": result["exits"]}
    if result["report"]:
        entry["trx_sha256"] = hashlib.sha256(result["report"].read_bytes()).hexdigest()
        try:
            counts = Counter(status for _, status in outcomes(result["report"]).elements())
            entry.update(passed=counts["Passed"], failed=counts["Failed"], skipped=counts["NotExecuted"])
        except (ValueError, KeyError, ET.ParseError):
            pass
    return entry


def execute(run, case, data, out, record):
    host = local_endpoint(run)
    image = run(["docker", "--host", host, "image", "inspect", "--format", "{{.Id}}", case["image"]],
                capture_output=True, text=True, timeout=30, check=True).stdout.strip()
    if not re.fullmatch(rf"sha256:{SHA256}", image):
        raise CaseError("prepared image not found")
    record["image_id"] = image
    tests = {"patches/2-tests.patch": data["tests.patch"]}
    stages = {"base-1": ("base.tar", {}), "base-2": ("base.tar", {}), "red": ("base.tar", tests),
              "head": ("head.tar", {}),
              "reference": ("base.tar", {"patches/1-change.patch": data["reference.patch"], **tests})}
    if "candidate.patch" in data:
        stages["candidate"] = ("base.tar", {"patches/1-change.patch": data["candidate.patch"], **tests})
    runs = {}
    for stage, (source, patches) in stages.items():
        print(f"running {stage}", flush=True)
        payload = pack({"source.tar": data[source], **patches})
        runs[stage] = run_stage(run, host, image, case, stage, payload, out, record["problems"])
    record["runs"] = {stage: summary(result) for stage, result in runs.items()}
    cleanup = list(record["problems"])
    problems, record["new_tests_passing_on_red"] = check_controls(case, runs)
    record["problems"] += problems
    if problems:
        return
    if "candidate" not in runs:
        record["tests"] = "no_patch"
    else:
        record["tests"], found = judge(case, runs)
        record["problems"] += found
    if record["tests"] != "unknown" and not cleanup:
        record["technical"] = "complete"


def main(argv=None, run=subprocess.run, ask=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("case", type=Path)
    parser.add_argument("--approve", help="input digest you reviewed (at least 12 characters)")
    parser.add_argument("--out", type=Path, help="new folder for results")
    args = parser.parse_args(argv)
    try:
        case, data = load(args.case)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Incomplete, nothing was run: {exc}")
        return INCOMPLETE
    now = datetime.now(timezone.utc)
    out = args.out or Path("verify-out") / f"{case['case_id']}-{now:%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:8]}"
    stamp = digest(case)
    record = {"case_id": case["case_id"], "input_digest": stamp, "graded_utc": now.isoformat(),
              "technical": "incomplete", "tests": "unknown", "process": "not_assessed",
              "review": "pending", "attempt": case.get("attempt"), "problems": [], "runs": {}}

    def save():
        (out / "result.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
        print(f"technical: {record['technical']}, tests: {record['tests']}, review: {record['review']}")
        for problem in record["problems"]:
            print(f"  - {problem}")
        print(f"Records: {out}")

    show(args.case, case, data)
    print(f"Input digest: {stamp}")
    try:
        if "candidate.patch" in data:
            try:
                check_patch(data["candidate.patch"], case["allowed"], case["test_paths"])
            except PatchError as exc:
                out.mkdir(parents=True)
                record.update(technical="not_run", tests="rejected", problems=[f"candidate: {exc}"])
                save()
                return REJECTED
        approval = args.approve
        if approval is None:
            ask = ask or (input if sys.stdin.isatty() else None)
            print("Review the files above. Project code runs only after approval.")
            try:
                approval = ask("Type the first 12 characters of the input digest to run: ").strip() if ask else ""
            except EOFError:  # an empty stdin can look like a terminal on Windows
                approval = ""
        if len(approval) < 12 or not stamp.startswith(approval):
            print(f"Not approved, nothing was run. After review add: --approve {stamp}")
            return INCOMPLETE
        out.mkdir(parents=True)
        try:
            execute(run, case, data, out, record)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            record["problems"].append(f"setup: {exc}")
        save()
    except (OSError, EOFError) as exc:
        print(f"Incomplete: {exc}")
        return INCOMPLETE
    if record["technical"] != "complete":
        return INCOMPLETE
    if record["tests"] != "pass":
        return REJECTED
    print("Automatic checks matched. A final pass still requires human review of the patch.")
    return PASSED


if __name__ == "__main__":
    sys.exit(main())
