import copy
import shutil
import tempfile
import time
from typing import Optional

import logging
import mailparser
import pandas as pd
from fastapi import UploadFile

from app.mailextractor.CleanBodyText import clean_email_body
from app.mailextractor.ExtractKeyFields import extract_basic_fields
from app.mailextractor.LanguageDetection import detect_language
from app.mailextractor.LoadParse import load_eml_files
from app.mailextractor.ParsAchments import process_attachments
from app.mailextractor.TokenLevelNormalization import normalize_tokens
from app.mailextractor.combined_text import make_combined_text
import os
import gc
import tempfile
from fastapi import UploadFile

logger = logging.getLogger(__name__)

def prepare_attachments_dir(upload_file):
    """
    Создаёт директорию для вложений конкретного письма.
    Возвращает путь к этой директории.
    """
    attachments_root = "attachments"
    os.makedirs(attachments_root, exist_ok=True)

    base_name = os.path.splitext(upload_file.filename)[0]
    attachments_dir = os.path.join(attachments_root, base_name)
    os.makedirs(attachments_dir, exist_ok=True)

    return attachments_dir

async def preprocess_eml_upload_file(upload_file: UploadFile, keep_attachments: bool = False):
    tmp_path = None
    attachments_dir = None

    content = await upload_file.read()
    await upload_file.seek(0)

    try:
        # temp eml
        with tempfile.NamedTemporaryFile(delete=False, suffix=".eml") as tmp:
            tmp.write(content)
            tmp.flush()
            os.fsync(tmp.fileno())
            tmp_path = tmp.name

        # where old function will save attachments
        attachments_dir = prepare_attachments_dir(upload_file)

        parsed = preprocess_eml_file(tmp_path, attachments_dir=attachments_dir)
        return parsed

    finally:
        # remove temp eml
        if tmp_path:
            try:
                os.remove(tmp_path)
            except Exception:
                pass

        if (attachments_dir is not None) and (not keep_attachments):
            try:
                shutil.rmtree(attachments_dir, ignore_errors=True)
            except Exception:
                pass


def preprocess_eml_file(filepath: str, attachments_dir: Optional[str] = None):
    mail = mailparser.parse_from_file(filepath)
    fields = extract_basic_fields(mail, msg_id=filepath)

    body_clean = clean_email_body(fields["body_raw"], fields["body_is_html"])
    body_norm = normalize_tokens(body_clean)

    # вложения: и мета, и текст (text/pdf/image)
    attachments_meta, attachments_text = process_attachments(
        mail,
        save_dir=attachments_dir,
        max_size_bytes=10 * 1024 * 1024,
        ocr_lang="eng+rus",
        max_pdf_pages=5,
    )

    lang = detect_language(fields["subject"] + "\n" + body_norm)

    combined_text = make_combined_text(
        subject=fields["subject"],
        body=body_norm,
        from_domain=fields["from_domain"],
        attachments_text = attachments_text,
    )

    return {
        "id": fields["id"],
        "subject": fields["subject"],
        "body_text": body_norm,
        "attachments_text": attachments_text,
        "attachments": attachments_meta,
        "lang": lang,
        "from_domain": fields["from_domain"],
        "to_domains": fields["to_domains"],
        "has_attachments": fields["has_attachments"],
        "combined_text": combined_text,
    }
