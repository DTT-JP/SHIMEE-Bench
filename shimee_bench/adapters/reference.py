"""
Reference systems used to validate the benchmark itself (floor, ceilings, shortcut cheats).

They are deliberately simple and are NOT models of any real product. See docs/VALIDITY.md.
"""

import csv
from collections import OrderedDict, defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from ..corpus import VOCAB_SURFACES
from ..kana import is_kanji, to_hiragana
from .base import IMEAdapter

_DEFAULT_TABLE = Path(__file__).resolve().parents[2] / "data" / "kanji_readings.tsv"


def _load_table(path: Optional[Path] = None) -> List[Dict[str, str]]:
    with (path or _DEFAULT_TABLE).open(encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


class NullIME(IMEAdapter):
    """Floor: echoes the reading. Must score 0."""

    name = "null"
    uses_left_context = False
    learns_from_commit = False
    thread_safe = True

    def convert(self, reading, left_context="", n_best=5):
        return [reading]


class ToyHistoryIME(IMEAdapter):
    """
    A minimal history-learning IME (no left-context use).

    Static knowledge: single-kanji readings from the kanji table (on and kun), ranked by table order.
    Learning: remembers committed (reading, surface) pairs in an LRU of `capacity` commits.
      generalize=False : only exact (reading, surface) pairs are rewarded
      generalize=True  : additionally gives a bonus to every kanji that occurs in a committed surface
                         still held in the LRU, for ANY reading (models per-character preference
                         learning; recency only, not frequency)
    Conversion: best segmentation of the reading into known single-kanji readings, scored by history.
    """

    uses_left_context = False
    learns_from_commit = True
    thread_safe = False

    def __init__(self, generalize: bool = False, capacity: int = 20_000, table: Optional[Path] = None):
        self.generalize = generalize
        self.capacity = capacity
        self.name = f"toy_history(generalize={generalize},capacity={capacity})"
        rows = _load_table(table)
        self._cands: Dict[str, List[str]] = defaultdict(list)  # reading -> kanji (static order)
        for r in rows:
            for rd in {r["common_on"], r["rare_reading"]}:
                self._cands[rd].append(r["kanji"])
        self._max_rd = max(len(k) for k in self._cands)
        self.reset()

    def reset(self) -> None:
        self._lru: "OrderedDict[int, Tuple[str, str]]" = OrderedDict()
        self._pair: Dict[Tuple[str, str], int] = defaultdict(int)
        self._kanji: Dict[str, int] = defaultdict(int)
        self._n = 0

    def _credit(self, reading: str, surface: str, delta: int) -> None:
        self._pair[(reading, surface)] += delta
        if self._pair[(reading, surface)] <= 0:
            del self._pair[(reading, surface)]
        if self.generalize:
            for c in {c for c in surface if is_kanji(c)}:
                self._kanji[c] += delta
                if self._kanji[c] <= 0:
                    del self._kanji[c]

    def commit(self, reading: str, surface: str) -> bool:
        self._n += 1
        self._lru[self._n] = (reading, surface)
        self._credit(reading, surface, +1)
        while len(self._lru) > self.capacity:
            _, (r, s) = self._lru.popitem(last=False)
            self._credit(r, s, -1)
        return True

    def _best_kanji(self, reading: str) -> Tuple[str, float]:
        cands = self._cands[reading]
        best, best_score = cands[0], -1.0
        for rank, k in enumerate(cands):
            sc = 2.0 * min(1, self._pair.get((reading, k), 0)) + (1.0 if self._kanji.get(k, 0) > 0 else 0.0) - rank * 1e-6
            if sc > best_score:
                best, best_score = k, sc
        return best, max(best_score, 0.0)

    def convert(self, reading: str, left_context: str = "", n_best: int = 5) -> List[str]:
        n = len(reading)
        best: List[Optional[Tuple[float, int, List[str]]]] = [None] * (n + 1)
        best[0] = (0.0, 0, [])
        for i in range(n):
            if best[i] is None:
                continue
            for j in range(i + 1, min(n, i + self._max_rd) + 1):
                rd = reading[i:j]
                if rd not in self._cands:
                    continue
                k, sc = self._best_kanji(rd)
                cand = (best[i][0] + sc, -(best[i][1] + 1), best[i][2] + [k])
                if best[j] is None or (cand[0], cand[1]) > (best[j][0], best[j][1]):
                    best[j] = (cand[0], cand[1], cand[2])
        if best[n] is None:
            return [reading]
        return ["".join(best[n][2])]


class ContextCopyIME(IMEAdapter):
    """
    Ceiling for context-reading systems: knows every kanji reading in the table and proposes
    kanji runs found in the last `max_context_chars` of left context whose characters can be
    read as the typed reading. Most recent match first. Stands in for an ideal LLM-style IME.
    """

    uses_left_context = True
    learns_from_commit = False
    thread_safe = True

    def __init__(self, max_context_chars: Optional[int] = None, table: Optional[Path] = None):
        self.max_context_chars = max_context_chars
        self.name = f"context_copy(max_context_chars={max_context_chars})"
        self._rd: Dict[str, set] = {r["kanji"]: {r["common_on"], r["rare_reading"]} for r in _load_table(table)}

    def _readable(self, run: str, reading: str) -> bool:
        def rec(i: int, pos: int) -> bool:
            if i == len(run):
                return pos == len(reading)
            for rd in self._rd.get(run[i], ()):
                if reading.startswith(rd, pos) and rec(i + 1, pos + len(rd)):
                    return True
            return False

        return rec(0, 0)

    def convert(self, reading, left_context="", n_best=5):
        ctx = left_context if self.max_context_chars is None else left_context[-self.max_context_chars :]
        runs, cur = [], ""
        for ch in ctx + "\0":
            if is_kanji(ch):
                cur += ch
            else:
                if len(cur) >= 2:
                    runs.append(cur)
                cur = ""
        out: List[str] = []
        for run in reversed(runs):
            if run not in out and self._readable(run, reading):
                out.append(run)
            if len(out) >= n_best:
                break
        return out or [reading]


class ShortcutCheatIME(IMEAdapter):
    """
    Reading-agnostic cheat. Knows the filler vocabulary (so it can ignore filler words) and
    guesses among the *remaining* kanji runs in the context using only length: the run whose
    length is closest to len(reading)/2.4. If the benchmark is sound this must stay near chance.
    """

    name = "shortcut_cheat"
    uses_left_context = True
    learns_from_commit = False
    thread_safe = True
    _FILLER_KANJI = frozenset("".join(VOCAB_SURFACES)) | frozenset("先週件連絡今日打合名前資料書話友達聞明確認予定関机上置昨準備忙言葉初")

    def convert(self, reading, left_context="", n_best=5):
        runs, cur = [], ""
        for ch in left_context + "\0":
            if is_kanji(ch):
                cur += ch
            else:
                if len(cur) >= 2:
                    runs.append(cur)
                cur = ""
        unknown = [r for r in dict.fromkeys(runs) if r not in VOCAB_SURFACES and not all(c in self._FILLER_KANJI for c in r)]
        if not unknown:
            return [reading]
        target_len = len(reading) / 2.4
        unknown.sort(key=lambda r: abs(len(r) - target_len))
        return unknown[:n_best]
