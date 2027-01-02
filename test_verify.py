"""Reviewer path on synthetic packages. Docker is replaced; no .NET, network or container runs."""
import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import verify

BASE, HEAD = "a" * 40, "b" * 40
OLD, NEW, EXTRA = "Toy.Tests.Smaller", "Toy.Tests.ExactLimit", "Toy.Tests.AlreadyWorks"
ENDPOINT = "npipe:////./pipe/dockerDesktopLinuxEngine"


def diff(path, old="old", new="new", header=""):
    return (f"diff --git a/{path} b/{path}\n{header}index 1111111..2222222 100644\n"
            f"--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@\n-{old}\n+{new}\n").encode()


def created(path, mode="100644"):
    return (f"diff --git a/{path} b/{path}\nnew file mode {mode}\nindex 0000000..2222222\n"
            f"--- /dev/null\n+++ b/{path}\n@@ -0,0 +1 @@\n+class Added {{ }}\n").encode()


def archive(commit, files, link=None):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.PAX_FORMAT,
                      pax_headers={"comment": commit}) as tar:
        for name, text in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(text)
            tar.addfile(info, io.BytesIO(text.encode()))
        if link:
            info = tarfile.TarInfo(link)
            info.type, info.linkname = tarfile.SYMTYPE, "/etc/passwd"
            tar.addfile(info)
    return buf.getvalue()


def make_case(folder, files=None, **changes):
    folder.mkdir()
    data = {
        "Dockerfile": b"FROM example.invalid/sdk@sha256:" + b"c" * 64 + b"\n",
        "base.tar": archive(BASE, {"src/Parcel.cs": "old\n"}),
        "head.tar": archive(HEAD, {"src/Parcel.cs": "new\n"}),
        "tests.patch": diff("tests/ParcelTests.cs"),
        "reference.patch": diff("src/Parcel.cs"),
        "candidate.patch": diff("src/Parcel.cs", new="other"),
    }
    data.update(files or {})
    data = {k: v for k, v in data.items() if v is not None}
    for name, content in data.items():
        (folder / name).write_bytes(content)
    case = dict(schema=1, case_id="toy", repository="https://example.invalid/toy.git",
                base=BASE, head=HEAD, image="tcb-case-toy", allowed=r"src/.+\.cs",
                test_paths=r"tests/.+", project="tests/Toy.Tests.csproj", framework="net10.0",
                new_tests=[NEW, EXTRA], expected_failures={NEW: "Expected: True But was: False"},
                add_hosts=[], limits=dict(timeout_s=120, cpus=2, memory="2g", pids=256, work="1g"),
                files={k: hashlib.sha256(v).hexdigest() for k, v in data.items()})
    case.update(changes)
    (folder / "case.json").write_text(json.dumps(case))
    return verify.digest(case)


GOOD = {"base-1": {OLD: "Passed"}, "base-2": {OLD: "Passed"},
        "red": {OLD: "Passed", NEW: "Failed", EXTRA: "Passed"},
        "head": {OLD: "Passed", NEW: "Passed", EXTRA: "Passed"},
        "reference": {OLD: "Passed", NEW: "Passed", EXTRA: "Passed"},
        "candidate": {OLD: "Passed", NEW: "Passed", EXTRA: "Passed"}}


def trx(tests, started, finished, message="\n  Expected: True\n  But was:  False\n"):
    iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.1234567+00:00")
    rows = "".join(
        f'<UnitTestResult testName="{n}" outcome="{o}">'
        + (f"<Output><ErrorInfo><Message>{message}</Message></ErrorInfo></Output>" if o == "Failed" else "")
        + "</UnitTestResult>" for n, o in tests.items())
    failed = sum(o == "Failed" for o in tests.values())
    passed = sum(o == "Passed" for o in tests.values())
    return (f'<TestRun xmlns="urn:fixture"><Times start="{iso(started)}" finish="{iso(finished)}"/>'
            f'<Results>{rows}</Results><ResultSummary outcome="{"Failed" if failed else "Completed"}">'
            f'<Counters total="{len(tests)}" executed="{passed + failed}" passed="{passed}" '
            f'failed="{failed}"/></ResultSummary></TestRun>').encode()


class Docker:
    """Stands in for the docker CLI. Each stage can be overridden."""

    def __init__(self, endpoint=ENDPOINT, **stages):
        self.endpoint, self.stages, self.calls, self.inputs = endpoint, stages, [], {}

    def __call__(self, args, **kw):
        self.calls.append(args)
        done = lambda out, code=0: subprocess.CompletedProcess(args, code, out, "")
        if "context" in args:
            return done(self.endpoint + "\n")
        if "image" in args:
            return done("sha256:" + "d" * 64 + "\n")
        if "rm" in args[:4]:
            return done("")
        name = args[args.index("--name") + 1]
        stage = name.split("-", 2)[2].rsplit("-", 1)[0]
        self.inputs[stage] = kw["input"]
        plan = self.stages.get(stage.replace("-", "_"), {})
        if plan.get("hang"):
            raise subprocess.TimeoutExpired(args, kw["timeout"])
        if "code" in plan:
            return subprocess.CompletedProcess(args, plan["code"], b"", b"")
        tests = plan.get("tests", GOOD[stage])
        exits = dict(started=1000, restore=0, build=0,
                     test=int("Failed" in tests.values()), finished=1010)
        exits.update(plan.get("exits", {}))
        if exits["build"]:
            exits.pop("test")
        files = {"./exits": "".join(f"{k}={v}\n" for k, v in exits.items()).encode(),
                 "./log.txt": b"log"}
        if "test" in exits and not plan.get("no_report"):
            report = plan.get("report", args[-1])
            files["./trx/" + report] = trx(tests, *plan.get("times", (1001, 1009)),
                                           **({"message": plan["message"]} if "message" in plan else {}))
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as tar:
            for member, content in files.items():
                info = tarfile.TarInfo(member)
                info.size = len(content)
                tar.addfile(info, io.BytesIO(content))
        return subprocess.CompletedProcess(args, 0, buf.getvalue(), b"")

    @property
    def runs(self):
        return [a for a in self.calls if "run" in a]


class ReviewerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("DOCKER_HOST", None)
        self.n = 0

    def review(self, docker=None, approve=None, files=None, **changes):
        self.n += 1
        folder, out = self.root / f"case{self.n}", self.root / f"out{self.n}"
        digest = make_case(folder, files, **changes)
        docker = docker or Docker()
        argv = [str(folder), "--out", str(out), "--approve", approve or digest]
        with contextlib.redirect_stdout(io.StringIO()) as text:
            code = verify.main(argv, run=docker)
        result = json.loads((out / "result.json").read_text()) if (out / "result.json").exists() else None
        return code, result, docker, text.getvalue()

    def assert_incomplete(self, docker, fragment):
        code, result, _, _ = self.review(docker)
        self.assertEqual(3, code)
        self.assertEqual("incomplete", result["technical"])
        self.assertIn(fragment, " ".join(result["problems"]))

    def test_correct_chain_waits_for_human_review(self):
        code, result, docker, text = self.review()
        self.assertEqual(0, code)
        self.assertEqual(("complete", "pass", "not_assessed", "pending"),
                         tuple(result[k] for k in ("technical", "tests", "process", "review")))
        self.assertEqual(6, len(docker.runs))
        self.assertEqual([EXTRA], result["new_tests_passing_on_red"])
        self.assertIn("human review", text)

    def test_containers_are_offline_without_mounts(self):
        _, _, docker, _ = self.review()
        for args in docker.runs:
            for flag in ("--network=none", "--read-only", "--cap-drop=ALL", "--pull=never",
                         "--security-opt=no-new-privileges", "--user=10001:10001"):
                self.assertIn(flag, args)
            self.assertFalse([a for a in args if a in ("-v", "--volume", "--mount", "--privileged")
                              or a.startswith(("--volume=", "--mount=", "--device", "-v="))])
            self.assertIn("sha256:" + "d" * 64, args)
            self.assertEqual(["--host", ENDPOINT], args[1:3])
        self.assertEqual(6, len({a[a.index("--name") + 1] for a in docker.runs}))

    def test_reviewed_patch_bytes_reach_the_candidate_copy_only(self):
        _, _, docker, _ = self.review()
        names = lambda stage: tarfile.open(fileobj=io.BytesIO(docker.inputs[stage])).getnames()
        self.assertEqual(["source.tar"], names("base-1"))
        self.assertEqual(["source.tar", "patches/2-tests.patch"], names("red"))
        self.assertEqual(["source.tar"], names("head"))
        with tarfile.open(fileobj=io.BytesIO(docker.inputs["candidate"])) as tar:
            self.assertEqual(diff("src/Parcel.cs", new="other"),
                             tar.extractfile("patches/1-change.patch").read())

    def test_wrong_patch(self):
        tests = {OLD: "Passed", NEW: "Failed", EXTRA: "Passed"}
        code, result, _, _ = self.review(Docker(candidate={"tests": tests}))
        self.assertEqual((1, "fail"), (code, result["tests"]))
        self.assertIn(NEW, " ".join(result["problems"]))

    def test_candidate_dropping_a_test_is_not_success(self):
        code, result, _, _ = self.review(Docker(candidate={"tests": {OLD: "Passed", NEW: "Passed"}}))
        self.assertEqual((1, "fail"), (code, result["tests"]))

    def test_candidate_build_failure(self):
        code, result, _, _ = self.review(Docker(candidate={"exits": {"build": 1}}))
        self.assertEqual((1, "fail"), (code, result["tests"]))

    def test_candidate_that_does_not_apply(self):
        code, result, _, _ = self.review(Docker(candidate={"code": 92}))
        self.assertEqual((1, "fail"), (code, result["tests"]))

    def test_control_build_failure_is_incomplete(self):
        self.assert_incomplete(Docker(base_1={"exits": {"build": 1}}), "build")

    def test_unstable_baseline(self):
        self.assert_incomplete(Docker(base_2={"tests": {OLD: "NotExecuted"}}), "base")

    def test_unexpected_failure_reason(self):
        self.assert_incomplete(Docker(red={"message": "NullReferenceException"}), "reason")

    def test_unexpected_failing_test_on_red(self):
        tests = {OLD: "Passed", NEW: "Failed", EXTRA: "Failed"}
        self.assert_incomplete(Docker(red={"tests": tests}), "expected")

    def test_stale_report_time(self):
        self.assert_incomplete(Docker(candidate={"times": (10, 20)}), "stale")

    def test_report_from_another_run(self):
        self.assert_incomplete(Docker(candidate={"report": "old.trx"}), "report")

    def test_missing_report(self):
        self.assert_incomplete(Docker(candidate={"no_report": True}), "report")

    def test_zero_tests(self):
        self.assert_incomplete(Docker(candidate={"tests": {}}), "empty")

    def test_head_missing_a_test(self):
        self.assert_incomplete(Docker(head={"tests": {OLD: "Passed", NEW: "Passed"}}), "head")

    def test_exit_code_contradicts_report(self):
        tests = {OLD: "Passed", NEW: "Failed", EXTRA: "Passed"}
        self.assert_incomplete(Docker(candidate={"tests": tests, "exits": {"test": 0}}), "exit")

    def test_nonzero_test_exit_without_failures(self):
        self.assert_incomplete(Docker(candidate={"exits": {"test": 1}}), "exit")

    def test_timeout_removes_the_container_and_does_not_retry(self):
        docker = Docker(candidate={"hang": True})
        self.assert_incomplete(docker, "timeout")
        name = docker.runs[-1][docker.runs[-1].index("--name") + 1]
        self.assertEqual(["docker", "--host", ENDPOINT, "rm", "-f", name], docker.calls[-1])
        self.assertEqual(6, len(docker.runs))

    def test_no_approval_runs_nothing(self):
        code, result, docker, text = self.review(approve="0" * 64)
        self.assertEqual(3, code)
        self.assertEqual([], docker.runs)
        self.assertIn("src/Parcel.cs", text)
        self.assertIn(BASE, text)

    def test_prompt_approval(self):
        folder = self.root / "asked"
        digest = make_case(folder)
        with contextlib.redirect_stdout(io.StringIO()):
            code = verify.main([str(folder), "--out", str(self.root / "o")],
                               run=Docker(), ask=lambda _: digest[:12])
        self.assertEqual(0, code)

    def test_closed_input_at_the_prompt_means_not_approved(self):
        # Windows reports an empty stdin as a terminal, so the prompt can hit end of file.
        folder = self.root / "closed"
        digest = make_case(folder)

        def closed(_):
            raise EOFError

        docker = Docker()
        with contextlib.redirect_stdout(io.StringIO()) as text:
            code = verify.main([str(folder), "--out", str(self.root / "o")], run=docker, ask=closed)
        self.assertEqual((3, []), (code, docker.calls))
        self.assertIn(f"Not approved, nothing was run. After review add: --approve {digest}", text.getvalue())

    def test_swapped_patch_is_rejected_before_execution(self):
        folder = self.root / "swapped"
        digest = make_case(folder)
        (folder / "candidate.patch").write_bytes(diff("src/Parcel.cs", new="swapped"))
        docker = Docker()
        with contextlib.redirect_stdout(io.StringIO()):
            code = verify.main([str(folder), "--out", str(self.root / "o"), "--approve", digest], run=docker)
        self.assertEqual((3, []), (code, docker.calls))

    def test_new_allowed_source_file_is_kept(self):
        content = diff("src/Parcel.cs") + created("src/Limits/Max.cs")
        code, _, docker, _ = self.review(files={"candidate.patch": content})
        self.assertEqual(0, code)
        with tarfile.open(fileobj=io.BytesIO(docker.inputs["candidate"])) as tar:
            self.assertIn(b"src/Limits/Max.cs", tar.extractfile("patches/1-change.patch").read())

    def test_forbidden_patches_never_run(self):
        traditional = diff("src/Parcel.cs") + b"--- a/tests/ParcelTests.cs\n+++ b/tests/ParcelTests.cs\n@@ -1 +1 @@\n-a\n+b\n"
        rename = (b"diff --git a/src/A.cs b/src/B.cs\nsimilarity index 100%\n"
                  b"rename from src/A.cs\nrename to src/B.cs\n")
        deletion = (b"diff --git a/src/A.cs b/src/A.cs\ndeleted file mode 100644\nindex 1111111..0000000\n"
                    b"--- a/src/A.cs\n+++ /dev/null\n@@ -1 +0,0 @@\n-x\n")
        bad = {"test edit": diff("tests/ParcelTests.cs"), "project": diff("src/Toy.csproj"),
               "dependency": diff("Directory.Packages.props"), "outside": diff("src/../x.cs"),
               "absolute": diff("/etc/x.cs"), "build output": diff("src/obj/x.cs"),
               "git dir": diff("src/.git/x.cs"), "symlink": created("src/Link.cs", "120000"),
               "executable": created("src/Run.cs", "100755"), "mode": diff("src/A.cs", header="old mode 100644\nnew mode 100755\n"),
               "binary": b"diff --git a/src/A.cs b/src/A.cs\nindex 1..2 100644\nGIT binary patch\n",
               "rename": rename, "deletion": deletion, "hidden section": traditional, "empty": b""}
        for label, content in bad.items():
            with self.subTest(label):
                code, result, docker, _ = self.review(files={"candidate.patch": content})
                self.assertEqual((1, "rejected"), (code, result["tests"]))
                self.assertEqual([], docker.runs)

    def test_bad_control_inputs_are_incomplete_before_execution(self):
        sdk = b"FROM example.invalid/sdk:10.0\n"
        bad = {"unpinned image": dict(files={"Dockerfile": sdk}),
               "wrong commit": dict(files={"base.tar": archive(HEAD, {"a": "x"})}),
               "link in source": dict(files={"base.tar": archive(BASE, {"a": "x"}, link="src/l")}),
               "test patch outside tests": dict(files={"tests.patch": diff("src/Parcel.cs")}),
               "short revision": dict(base="abc"),
               "unsafe project": dict(project="x; rm -rf /"),
               "host route": dict(add_hosts=["example.com:10.0.0.1"]),
               "reason without test": dict(expected_failures={})}
        for label, kwargs in bad.items():
            with self.subTest(label):
                code, _, docker, _ = self.review(**kwargs)
                self.assertEqual((3, []), (code, docker.calls))

    def test_remote_docker_is_refused(self):
        code, result, docker, _ = self.review(Docker(endpoint="tcp://example.invalid:2375"))
        self.assertEqual((3, []), (code, docker.runs))
        with patch.dict(os.environ, DOCKER_HOST="ssh://example.invalid"):
            code, _, docker, _ = self.review()
        self.assertEqual((3, []), (code, docker.runs))

    def test_attempt_without_patch_keeps_the_reason(self):
        files = {"candidate.patch": None, "attempt.md": b"Agent hit the time limit.\n"}
        code, result, docker, _ = self.review(
            files=files, attempt=dict(outcome="timeout", reason="time limit", evidence="attempt.md"))
        self.assertEqual((1, "complete", "no_patch"), (code, result["technical"], result["tests"]))
        self.assertEqual("time limit", result["attempt"]["reason"])
        self.assertEqual(5, len(docker.runs))

    def test_verification_guide_example_is_a_valid_manifest(self):
        guide = (Path(verify.__file__).parent / "VERIFYING.md").read_text(encoding="utf-8")
        block = guide.split("```json\n", 1)[1].split("```", 1)[0]
        verify.check_manifest(json.loads(block))


class PatchTests(unittest.TestCase):
    def test_split_preserves_bytes_and_never_relaxes_grader_scope(self):
        fix = diff("src/A.cs", new="diff --git a/p b/p\r")
        extra = created("tests/Unit/Parsing/Regression.cs")
        other = created("src/B.cs")
        args = (r"src/.+\.cs", "tests/.+", "tests/Unit/Unit.csproj")
        self.assertEqual((fix + other, extra), verify.split_submission(fix + extra + other, *args))
        self.assertEqual((fix, b""), verify.split_submission(fix, *args))
        self.assertEqual((b"", extra), verify.split_submission(extra, *args))
        with self.assertRaises(verify.PatchError):
            verify.check_patch(fix + extra, *args[:2])

    def test_forbidden_changes_cannot_be_filtered_out(self):
        extra = created("tests/Unit/Regression.cs")
        for bad in (diff("tests/Unit/Original.cs"), created("tests/Other/A.cs"),
                    created("tests/Unit/obj/A.cs"), created("tests/Unit/A.csproj"),
                    created("tests/Unit/../A.cs"), created("tests/Unit/A.cs", "120000"),
                    extra + extra, extra + b"bad\n", diff("Directory.Build.props")):
            with self.subTest(bad=bad), self.assertRaises(verify.PatchError):
                verify.split_submission(diff("src/A.cs") + bad, r"src/.+\.cs", "tests/.+", "tests/Unit/U.csproj")

    def test_real_git_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            git = lambda *a: subprocess.run(
                ["git", "-c", "core.autocrlf=false", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a],
                cwd=tmp, check=True, capture_output=True).stdout
            git("init", "-q")
            src = Path(tmp, "src")
            src.mkdir()
            (src / "A.cs").write_bytes(b"one\n\ntwo\n-- three\ndiff --git a/x b/x")
            git("add", "-A")
            git("commit", "-qm", "base")
            (src / "A.cs").write_bytes(b"one\n\nTWO\n-- three\ndiff --git a/x b/x")
            (src / "B.cs").write_bytes(b"class B { }")
            git("add", "-A")
            output = git("diff", "--cached", "--binary")
        self.assertEqual([("src/A.cs", "modified"), ("src/B.cs", "added")], verify.patch_files(output))


class ContainerScriptTests(unittest.TestCase):
    """The in-container shell, run locally with a fake dotnet to check its control flow."""

    def script(self, dotnet_body, patch_text=None):
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("bash unavailable")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        posix = lambda p: (f"/{p.drive[0].lower()}" if p.drive else "") + p.as_posix()[len(p.drive):]
        for name in ("work", "t", "bin"):
            (root / name).mkdir()
        (root / "bin" / "dotnet").write_bytes(b"#!/bin/sh\n" + dotnet_body.encode())
        (root / "bin" / "dotnet").chmod(0o755)
        files = {"source.tar": archive(BASE, {"A.cs": "old\n"})}
        if patch_text:
            files["patches/1-change.patch"] = patch_text
        text = verify.SCRIPT.replace("/tmp/", posix(root / "t") + "/").replace("/work", posix(root / "work"))
        text = f'PATH="{posix(root / "bin")}:$PATH"\n' + text
        done = subprocess.run([bash, "-c", text, "sh", "p.csproj", "net10.0", "r.trx"],
                              input=verify.pack(files), capture_output=True, timeout=60)
        return done, root

    def members(self, done):
        with tarfile.open(fileobj=io.BytesIO(done.stdout)) as tar:
            return {m.name: tar.extractfile(m).read() for m in tar if m.isfile()}

    def test_records_each_step_and_applies_the_patch(self):
        done, root = self.script('echo "$1" >> ran\n[ "$1" != test ]\n', diff("A.cs"))
        self.assertEqual(0, done.returncode, done.stderr)
        exits = self.members(done)["./exits"].decode().split()
        self.assertEqual(["restore=0", "build=0", "test=1"], exits[1:4])
        self.assertTrue(exits[0].startswith("started=") and exits[4].startswith("finished="))
        self.assertEqual("new\n", (root / "work" / "A.cs").read_text())

    def test_build_failure_skips_tests(self):
        done, _ = self.script('[ "$1" != build ]\n')
        exits = self.members(done)["./exits"].decode()
        self.assertIn("build=1", exits)
        self.assertNotIn("test=", exits)

    def test_patch_that_does_not_apply(self):
        done, _ = self.script("exit 0\n", diff("A.cs", old="different"))
        self.assertEqual(92, done.returncode)


if __name__ == "__main__":
    unittest.main()
