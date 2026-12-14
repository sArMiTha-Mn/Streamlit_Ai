"""Language helpers: names, script/Tanglish detection (for voice) and prompt rules."""
import re

LANGUAGES = {
    "en": "English", "ta": "Tamil", "tanglish": "Tanglish (Tamil in English letters)",
    "hi": "Hindi", "de": "German", "fr": "French", "es": "Spanish", "pt": "Portuguese",
    "it": "Italian", "ru": "Russian", "ar": "Arabic", "zh": "Chinese", "ja": "Japanese",
    "ko": "Korean", "te": "Telugu", "ml": "Malayalam", "kn": "Kannada", "bn": "Bengali",
}

# Unicode block -> language (enough to pick the right speech voice)
_SCRIPTS = [("ta", 0x0B80, 0x0BFF), ("hi", 0x0900, 0x097F), ("te", 0x0C00, 0x0C7F),
            ("ml", 0x0D00, 0x0D7F), ("kn", 0x0C80, 0x0CFF), ("bn", 0x0980, 0x09FF),
            ("ar", 0x0600, 0x06FF), ("ru", 0x0400, 0x04FF), ("ja", 0x3040, 0x30FF),
            ("ko", 0xAC00, 0xD7AF), ("zh", 0x4E00, 0x9FFF)]

# Very common Tamil-in-English-letters words. Two or more hits -> Tanglish.
_TANGLISH = {"enakku", "unakku", "pannunga", "panna", "pannu", "sollu", "sollunga", "epdi", "eppadi",
             "enna", "illa", "illai", "irukku", "irukka", "vendum", "venum", "theriyuma", "theriyum",
             "romba", "nalla", "seri", "vanakkam", "nandri", "naan", "nee", "neenga", "inga", "anga",
             "enga", "yenna", "paaru", "paarunga", "puriyala", "puriyuthu", "kudunga", "podunga",
             "athu", "ithu", "oru", "konjam", "mudiyuma", "mudiyum", "payanpaduthu", "padikka"}


def detect_language(text: str) -> str:
    counts: dict[str, int] = {}
    for ch in text:
        cp = ord(ch)
        for code, lo, hi in _SCRIPTS:
            if lo <= cp <= hi:
                counts[code] = counts.get(code, 0) + 1
                break
    if counts:
        return max(counts, key=counts.get)
    words = set(re.findall(r"[a-z]+", text.lower()))
    if len(words & _TANGLISH) >= 2:
        return "tanglish"
    try:
        from langdetect import DetectorFactory, detect
        DetectorFactory.seed = 0
        code = detect(text)
        code = {"zh-cn": "zh", "zh-tw": "zh"}.get(code, code)
        return code if code in LANGUAGES else "en"
    except Exception:
        return "en"


def language_rule(code: str) -> str:
    return (
        "IMPORTANT: You are Nova AI. Always respond in English. "
        "Never respond in Arabic, Tamil, Hindi, or any other language. "
        "Even if the user writes in another language, understand their "
        "question and answer only in clear, simple English. "
        "Keep programming code and technical terms correct."
    )
    