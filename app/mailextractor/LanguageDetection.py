from langdetect import detect, DetectorFactory
DetectorFactory.seed = 42  # for reproducibility

def detect_language(text: str) -> str:
    text_short = text[:2000]  # speed
    try:
        return detect(text_short)
    except Exception:
        return "unknown"
