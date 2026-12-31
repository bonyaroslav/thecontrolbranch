"""Check three local .NET TRX reports for a reproducible regression."""
import argparse
from collections import Counter
import xml.etree.ElementTree as ET


def outcomes(path):
    root = ET.parse(path).getroot()
    summaries = root.findall("./{*}ResultSummary")
    if len(summaries) != 1 or summaries[0].get("outcome") not in {"Completed", "Passed", "Failed"}:
        raise ValueError(f"{path}: missing or incomplete test run")
    summary = summaries[0]
    tests = root.findall("./{*}Results/{*}UnitTestResult")
    if len(root.findall(".//{*}UnitTestResult")) != len(tests):
        raise ValueError(f"{path}: nested results require manual review")
    results = Counter((t.attrib["testName"], t.attrib["outcome"]) for t in tests)
    if not results or any(not name.strip() or status not in {"Passed", "Failed", "NotExecuted"}
                          for name, status in results):
        raise ValueError(f"{path}: empty or inconclusive test run")
    if len({t.attrib["testName"] for t in tests}) != len(tests):
        raise ValueError(f"{path}: ambiguous repeated names require manual review")
    counts = Counter(t.attrib["outcome"] for t in tests)
    if (summary.get("outcome") == "Failed") != bool(counts["Failed"]):
        raise ValueError(f"{path}: summary conflicts with individual outcomes")
    counters = summary.findall("./{*}Counters")
    expected = {"total": len(tests), "passed": counts["Passed"], "failed": counts["Failed"],
                "executed": counts["Passed"] + counts["Failed"]}
    if len(counters) != 1 or any(int(counters[0].get(k, "-1")) != v for k, v in expected.items()):
        raise ValueError(f"{path}: missing or inconsistent test counters")
    if any(int(counters[0].get(k, "0")) for k in ("error", "timeout", "aborted", "disconnected")):
        raise ValueError(f"{path}: test infrastructure reported an error")
    return results


def messages(path):
    """Failure message per test name, for checking why a test failed."""
    found = {}
    for test in ET.parse(path).getroot().findall("./{*}Results/{*}UnitTestResult"):
        node = test.find("./{*}Output/{*}ErrorInfo/{*}Message")
        if node is not None:
            found[test.attrib["testName"]] = node.text or ""
    return found


def check(base, red, green, expected):
    original, broken, fixed = map(outcomes, (base, red, green))
    if not any(s == "Passed" for _, s in original) or any(s == "Failed" for _, s in original):
        raise ValueError("Baseline must pass")
    if not expected or len(expected) != len(set(expected)) or any(n in expected for n, _ in original):
        raise ValueError("Supply exact new TRX test names")
    if not original <= broken or not original <= fixed:
        raise ValueError("A baseline result disappeared or changed")
    names = {name for name, _ in original} | set(expected)
    if any({name for name, _ in run} != names for run in (broken, fixed)):
        raise ValueError("Unexpected change to the test inventory")
    failures = {n for n, s in broken if s == "Failed"}
    if not failures or not failures <= set(expected):
        raise ValueError("Expected failures only in the named new tests")
    if any(s == "Failed" for _, s in fixed):
        raise ValueError("The fixed copy still fails")
    for name in expected:
        total = broken[name, "Passed"] + broken[name, "Failed"]
        if not total or fixed[name, "Passed"] != total:
            raise ValueError(f"Missing test or execution count changed: {name}")
    return sorted(failures)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "red", "green"):
        parser.add_argument(name)
    parser.add_argument("names", nargs="+", help="Exact testName values in the TRX files")
    args = parser.parse_args()
    try:
        failed = check(args.base, args.red, args.green, args.names)
        print("Observed failures that became passes:", *failed, sep="\n")
        print("Manually confirm each failure matches the reported bug.")
    except (ValueError, KeyError, ET.ParseError, OSError) as exc:
        parser.error(str(exc))
