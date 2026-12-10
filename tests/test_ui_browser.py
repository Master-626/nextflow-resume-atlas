"""Optional offline browser acceptance; ATLAS_REQUIRE_BROWSER=1 requires SDK and browser."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from resume_atlas import compare, share_report
from resume_atlas.web import render_report

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples" / "synthetic"
try:
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import sync_playwright
except ImportError:
    PlaywrightError = ()
    sync_playwright = None


def _launch_chromium(playwright):
    executable = os.getenv("ATLAS_BROWSER_EXE") or None
    try:
        return playwright.chromium.launch(executable_path=executable)
    except PlaywrightError as exc:
        # Only an absent managed download is optional. Explicit paths and
        # other launch failures must still fail, including in required CI.
        if (not executable and os.environ.get("ATLAS_REQUIRE_BROWSER") != "1"
                and str(exc).startswith("BrowserType.launch: Executable doesn't exist at ")):
            raise unittest.SkipTest("Optional Playwright Chromium executable is not installed") from exc
        raise


class WorkbenchBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not sync_playwright:
            if os.environ.get("ATLAS_REQUIRE_BROWSER") == "1":
                raise RuntimeError("Browser acceptance requires playwright and Chromium")
            raise unittest.SkipTest("Optional browser SDK not installed")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.path = Path(cls.tmp.name)
        for name, flags in (("local", []), ("shared", ["--share"])):
            subprocess.run([sys.executable, "-m", "resume_atlas", "compare",
                            str(DEMO / "before"), str(DEMO / "after"),
                            "--out", str(cls.path / name), *flags], cwd=ROOT, check=True,
                           capture_output=True, text=True)
        cls.raw = json.loads((cls.path / "local" / "report.json").read_text("utf-8"))
        cls.safe = json.loads((cls.path / "shared" / "report.json").read_text("utf-8"))
        cls.pw = sync_playwright().start()
        cls.addClassCleanup(cls.pw.stop)
        cls.browser = _launch_chromium(cls.pw)
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.context = self.browser.new_context(offline=True, viewport={"width": 1280, "height": 850})
        self.addCleanup(self.context.close)
        self.p = self.context.new_page()
        self.errors, self.requests = [], []
        self.p.on("pageerror", lambda exc: self.errors.append(str(exc)))
        self.p.on("request", lambda req: self.requests.append(req.url))
        self.p.on("console", lambda msg: self.errors.append(msg.text) if msg.type == "error" else None)
        self.p.goto((self.path / "local" / "index.html").as_uri())
        self.p.locator(".row").first.wait_for()

    def tearDown(self):
        self.assertEqual(self.errors, [])
        self.assertFalse(any(x.startswith(("https://", "http://")) for x in self.requests))

    def test_filter_inspect_and_recover(self):
        p = self.p
        p.locator('[data-l="inferred"]').click()
        self.assertEqual(p.locator(".row").count(), self.raw["summary"]["inferred"])
        self.assertTrue(p.locator(".inline-ref").first.is_visible())
        p.locator(".inline-ref").first.click()
        self.assertIn("Confirmed", p.locator("#detail .badge").inner_text())
        p.locator("#match-filter").select_option("ambiguous")
        self.assertIn("Ambiguous", p.locator("#detail .key").inner_text())
        self.assertGreater(p.locator("#detail .attempt").count(), 2)
        p.locator("#query").fill("nothing-matches-this-fixture")
        self.assertIn("No matching findings", p.locator("#rows").inner_text())
        p.get_by_role("button", name="Clear filters").click()
        self.assertEqual(p.locator(".row").count(), len(self.raw["rows"]))
        p.locator("#outcome-filter").select_option("cached")
        self.assertEqual(p.locator(".row").count(), self.raw["summary"]["cached"])

    def test_share_projection_exactly_and_guidance(self):
        p = self.p
        p.get_by_role("button",name="Guide",exact=True).click()
        self.assertIn("not execution order", p.locator("dialog").inner_text())
        p.keyboard.press("Escape")
        p.locator("#share").click()
        p.locator("dialog summary").click()
        self.assertEqual(json.loads(p.locator("dialog pre").inner_text()), self.safe)
        with p.expect_download() as info:
            p.get_by_role("button",name="Download redacted JSON").click()
        self.assertEqual(json.loads(Path(info.value.path()).read_text("utf-8")), self.safe)
        p.goto((self.path / "shared" / "index.html").as_uri())
        self.assertEqual(p.locator("#mode").inner_text(), "Redacted report")
        self.assertNotIn("SORT_WORDS", p.locator("html").inner_html())
        self.assertEqual(p.locator("#n-time").inner_text(), "—")

    def test_group_navigation_and_mobile(self):
        p = self.p
        group = next(g for g in self.raw["groups"] if len(g["rows"]) > 1)
        p.locator("#groups button").first.click()
        p.get_by_role("button",name="Show group in ledger").click()
        self.assertEqual(p.locator(".row").count(), len(group["rows"]))
        p.get_by_role("button",name="Clear group filter").click()
        p.set_viewport_size({"width":375,"height":700})
        self.assertTrue(p.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        p.locator(".map-cell").last.click()
        self.assertEqual(p.locator("#inspect-id").inner_text(),self.raw["rows"][-1]["id"])
        p.locator("#query").fill("COUNT_LINES")
        self.assertTrue(all("COUNT_LINES" in x for x in p.locator(".row").all_inner_texts()))

    def test_treat_imported_text_as_text(self):
        local = compare(DEMO / "before", DEMO / "after")
        local["rows"][0]["process"] = 'angle < bracket & "quoted" / 记录'
        path = self.path / "quoted.html"
        path.write_text(render_report(local,share_report(local)), "utf-8")
        self.p.goto(path.as_uri())
        self.p.locator(".row").first.click()
        self.assertEqual(self.p.locator("#detail h2").inner_text(), local["rows"][0]["process"])
        self.assertEqual(self.p.locator("#detail h2 *").count(), 0)

    def test_trace_only_empty_and_multi_page_review(self):
        p = self.p
        local = compare(DEMO / "before", DEMO / "after")
        template = local["rows"][0]
        local["rows"] = [dict(template, id=f"L{i:03d}", process=f"Item {i}") for i in range(60)]
        local["groups"] = []
        for name in ("paged","empty"):
            target = self.path / (name+".html")
            target.write_text(render_report(local), "utf-8")
            p.goto(target.as_uri())
            if name == "paged":
                self.assertEqual(p.locator(".row").count(), 25)
                p.get_by_role("button",name="Next page").click()
                self.assertIn("26–50",p.locator("#range").inner_text())
                p.get_by_role("button",name="Next page").click()
                self.assertEqual(p.locator(".row").count(), 10)
                self.assertTrue(p.get_by_role("button",name="Next page").is_disabled())
            else:
                self.assertIn("no findings",p.locator("#rows").inner_text())
                p.locator("#share").click()
                self.assertEqual(p.get_by_role("button",name="Download redacted JSON").count(),0)
            local["rows"] = []
