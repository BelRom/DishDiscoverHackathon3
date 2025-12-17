import re

# --- базовые сущности ---
RE_URL = re.compile(r"https?://\S+", re.IGNORECASE)
RE_EMAIL = re.compile(r"\b[\w\.-]+@[\w\.-]+\.\w+\b")

# --- ДАТА ---
# 06.12.2024 | 06/12/24 | 2024-12-06
RE_DATE = re.compile(
    r"\b("
    r"\d{1,2}[./-]\d{1,2}[./-]\d{2,4}"
    r"|"
    r"\d{4}[./-]\d{1,2}[./-]\d{1,2}"
    r")\b"
)

# --- ВРЕМЯ ---
# 12:45 | 12:45:30 | 12.45
RE_TIME = re.compile(
    r"\b\d{1,2}[:.]\d{2}([:.]\d{2})?\b"
)

# --- ТЕЛЕФОН ---
# +7 999 123-45-67 | 8 (999) 1234567
RE_PHONE = re.compile(
    r"\b(\+?\d[\d\s\-()]{7,}\d)\b"
)

# --- ПРОСТО ЧИСЛА (ПОСЛЕ ВСЕГО ВЫШЕ) ---
RE_NUM = re.compile(r"\b\d+\b")

# --- ВСТАВКА ПРОБЕЛОВ ---
# буква + Заглавная буква
RE_LOWER_UPPER = re.compile(r"([a-zа-яё])([A-ZА-ЯЁ])")

# буква + цифра
RE_LETTER_DIGIT = re.compile(r"([a-zA-Zа-яА-ЯёЁ])(\d)")

# цифра + буква
RE_DIGIT_LETTER = re.compile(r"(\d)([a-zA-Zа-яА-ЯёЁ])")


def normalize_tokens(text: str) -> str:
    if not text:
        return ""

    # --- вставка пробелов (СНАЧАЛА) ---
    text = RE_LOWER_UPPER.sub(r"\1 \2", text)
    text = RE_LETTER_DIGIT.sub(r"\1 \2", text)
    text = RE_DIGIT_LETTER.sub(r"\1 \2", text)

    # --- сущности ---
    text = RE_URL.sub(" URL ", text)
    text = RE_EMAIL.sub(" EMAIL ", text)

    # порядок важен!
    text = RE_DATE.sub(" DATE_TOKEN ", text)
    text = RE_TIME.sub(" TIME_TOKEN ", text)
    text = RE_PHONE.sub(" PHONE_TOKEN ", text)

    # оставшиеся числа
    text = RE_NUM.sub(" NUM ", text)

    # нормализация пробелов
    text = re.sub(r"\s{2,}", " ", text)

    return text.strip()