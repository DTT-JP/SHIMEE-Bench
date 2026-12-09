#!/usr/bin/env python3
"""
Generate data/shimee_v2.jsonl (deterministic given seed + dictionary versions).

Kanji are drawn uniformly from the *verified* table (data/kanji_readings.tsv).
Per tier:
  common_reading : target reading = on-yomi, alt reading (Method B) = kun-yomi
  rare_reading   : target reading = kun-yomi, alt reading (Method B) = on-yomi

A candidate is rejected if it is (or contains) a word an IME already knows:
  1. whole surface is a JMdict entry / JMnedict name / single non-OOV Sudachi token
  2. any substring of length >= 2 is a JMdict word whose kana form equals the reading that
     the candidate assigns to that substring
  3. Sudachi tokenises a span of >= 2 characters as a known word with the same reading

Requires dev dependencies:  pip install -e ".[dev]"
"""
import argparse
import csv
import json
from pathlib import Path
import random
from typing import Dict, List, Set

QUOTAS_PER_TIER = {2: 150, 3: 100, 4: 75, 5: 50, 6: 25}
# "core" = the AJIMEE-sized 200-item subset: 100 per tier, kanji counts 2/3/4/5/6 = 40/30/15/10/5 per tier
CORE_PER_TIER = {2: 40, 3: 30, 4: 15, 5: 10, 6: 5}


def hira(s: str) -> str:
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in s)


class KnownWordFilter:
    def __init__(self) -> None:
        from jamdict import Jamdict
        from sudachipy import dictionary, tokenizer

        self.jam = Jamdict()
        self.tk = dictionary.Dictionary().create()
        self.mode = tokenizer.Tokenizer.SplitMode.C
        self._cache: Dict[str, Set[str]] = {}

    def _jm_kana(self, surface: str) -> Set[str]:
        if surface not in self._cache:
            forms: Set[str] = set()
            res = self.jam.lookup(surface)
            for e in res.entries:
                if any(kf.text == surface for kf in e.kanji_forms):
                    forms |= {hira(kf.text) for kf in e.kana_forms}
            for n in res.names:
                if any(kf.text == surface for kf in n.kanji_forms):
                    forms.add("*name*")
            self._cache[surface] = forms
        return self._cache[surface]

    def is_known(self, surface: str, seg_readings: List[str]) -> str:
        """Return a reason string if the candidate collides with a known word, else ''."""
        n = len(surface)
        if self._jm_kana(surface):
            return "whole_in_jmdict"
        toks = self.tk.tokenize(surface, self.mode)
        if len(toks) == 1 and not toks[0].is_oov():
            return "whole_in_sudachi"
        for i in range(n):
            for j in range(i + 2, n + 1):
                sub, rd = surface[i:j], "".join(seg_readings[i:j])
                forms = self._jm_kana(sub)
                if "*name*" in forms or rd in forms:
                    return f"substring_known:{sub}"
        for t in toks:
            b, e = t.begin(), t.end()
            if e - b >= 2 and not t.is_oov() and hira(t.reading_form()) == "".join(seg_readings[b:e]):
                return f"sudachi_token:{t.surface()}"
        return ""


def load_table(path: Path) -> List[Dict[str, str]]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def make_segment(row: Dict[str, str], tier: str) -> Dict:
    target = row["common_on"] if tier == "common_reading" else row["rare_reading"]
    alt = row["rare_reading"] if tier == "common_reading" else row["common_on"]
    return {
        "kanji": row["kanji"],
        "target_reading": target,
        "alt_reading": alt,
        "borrow_word": {
            "reading": row["borrow_reading"],
            "surface": row["borrow_surface"],
            "delete_chars": row["delete_chars"],
        },
    }


def generate_tier(tier, rows, flt, rng, seen_surface, seen_reading, stats):
    items = []
    usable = [r for r in rows if r["common_on"] != r["rare_reading"]]
    for n_chars, quota in sorted(QUOTAS_PER_TIER.items()):
        got, tries = 0, 0
        while got < quota:
            tries += 1
            if tries > quota * 4000:
                raise RuntimeError(f"cannot fill tier={tier} len={n_chars}")
            picked = rng.sample(usable, n_chars)
            segs = [make_segment(r, tier) for r in picked]
            surface = "".join(s["kanji"] for s in segs)
            reading = "".join(s["target_reading"] for s in segs)
            if surface in seen_surface or reading in seen_reading:
                continue
            why = flt.is_known(surface, [s["target_reading"] for s in segs])
            if why:
                stats[why.split(":")[0]] = stats.get(why.split(":")[0], 0) + 1
                continue
            seen_surface.add(surface)
            seen_reading.add(reading)
            got += 1
            items.append({"tier": tier, "reading": reading, "surface": surface, "segments": segs, "n": n_chars})
    return items


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", type=Path, default=Path("data/kanji_readings.tsv"))
    ap.add_argument("--output", type=Path, default=Path("data/shimee_v2.jsonl"))
    ap.add_argument("--seed", type=int, default=20261208)
    args = ap.parse_args()

    rows = load_table(args.table)
    flt = KnownWordFilter()
    seen_s: Set[str] = set()
    seen_r: Set[str] = set()
    stats: Dict[str, int] = {}
    per_tier = []
    for k, tier in enumerate(("common_reading", "rare_reading")):
        per_tier.append(generate_tier(tier, rows, flt, random.Random(args.seed + k), seen_s, seen_r, stats))

    # core subset: per tier and kanji count, the first CORE_PER_TIER items in generation order whose
    # kanji are disjoint from every core item of the same kanji count (both tiers). This makes every
    # same-length group packable into clean sessions and widens kanji coverage.
    records = []
    core_count: Dict = {}
    core_kanji: Dict[int, Set[str]] = {}
    for tier_items in per_tier:
        for it in tier_items:
            key = (it["tier"], it["n"])
            ks = set(it["surface"])
            take = core_count.get(key, 0) < CORE_PER_TIER[it["n"]] and not (ks & core_kanji.get(it["n"], set()))
            if take:
                core_count[key] = core_count.get(key, 0) + 1
                core_kanji.setdefault(it["n"], set()).update(ks)
            records.append((it, take))
    for t in ("common_reading", "rare_reading"):
        for n, q in CORE_PER_TIER.items():
            if core_count.get((t, n), 0) != q:
                raise RuntimeError(f"core subset incomplete for tier={t} len={n}: {core_count.get((t, n), 0)}/{q}")
    # interleave tiers/lengths deterministically so that file order carries no structure
    random.Random(args.seed + 99).shuffle(records)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as f:
        for idx, (it, core) in enumerate(records, 1):
            strict = all(not s["borrow_word"]["reading"].startswith(s["target_reading"]) for s in it["segments"])
            rec = {
                "index": idx,
                "id": f"shimee_{idx:04d}",
                "tier": it["tier"],
                "input": "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ゖ" else c for c in it["reading"]),
                "reading": it["reading"],
                "expected_output": [it["surface"]],
                "n_chars": it["n"],
                "subsets": ["core"] if core else [],
                "c_strict": strict,
                "segments": it["segments"],
            }
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"wrote {len(records)} items -> {args.output}; rejected by reason: {stats}")


if __name__ == "__main__":
    main()
