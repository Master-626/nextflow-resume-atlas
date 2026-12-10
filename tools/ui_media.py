"""Rebuild original media from the checked-in synthetic fixture.

Development dependencies: Python Playwright + Chromium/Playwright FFmpeg, and
an ffmpeg executable with libx264. Nothing from here is needed by the product.
"""
import argparse
import base64
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def cover_design(preview):
    png = base64.b64encode(preview.read_bytes()).decode("ascii")
    return """<!doctype html><meta charset=utf-8><style>
    *{box-sizing:border-box}body{width:1280px;height:640px;margin:0;overflow:hidden;background:#24316b;
    color:white;font:19px/1.38 "Segoe UI",Arial,sans-serif}
    main{height:100%;position:relative;overflow:hidden}
    .carto{position:absolute;inset:0} .left{position:absolute;left:54px;top:48px;width:420px}
    .mark{display:flex;align-items:center;gap:10px;color:#d8e6ff;font-size:19px;font-weight:600}
    h1{font:normal 96px/.92 Georgia,serif;letter-spacing:-6px;margin:78px 0 24px}
    p{color:#eff5ff;font-size:25px;line-height:1.32;max-width:410px;margin:0}
    .foot{position:absolute;left:56px;bottom:37px;color:#c4d8f9;font-size:15px}
    .frame{position:absolute;left:498px;top:74px;width:763px;height:479px;border-radius:11px;
    border:3px solid #b7caef;background:#f5f7fc;box-shadow:11px 14px 0 #172457;overflow:hidden}
    .frame img{display:block;width:100%;height:100%;object-fit:cover;object-position:top}
    .caption{position:absolute;right:22px;top:567px;font:14px "Segoe UI",Arial;color:#dbe8ff}
    </style><main>
    <svg class=carto viewBox="0 0 1280 640" fill="none" aria-hidden=true>
    <g stroke="#42578e" stroke-width="1.2"><path d="M408 -16c-86 93-88 176-35 230s95 81 125 170 96 133 93 270M438 -16c-84 97-95 167-47 218s98 83 128 174 98 132 92 278M468 -16c-81 100-101 158-60 204s101 86 131 178 101 131 92 288M498 -16c-78 103-107 148-73 191s104 88 134 181 104 130 93 298M528 -16c-75 106-113 139-86 178s107 90 137 184 107 129 93 308"/>
    <path d="M802 -12c52 44 92 73 163 79s143-26 261-22 145 21 173 35M843 -12c52 40 81 53 149 58s125-26 237-20 121 21 157 35M884 -12c52 36 70 33 135 37s107-26 213-18 97 21 141 35"/></g>
    </svg><div class=left><div class=mark><svg width=34 height=34 viewBox="0 0 40 40" fill=none><rect width=40 height=40 rx=8 fill="#badaff"/><g stroke="#293971" stroke-linecap=round stroke-linejoin=round stroke-width=2.7><path d="M9 29V20L19 9l10 11v9M14 29v-7l5-6 5 6v7m-10-3h10"/></g></svg>Nextflow run review</div>
    <h1>Resume<br>Atlas</h1><p>See what ran again.<br>Inspect the evidence.</p></div>
    <div class=foot>Offline workbench for two workflow runs</div><div class=frame><img alt="Actual evidence workbench" src="data:image/png;base64,"""+png+""""></div><div class=caption>Actual workbench / bundled synthetic comparison</div></main>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    opts = parser.parse_args()
    out = opts.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t, sync_playwright() as pw:
        tmp = Path(t)
        subprocess.run([sys.executable,"-m","resume_atlas","compare","examples/synthetic/before",
                        "examples/synthetic/after","--out",str(tmp/"report")],cwd=ROOT,check=True)
        browser = pw.chromium.launch(executable_path=os.getenv("ATLAS_BROWSER_EXE") or None)
        ctx = browser.new_context(offline=True,viewport={"width":1440,"height":1140},device_scale_factor=1)
        page = ctx.new_page()
        page.goto((tmp/"report/index.html").as_uri())
        page.locator(".row").first.wait_for()
        page.screenshot(path=out/"workbench.png")
        # A second actual screenshot at the cover's viewport; never draw a fake interface.
        page.set_viewport_size({"width":1150,"height":730})
        page.screenshot(path=tmp/"preview.png")
        page = ctx.new_page() # Blank document; do not inherit the report CSP.
        page.set_viewport_size({"width":1280,"height":640})
        page.set_content(cover_design(tmp/"preview.png"))
        page.locator("img").evaluate("img => img.decode()")
        page.screenshot(path=out/"cover.png")
        ctx.close()

        size = {"width":1280,"height":800}
        ctx = browser.new_context(offline=True,viewport=size,device_scale_factor=1,
                                  record_video_dir=tmp/"video",record_video_size=size)
        p = ctx.new_page()
        p.goto((tmp/"report/index.html").as_uri())
        p.locator(".row").first.wait_for()
        def pause(sec):
            p.wait_for_timeout(round(sec*1000))

        pause(2.2)
        p.locator("#detail .sect .digest-fold summary").first.click()
        pause(2.4)
        p.locator('[data-l="inferred"]').click()
        pause(2.8)
        p.locator("#detail .inline-ref").first.click()
        pause(2.3)
        p.locator("#match-filter").select_option("ambiguous")
        pause(2.5)
        p.locator("#match-filter").select_option("")
        p.locator("#query").press_sequentially("COUNT_LINES",delay=120)
        pause(1.8)
        p.locator("#query").fill("")
        p.locator("#guide").click()
        pause(2.3)
        p.keyboard.press("Escape")
        p.locator("#share").click()
        pause(2)
        p.locator("dialog summary").click()
        pause(2.2)
        with p.expect_download() as down:
            p.get_by_role("button",name="Download redacted JSON").click()
        assert down.value.suggested_filename=="resume-atlas-redacted.json"
        pause(1)
        p.keyboard.press("Escape")
        p.locator("#map .map-cell").first.click()
        pause(1.4)
        video = p.video
        ctx.close()
        raw = video.path()
        subprocess.run([opts.ffmpeg,"-hide_banner","-loglevel","error","-y","-i",str(raw),
                        "-c:v","libx264","-preset","medium","-crf","19","-pix_fmt","yuv420p",
                        "-movflags","+faststart","-map_metadata","-1","-an",str(out/"walkthrough.mp4")],
                       check=True)
        browser.close()


if __name__ == "__main__":
    main()
