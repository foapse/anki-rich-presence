"""Detect which language a deck is about, to show the matching flag."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Optional

# Round flags from github.com/HatScripts/circle-flags (MIT), converted to PNG by wsrv.nl
FLAG_URL = "https://wsrv.nl/?url=hatscripts.github.io/circle-flags/flags/{code}.svg&w=256&h=256&output=png"


@dataclass(frozen=True)
class Language:
    name: str
    flag_url: Optional[str]


# key: (display name, flag country code, keywords found in deck names)
LANGUAGES: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "chinese": ("Chinese", "cn", ("chinese", "chinesisch", "mandarin", "hsk", "中文", "汉语", "漢語", "普通话", "hanzi")),
    "cantonese": ("Cantonese", "hk", ("cantonese", "kantonesisch", "粵語", "粤语", "廣東話")),
    "japanese": ("Japanese", "jp", ("japanese", "japanisch", "nihongo", "jlpt", "kanji", "hiragana", "katakana", "日本語")),
    "korean": ("Korean", "kr", ("korean", "koreanisch", "topik", "hangul", "한국어")),
    "english": ("English", "gb", ("english", "englisch")),
    "german": ("German", "de", ("german", "deutsch")),
    "french": ("French", "fr", ("french", "französisch", "franzoesisch", "français", "francais")),
    "spanish": ("Spanish", "es", ("spanish", "spanisch", "español", "espanol")),
    "italian": ("Italian", "it", ("italian", "italienisch", "italiano")),
    "brazilian": ("Brazilian Portuguese", "br", ("brazilian", "brasilianisch", "pt-br", "brasileiro")),
    "portuguese": ("Portuguese", "pt", ("portuguese", "portugiesisch", "português", "portugues")),
    "russian": ("Russian", "ru", ("russian", "russisch", "русский")),
    "ukrainian": ("Ukrainian", "ua", ("ukrainian", "ukrainisch", "українська")),
    "polish": ("Polish", "pl", ("polish", "polnisch", "polski")),
    "czech": ("Czech", "cz", ("czech", "tschechisch", "čeština", "cestina")),
    "dutch": ("Dutch", "nl", ("dutch", "niederländisch", "niederlaendisch", "nederlands")),
    "swedish": ("Swedish", "se", ("swedish", "schwedisch", "svenska")),
    "norwegian": ("Norwegian", "no", ("norwegian", "norwegisch", "norsk")),
    "danish": ("Danish", "dk", ("danish", "dänisch", "daenisch", "dansk")),
    "finnish": ("Finnish", "fi", ("finnish", "finnisch", "suomi")),
    "greek": ("Greek", "gr", ("greek", "griechisch", "ελληνικά")),
    "turkish": ("Turkish", "tr", ("turkish", "türkisch", "tuerkisch", "türkçe", "turkce")),
    "arabic": ("Arabic", "sa", ("arabic", "arabisch", "العربية")),
    "hebrew": ("Hebrew", "il", ("hebrew", "hebräisch", "hebraeisch", "עברית")),
    "hindi": ("Hindi", "in", ("hindi", "हिन्दी", "हिंदी")),
    "vietnamese": ("Vietnamese", "vn", ("vietnamese", "vietnamesisch", "tiếng việt")),
    "thai": ("Thai", "th", ("thai", "thailändisch", "thailaendisch", "ภาษาไทย")),
    "indonesian": ("Indonesian", "id", ("indonesian", "indonesisch", "bahasa indonesia")),
    "hungarian": ("Hungarian", "hu", ("hungarian", "ungarisch", "magyar")),
    "romanian": ("Romanian", "ro", ("romanian", "rumänisch", "rumaenisch", "română", "romana")),
    "bulgarian": ("Bulgarian", "bg", ("bulgarian", "bulgarisch", "български")),
    "croatian": ("Croatian", "hr", ("croatian", "kroatisch", "hrvatski")),
    "serbian": ("Serbian", "rs", ("serbian", "serbisch", "српски", "srpski")),
    "icelandic": ("Icelandic", "is", ("icelandic", "isländisch", "islaendisch", "íslenska")),
    "persian": ("Persian", "ir", ("persian", "persisch", "farsi", "فارسی")),
    "tagalog": ("Tagalog", "ph", ("tagalog", "filipino")),
    "malay": ("Malay", "my", ("malay", "malaiisch", "bahasa melayu")),
    "swahili": ("Swahili", "tz", ("swahili", "suaheli", "kiswahili")),
    "latin": ("Latin", "va", ("latin", "latein", "latina")),
}


def _is_latin(text: str) -> bool:
    return all(ord(c) < 0x250 for c in text)


def _pattern(keyword: str) -> re.Pattern:
    escaped = re.escape(keyword)
    if _is_latin(keyword):
        return re.compile(rf"(?<![^\W\d_]){escaped}(?![^\W\d_])", re.IGNORECASE)
    # Scripts without word boundaries (CJK, Thai, ...)
    return re.compile(escaped)


_PATTERNS: list[tuple[str, re.Pattern]] = [
    (key, _pattern(kw)) for key, (_, _, keywords) in LANGUAGES.items() for kw in keywords
]


def _flag_url(value: Any) -> Optional[str]:
    if not value:
        return None
    value = str(value).strip()
    if value.startswith(("http://", "https://")):
        return value
    return FLAG_URL.format(code=value.lower())


def _known(key: str) -> Language:
    name, flag, _ = LANGUAGES[key]
    return Language(name, _flag_url(flag))


def lookup(name: str) -> Optional[str]:
    needle = name.strip().casefold()
    for key, (display, _, keywords) in LANGUAGES.items():
        if needle in (key, display.casefold()) or needle in (k.casefold() for k in keywords):
            return key
    return None


def _from_override(value: Any) -> Optional[Language]:
    if isinstance(value, dict):
        name = str(value.get("name") or "").strip()
        known = lookup(name) if name else None
        flag = _flag_url(value.get("flag")) if value.get("flag") else None
        if known and not flag:
            return _known(known)
        return Language(name, flag) if name else None
    if isinstance(value, str) and value.strip():
        key = lookup(value)
        return _known(key) if key else Language(value.strip(), None)
    return None


def detect_language(deck_name: str, config: dict) -> Optional[Language]:
    # Manual mapping, most specific deck first
    overrides = {
        str(k).strip().casefold(): v for k, v in (config.get("deck_languages") or {}).items()
    }
    parts = deck_name.split("::")
    for i in range(len(parts), 0, -1):
        prefix = "::".join(parts[:i]).casefold()
        if prefix in overrides:
            return _from_override(overrides[prefix])

    if not config.get("auto_detect", True):
        return None

    # Auto-detection: the earliest keyword in the name wins
    skip = {lookup(s) for s in config.get("skip_languages") or [] if isinstance(s, str)}
    best: Optional[tuple[int, str]] = None
    for key, pattern in _PATTERNS:
        if key in skip:
            continue
        match = pattern.search(deck_name)
        if match and (best is None or match.start() < best[0]):
            best = (match.start(), key)
    return _known(best[1]) if best else None
