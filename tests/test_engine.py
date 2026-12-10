"""Decision-boundary, parser, privacy and I/O regression tests (stdlib only)."""
import contextlib
import csv
import hashlib
import io
import json
from pathlib import Path
import random
import shutil
import tempfile
import unittest
from unittest import mock

from resume_atlas import CaptureError, compare, share_report
from resume_atlas.__main__ import main
from resume_atlas.capture import milliseconds

HERE = Path(__file__).resolve().parents[1]
FIX = HERE / "examples" / "synthetic"


def write(path,text):
    path.write_text(text,encoding="utf-8",newline="\n")


def table(path, columns, rows):
    with path.open("w",encoding="utf-8",newline="") as fh:
        w = csv.writer(fh,delimiter="\t",lineterminator="\n")
        w.writerow(columns)
        w.writerows(rows)


def digest_files(path):
    return {f.relative_to(path).as_posix():hashlib.sha256(f.read_bytes()).hexdigest()
            for f in path.rglob("*") if f.is_file()}


class Engine(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.a, self.b = self.root/"one",self.root/"two"
        shutil.copytree(FIX/"before",self.a)
        shutil.copytree(FIX/"after",self.b)

    def report(self, **opts):
        return compare(self.a,self.b,**opts)

    def select(self,proc,key=None):
        return next(r for r in self.report()["rows"] if r["process"]==proc and (key is None or r["key"]==key))

    def small(self,before,after=None):
        for root,rows in ((self.a,before),(self.b,after if after is not None else before)):
            for path in root.iterdir():
                path.unlink()
            table(root/"trace.tsv",["task_id","hash","name","status","duration"],rows)

    def test_countsare_attempts_not_disjoint_evidence_rows(self):
        s=self.report()["summary"]
        self.assertEqual(s,dict(before_tasks=10,after_tasks=11,executed=9,cached=2,
                                after_runtime_ms=4460,timed_tasks=9,confirmed=5,inferred=2,unknown=3,ambiguous=1))
        self.assertEqual(len(self.report()["rows"]),10)

    def test_group_same_direct_delta_across_tasks(self):
        r=self.report()
        group=next(g for g in r["groups"] if g["component"]=="script")
        self.assertEqual(len(group["rows"]),2)
        for rid in group["rows"]:
            row=next(i for i in r["rows"] if i["id"]==rid)
            self.assertEqual(row["process"],"SORT_WORDS")
            self.assertEqual([(c["component"],c["slot"]) for c in row["changes"]],[("script",2)])
            self.assertNotEqual(row["changes"][0]["before_digest"],row["changes"][0]["after_digest"])

    def test_edges_are_required_in_both_captures_and_never_prove_cause(self):
        r=self.select("COUNT_LINES","amber")
        self.assertEqual((r["reason"],r["level"]),("downstream","inferred"))
        self.assertEqual(len(r["parents"]),1)
        (self.a/"edges.tsv").unlink()
        r=self.select("COUNT_LINES","amber")
        self.assertEqual((r["reason"],r["level"]),("components","confirmed"))
        self.assertEqual(r["parents"],[])

    def test_unknown_even_if_work_hash_changes(self):
        r=self.select("WRITE_NOTE")
        self.assertNotEqual(r["before"][0]["hash"],r["after"][0]["hash"])
        self.assertEqual((r["reason"],r["level"]),("same-base","unknown"))

    def test_retry_is_not_a_pair(self):
        r=self.select("RETRY_TEST")
        self.assertEqual((r["match"],r["changes"],len(r["after"])),("ambiguous",[],2))

    def test_isolated_retry_is_not_a_pair_either(self):
        p=self.b/"trace.tsv"
        t=p.read_text().replace("CHECK_TEXT (pilot)\tCACHED\t1","CHECK_TEXT (pilot)\tCACHED\t2")
        write(p,t)
        self.assertEqual(self.select("CHECK_TEXT","pilot")["match"],"ambiguous")

    def test_reverse_all_file_row_orders(self):
        first=self.report()
        for root in self.a,self.b:
            for p in root.glob("*.tsv"):
                lines=p.read_text().splitlines()
                rows=lines[1:]
                random.Random(2026).shuffle(rows)
                write(p,"\n".join([lines[0]]+rows)+"\n")
        self.assertEqual(first,self.report())

    def test_declare_no_tag_by_default_and_never_use_default_numeric_tag(self):
        self.small([["42","00/abcdef","Q (oak)","COMPLETED","0ms"],
                    ["85","01/ffeedd","N (1)","COMPLETED","-"]])
        self.assertTrue(all(r["match"]=="unresolved" for r in self.report()["rows"]))
        self.assertTrue(any("identities.tsv" in w and "--trust-tags" in w for w in self.report()["warnings"]))
        d={r["process"]:r for r in self.report(trust_tags=True)["rows"]}
        self.assertEqual(d["Q"]["match"],"paired")
        self.assertEqual(d["N"]["match"],"unresolved")
        self.assertEqual(d["Q"]["level"],"unknown")

    def test_full_hash_but_not_abbreviation_can_supply_equivalence(self):
        self.small([["1","a"*32,"S (1)","COMPLETED","-"]],
                   [["8","a"*32,"S (9)","CACHED","-"]])
        r=self.report()["rows"][0]
        self.assertEqual((r["match"],r["basis"],r["reason"]),("paired","full","cached"))

    def test_unknown_status_cannot_impersonate_cached(self):
        self.small([["1","a"*32,"S (one)","NOT_CACHED","-"]])
        r=self.report()["rows"][0]
        self.assertEqual((r["outcome"],r["level"],r["after"][0]["status"]),("other","unknown","UNKNOWN"))

    def test_missing_dumps_and_partial_sidecars(self):
        (self.b/"hashes.log").unlink()
        self.assertEqual(self.select("INDEX_TEXT")["reason"],"work-hash")
        p=self.a/"identities.tsv"
        write(p,"\n".join(line for line in p.read_text().splitlines() if not line.startswith("14\t"))+"\n")
        rows=[r for r in self.report()["rows"] if r["process"]=="INDEX_TEXT"]
        self.assertTrue(all(r["match"]!="paired" for r in rows))

    def test_unlabelled_slots_never_guessed(self):
        (self.b/"slots.tsv").unlink()
        self.assertEqual(self.select("SORT_WORDS","amber")["changes"][0]["component"],"hash-entry")
        self.assertNotEqual(self.select("COUNT_LINES","amber")["level"],"inferred")

    def test_type_layout_not_aligned_positionally(self):
        p=self.b/"hashes.log"
        write(p,p.read_text().replace('"type": "java.util.UUID"','"type": "java.lang.Long"',1))
        self.assertEqual(self.select("SORT_WORDS","amber")["reason"],"layout")

    def test_duplicate_log_names_never_linked(self):
        p=self.b/"hashes.log"
        write(p,p.read_text()+p.read_text())
        self.assertEqual(self.select("SORT_WORDS","amber")["level"],"unknown")

    def test_malformed_recognized_log_fails_closed(self):
        p=self.b/"hashes.log"
        write(p,p.read_text()[:-15])
        with self.assertRaisesRegex(CaptureError,"invalid entries"):
            self.report()

    def test_corrupt_or_foreign_sidecars(self):
        p=self.b/"edges.tsv"
        write(p,"upstream_id\tdownstream_id\n99\t800\n")
        with self.assertRaisesRegex(CaptureError,"edge"):
            self.report()
        write(p,"upstream_id\tdownstream_id\n72\t71\n71\t72\n")
        with self.assertRaisesRegex(CaptureError,"acyclic"):
            self.report()

    def test_bad_headers_empty_trace_and_multiline_tsv(self):
        self.small([])
        self.assertEqual(self.report()["summary"]["before_tasks"],0)
        self.assertIsNone(self.report()["summary"]["after_runtime_ms"])
        self.small([["1","00/abcdef","X\n(two)","COMPLETED","52ms"]])
        self.assertEqual(self.report()["rows"][0]["before"][0]["name"],"X\n(two)")
        write(self.b/"trace.tsv","task_id\tname\thash\tname\n")
        with self.assertRaisesRegex(CaptureError,"headers"):
            self.report()

    def test_utf8_and_duplicate_attempt_ids_fail_cleanly(self):
        (self.b/"trace.tsv").write_bytes(b"\xff\x80")
        with self.assertRaisesRegex(CaptureError,"UTF-8"):
            self.report()
        self.small([["1","aa/111111","X","COMPLETED","1s"]]*2)
        with self.assertRaisesRegex(CaptureError,"duplicate"):
            self.report()

    def test_symbolic_link_rejected_if_supported(self):
        p=self.a/"trace.tsv"
        p.rename(self.a/"payload.tsv")
        try:
            p.symlink_to(self.a/"payload.tsv")
        except OSError:
            self.skipTest("This Windows session does not grant symlink creation.")
        with self.assertRaisesRegex(CaptureError,"non-linked"):
            self.report()

    def test_duration_units(self):
        for text,val in [("3h 2m 0.5s",10920500),("0ms",0),("1d 2h",93600000),
                         ("4000",4000),("-3",None),("NaN",None),("-",None),("1 hour",None)]:
            self.assertEqual(milliseconds(text),val)

    def test_never_executes_follows_inputs_or_mutates_captures(self):
        marker=self.root/"must-not-exist"
        script=f"from pathlib import Path\nPath({str(marker)!r}).touch()"
        write(self.b/"setup.py",script)
        write(self.b/"main.nf",script)
        before=[digest_files(p) for p in (self.a,self.b)]
        with mock.patch("subprocess.Popen",side_effect=AssertionError("subprocess forbidden")), \
             mock.patch("socket.socket",side_effect=AssertionError("network forbidden")):
            self.report()
        self.assertFalse(marker.exists())
        self.assertEqual(before,[digest_files(p) for p in (self.a,self.b)])

    def test_share_sentinels_in_every_data_bearing_surface(self):
        path="/private/ATLAS_abs_784"
        token="ATLAS_CREDENTIAL_784"
        sample="ATLAS_sample_784"
        param="ATLAS_parameter_784"
        command="ATLAS_command_784"
        for root in self.a,self.b:
            p=root/"trace.tsv"
            text=p.read_text().replace("SORT_WORDS","SecretProcess").replace("amber",sample)
            lines=text.splitlines()
            lines[0]+="\tworkdir\tscript\tparams"
            for i in range(1,len(lines)):
                lines[i]+="\t"+path+"\t"+command+"\t"+param
            write(p,"\n".join(lines)+"\n")
            p=root/"identities.tsv"
            write(p,p.read_text().replace("amber",token))
            p=root/"hashes.log"
            write(p,p.read_text().replace("SORT_WORDS","SecretProcess").replace("amber",sample).replace("synthetic-session",path).replace("sort -r",command))
        local=self.report()
        shared=self.report(share=True)
        s=json.dumps(shared,ensure_ascii=False)
        self.assertIn(sample,json.dumps(local))
        for secret in [path,token,sample,param,command,"SecretProcess",local["rows"][0]["before"][0]["hash"]]:
            self.assertNotIn(secret,s)
        for row in shared["rows"]:
            for t in row["before"]+row["after"]:
                self.assertEqual((t["hash"],t["duration_ms"],t["name"]),("",None,""))
        for row in local["rows"]:
            for c in row["changes"]:
                for key in ("before_digest","after_digest"):
                    self.assertNotIn(c[key],s)
            for t in row["before"]+row["after"]:
                if t["base_hash"]:
                    self.assertNotIn(t["base_hash"],s)
        self.assertEqual(shared,share_report(local))
        self.assertEqual(shared["summary"]["after_runtime_ms"],None)
        self.assertEqual(shared["summary"]["executed"],local["summary"]["executed"])

        out = self.root/"shared"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["compare",str(self.a),str(self.b),"--out",str(out),"--share"]),0)
        for f in out.iterdir():
            published = f.read_text(encoding="utf-8")
            for secret in (path,token,sample,param,command,"SecretProcess"):
                self.assertNotIn(secret,published)

    def test_lazy_task_hash_name_cannot_be_linked_by_numeric_display_collision(self):
        for root in self.a,self.b:
            for fn in ("trace.tsv","hashes.log"):
                p = root/fn
                write(p,p.read_text().replace("SORT_WORDS (amber)","SORT_WORDS (2)"))
        self.assertEqual(self.select("SORT_WORDS","amber")["reason"],"work-hash")

    def test_verified_numeric_dump_links_and_original_reference(self):
        for root,tid in ((self.a,"10"),(self.b,"72")):
            p = root/"hashes.log"
            write(p,p.read_text().replace("[SORT_WORDS (amber)]","[SORT_WORDS (9)]"))
            table(root/"dump-links.tsv",["task_id","dump_name"],[[tid,"SORT_WORDS (9)"]])
        case=self.select("SORT_WORDS","amber")
        self.assertEqual(case["reason"],"components")
        self.assertIn("After · hashes.log · [SORT_WORDS (9)]",case["refs"])
        self.assertIn("After · dump-links.tsv · task_id=72",case["refs"])

    def test_nonunique_cross_process_or_missing_explicit_links_fail_closed(self):
        for bad in ([["10","SORT_WORDS (amber)"],["11","SORT_WORDS (amber)"]],
                    [["10","SORT_WORDS (amber)"],["10","SORT_WORDS (cobalt)"]],
                    [["10","COUNT_LINES (amber)"]], [["unknown-id","SORT_WORDS (amber)"]],
                    [["10","SORT_WORDS (3)"]]):
            with self.subTest(bad=bad):
                table(self.a/"dump-links.tsv",["task_id","dump_name"],bad)
                with self.assertRaisesRegex(CaptureError,"unique"):
                    self.report()

    def test_output_write_failure_cleans_only_owned_files_and_can_retry(self):
        out=self.root/"new"
        args=["compare",str(self.a),str(self.b),"--out",str(out)]
        orig=Path.open
        injected=[]
        def faulty(path,*a,**kw):
            # Windows temp paths can have 8.3 aliases; the CLI resolves its
            # destination before writing. Compare canonical parent paths.
            mode=a[0] if a else kw.get("mode","r")
            if path.name=="index.html" and path.parent.resolve()==out.resolve() and mode=="x":
                injected.append(path.name)
                raise OSError("simulated full drive")
            return orig(path,*a,**kw)
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            with mock.patch.object(Path,"open",faulty):
                self.assertEqual(main(args),2)
            self.assertEqual(injected,["index.html"])
            self.assertFalse(out.exists())
            self.assertEqual(main(args),0)

    def test_cli_invalid_input_then_recovery_new_dir_and_no_overwrite(self):
        out=self.root/"report"
        p=self.b/"trace.tsv"
        old=p.read_bytes()
        write(p,"bad\n")
        args=["compare",str(self.a),str(self.b),"--out",str(out),"--share"]
        with contextlib.redirect_stderr(io.StringIO()),contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(args),2)
            self.assertFalse(out.exists())
            p.write_bytes(old)
            self.assertEqual(main(args),0)
            self.assertEqual({i.name for i in out.iterdir()},{"report.json","index.html"})
            result=json.loads((out/"report.json").read_text(encoding="utf8"))
            self.assertEqual(result,self.report(share=True))
            before=digest_files(out)
            self.assertEqual(main(args),2)
            self.assertEqual(before,digest_files(out))
            self.assertEqual(main(["compare",str(self.a),str(self.b),"--out",str(self.a/"nested")]),2)
            self.assertFalse((self.a/"nested").exists())

    def test_cli_separate_paths_rebuild_identically(self):
        args=["compare",str(self.a),str(self.b),"--out"]
        d1,d2=self.root/"alpha",self.root/"beta"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(args+[str(d1)]),0)
            self.assertEqual(main(args+[str(d2)]),0)
        self.assertEqual(digest_files(d1),digest_files(d2))


if __name__ == "__main__":
    unittest.main()
