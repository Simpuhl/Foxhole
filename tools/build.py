"""Rebuild the public files from data/ and renders/: boards, stats guides, galleries, previews and README numbers.

  python tools/build.py            rebuild whatever changed
  python tools/build.py --force    rebuild everything
  python tools/build.py --record   trust the PDFs that are there and only record what they were made from
"""
import argparse
import hashlib
import re
import sys

from PIL import Image

from boards import BOARDS
from common import CACHE, DATA, KINDS, ROOT, load_json, load_roster, save_json
from guides import guides
from merge_stats import load as load_stats, record
from pages import write_pages
from pictures import SOURCE

FOOTER = ('<div style="width:100%;padding:0 .6in;font:8px Arial;color:#667;display:flex;justify-content:space-between">'
          '<span class="title"></span><span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>')
# A tile's text must fit on one line, and every tile must stay inside the page.
OVERFLOW = """() => [...document.querySelectorAll('.t')].flatMap(t => {
  const r = t.getBoundingClientRect(), name = t.querySelector('b').textContent, out = [];
  if (r.right > 1921 || r.bottom > 1081) out.push(name + ': outside the page');
  if (t.querySelector('.p').clientHeight < 60) out.push(name + ': picture squeezed');
  for (const e of t.querySelectorAll('b, em, i, u')) if (e.scrollWidth > t.clientWidth + 1) out.push(name + ': text too wide (' + e.textContent + ')');
  return out; })"""


def fingerprint(markup):
    """What a PDF was made from: its HTML, with each picture replaced by the fingerprint of its render."""
    return hashlib.sha1(re.sub(r'file://[^"]+', lambda m: SOURCE[m[0]], markup).encode()).hexdigest()[:16]


class Printer:
    def __init__(self, a):
        self.a, self.made, self.changed, self.warnings = a, load_json(DATA / "build.json", {}), [], []
        self.browser = None

    def page(self, **options):
        if not self.browser:
            from playwright.sync_api import sync_playwright
            self.pw = sync_playwright().start()
            try:
                self.browser = self.pw.chromium.launch()
            except Exception as e:
                raise SystemExit(f"Playwright's browser is missing. Run: python -m playwright install chromium\n{e}")
        return self.browser.new_page(**options)

    def needed(self, name, mark, *files):
        if self.a.record and all(f.exists() for f in files):
            self.made[name] = mark
        if not self.a.force and self.made.get(name) == mark and all(f.exists() for f in files):
            return False
        self.made[name] = mark
        self.changed.append(name)
        return True

    def open(self, name, markup, **options):
        src = CACHE / "html" / f"{name}.html"
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_text(markup, encoding="utf-8")
        page = self.page(**options)
        page.goto(src.as_uri(), wait_until="load")
        if page.evaluate("[...document.images].filter(i=>!i.complete||!i.naturalWidth).length"):
            raise SystemExit(f"{name}: a picture did not load")
        return page

    def board(self, name, markup):
        pdf, png = (ROOT / "boards" / f"{name}-spotting-board.{e}" for e in ("pdf", "png"))
        if self.needed(f"boards/{name}", fingerprint(markup), pdf, png):
            page = self.open(f"{name}-board", markup, viewport={"width": 1920, "height": 1080}, device_scale_factor=2)
            self.warnings += [f"{name} board: {w}" for w in page.evaluate(OVERFLOW)]
            page.screenshot(path=str(png))
            page.pdf(path=str(pdf), prefer_css_page_size=True, print_background=True)
            page.close()
            Image.open(png).convert("RGB").resize((1600, 900), Image.LANCZOS).save(ROOT / "previews" / f"{name}-board.jpg", quality=84, optimize=True)
            print("made", pdf.relative_to(ROOT).as_posix(), flush=True)

    def guide(self, folder, name, markup):
        pdf = ROOT / folder / f"{name}.pdf"
        if self.needed(f"{folder}/{name}", fingerprint(markup), pdf):
            page = self.open(name, markup)
            page.pdf(path=str(pdf), prefer_css_page_size=True, print_background=True, display_header_footer=True,
                     header_template="<span></span>", footer_template=FOOTER)
            page.close()
            print("made", pdf.relative_to(ROOT).as_posix(), flush=True)

    def combine(self, name, title, parts):
        """One PDF with bookmarks. parts: (bookmark, file, key in build.json)."""
        out = ROOT / f"{name}.pdf"
        mark = hashlib.sha1("".join(self.made[k] for _, _, k in parts).encode()).hexdigest()[:16]
        if self.needed(name, mark, out):
            from pypdf import PdfReader, PdfWriter
            book = PdfWriter()
            for label, path, _ in parts:
                start = len(book.pages)
                for sheet in PdfReader(path).pages:
                    book.add_page(sheet)
                book.add_outline_item(label, start)
            book.add_metadata({"/Title": title})
            book.write(out)
            print("made", out.relative_to(ROOT).as_posix(), flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--record", action="store_true")
    a = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    roster, (stats, log), p = load_roster(), load_stats(), Printer(a)
    for folder in ("boards", "tank-guides", "stats-guides", "previews"):
        (ROOT / folder).mkdir(exist_ok=True)
    for name, make in BOARDS.items():
        p.board(name, make(roster))
    p.combine("boards/all-spotting-boards", "Foxhole: all spotting boards",
              [(f"{n.capitalize()}s", ROOT / "boards" / f"{n}-spotting-board.pdf", f"boards/{n}") for n in BOARDS])
    book = []
    for folder, name, markup in guides(roster, stats):
        p.guide(folder, name, markup)
        if name.endswith("full-stats"):
            faction, kind = name.split("-")[:2]
            book.append((f"{faction.capitalize()} {kind}", ROOT / folder / f"{name}.pdf", f"{folder}/{name}"))
    p.combine("stats-guides/all-full-stats-guides", "Foxhole: all full stats guides", book)
    save_json(DATA / "build.json", p.made)
    record(log)
    write_pages(roster, stats)
    save_json(CACHE / "build-report.json", {"changed": p.changed, "warnings": p.warnings})
    print(f"{len(p.changed)} PDF set(s) rebuilt, {len(p.made) - len(p.changed)} unchanged")
    for w in p.warnings:
        print("WARNING ", w)
    if p.browser:
        p.browser.close()
        p.pw.stop()


if __name__ == "__main__":
    main()
