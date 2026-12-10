"""Single-capture CLI validation stays offline, read-only and privacy-safe."""

import contextlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from resume_atlas.__main__ import main

ROOT = Path(__file__).resolve().parents[1]
REAL = ROOT / "examples" / "real" / "base"


class ValidateCLI(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.capture = self.root / "private-capture-sentinel"
        shutil.copytree(REAL, self.capture)

    def invoke(self, path=None):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(["validate", str(self.capture if path is None else path)])
        return code, stdout.getvalue(), stderr.getvalue()

    def test_valid_capture_is_read_only_and_needs_no_renderer_or_network(self):
        before = {p.relative_to(self.root): p.read_bytes()
                  for p in self.root.rglob("*") if p.is_file()}
        with mock.patch("socket.socket", side_effect=AssertionError("network forbidden")), \
             mock.patch("subprocess.Popen", side_effect=AssertionError("subprocess forbidden")), \
             mock.patch("resume_atlas.web.render_report", side_effect=AssertionError("render forbidden")):
            code, stdout, stderr = self.invoke()
        self.assertEqual(code, 0)
        self.assertEqual(stdout, "Resume Atlas: valid capture; 4 tasks; 2 dependency edges.\n")
        self.assertEqual(stderr, "")
        after = {p.relative_to(self.root): p.read_bytes()
                 for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(before, after)
        self.assertEqual(list(self.root.iterdir()), [self.capture])

    def test_trace_only_capture_warns_without_exposing_values(self):
        for path in self.capture.iterdir():
            path.unlink()
        (self.capture / "trace.tsv").write_text(
            "task_id\thash\tname\tstatus\n"
            "PRIVATE_TASK_ID\taa/123456\tPRIVATE_PROCESS (记录)\tCOMPLETED\n",
            encoding="utf-8",
        )
        code, stdout, stderr = self.invoke()
        self.assertEqual(code, 0)
        self.assertIn("1 tasks; 0 dependency edges", stdout)
        self.assertIn("warning: No hashes.log supplied", stderr)
        for value in ("PRIVATE_TASK_ID", "PRIVATE_PROCESS", "记录", str(self.capture)):
            self.assertNotIn(value, stdout + stderr)

    def test_empty_trace_with_headers_is_valid(self):
        for path in self.capture.iterdir():
            path.unlink()
        (self.capture / "trace.tsv").write_text(
            "task_id\thash\tname\tstatus\n", encoding="utf-8"
        )
        code, stdout, stderr = self.invoke()
        self.assertEqual(code, 0)
        self.assertIn("0 tasks; 0 dependency edges", stdout)
        self.assertIn("No hashes.log supplied", stderr)

    def test_invalid_capture_fails_without_success_output(self):
        for payload in (b"wrong-header\n", b"\xff\x80"):
            with self.subTest(payload=payload):
                (self.capture / "trace.tsv").write_bytes(payload)
                code, stdout, stderr = self.invoke()
                self.assertEqual(code, 2)
                self.assertEqual(stdout, "")
                self.assertTrue(stderr.startswith("resume-atlas: "))
                self.assertNotIn(str(self.capture), stderr)
                self.assertNotIn("Traceback", stderr)

    def test_invalid_optional_sidecar_is_not_ignored(self):
        (self.capture / "edges.tsv").write_text(
            "upstream_id\tdownstream_id\nPRIVATE_UNKNOWN\tANOTHER_UNKNOWN\n",
            encoding="utf-8",
        )
        code, stdout, stderr = self.invoke()
        self.assertEqual(code, 2)
        self.assertEqual(stdout, "")
        self.assertIn("edges.tsv", stderr)
        self.assertNotIn("PRIVATE_UNKNOWN", stderr)

    def test_missing_directory_returns_safe_error(self):
        code, stdout, stderr = self.invoke(self.root / "private-missing-path")
        self.assertEqual(code, 2)
        self.assertEqual(stdout, "")
        self.assertNotIn("private-missing-path", stderr)
        self.assertIn("Expected a capture directory", stderr)

    def test_filesystem_failure_does_not_echo_raw_exception(self):
        with mock.patch("resume_atlas.__main__.load_capture",
                        side_effect=PermissionError("private-path-and-payload")):
            code, stdout, stderr = self.invoke()
        self.assertEqual(code, 2)
        self.assertEqual(stdout, "")
        self.assertIn("PermissionError", stderr)
        self.assertNotIn("private-path-and-payload", stderr)

    def test_module_entrypoint_works_without_pythonpath_or_installation(self):
        env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
        result = subprocess.run(
            [sys.executable, "-m", "resume_atlas", "validate", str(self.capture)],
            cwd=ROOT, env=env, capture_output=True, text=True, timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "Resume Atlas: valid capture; 4 tasks; 2 dependency edges.\n")
        self.assertEqual(result.stderr, "")


if __name__ == "__main__":
    unittest.main()
