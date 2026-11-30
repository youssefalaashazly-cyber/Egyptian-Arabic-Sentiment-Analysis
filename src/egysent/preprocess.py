"""Light cleaning for Egyptian Arabic tweets, shared by the baseline and the transformer."""

from __future__ import annotations

import re
import unicodedata

try:
    import egyptian_arabizi_franco as _franco
except ImportError:
    _franco = None

_URL = re.compile(r"https?://\S+|www\.\S+")
_MENTION = re.compile(r"@\w+")
_HASHTAG = re.compile(r"#(\w+)")
_LATIN = re.compile(r"[a-zA-Z]")
# Unicode escapes prevent Windows encoding corruption
_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
_TATWEEL = "\u0640"
_ALEF = re.compile(r"[\u0622\u0623\u0625\u0671]")  # آ أ إ ٱ -> ا
_REPEATS = re.compile(r"(.)\1{2,}")
_SPACES = re.compile(r"\s+")

USER_TOKEN = "مستخدم"
URL_TOKEN = "رابط"

_COMMON_EN_WORDS = [
    (re.compile(r"\b(el\s*)?service\b", re.IGNORECASE), "الخدمة"),
    (re.compile(r"\b(el\s*)?team\b", re.IGNORECASE), "التيم"),
    (re.compile(r"\b(el\s*)?order\b", re.IGNORECASE), "الأوردر"),
    (re.compile(r"\b(el\s*)?delivery\b", re.IGNORECASE), "التوصيل"),
    (re.compile(r"\b(el\s*)?app\b", re.IGNORECASE), "التطبيق"),
    (re.compile(r"\b(el\s*)?price\b", re.IGNORECASE), "السعر"),
    (re.compile(r"\b(el\s*)?quality\b", re.IGNORECASE), "الجودة"),
]


def _convert_franco(text: str) -> str:
    if _franco is None or not _LATIN.search(text):
        return text
    for pattern, ar_word in _COMMON_EN_WORDS:
        text = pattern.sub(ar_word, text)
    if _LATIN.search(text):
        converted = _franco.convert(text)
        if converted and converted.strip():
            text = converted
    return text


def clean_tweet(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = _URL.sub(f" {URL_TOKEN} ", text)
    text = _MENTION.sub(f" {USER_TOKEN} ", text)
    text = _HASHTAG.sub(lambda m: " " + m.group(1).replace("_", " ") + " ", text)
    text = _convert_franco(text)
    text = _DIACRITICS.sub("", text).replace(_TATWEEL, "")
    text = _ALEF.sub("\u0627", text)
    text = text.replace("\u0649", "\u064A")  # ى -> ي
    text = _REPEATS.sub(r"\1\1", text)
    return _SPACES.sub(" ", text).strip()