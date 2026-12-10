"""Re-create the three hosted offline demos from the public capture files."""
import argparse
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# Direct script execution needs the checkout root before importing the package.
from resume_atlas import compare, share_report  # noqa: E402
from resume_atlas.web import render_report  # noqa: E402

CASES = {
    "demo.html": ("real/base", "real/input-change"),
    "missing-output.html": ("real/base", "real/missing-output"),
    "synthetic.html": ("synthetic/before", "synthetic/after"),
}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true", help="check the committed HTML without changing it")
    args = p.parse_args()
    for page, (first, second) in CASES.items():
        r = compare(ROOT/"examples"/first, ROOT/"examples"/second)
        data = render_report(r, share_report(r)).encode("utf-8")
        dest = ROOT/"docs"/page
        if args.check:
            if dest.read_bytes() != data:
                raise SystemExit("Demo needs rebuilding: " + page)
        else:
            dest.write_bytes(data)
        print(page, r["summary"]["executed"], "executed,",r["summary"]["unknown"],"unknown")


if __name__ == "__main__":
    main()
