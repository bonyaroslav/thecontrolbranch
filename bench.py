"""Offline planning and paired reports. No network, installation or model calls."""
import argparse
import csv
import hashlib
import json
import math
import re
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
PLAN = ROOT / "studies/pair.json"
HOSTS = ("windows", "mac")
KEY = ("plan", "case", "model", "round")
METRICS = ("cpu_mean_pct", "gpu_mean_pct", "host_used_peak_gib",
           "vram_peak_gib", "swap_delta_gib")
NUMBERS = ("elapsed_s", "load_s", "grade_s", "input_tokens", "output_tokens") + METRICS
FIELDS = KEY + ("host", "outcome", "tests", "review") + NUMBERS + ("evidence", "notes")
OUTCOMES = {"pass", "fail", "timeout", "blocked", "no_fit", "infra"}


def matrix(plan):
    if not plan["cases"] or not plan["models"]:
        raise ValueError("Waiting for selected cases and model files. No attempts scheduled.")
    required_settings = ("suite", "harness", "harness_version", "engine", "engine_revision",
                         "sdk_version", "shared_settings", "sandbox")
    pending = [s for s in required_settings if not plan.get(s)]
    if pending:
        raise ValueError("Complete the shared settings: " + ", ".join(pending))
    for key in ("rounds", "timeout_s", "context_tokens"):
        if type(plan[key]) is not int or plan[key] < 1:
            raise ValueError(f"Invalid {key}")
    for group, required in (("cases", ("id", "repository", "base", "prompt", "test_patch_sha256",
                                       "test_command", "preflight_evidence")),
                            ("models", ("id", "source", "files_sha256", "settings"))):
        seen = set()
        for item in plan[group]:
            if not all(item.get(k) for k in required):
                raise ValueError(f"Missing field in {group}. Required: {required}")
            name = item["id"]
            if not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", name) or name in seen:
                raise ValueError(f"Invalid or duplicate ID {name}")
            seen.add(name)
            if group == "cases":
                if not re.fullmatch("[0-9a-f]{40}", item["base"]):
                    raise ValueError("Use full base commit IDs")
                hashes = [item["test_patch_sha256"]]
            else:
                hashes = item["files_sha256"]
            if not isinstance(hashes, list) or not all(re.fullmatch("[0-9a-f]{64}", h) for h in hashes):
                raise ValueError("Expected SHA-256 values")
    canonical = json.dumps(plan, sort_keys=True).encode()
    stamp = hashlib.sha256(canonical).hexdigest()
    rows = []
    for case in plan["cases"]:
        for n in range(1, plan["rounds"] + 1):
            for model in plan["models"][::1 if n % 2 else -1]:
                rows.append(dict(zip(KEY, (stamp, case["id"], model["id"], str(n)))))
    return rows


def template(plan, host, path):
    rows = matrix(plan)
    with path.open("x", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow(dict(row, host=host))


def identity(row):
    return tuple(row[k] for k in KEY)


def read_runs(path, host, plan):
    expected = {identity(r) for r in matrix(plan)}
    runs = {}
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError(f"{path}: wrong CSV columns")
        for r in reader:
            k = identity(r)
            if k not in expected or k in runs or r["host"] != host:
                raise ValueError(f"{path}: unexpected plan, host or duplicate attempt")
            if None in r or None in r.values():
                raise ValueError(f"{path}: invalid row length")
            if r["outcome"] not in OUTCOMES or not r["evidence"].strip():
                raise ValueError(f"{path}: record outcome and evidence for each attempt")
            ref = r["evidence"]
            if not re.fullmatch(r"[a-zA-Z0-9._/-]+", ref) or ref.startswith("/") or ".." in ref.split("/"):
                raise ValueError(f"{path}: use a relative evidence file path")
            evidence = (path.parent / ref).resolve()
            if (not evidence.is_relative_to(path.parent.resolve()) or evidence == path.resolve()
                    or not evidence.is_file() or not evidence.stat().st_size):
                raise ValueError(f"{path}: missing or invalid evidence file for {k[1:]}")
            if any(r[f] not in {"", "pass", "fail"} for f in ("tests", "review")):
                raise ValueError(f"{path}: invalid grading field")
            if r["outcome"] == "pass" and (r["tests"], r["review"]) != ("pass", "pass"):
                raise ValueError(f"{path}: passing requires independent tests and review")
            for f in NUMBERS:
                if r[f]:
                    v = float(r[f])
                    if not math.isfinite(v) or (v < 0 and f != "swap_delta_gib"):
                        raise ValueError(f"Invalid {f}")
                    if f.endswith("_pct") and v > 100:
                        raise ValueError(f"Invalid {f}")
            if r["outcome"] in {"pass", "fail", "timeout"} and not float(r["elapsed_s"] or 0):
                raise ValueError(f"{path}: elapsed time required")
            if r["outcome"] in {"pass", "fail"} and float(r["elapsed_s"]) > plan["timeout_s"]:
                raise ValueError(f"{path}: result exceeded the time budget")
            runs[k] = r
    if set(runs) != expected:
        raise ValueError(f"{path}: missing attempts")
    return runs


def report(plan, windows, mac):
    win, apple = [read_runs(p, h, plan) for p, h in zip((windows, mac), HOSTS)]
    lines = ["| Case | Model | Round | Windows (s) | Mac (s) | Mac / Win time |",
             "|---|---|---:|---|---|---:|"]
    for k, w in win.items():
        m = apple[k]
        ratio = "-"
        if w["outcome"] == m["outcome"] == "pass":
            ratio = f'{float(m["elapsed_s"]) / float(w["elapsed_s"]):.2f}x'
        cells = [f'{r["outcome"]} {r["elapsed_s"]}'.rstrip() for r in (w, m)]
        lines.append("| " + " | ".join([*k[1:], *cells, ratio]) + " |")
    lines += ["", "Ratios use paired passes only. Above 1 means more time on Mac.",
              "Load and grading times are separate. Utilization is host-specific.",
              "", "| Model | Host | Metric | Median | Samples |", "|---|---|---|---:|---:|"]
    for model in plan["models"]:
        for host, runs in zip(HOSTS, (win, apple)):
            for field in ("load_s", "grade_s", *METRICS):
                values = [float(r[field]) for r in runs.values() if r[field]
                          and r["model"] == model["id"] and r["outcome"] not in {"infra", "no_fit"}]
                if values:
                    lines.append(f'| {model["id"]} | {host} | {field} | {median(values):.2f} | {len(values)} |')
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="action", required=True)
    cmd.add_parser("status")
    create = cmd.add_parser("plan")
    create.add_argument("host", choices=HOSTS)
    create.add_argument("output", type=Path)
    compare = cmd.add_parser("compare")
    compare.add_argument("windows", type=Path)
    compare.add_argument("mac", type=Path)
    args = parser.parse_args()
    try:
        plan = json.loads(PLAN.read_text(encoding="utf-8"))
        if args.action == "status":
            print("Offline records only. Live isolation has not been verified by this tool.")
            print(f'{len(plan["cases"])} cases, {len(plan["models"])} model configurations')
            if not plan["cases"]:
                print("Awaiting owner-supplied cases. See PREFLIGHT.md before execution.")
            elif not plan["models"]:
                print("Next: select one model and pin its files.")
            else:
                print(f"{len(matrix(plan))} planned attempts per host")
        elif args.action == "plan":
            template(plan, args.host, args.output)
        else:
            print(report(plan, args.windows, args.mac))
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
