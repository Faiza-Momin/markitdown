import io
import os
import base64
import tempfile
import requests
import fitz  # PyMuPDF
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from flask import Flask, request, jsonify, render_template
from markitdown import MarkItDown

app = Flask(__name__, template_folder="templates")
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB

OCR_EXTENSIONS = {'.pdf', '.png', '.jpg', '.jpeg', '.tiff', '.tif'}
IMAGE_MAX_BYTES = 20 * 1024 * 1024   # Power Automate hard limit
IMAGE_TARGET_BYTES = 19 * 1024 * 1024  # compress to this to leave headroom
PDF_SPLIT_THRESHOLD = 10             # pages: split anything above this
PDF_CHUNK_PAGES = 3                  # pages per chunk (safe for PA 2-min timeout)
OCR_CONCURRENCY = 5                  # chunks OCR'd in parallel

_converter = None


def get_converter():
    global _converter
    if _converter is None:
        _converter = MarkItDown()
    return _converter


def compress_image(image_bytes):
    """
    Compress an image to fit under IMAGE_TARGET_BYTES.
    Tries decreasing JPEG quality first, then resizes if still too large.
    Always returns JPEG bytes (safe for OCR; transparency not needed).
    """
    img = Image.open(io.BytesIO(image_bytes))
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")

    for quality in (85, 72, 60, 45, 30):
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality, optimize=True)
        if buf.tell() <= IMAGE_TARGET_BYTES:
            return buf.getvalue()

    for scale in (0.75, 0.5, 0.35):
        w, h = img.size
        resized = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
        for quality in (80, 60):
            buf = io.BytesIO()
            resized.save(buf, format="JPEG", quality=quality, optimize=True)
            if buf.tell() <= IMAGE_TARGET_BYTES:
                return buf.getvalue()

    raise ValueError("Image could not be compressed to under 19 MB for OCR")


def call_ocr(file_bytes):
    endpoint = os.environ.get("POWER_AUTOMATE_OCR_ENDPOINT")
    if not endpoint:
        raise ValueError("POWER_AUTOMATE_OCR_ENDPOINT is not configured on this server")

    b64 = base64.b64encode(file_bytes).decode("utf-8")
    resp = requests.post(
        endpoint,
        json={"fileBase64": b64},
        timeout=200,  # Power Automate flow timeout is now 3 minutes
    )
    resp.raise_for_status()
    data = resp.json()
    return data.get("recognizedText") or data.get("ocrText") or data.get("text") or ""


def ocr_pdf(pdf_bytes):
    """
    OCR a PDF via Power Automate.
    Splits into PDF_CHUNK_PAGES-page chunks when the doc has more than
    PDF_SPLIT_THRESHOLD pages or exceeds 20 MB, to stay within the
    Power Automate 2-minute timeout and size limit.
    """
    src = fitz.open(stream=pdf_bytes, filetype="pdf")
    total_pages = len(src)
    needs_split = total_pages > PDF_SPLIT_THRESHOLD or len(pdf_bytes) > IMAGE_MAX_BYTES

    if not needs_split:
        src.close()
        return call_ocr(pdf_bytes)

    chunks = []
    for start in range(0, total_pages, PDF_CHUNK_PAGES):
        end = min(start + PDF_CHUNK_PAGES, total_pages) - 1
        chunk_doc = fitz.open()
        chunk_doc.insert_pdf(src, from_page=start, to_page=end)
        chunk_bytes = chunk_doc.tobytes()
        chunk_doc.close()

        # Skip a chunk that's still too large after extraction
        if len(chunk_bytes) > IMAGE_MAX_BYTES:
            continue

        chunks.append(chunk_bytes)

    src.close()

    with ThreadPoolExecutor(max_workers=OCR_CONCURRENCY) as executor:
        results = executor.map(call_ocr, chunks)
        parts = [text for text in results if text]

    return "\n\n".join(parts)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/convert", methods=["POST"])
def convert():
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    ext = os.path.splitext(file.filename)[1].lower()

    if ext in OCR_EXTENSIONS:
        file_bytes = file.read()
        try:
            if ext == ".pdf":
                text = ocr_pdf(file_bytes)
            else:
                if len(file_bytes) > IMAGE_MAX_BYTES:
                    file_bytes = compress_image(file_bytes)
                text = call_ocr(file_bytes)

            return jsonify({"markdown": text, "filename": file.filename, "via": "ocr"})
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    else:
        suffix = ext or ".bin"
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            file.save(tmp.name)
            tmp_path = tmp.name
        try:
            result = get_converter().convert(tmp_path)
            return jsonify({"markdown": result.text_content, "filename": file.filename})
        except Exception as e:
            return jsonify({"error": str(e)}), 500
        finally:
            os.unlink(tmp_path)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
