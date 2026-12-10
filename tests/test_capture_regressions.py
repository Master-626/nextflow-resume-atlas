"""Regression coverage for native JSON dump header names."""

import csv
import json
import tempfile
import unittest
from pathlib import Path

from resume_atlas import CaptureError
from resume_atlas.capture import load_capture, read_dumps


class DumpHeaderNames(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    @staticmethod
    def dump(name, *, prefix="", entries=None):
        if entries is None:
            entries = [{"hash": "b" * 32, "type": "java.lang.String", "value": "ignored"}]
        return (
            f"{prefix}[{name}] cache hash: {'a' * 32}; mode: STANDARD; entries: "
            + json.dumps(entries, indent=2)
            + "\n"
        )

    def trace(self, name):
        with (self.root / "trace.tsv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
            writer.writerow(["task_id", "hash", "name", "status"])
            writer.writerow(["1", "ab/123456", name, "COMPLETED"])

    def test_bracketed_tag_auto_links_to_its_exact_native_name(self):
        for name in (
            "ALIGN (sample[case])",
            "ALIGN (sample - [case])",
            "ALIGN (sample[case] - [batch])",
            "ALIGN (sample - [case (inner)])",
        ):
            with self.subTest(name=name):
                self.trace(name)
                (self.root / "hashes.log").write_text(self.dump(name), encoding="utf-8")

                task = load_capture(self.root).tasks["1"]

                self.assertIsNotNone(task.dump)
                self.assertEqual(task.dump_name, name)
                self.assertEqual(task.dump.entries, (("java.lang.String", "b" * 32),))

    def test_bracketed_name_accepts_a_verified_explicit_dump_link(self):
        name = "ALIGN (sample[case])"
        self.trace("ALIGN (display-tag)")
        (self.root / "hashes.log").write_text(self.dump(name), encoding="utf-8")
        (self.root / "dump-links.tsv").write_text(
            f"task_id\tdump_name\n1\t{name}\n", encoding="utf-8"
        )

        task = load_capture(self.root).tasks["1"]

        self.assertTrue(task.explicit_link)
        self.assertEqual(task.dump_name, name)
        self.assertEqual(task.dump.base, "a" * 32)

    def test_log_prefix_and_adjacent_bracketed_names_preserve_record_boundaries(self):
        names = ("ALIGN (sample)", "ALIGN (sample[case])", "ALIGN (sample - [case (inner)])")
        for prefix in (
            "Dec-10 09:00:00 [Task submitter] DEBUG n.processor.TaskProcessor - ",
            "[Task submitter] DEBUG n.processor.TaskProcessor - ",
            "Dec-10 09:00:00 [Task monitor (0)] DEBUG n.processor.TaskProcessor - ",
        ):
            with self.subTest(prefix=prefix):
                raw = "unrelated [log] line\n" + "".join(
                    self.dump(name, prefix=prefix) for name in names
                )

                records = read_dumps(raw)

                self.assertEqual(set(records), set(names))
                self.assertTrue(all(len(records[name]) == 1 for name in names))

    def test_malformed_bracketed_record_fails_closed(self):
        raw = f"[ALIGN (sample[case])] cache hash: {'a' * 32}; mode: STANDARD; entries: [broken\n"

        with self.assertRaisesRegex(CaptureError, "invalid entries"):
            read_dumps(raw)


if __name__ == "__main__":
    unittest.main()
