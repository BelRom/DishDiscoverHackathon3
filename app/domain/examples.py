import logging
import re
import sys
from pathlib import Path as _Path
from typing import Dict, List

# Ensure project root is on sys.path so top-level package `mailextractor` can be imported
sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))

from app.mailextractor.LoadParse import load_eml_files
from app.mailextractor.preprocess_eml_file import preprocess_eml_file

log = logging.getLogger(__name__)

def extract_text(parsed: dict) -> str:
    return (
        parsed.get("combined_text")
        or parsed.get("body_text")
        or parsed.get("subject")
        or ""
    )

def build_examples(
    labels: Dict[str, str],
    project_root: _Path,
    max_per_label: int = 5,
) -> Dict[str, List[str]]:
    """
    Собирает примеры ТОЛЬКО из:
        mails/<label>/*.eml

    Структура:
        mails/
          ├── Техническая поддержка/
          │     ├── mail1.eml
          │     └── mail2.eml
          ├── Финансовые операции, чеки и счета/
          │     └── invoice.eml
    """
    examples: Dict[str, List[str]] = {label: [] for label in labels}

    mails_dir = project_root / "mails"

    if not mails_dir.exists() or not mails_dir.is_dir():
        log.warning("Examples: mails/ directory not found: %s", mails_dir)
        return examples

    for label in labels:
        label_dir = mails_dir / label

        if not label_dir.exists() or not label_dir.is_dir():
            log.warning("Examples: no directory for label '%s': %s", label, label_dir)
            continue

        log.info("Examples: loading samples for label '%s' from %s", label, label_dir)

        for filepath, _ in load_eml_files(str(label_dir / "*.eml")):
            if len(examples[label]) >= max_per_label:
                break

            try:
                parsed = preprocess_eml_file(filepath)
                text = extract_text(parsed)
                if text:
                    examples[label].append(text)
            except Exception as e:
                log.debug(
                    "Examples: failed to parse %s for label '%s': %s",
                    filepath, label, str(e)
                )

    return examples

