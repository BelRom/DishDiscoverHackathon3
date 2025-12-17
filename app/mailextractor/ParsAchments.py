import os
import io
import re
import unicodedata
import logging
from typing import List, Dict, Optional, Tuple

from pypdf import PdfReader
from PIL import Image
import pytesseract

import base64
from PIL import Image, UnidentifiedImageError
import io

logger = logging.getLogger(__name__)

# Набор расширений
TEXT_EXTS = (".txt", ".csv", ".log", ".md", ".json")
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".gif")
PDF_EXTS = (".pdf",)

# Невидимые символы, как ты ловил ранее
INVISIBLE_CHARS = (
    "\u200b"  # zero width space
    "\u200c"  # zero width non-joiner
    "\u200d"  # zero width joiner
    "\uFEFF"  # BOM
    "\u00A0"  # NBSP
    "\u2007"  # figure space
    "\u2060"  # word joiner
    "\u00AD"  # soft hyphen
    "͏"       # U+034F
)
RE_INVISIBLE = re.compile(f"[{''.join(INVISIBLE_CHARS)}]")


def clean_invisible(text: str) -> str:
    text = RE_INVISIBLE.sub("", text)
    return "".join(
        ch for ch in text
        if unicodedata.category(ch) not in ("Cf", "Cc")
    )


def sanitize_text(text: str) -> str:
    if not text:
        return ""
    text = clean_invisible(text)
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _classify_attachment_type(filename: str, content_type: str) -> str:
    filename = (filename or "").lower()
    ct = (content_type or "").lower()

    if any(filename.endswith(ext) for ext in TEXT_EXTS) or ct.startswith("text/"):
        return "text"
    if any(filename.endswith(ext) for ext in PDF_EXTS) or "pdf" in ct:
        return "pdf"
    if any(filename.endswith(ext) for ext in IMAGE_EXTS) or ct.startswith("image/"):
        return "image"
    return "other"


def _extract_text_from_pdf_bytes(pdf_bytes: bytes, max_pages: int = 5) -> str:
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
        pages_text = []
        for i, page in enumerate(reader.pages[:max_pages]):
            try:
                t = page.extract_text() or ""
            except Exception as e:
                logger.warning("PDF page extract error: %s", e)
                t = ""
            if t:
                pages_text.append(t)
        return "\n\n".join(pages_text)
    except Exception as e:
        logger.warning("PDF extract error: %s", e)
        return ""


def _extract_text_from_image_bytes(img_bytes: bytes, ocr_lang: str = "eng+rus") -> str:
    try:
        img = Image.open(io.BytesIO(img_bytes))
        img = img.convert("L")  # ч/б
        text = pytesseract.image_to_string(img, lang=ocr_lang)
        return text
    except Exception as e:
        logger.warning("Image OCR error: %s", e)
        return ""

def process_attachments(
    mail,
    save_dir: Optional[str] = None,
    max_size_bytes: int = 10 * 1024 * 1024,
    ocr_lang: str = "eng+rus",
    max_pdf_pages: int = 5,
) -> Tuple[List[Dict], str]:
    attachments_meta: List[Dict] = []
    attachments_text_parts: List[str] = []

    if not mail.attachments:
        return attachments_meta, ""

    if save_dir:
        os.makedirs(save_dir, exist_ok=True)

    for idx, att in enumerate(mail.attachments):
        filename = att.get("filename") or f"attachment_{idx}"
        content_type = att.get("mail_content_type") or att.get("content_type") or "application/octet-stream"
        payload = att.get("payload")

        if payload is None:
            continue

        kind = _classify_attachment_type(filename, content_type)

        # --- НОРМАЛИЗАЦИЯ payload ---
        # mailparser чаще всего уже даёт bytes;
        # если всё-таки str:
        if isinstance(payload, str):
            if kind in ("pdf", "image", "other"):
                # для бинарных форматов пробуем base64 декодировать
                try:
                    payload = base64.b64decode(payload, validate=False)
                except Exception:
                    # если не получилось — считаем, что файл битый
                    payload = b""
            else:
                # текстовые вложения можно считать utf-8
                payload = payload.encode("utf-8", errors="ignore")

        if not isinstance(payload, (bytes, bytearray)):
            # на всякий случай
            payload = bytes(payload)

        size = len(payload)
        skipped_due_to_size = size > max_size_bytes

        saved_path = None
        if not skipped_due_to_size and save_dir and payload:
            safe_name = filename.replace("/", "_").replace("\\", "_")
            saved_path = os.path.join(save_dir, safe_name)
            try:
                with open(saved_path, "wb") as f:
                    f.write(payload)
            except Exception as e:
                logger.warning("Failed to save attachment %s: %s", filename, e)
                saved_path = None

        # --- Извлечение текста ---
        text_extracted = False
        extracted_text = ""

        if not skipped_due_to_size and payload:
            if kind == "text":
                try:
                    extracted_text = payload.decode("utf-8", errors="ignore")
                except Exception:
                    extracted_text = ""
                text_extracted = bool(extracted_text)

            elif kind == "pdf":
                extracted_text = _extract_text_from_pdf_bytes(payload, max_pages=max_pdf_pages)
                text_extracted = bool(extracted_text)

            elif kind == "image":
                extracted_text = _extract_text_from_image_bytes(payload, ocr_lang=ocr_lang)
                text_extracted = bool(extracted_text)

        extracted_text = sanitize_text(extracted_text)

        if extracted_text:
            attachments_text_parts.append(f"[ATTACHMENT: {filename}]")
            attachments_text_parts.append(extracted_text)

        attachments_meta.append(
            {
                "filename": filename,
                "content_type": content_type,
                "size": size,
                "saved_path": saved_path,
                "skipped_due_to_size": skipped_due_to_size,
                "kind": kind,
                "text_extracted": text_extracted,
                "text_preview": extracted_text[:200] if extracted_text else "",
            }
        )

    attachments_text = "\n\n".join(attachments_text_parts)
    return attachments_meta, attachments_text
