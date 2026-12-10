"""Command-line interface; no server, subprocess, Java runtime or package install required."""
import argparse
import json
import sys
from pathlib import Path

from . import CaptureError, __version__, compare, share_report
from .capture import load_capture


def _resolve_path(path):
    try:
        return path.resolve()
    except RuntimeError:
        # Python 3.10–3.12 raise RuntimeError rather than OSError for symlink loops.
        raise CaptureError("Cannot resolve a path containing a symbolic-link loop.") from None


def main(argv=None):
    parser = argparse.ArgumentParser(prog="resume-atlas",description="Validate or compare static Nextflow capture directories offline.")
    parser.add_argument("--version",action="version",version="%(prog)s "+__version__)
    sub = parser.add_subparsers(dest="cmd",required=True)
    cmd = sub.add_parser("compare",help="write a self-contained reviewer and deterministic JSON")
    cmd.add_argument("before",type=Path)
    cmd.add_argument("after",type=Path)
    cmd.add_argument("--out",type=Path,required=True,help="new output directory outside both captures")
    cmd.add_argument("--share",action="store_true",help="write only the redacted sharing projection")
    cmd.add_argument("--trust-tags",action="store_true",help="assert nonnumeric display tags are stable within each process")
    validate = sub.add_parser("validate", help="check one capture without creating a report")
    validate.add_argument("capture", type=Path, help="capture directory containing trace.tsv and optional sidecars")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "validate":
            capture = load_capture(args.capture)
            print(f"Resume Atlas: valid capture; {len(capture.tasks)} tasks; {len(capture.edges)} dependency edges.")
            for warning in capture.warnings:
                print("resume-atlas: warning: " + warning, file=sys.stderr)
            return 0
        dest = _resolve_path(args.out)
        if any(dest.is_relative_to(_resolve_path(i)) for i in (args.before,args.after)) or ".nextflow" in dest.parts:
            raise CaptureError("--out must be outside capture and .nextflow directories.")
        if dest.exists() or args.out.is_symlink():
            raise CaptureError("--out already exists; choose a new directory. No files overwritten.")
        model = compare(args.before,args.after,trust_tags=args.trust_tags)
        from .web import render_report
        shared = share_report(model)
        model = shared if args.share else model
        files = {"report.json": json.dumps(model,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n",
                 "index.html":render_report(model,shared)}
        dest.mkdir(parents=True,exist_ok=False)
        owned = []
        try:
            for name,body in files.items():
                target = dest/name
                with target.open("x",encoding="utf-8",newline="\n") as stream:
                    owned.append(target)
                    stream.write(body)
        except BaseException:
            for target in owned:
                target.unlink(missing_ok=True)
            if not any(dest.iterdir()):
                dest.rmdir()
            raise
    except (CaptureError,OSError) as exc:
        # Never echo paths, raw log values or parser internals in automated diagnostics.
        error = str(exc) if isinstance(exc,CaptureError) else type(exc).__name__+" while reading or writing; check filesystem permissions."
        print("resume-atlas: "+error,file=sys.stderr)
        return 2
    if model["rows"] and not any(r["match"] == "paired" for r in model["rows"]):
        print("No pairs: provide corresponding task_id/key declarations in both identities.tsv files. See docs/engine.md.",file=sys.stderr)
    print(f"Resume Atlas: {len(model['rows'])} comparison rows; {model['sharing']} index.html and report.json written.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
