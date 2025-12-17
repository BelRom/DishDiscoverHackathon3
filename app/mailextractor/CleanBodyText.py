import re
from bs4 import BeautifulSoup
import unicodedata

RE_QUOTE = re.compile(r"^\s*>+.*$", re.MULTILINE)
RE_SIGNATURE = re.compile(r"(?i)(^--\s*$|^best regards,|^kind regards,|^sent from my )", re.MULTILINE)

def html_to_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    # remove script/style
    for tag in soup(["script", "style"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    return text


# Полный набор "невидимых" символов, которые обычно встречаются в email-HTML.
INVISIBLE_CHARS = (
    "\u200b"  # zero width space
    "\u200c"  # zero width non-joiner
    "\u200d"  # zero width joiner
    "\uFEFF"  # zero width no-break space (BOM)
    "\u00A0"  # non-breaking space
    "\u2007"  # figure space
    "\u2060"  # word joiner
    "\u00AD"  # soft hyphen
    "͏"       # combining grapheme joiner (U+034F)
)

# Регекс для удаления любых подобных символов
RE_INVISIBLE = re.compile(f"[{''.join(INVISIBLE_CHARS)}]")

def clean_invisible(text: str) -> str:
    # удаляем из текста
    text = RE_INVISIBLE.sub("", text)
    # дополнительно убираем любые невидимые категории юникода
    return "".join(
        ch for ch in text
        if not unicodedata.category(ch) in ("Cf", "Cc")
    )


def sanitize_email_text(text: str) -> str:
    # убрать мусорные юникод-символы
    text = clean_invisible(text)

    # нормализовать пробелы
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)

    # убрать мягкие переносы
    text = text.replace("\u00AD", "")

    # финальная нормализация
    return text.strip()


def clean_email_body(body_raw: str, is_html: bool) -> str:
    text = html_to_text(body_raw) if is_html else body_raw
    text = sanitize_email_text(text)

    # Remove quoted lines (previous messages)
    text = RE_QUOTE.sub("", text)

    # Truncate at signature if found
    sig_match = RE_SIGNATURE.search(text)
    if sig_match:
        text = text[:sig_match.start()]

    # Normalize
    text = text.replace("\r", "\n")
    text = re.sub(r"\n{3,}", "\n\n", text)  # collapse many blank lines
    text = re.sub(r"[ \t]+", " ", text)     # collapse spaces
    return text.strip()
