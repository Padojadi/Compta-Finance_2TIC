"""Extraction du texte des PDF, documents Word et images."""

from __future__ import annotations

import io
import shutil
import re
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageOps

ALLOWED_EXTENSIONS = {".pdf", ".doc", ".docx", ".jpg", ".jpeg", ".tif", ".tiff", ".png"}
MAX_BYTES = 20 * 1024 * 1024
MAX_OCR_PAGES = 8


class ExtractError(Exception):
    pass


def sniff(filename: str, payload: bytes) -> str:
    extension = Path(filename or "").suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise ExtractError("Format non accepté. Utilisez PDF, Word, JPEG, TIFF ou PNG.")
    if not payload:
        raise ExtractError("Le fichier est vide.")
    if len(payload) > MAX_BYTES:
        raise ExtractError("Le fichier dépasse 20 Mo.")
    head = payload[:8]
    if extension == ".pdf" and not payload.startswith(b"%PDF"):
        raise ExtractError("Le fichier n'est pas un PDF lisible.")
    if extension == ".png" and not payload.startswith(b"\x89PNG"):
        raise ExtractError("Le fichier n'est pas un PNG lisible.")
    if extension in {".jpg", ".jpeg"} and not payload.startswith(b"\xff\xd8"):
        raise ExtractError("Le fichier n'est pas un JPEG lisible.")
    if extension in {".tif", ".tiff"} and not (payload.startswith(b"II*\x00") or payload.startswith(b"MM\x00*")):
        raise ExtractError("Le fichier n'est pas un TIFF lisible.")
    if extension == ".docx" and not payload.startswith(b"PK"):
        raise ExtractError("Le fichier n'est pas un document Word .docx lisible.")
    if extension == ".doc" and not head.startswith(b"\xd0\xcf\x11\xe0"):
        raise ExtractError("Le fichier n'est pas un document Word .doc lisible.")
    return extension


def _ocr_image(image: Image.Image) -> str:
    import pytesseract

    prepared = ImageOps.exif_transpose(image).convert("L")
    if max(prepared.size) > 3500:
        prepared.thumbnail((3500, 3500))
    try:
        return pytesseract.image_to_string(prepared, lang="fra+eng") or ""
    except pytesseract.TesseractError:
        return pytesseract.image_to_string(prepared, lang="eng") or ""


def _pdf_text(path: Path) -> str:
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        chunks = []
        for page in reader.pages[:30]:
            chunks.append(page.extract_text() or "")
        text = "\n".join(chunks).strip()
        if len(text) >= 40:
            return text
    except Exception:
        text = ""
    if shutil.which("pdftotext"):
        result = subprocess.run(
            ["pdftotext", "-layout", str(path), "-"],
            capture_output=True,
            timeout=40,
            check=False,
        )
        extracted = result.stdout.decode("utf-8", errors="ignore").strip()
        if len(extracted) >= 40:
            return extracted
    return text


def _ocr_pdf(path: Path) -> str:
    if not shutil.which("pdftoppm"):
        return ""
    with tempfile.TemporaryDirectory() as folder:
        prefix = str(Path(folder) / "page")
        subprocess.run(
            ["pdftoppm", "-png", "-r", "160", "-f", "1", "-l", str(MAX_OCR_PAGES), str(path), prefix],
            capture_output=True,
            timeout=90,
            check=False,
        )
        texts = []
        for image_path in sorted(Path(folder).glob("page*.png")):
            with Image.open(image_path) as image:
                texts.append(_ocr_image(image))
        return "\n".join(texts).strip()


def _docx_text(path: Path) -> str:
    import docx

    document = docx.Document(str(path))
    parts = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return "\n".join(parts).strip()


def _doc_text(path: Path) -> str:
    if not shutil.which("antiword"):
        raise ExtractError("La lecture des anciens fichiers .doc n'est pas disponible sur ce serveur.")
    result = subprocess.run(["antiword", str(path)], capture_output=True, timeout=40, check=False)
    text = result.stdout.decode("utf-8", errors="ignore").strip()
    if result.returncode != 0 and not text:
        raise ExtractError("Le document Word .doc n'a pas pu être lu.")
    return text


def extract_text(filename: str, payload: bytes) -> dict:
    extension = sniff(filename, payload)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / f"piece{extension}"
        path.write_bytes(payload)
        method = extension.lstrip(".")
        try:
            if extension == ".pdf":
                text = _pdf_text(path)
                method = "pdf"
                needs_ocr = len(text.strip()) < 40 or not re.search(r"\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}", text)
                if needs_ocr:
                    ocr = _ocr_pdf(path)
                    if ocr and re.search(r"\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}", ocr):
                        text = ocr
                        method = "pdf-ocr"
                    elif len(ocr) > len(text):
                        text = ocr
                        method = "pdf-ocr"
            elif extension == ".docx":
                text = _docx_text(path)
                method = "docx"
            elif extension == ".doc":
                text = _doc_text(path)
                method = "doc"
            else:
                with Image.open(path) as image:
                    text = _ocr_image(image)
                method = "ocr"
        except ExtractError:
            raise
        except Exception as error:
            raise ExtractError(f"Lecture impossible ({error.__class__.__name__}).") from error
    cleaned = (text or "").replace("\x00", "").strip()
    if len(cleaned) > 200_000:
        cleaned = cleaned[:200_000]
    return {"text": cleaned, "method": method, "error": None if cleaned else "Aucun texte lisible dans le fichier."}
