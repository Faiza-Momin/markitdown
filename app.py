import os
import base64
import tempfile
import requests
from flask import Flask, request, jsonify, render_template
from markitdown import MarkItDown

app = Flask(__name__, template_folder="templates")
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB

OCR_EXTENSIONS = {'.pdf', '.png', '.jpg', '.jpeg', '.tiff', '.tif'}
OCR_MAX_BYTES = 20 * 1024 * 1024  # Power Automate limit

_converter = None


def get_converter():
    global _converter
    if _converter is None:
        _converter = MarkItDown()
    return _converter


def call_ocr(file_bytes):
    endpoint = os.environ.get("POWER_AUTOMATE_OCR_ENDPOINT")
    if not endpoint:
        raise ValueError("POWER_AUTOMATE_OCR_ENDPOINT is not configured on this server")

    b64 = base64.b64encode(file_bytes).decode("utf-8")
    resp = requests.post(
        endpoint,
        json={"fileBase64": b64},
        timeout=130,  # Power Automate flow has a 2-minute timeout
    )
    resp.raise_for_status()
    data = resp.json()
    return data.get("recognizedText") or data.get("ocrText") or data.get("text") or ""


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
        size_mb = len(file_bytes) / 1024 / 1024
        if len(file_bytes) > OCR_MAX_BYTES:
            return jsonify({
                "error": f"File is {size_mb:.1f} MB — OCR supports up to 20 MB"
            }), 413
        try:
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
