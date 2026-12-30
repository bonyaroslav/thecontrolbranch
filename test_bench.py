"""Synthetic fixtures only. No project, GPU, network or SDK required."""
import csv
import tempfile
import unittest
from pathlib import Path

import bench
from check_trx import check


class OfflineTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.plan = dict(suite="fixture", rounds=1, timeout_s=90, context_tokens=1024,
                         harness="fake", harness_version="fixture", engine="fake", engine_revision="fixture",
                         sdk_version="fixture", shared_settings="fixture", sandbox="fixture",
                         cases=[dict(id="bug", repository="fixture", base="a"*40, prompt="fix",
                                     test_patch_sha256="b"*64, test_command="fixture",
                                     preflight_evidence="dummy")],
                         models=[dict(id="local", source="fixture", files_sha256=["c"*64],
                                      settings="fixture")])
        self.files = [self.root / (h+".csv") for h in bench.HOSTS]

    def rows(self, host, outcome="pass", elapsed="10", **extras):
        path = self.files[host]
        bench.template(self.plan, bench.HOSTS[host], path)
        with path.open(newline="") as src:
            row = next(csv.DictReader(src))
        evidence = path.with_suffix(".txt")
        evidence.write_text("Synthetic evidence only")
        grade = "pass" if outcome == "pass" else ""
        row.update(outcome=outcome, elapsed_s=elapsed, evidence=evidence.name, tests=grade, review=grade)
        row.update(extras)
        with path.open("w", newline="") as dest:
            w = csv.DictWriter(dest, fieldnames=bench.FIELDS)
            w.writeheader()
            w.writerow(row)

    def test_pair(self):
        self.rows(0, gpu_mean_pct="80")
        self.rows(1, elapsed="15", swap_delta_gib="-0.2")
        text = bench.report(self.plan, *self.files)
        self.assertIn("1.50x", text)
        self.assertIn("80.00", text)
        self.assertIn("-0.20", text)

    def test_no_ratio_on_failure(self):
        self.rows(0)
        self.rows(1, "no_fit", "")
        self.assertNotIn("1.00x", bench.report(self.plan, *self.files))

    def test_changed_plan(self):
        self.rows(0)
        self.plan["cases"][0]["prompt"] = "different"
        self.rows(1)
        with self.assertRaises(ValueError):
            bench.report(self.plan, *self.files)

    def test_no_overwrite(self):
        self.rows(0)
        with self.assertRaises(FileExistsError):
            bench.template(self.plan, "windows", self.files[0])

    def test_empty_plan(self):
        with self.assertRaises(ValueError):
            bench.matrix(dict(self.plan, cases=[]))

    def test_invalid_load(self):
        self.rows(0, cpu_mean_pct="101")
        with self.assertRaises(ValueError):
            bench.read_runs(self.files[0], "windows", self.plan)

    def test_late_pass(self):
        self.rows(0, elapsed="120")
        with self.assertRaisesRegex(ValueError, "exceeded"):
            bench.read_runs(self.files[0], "windows", self.plan)

    def test_pass_requires_review(self):
        self.rows(0, review="fail")
        with self.assertRaisesRegex(ValueError, "independent"):
            bench.read_runs(self.files[0], "windows", self.plan)

    def test_missing_evidence(self):
        self.rows(0, evidence="missing.txt")
        with self.assertRaisesRegex(ValueError, "evidence"):
            bench.read_runs(self.files[0], "windows", self.plan)

    def test_evidence_outside(self):
        self.rows(0, evidence="../other.txt")
        with self.assertRaisesRegex(ValueError, "relative"):
            bench.read_runs(self.files[0], "windows", self.plan)

    def trx(self, name, extra="", baseline=True):
        p = self.root / name
        results = '<UnitTestResult testName="old" outcome="Passed"/>' if baseline else ""
        if extra:
            results += f'<UnitTestResult testName="new" outcome="{extra}"/>'
        status = "Failed" if extra == "Failed" else "Completed"
        total = int(baseline) + int(bool(extra))
        failed = int(extra == "Failed")
        executed = total - int(extra == "NotExecuted")
        p.write_text(f'<TestRun xmlns="urn:fixture"><Results>{results}</Results>'
                     f'<ResultSummary outcome="{status}"><Counters total="{total}" executed="{executed}" '
                     f'passed="{executed-failed}" failed="{failed}"/></ResultSummary></TestRun>')
        return p

    def test_unexpected_skip(self):
        green = self.trx("green", "Passed")
        green.write_text(green.read_text().replace('total="2"', 'total="3"').replace(
            '</Results>', '<UnitTestResult testName="other" outcome="NotExecuted"/></Results>'))
        with self.assertRaisesRegex(ValueError, "inventory"):
            check(self.trx("base"), self.trx("red", "Failed"), green, ["new"])

    def test_misleading_summary(self):
        green = self.trx("green", "Passed")
        green.write_text(green.read_text().replace('failed="0"', 'failed="1"'))
        with self.assertRaisesRegex(ValueError, "counters"):
            check(self.trx("base"), self.trx("red", "Failed"), green, ["new"])

    def test_ambiguous_test_name(self):
        green = self.trx("green", "Passed")
        green.write_text(green.read_text().replace('testName="old"', 'testName="new"'))
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            check(self.trx("base"), self.trx("red", "Failed"), green, ["new"])

    def test_reproduced(self):
        self.assertEqual(["new"], check(self.trx("base"), self.trx("red", "Failed"),
                                       self.trx("green", "Passed"), ["new"]))

    def test_missing_regression(self):
        with self.assertRaises(ValueError):
            check(self.trx("base"), self.trx("red", "Failed"), self.trx("green"), ["new"])

    def test_dropped_baseline(self):
        with self.assertRaises(ValueError):
            check(self.trx("base"), self.trx("red", "Failed"),
                  self.trx("green", "Passed", False), ["new"])

    def test_false_positive(self):
        with self.assertRaises(ValueError):
            check(self.trx("base"), self.trx("red", "Passed"), self.trx("green", "Passed"), ["new"])
