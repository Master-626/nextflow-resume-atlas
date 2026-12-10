"""Check engine conclusions for this project's newly produced seven-run series."""
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# Direct script execution needs the checkout root before importing the package.
from resume_atlas import compare  # noqa: E402

EXPECTED = {
    "resumed":(0,4,4,0,0), "reordered":(0,4,4,0,0), "input-change":(2,2,3,1,0),
    "script-change":(4,0,2,2,0), "missing-output":(1,3,3,0,1), "recovered":(0,4,4,0,0)
}
if __name__ == "__main__":
    root = Path(sys.argv[1])
    for case, expected in EXPECTED.items():
        r = compare(root/"base", root/case)
        actual = tuple(r["summary"][field] for field in ("executed","cached","confirmed","inferred","unknown"))
        if actual != expected or r["summary"]["ambiguous"]:
            raise SystemExit(f"{case}: {actual} differs from {expected}, or pairing is ambiguous")
        print(f"{case}: {actual}")
