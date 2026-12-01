import importlib.util
import tempfile
import unittest
from pathlib import Path
from shutil import copytree

from resume_atlas import compare

ROOT = Path(__file__).resolve().parents[1] / "examples" / "real"
spec = importlib.util.spec_from_file_location("real_oracle", ROOT / "verify.py")
oracle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(oracle)


class RealCaptures(unittest.TestCase):
    def test_independent_oracle(self):
        self.assertEqual(oracle.verify(ROOT), 7)

    def test_real_semantics(self):
        for case, nums in {
            "resumed": (0, 4, 4, 0, 0), "reordered": (0, 4, 4, 0, 0),
            "input-change": (2, 2, 3, 1, 0), "script-change": (4, 0, 2, 2, 0),
            "missing-output": (1, 3, 3, 0, 1), "recovered": (0, 4, 4, 0, 0)
        }.items():
            with self.subTest(case=case):
                report = compare(ROOT/"base", ROOT/case)
                s = report["summary"]
                self.assertEqual(tuple(s[k] for k in ("executed", "cached", "confirmed", "inferred", "unknown")), nums)
                self.assertEqual(s["ambiguous"], 0)
                rows = {(r["process"], r["key"]): r for r in report["rows"]}
                self.assertEqual(set(rows), oracle.KEYS)
                if case == "missing-output":
                    self.assertEqual(rows["COUNT_LINES","amber"]["reason"], "same-base")
                if case == "input-change":
                    self.assertEqual([(c["component"], c["slot"]) for c in rows["SORT_WORDS","amber"]["changes"]], [("input", 6)])
                    self.assertEqual(rows["COUNT_LINES","amber"]["reason"], "downstream")
                if case == "script-change":
                    self.assertTrue(any(g["component"] == "script" and len(g["rows"]) == 2 for g in report["groups"]))

    def test_reordered_trace_is_not_identity(self):
        ref = compare(ROOT/"base", ROOT/"input-change")
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)/"copy"
            copytree(ROOT/"input-change", d)
            t = d/"trace.tsv"
            head, *rows = t.read_text().splitlines()
            t.write_text("\n".join([head, *reversed(rows)])+"\n")
            self.assertEqual(ref, compare(ROOT/"base", d))

    def test_unlinked_native_numeric_headers_stay_inconclusive(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)/"copy"
            copytree(ROOT/"input-change", d)
            (d/"dump-links.tsv").unlink()
            report = compare(ROOT/"base", d)
            for row in report["rows"]:
                if row["outcome"] == "executed":
                    self.assertEqual(row["level"], "unknown")
