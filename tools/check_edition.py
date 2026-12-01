"""Black-box offline rehearsal: clean extraction, two reviewers, failed import, deterministic rebuild."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ZIP = "nextflow-resume-atlas-1.0.0-offline.zip"
PYZ = "resume-atlas.pyz"


def cmd(*argv, cwd, ok=True, env=None):
    p = subprocess.run([sys.executable, *map(str, argv)], cwd=cwd, env=env,
                       capture_output=True, text=True, timeout=120)
    if (p.returncode == 0) != ok:
        raise RuntimeError(f"unexpected exit {p.returncode}: {p.stderr[-1600:]}")
    return p


def dig(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def tree(p):
    return {f.relative_to(p).as_posix():dig(f) for f in p.rglob("*") if f.is_file()}


def rehearse():
    with tempfile.TemporaryDirectory(prefix="atlas-edition-") as t:
        scratch = Path(t)
        cmd("tools/build_release.py", scratch / "one", cwd=ROOT)
        out = scratch / "one"
        with zipfile.ZipFile(out / ZIP) as z:
            assert z.testzip() is None
            z.extractall(scratch / "unpacked")
        unpacked = scratch / "unpacked"
        cmd("tools/build_release.py", scratch / "two", cwd=unpacked)
        assert tree(out) == tree(scratch / "two"), "rebuilt bytes differ"
        assert dig(unpacked/PYZ) == dig(out/PYZ)
        # Abort on DNS/socket, subprocess and shell requests from the product.
        guard = scratch / "guard.py"
        guard.write_text("import runpy,sys\n"
                         "def guard(name, args):\n"
                         "    if name.startswith('socket.') or name in ('subprocess.Popen','os.system','os.exec','os.posix_spawn'): raise RuntimeError('offline boundary: '+name)\n"
                         "sys.addaudithook(guard)\nsys.argv=sys.argv[1:]\nrunpy.run_path(sys.argv[0],run_name='__main__')\n", encoding="utf-8")
        reports = []
        for who in ("reviewer-one", "another-reviewer"):
            user = scratch / who
            user.mkdir()
            shutil.copytree(unpacked/"examples"/"synthetic", user/"input")
            shutil.copyfile(out/PYZ, user/PYZ)
            before = tree(user/"input")
            # Isolated mode ignores user and globally configured PYTHONPATH entries.
            for flag, dest in (([], "private"), (["--share"], "handoff")):
                cmd("-I", guard, PYZ, "compare", "input/before", "input/after", "--out", dest, *flag, cwd=user)
                json.loads((user/dest/"report.json").read_bytes())
                assert (user/dest/"index.html").stat().st_size > 1500
            assert before == tree(user/"input"), "inputs modified"
            keep = tree(user/"handoff")
            cmd("-I", guard, PYZ, "compare", "input/before", "input/after", "--out", "handoff", "--share", cwd=user, ok=False)
            assert keep == tree(user/"handoff"), "existing output changed"
            reports.append((tree(user/"private"), tree(user/"handoff")))
        assert reports[0] == reports[1], "independent offline reviewers produced different bytes"
        pending = user/"input"/"before"/"trace.tsv"
        orig = pending.read_bytes()
        pending.write_text("wrong-header\nnot a trace\n",encoding="utf-8")
        cmd("-I", guard, PYZ, "compare", "input/before", "input/after", "--out", "recovery", cwd=user, ok=False)
        assert not (user/"recovery").exists(), "partial report survived failed import"
        pending.write_bytes(orig)
        cmd("-I", guard, PYZ, "compare", "input/before", "input/after", "--out", "recovery", cwd=user)
        assert tree(user/"recovery") == reports[0][0], "recovery did not reproduce original"
        print((out/"SHA256SUMS").read_text(encoding="ascii"),end="")
        print("PASS: unpack/rebuild; isolated CLI x2; no network or shell; read-only inputs; no clobber; repair/replay.")


if __name__ == "__main__":
    rehearse()
