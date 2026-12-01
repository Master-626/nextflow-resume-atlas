"""Independently check the shipped demo and the public-facing offline navigation."""
from html.parser import HTMLParser
from pathlib import Path
import unittest
from urllib.parse import urlparse
from resume_atlas import compare, share_report
from resume_atlas.web import render_report

ROOT = Path(__file__).resolve().parents[1]


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        self.links.extend(v for k, v in attrs if k in ("href", "src", "poster") and v)


class Delivery(unittest.TestCase):
    def test_shipped_demo_replays_exactly(self):
        cases = ROOT / "examples" / "real"
        report = compare(cases / "base", cases / "input-change")
        self.assertEqual(render_report(report, share_report(report)).encode("utf-8"),
                         (ROOT / "docs/demo.html").read_bytes())

    def test_local_site_targets_exist(self):
        page = ROOT / "docs/index.html"
        links = Links()
        links.feed(page.read_text(encoding="utf-8"))
        for link in links.links:
            part = urlparse(link)
            if part.scheme or not part.path:
                continue
            with self.subTest(link=link):
                self.assertTrue((page.parent / part.path).exists())
