"""Kana helpers."""

_HIRA_START, _HIRA_END = 0x3041, 0x3096
_KATA_OFFSET = 0x60


def to_katakana(s: str) -> str:
    return "".join(chr(ord(c) + _KATA_OFFSET) if _HIRA_START <= ord(c) <= _HIRA_END else c for c in s)


def to_hiragana(s: str) -> str:
    return "".join(chr(ord(c) - _KATA_OFFSET) if "ァ" <= c <= "ヶ" else c for c in s)


def is_hiragana(s: str) -> bool:
    return bool(s) and all(_HIRA_START <= ord(c) <= _HIRA_END or c == "ー" for c in s)


def is_kanji(c: str) -> bool:
    o = ord(c)
    return 0x4E00 <= o <= 0x9FFF or o in (0x3005, 0x3007) or 0x3400 <= o <= 0x4DBF
