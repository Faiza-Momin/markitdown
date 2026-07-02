# MarkItDown

A web app that converts documents to Markdown. Built for the Welspun One AI Department.

Live at **[markitdown.welspunoneai.com](https://markitdown.welspunoneai.com)**

---

## What it does

Upload one or more files — the app converts them to Markdown and lets you copy, preview, or download the result.

Two conversion paths run depending on the file type:

| File type | How it's converted |
|-----------|-------------------|
| PDF | OCR via Power Automate → Azure AI Builder |
| PNG, JPG, JPEG, TIFF | OCR via Power Automate → Azure AI Builder |
| DOCX, PPTX, XLSX, HTML, CSV, EPUB | Microsoft markitdown library |

**Large file handling:**
- PDFs over 10 pages or 20 MB are automatically split into 3-page chunks, each OCR'd separately and stitched back together
- Images over 20 MB are compressed to under 19 MB before being sent to OCR

## Stack

- **Backend:** Python / Flask, gunicorn
- **OCR:** Power Automate HTTP trigger → Azure AI Builder (Form Recognizer)
- **Document conversion:** [microsoft/markitdown](https://github.com/microsoft/markitdown)
- **PDF splitting:** PyMuPDF
- **Frontend:** Vanilla JS, JSZip (no framework)
- **Hosting:** Railway
- **Domain:** Cloudflare → Railway custom domain

## Running locally

```bash
# Install dependencies
pip install -r requirements.txt

# Set your Power Automate OCR endpoint (required for PDF/image conversion)
export POWER_AUTOMATE_OCR_ENDPOINT="https://prod-xx.westus.logic.azure.com/..."

# Start the server
python app.py
# → http://localhost:8080
```

## Environment variables

| Variable | Required | Description |
|----------|----------|-------------|
| `POWER_AUTOMATE_OCR_ENDPOINT` | Yes (for OCR) | HTTP trigger URL for the Power Automate flow that calls Azure AI Builder |
| `PORT` | No | Port to bind (default: 8080) |

## Running tests

With the server running locally:

```bash
python tests/test_all.py
```

The test script creates 10 sample files (PDF, PNG, JPG, TIFF, HTML, CSV, TXT, DOCX, XLSX, multipage PDF) and sends each through `/convert`, reporting pass/fail and extracted character counts.

## Deployment

The app is deployed on Railway. On every push to `main`, Railway picks up the change automatically via the connected GitHub repo.

To deploy manually:
```bash
railway up --service <service-name>
```

The `POWER_AUTOMATE_OCR_ENDPOINT` variable must be set in Railway's environment variables for OCR to work in production.

## Project structure

```
app.py              Flask app — routing, OCR, markitdown conversion
requirements.txt    Python dependencies
Procfile            gunicorn startup command for Railway
templates/
  index.html        Single-page frontend (upload, preview, download)
tests/
  test_all.py       Integration test script
  sample_files/     Auto-generated sample files used by tests
```
