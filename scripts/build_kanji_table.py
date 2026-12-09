#!/usr/bin/env python3
"""
Verify the raw kanji reading table against external dictionaries and write the cleaned table.

  - common_on     must be an on-yomi of the kanji in KANJIDIC2 (via jamdict)
  - rare_reading  must be a kun-yomi (stem or full form, okurigana removed) in KANJIDIC2
  - borrow word   surface == kanji + delete_chars, and borrow_reading must equal
                  Sudachi's reading of the surface or appear among JMdict kana forms of it

Rows that fail are removed and listed in data/kanji_dropped.tsv with the reason.
Requires dev dependencies:  pip install -e ".[dev]"
"""
import argparse
import csv
from pathlib import Path


def hira(s: str) -> str:
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in s)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, default=Path("data/raw/kanji_readings_gemini_raw.tsv"))
    ap.add_argument("--out", type=Path, default=Path("data/kanji_readings.tsv"))
    ap.add_argument("--dropped", type=Path, default=Path("data/kanji_dropped.tsv"))
    args = ap.parse_args()

    from jamdict import Jamdict
    from sudachipy import dictionary, tokenizer

    jam = Jamdict()
    tk = dictionary.Dictionary().create()
    mode = tokenizer.Tokenizer.SplitMode.C

    with args.raw.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))

    kept, dropped = [], []
    for r in rows:
        k = r["kanji"]
        reasons = []
        res = jam.lookup(k)
        chars = [c for c in res.chars if c.literal == k]
        ons, kuns = set(), set()
        if chars:
            for g in chars[0].rm_groups:
                for rg in g.readings:
                    if rg.r_type == "ja_on":
                        ons.add(hira(rg.value))
                    elif rg.r_type == "ja_kun":
                        v = rg.value.replace("-", "")
                        kuns.add(v.split(".")[0])
                        kuns.add(v.replace(".", ""))
        else:
            reasons.append("not_in_kanjidic")
        if r["common_on"] not in ons:
            reasons.append("common_on_not_on_yomi")
        if r["rare_reading"] not in kuns:
            reasons.append("rare_reading_not_kun_yomi")

        surf, brd, dele = r["borrow_surface"], r["borrow_reading"], r["delete_chars"]
        if not dele or surf != k + dele:
            reasons.append("borrow_surface_ne_kanji_plus_delete")
        else:
            sud = hira("".join(t.reading_form() for t in tk.tokenize(surf, mode)))
            jm_forms = set()
            for e in jam.lookup(surf).entries:
                if any(kf.text == surf for kf in e.kanji_forms):
                    jm_forms |= {hira(kf.text) for kf in e.kana_forms}
            if brd != sud and brd not in jm_forms:
                reasons.append("borrow_reading_unverified")
        (dropped if reasons else kept).append((r, reasons))

    cols = ["kanji", "common_on", "rare_reading", "borrow_surface", "borrow_reading", "delete_chars"]
    with args.out.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(cols)
        for r, _ in kept:
            w.writerow([r[c] for c in cols])
    with args.dropped.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(cols + ["reasons"])
        for r, rs in dropped:
            w.writerow([r[c] for c in cols] + [",".join(rs)])
    print(f"raw={len(rows)} kept={len(kept)} dropped={len(dropped)}")


if __name__ == "__main__":
    main()
