#!/usr/bin/env python3
"""
OCR + MarkItDown integration test
Generates 10 sample files, sends each to /convert, prints a result table.

Usage:
  1. In one terminal: POWER_AUTOMATE_OCR_ENDPOINT=<url> python app.py
  2. In another:      python tests/test_all.py
"""

import io
import os
import sys
import time
import requests
from pathlib import Path

SERVER = os.environ.get("TEST_SERVER", "http://localhost:8080")
SAMPLES_DIR = Path(__file__).parent / "sample_files"
SAMPLES_DIR.mkdir(exist_ok=True)

OCR_ROUTE  = {"pdf", "png", "jpg", "jpeg", "tiff", "tif"}
MD_ROUTE   = {"html", "csv", "docx", "xlsx", "txt"}

RESET = "\033[0m"
GREEN = "\033[92m"
RED   = "\033[91m"
CYAN  = "\033[96m"
BOLD  = "\033[1m"
DIM   = "\033[2m"


# ─── Sample file creators ──────────────────────────────────────────────────────

def make_png():
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (500, 200), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((20, 20),  "SAMPLE PNG - OCR Test",        fill="black")
    draw.text((20, 60),  "This text should be extracted", fill="black")
    draw.text((20, 100), "by Azure Form Recognizer.",     fill="black")
    draw.text((20, 140), "Welspun One | AI Department",   fill="black")
    path = SAMPLES_DIR / "sample.png"
    img.save(path)
    return path

def make_jpg():
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (500, 200), color="#FFF8E7")
    draw = ImageDraw.Draw(img)
    draw.text((20, 20),  "SAMPLE JPEG - OCR Test",       fill="#333333")
    draw.text((20, 60),  "Invoice #1042",                 fill="#333333")
    draw.text((20, 100), "Amount: Rs. 50,000",            fill="#333333")
    draw.text((20, 140), "Date: 2026-07-02",              fill="#333333")
    path = SAMPLES_DIR / "sample.jpg"
    img.save(path, "JPEG", quality=90)
    return path

def make_tiff():
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (500, 200), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((20, 20),  "SAMPLE TIFF - OCR Test",       fill="black")
    draw.text((20, 60),  "Scanned document simulation",  fill="black")
    draw.text((20, 100), "Project: MarkItDown",           fill="black")
    path = SAMPLES_DIR / "sample.tiff"
    img.save(path, "TIFF")
    return path

def make_pdf():
    from fpdf import FPDF
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=14)
    pdf.cell(0, 12, "SAMPLE PDF - OCR Test", ln=True)
    pdf.set_font("Helvetica", size=11)
    pdf.cell(0, 10, "This is a text-based PDF.", ln=True)
    pdf.cell(0, 10, "The OCR should extract this content via Power Automate.", ln=True)
    pdf.cell(0, 10, "Welspun One | AI Department | 2026", ln=True)
    path = SAMPLES_DIR / "sample.pdf"
    pdf.output(str(path))
    return path

def make_html():
    content = """<!DOCTYPE html>
<html>
<head><title>Sample HTML</title></head>
<body>
  <h1>Welspun One - AI Department</h1>
  <p>This HTML file is converted via <strong>MarkItDown</strong>.</p>
  <ul>
    <li>Item 1: Document processing</li>
    <li>Item 2: OCR integration</li>
    <li>Item 3: Markdown output</li>
  </ul>
</body>
</html>"""
    path = SAMPLES_DIR / "sample.html"
    path.write_text(content)
    return path

def make_csv():
    content = "Name,Department,Role\n"
    content += "Faiza Momin,AI,Lead Engineer\n"
    content += "John Doe,IT,Developer\n"
    content += "Jane Smith,Finance,Analyst\n"
    path = SAMPLES_DIR / "sample.csv"
    path.write_text(content)
    return path

def make_txt():
    content = "SAMPLE PLAIN TEXT\n\nThis is plain text passed through MarkItDown.\n\nWelspun One | AI Department\n"
    path = SAMPLES_DIR / "sample.txt"
    path.write_text(content)
    return path

def make_docx():
    import docx
    doc = docx.Document()
    doc.add_heading("Welspun One - Sample Document", 0)
    doc.add_paragraph("This DOCX file is converted via MarkItDown.")
    doc.add_paragraph("It contains structured content including headings and paragraphs.")
    doc.add_heading("Section 1", level=1)
    doc.add_paragraph("AI Department uses MarkItDown to convert documents to Markdown.")
    path = SAMPLES_DIR / "sample.docx"
    doc.save(str(path))
    return path

def make_xlsx():
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "AI Projects"
    ws.append(["Project", "Status", "Owner"])
    ws.append(["MarkItDown", "Live", "Faiza"])
    ws.append(["OCR Integration", "In Progress", "Faiza"])
    ws.append(["Data Pipeline", "Planned", "Team"])
    path = SAMPLES_DIR / "sample.xlsx"
    wb.save(str(path))
    return path

def make_multipage_pdf():
    """15-page PDF — above the 10-page split threshold, exercises chunked OCR."""
    from fpdf import FPDF
    pdf = FPDF()
    for i in range(1, 16):
        pdf.add_page()
        pdf.set_font("Helvetica", size=16)
        pdf.cell(0, 14, f"Page {i} of 15 - Split OCR Test", ln=True)
        pdf.set_font("Helvetica", size=11)
        pdf.cell(0, 10, f"This is page {i}. Content should be extracted via chunked OCR.", ln=True)
        pdf.cell(0, 10, "Welspun One | AI Department | MarkItDown", ln=True)
    path = SAMPLES_DIR / "multipage.pdf"
    pdf.output(str(path))
    return path


# ─── File registry ─────────────────────────────────────────────────────────────

TESTS = [
    ("sample.png",     make_png,            "OCR — image"),
    ("sample.jpg",     make_jpg,            "OCR — image"),
    ("sample.tiff",    make_tiff,           "OCR — image"),
    ("sample.pdf",     make_pdf,            "OCR — single PDF"),
    ("multipage.pdf",  make_multipage_pdf,  "OCR — 15-page split"),
    ("sample.html",    make_html,           "MarkItDown"),
    ("sample.csv",     make_csv,            "MarkItDown"),
    ("sample.txt",     make_txt,            "MarkItDown"),
    ("sample.docx",    make_docx,           "MarkItDown"),
    ("sample.xlsx",    make_xlsx,           "MarkItDown"),
]


# ─── Test runner ───────────────────────────────────────────────────────────────

def send_file(path):
    with open(path, "rb") as f:
        resp = requests.post(
            f"{SERVER}/convert",
            files={"file": (path.name, f)},
            timeout=150,
        )
    return resp

def run_tests():
    print(f"\n{BOLD}MarkItDown × OCR — Integration Tests{RESET}")
    print(f"{DIM}Server: {SERVER}{RESET}\n")

    # Check server is up
    try:
        requests.get(SERVER, timeout=5)
    except Exception:
        print(f"{RED}✗ Cannot reach {SERVER} — start the Flask app first:{RESET}")
        print(f"  {DIM}POWER_AUTOMATE_OCR_ENDPOINT=<url> python app.py{RESET}\n")
        sys.exit(1)

    results = []

    for filename, creator, expected_route in TESTS:
        path = SAMPLES_DIR / filename

        # Create sample file if missing
        try:
            if not path.exists():
                creator()
        except Exception as e:
            results.append((filename, expected_route, "SKIP", f"Could not create file: {e}", 0, 0))
            continue

        size_kb = path.stat().st_size / 1024
        t0 = time.time()

        try:
            resp = send_file(path)
            elapsed = time.time() - t0
            data = resp.json()

            if resp.status_code == 200:
                text = data.get("markdown", "")
                via = data.get("via", "markitdown")
                status = f"{GREEN}PASS{RESET}"
                detail = f"{len(text)} chars via {via}"
            else:
                status = f"{RED}FAIL{RESET}"
                detail = data.get("error", f"HTTP {resp.status_code}")

        except Exception as e:
            elapsed = time.time() - t0
            status = f"{RED}ERR{RESET}"
            detail = str(e)

        results.append((filename, expected_route, status, detail, elapsed, size_kb))

    # ─── Print table ───────────────────────────────────────────────────────────
    col1 = max(len(r[0]) for r in results) + 2
    col2 = max(len(r[1]) for r in results) + 2

    header = f"{'File':<{col1}} {'Route':<{col2}} {'Result':<12} {'Time':>7}  Details"
    print(BOLD + header + RESET)
    print("─" * (len(header) + 10))

    passed = failed = skipped = 0
    for filename, route, status, detail, elapsed, size_kb in results:
        time_str = f"{elapsed:.1f}s" if elapsed else "—"
        print(f"{filename:<{col1}} {route:<{col2}} {status:<20} {time_str:>7}  {DIM}{detail}{RESET}")
        if "PASS" in status:
            passed += 1
        elif "SKIP" in status:
            skipped += 1
        else:
            failed += 1

    print("─" * (len(header) + 10))
    total = len(results)
    colour = GREEN if failed == 0 else RED
    print(f"\n{colour}{BOLD}{passed}/{total} passed{RESET}", end="")
    if skipped:
        print(f"  {DIM}{skipped} skipped{RESET}", end="")
    if failed:
        print(f"  {RED}{failed} failed{RESET}", end="")
    print("\n")

    if failed:
        sys.exit(1)


if __name__ == "__main__":
    run_tests()
