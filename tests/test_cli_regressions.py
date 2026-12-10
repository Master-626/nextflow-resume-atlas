"""CLI filesystem failures must retain the safe, non-destructive error contract."""

import contextlib
import io
import os
from pathlib import Path
import tempfile
import unittest

from resume_atlas.__main__ import main


class SymlinkLoopErrors(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.before = self.root / "before"
        self.after = self.root / "after"
        for capture in (self.before, self.after):
            capture.mkdir()
            (capture / "trace.tsv").write_text(
                "task_id\tname\thash\tstatus\n", encoding="utf-8"
            )
        self.loop = self.root / "PRIVATE_LOOP_SENTINEL"
        try:
            self.loop.symlink_to(self.loop, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("This session does not permit directory symlinks.")

    def assert_safe_failure(self, before, out):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            result = main([
                "compare", str(before), str(self.after), "--out", str(out)
            ])
        self.assertEqual(result, 2)
        self.assertEqual(stdout.getvalue(), "")
        self.assertTrue(stderr.getvalue().startswith("resume-atlas: "))
        self.assertNotIn("Traceback", stderr.getvalue())
        self.assertNotIn(str(self.root), stderr.getvalue())
        self.assertNotIn(self.loop.name, stderr.getvalue())
        self.assertTrue(self.loop.is_symlink())
        target = str(self.loop.readlink())
        expected = str(self.loop)
        if os.name == "nt":
            target = target.removeprefix("\\\\?\\")
            expected = expected.removeprefix("\\\\?\\")
        self.assertEqual(os.path.normcase(target), os.path.normcase(expected))
        for capture in (self.before, self.after):
            self.assertEqual(
                (capture / "trace.tsv").read_text(encoding="utf-8"),
                "task_id\tname\thash\tstatus\n",
            )
            self.assertEqual({p.name for p in capture.iterdir()}, {"trace.tsv"})
        self.assertFalse((self.root / "review").exists())
        self.assertEqual(
            {p.name for p in self.root.iterdir()},
            {"before", "after", self.loop.name},
        )

    def test_output_directory_symlink_loop_returns_safe_error(self):
        self.assert_safe_failure(self.before, self.loop)

    def test_capture_directory_symlink_loop_returns_safe_error(self):
        self.assert_safe_failure(self.loop, self.root / "review")

    def test_output_ancestor_symlink_loop_returns_safe_error(self):
        self.assert_safe_failure(self.before, self.loop / "review")


if __name__ == "__main__":
    unittest.main()
