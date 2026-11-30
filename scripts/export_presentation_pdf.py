"""Export presentation.html to a one-slide-per-page PDF with headless Chrome or Edge.

The deck's print stylesheet lays every slide out at 1280 x 720 px on its own page,
so the browser's built-in "print to PDF" produces the final file. No Python
packages are required. Run from the repository root:

    python scripts/export_presentation_pdf.py

Options:
    --input   HTML file to export          (default: presentation.html)
    --output  PDF file to write            (default: presentation.pdf)
    --browser path to Chrome/Edge/Chromium (default: auto-detect, or $CHROME_PATH)

If PyMuPDF (``pip install pymupdf``) or pypdf is installed, the script also checks
that the PDF has exactly one 16:9 page per slide.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

CANDIDATES = [
    # Windows
    r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
    r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
    r"%LocalAppData%\Google\Chrome\Application\chrome.exe",
    r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
    r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
    # macOS
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
]
NAMES = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge", "microsoft-edge"]


def find_browser(explicit: str | None) -> str:
    for option in (explicit, os.environ.get("CHROME_PATH")):
        if option:
            if Path(option).is_file():
                return option
            sys.exit(f"Browser not found: {option}")
    for candidate in CANDIDATES:
        path = Path(os.path.expandvars(candidate))
        if path.is_file():
            return str(path)
    for name in NAMES:
        found = shutil.which(name)
        if found:
            return found
    sys.exit("No Chrome, Edge or Chromium found. Pass --browser or set CHROME_PATH.")


def export(browser: str, source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as profile:
        command = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            f"--user-data-dir={profile}",  # separate profile: works while the browser is open
            "--no-pdf-header-footer",
            "--print-to-pdf-no-header",  # older name of the same option
            "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=10000",  # let fonts and the deck script finish
            f"--print-to-pdf={target}",
            source.as_uri(),
        ]
        result = subprocess.run(command, capture_output=True, text=True, timeout=180)
    if result.returncode != 0 or not target.is_file():
        sys.exit(f"PDF export failed ({result.returncode}):\n{result.stderr.strip()}")


def page_sizes(pdf: Path) -> list[tuple[float, float]] | None:
    try:
        import fitz  # PyMuPDF

        with fitz.open(pdf) as document:
            return [(page.rect.width, page.rect.height) for page in document]
    except ImportError:
        pass
    try:
        from pypdf import PdfReader

        return [(float(p.mediabox.width), float(p.mediabox.height)) for p in PdfReader(pdf).pages]
    except ImportError:
        return None


def check(pdf: Path, slides: int) -> None:
    sizes = page_sizes(pdf)
    if sizes is None:
        print("Install pymupdf or pypdf to check the page count automatically.")
        return
    problems = []
    if len(sizes) != slides:
        problems.append(f"expected {slides} pages, found {len(sizes)}")
    odd = [i + 1 for i, (w, h) in enumerate(sizes) if abs(w / h - 16 / 9) > 0.01]
    if odd:
        problems.append(f"pages without a 16:9 size: {odd}")
    if problems:
        sys.exit("PDF check failed: " + "; ".join(problems))
    width, height = sizes[0]
    print(f"Checked: {len(sizes)} pages, {width:.0f} x {height:.0f} pt each.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", type=Path, default=Path("presentation.html"))
    parser.add_argument("--output", type=Path, default=Path("presentation.pdf"))
    parser.add_argument("--browser")
    args = parser.parse_args()

    source, target = args.input.resolve(), args.output.resolve()
    if not source.is_file():
        sys.exit(f"Input not found: {source}")
    slides = len(re.findall(r'<section class="slide[ "]', source.read_text(encoding="utf-8")))
    browser = find_browser(args.browser)
    print(f"Exporting {source.name} ({slides} slides) with {Path(browser).name} ...")
    export(browser, source, target)
    print(f"Wrote {target} ({target.stat().st_size / 1024:.0f} KiB).")
    check(target, slides)


if __name__ == "__main__":
    main()
