"""
Dataset schema for SHIMEE-Bench v2 (JSONL, one item per line).

Field names follow AJIMEE-Bench where they overlap:
  input            full reading in katakana  (AJIMEE: "input")
  expected_output  list of accepted surfaces (here always exactly one)
  index            1-based row number
"""

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, Dict, List

from .kana import is_hiragana, is_kanji, to_katakana

TIERS = ("common_reading", "rare_reading")
SCHEMA_VERSION = 2


@dataclass(frozen=True)
class BorrowWord:
    reading: str  # hiragana
    surface: str  # == kanji + delete_chars
    delete_chars: str


@dataclass(frozen=True)
class Segment:
    kanji: str
    target_reading: str  # hiragana, the reading used by the test query
    alt_reading: str  # hiragana, a different valid reading (used by Method B)
    borrow_word: BorrowWord  # used by Method C


@dataclass(frozen=True)
class Item:
    index: int
    id: str
    tier: str
    reading: str  # hiragana, concatenation of target readings
    expected_output: List[str]
    segments: List[Segment]
    subsets: List[str]
    c_strict: bool  # True if no borrow reading starts with that segment's target reading

    @property
    def target(self) -> str:
        return self.expected_output[0]

    @property
    def input(self) -> str:
        return to_katakana(self.reading)

    @property
    def n_chars(self) -> int:
        return len(self.target)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "id": self.id,
            "tier": self.tier,
            "input": self.input,
            "reading": self.reading,
            "expected_output": self.expected_output,
            "n_chars": self.n_chars,
            "subsets": self.subsets,
            "c_strict": self.c_strict,
            "segments": [
                {
                    "kanji": s.kanji,
                    "target_reading": s.target_reading,
                    "alt_reading": s.alt_reading,
                    "borrow_word": {
                        "reading": s.borrow_word.reading,
                        "surface": s.borrow_word.surface,
                        "delete_chars": s.borrow_word.delete_chars,
                    },
                }
                for s in self.segments
            ],
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Item":
        segs = [
            Segment(
                kanji=s["kanji"],
                target_reading=s["target_reading"],
                alt_reading=s["alt_reading"],
                borrow_word=BorrowWord(**s["borrow_word"]),
            )
            for s in d["segments"]
        ]
        return cls(
            index=d["index"],
            id=d["id"],
            tier=d["tier"],
            reading=d["reading"],
            expected_output=list(d["expected_output"]),
            segments=segs,
            subsets=list(d.get("subsets", [])),
            c_strict=bool(d["c_strict"]),
        )


def load_dataset(path: Path) -> List[Item]:
    items: List[Item] = []
    with Path(path).open("r", encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if line:
                try:
                    items.append(Item.from_dict(json.loads(line)))
                except Exception as exc:  # noqa: BLE001
                    raise ValueError(f"Invalid record at line {n}: {exc}") from exc
    return items


def validate_items(items: List[Item]) -> Dict[str, Any]:
    """Structural validation. Raises ValueError on the first problem."""
    ids, targets, readings = set(), set(), set()
    for it in items:
        if it.id in ids:
            raise ValueError(f"duplicate id {it.id}")
        ids.add(it.id)
        if it.tier not in TIERS:
            raise ValueError(f"{it.id}: bad tier {it.tier}")
        if len(it.expected_output) != 1:
            raise ValueError(f"{it.id}: expected_output must have exactly 1 entry")
        if it.target in targets:
            raise ValueError(f"duplicate target {it.target}")
        targets.add(it.target)
        if it.reading in readings:
            raise ValueError(f"duplicate reading {it.reading} ({it.id})")
        readings.add(it.reading)
        if "".join(s.kanji for s in it.segments) != it.target:
            raise ValueError(f"{it.id}: segments do not spell the target")
        if "".join(s.target_reading for s in it.segments) != it.reading:
            raise ValueError(f"{it.id}: segment readings do not spell the reading")
        if len(set(it.target)) != len(it.target):
            raise ValueError(f"{it.id}: repeated kanji inside item")
        for s in it.segments:
            if len(s.kanji) != 1 or not is_kanji(s.kanji):
                raise ValueError(f"{it.id}: segment kanji must be a single kanji: {s.kanji!r}")
            if not is_hiragana(s.target_reading) or not is_hiragana(s.alt_reading):
                raise ValueError(f"{it.id}: readings must be hiragana")
            if s.alt_reading == s.target_reading:
                raise ValueError(f"{it.id}: alt_reading == target_reading for {s.kanji}")
            bw = s.borrow_word
            if not bw.delete_chars or bw.surface != s.kanji + bw.delete_chars:
                raise ValueError(f"{it.id}: borrow surface must equal kanji + delete_chars: {bw}")
        strict = all(not s.borrow_word.reading.startswith(s.target_reading) for s in it.segments)
        if strict != it.c_strict:
            raise ValueError(f"{it.id}: c_strict flag inconsistent")
    by_tier = {t: sum(1 for i in items if i.tier == t) for t in TIERS}
    by_len: Dict[int, int] = {}
    for i in items:
        by_len[i.n_chars] = by_len.get(i.n_chars, 0) + 1
    return {"total": len(items), "by_tier": by_tier, "by_length": dict(sorted(by_len.items()))}


def select_subset(items: List[Item], subset: str) -> List[Item]:
    if subset == "full":
        return list(items)
    out = [i for i in items if subset in i.subsets]
    if not out:
        raise ValueError(f"unknown or empty subset: {subset}")
    return out
