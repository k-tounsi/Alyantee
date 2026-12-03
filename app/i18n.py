import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
LOCALES_DIR = BASE_DIR / "locales"
SUPPORTED_LANGS = ("it", "fr", "en")

_TRANSLATIONS = {}

def load_translations():
    for lang in SUPPORTED_LANGS:
        file_path = LOCALES_DIR / f"{lang}.json"
        if file_path.exists():
            with open(file_path, "r", encoding="utf-8") as f:
                _TRANSLATIONS[lang] = json.load(f)

load_translations()

def get_locale(lang: str) -> dict:
    code = (lang or "fr").lower().strip()
    if code == "fra":
        code = "fr"
    elif code == "ita":
        code = "it"
    elif code == "eng":
        code = "en"
    if code not in _TRANSLATIONS:
        code = "fr"
    return _TRANSLATIONS[code]
