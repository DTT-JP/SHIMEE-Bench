from collections import Counter
import json
import unittest

from shimee_bench.corpus import TEACH_TEMPLATES, DistractorStream, surface_of, teach_sentence
from shimee_bench.kana import is_hiragana, to_hiragana, to_katakana
from shimee_bench.schema import load_dataset, select_subset, validate_items

from .helpers import DATASET, ROOT


class TestDataset(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = load_dataset(DATASET)

    def test_shape(self):
        st = validate_items(self.items)
        self.assertEqual(st["total"], 800)
        self.assertEqual(st["by_tier"], {"common_reading": 400, "rare_reading": 400})
        self.assertEqual(st["by_length"], {2: 300, 3: 200, 4: 150, 5: 100, 6: 50})
        for t in ("common_reading", "rare_reading"):
            self.assertEqual(Counter(i.n_chars for i in self.items if i.tier == t),
                             {2: 150, 3: 100, 4: 75, 5: 50, 6: 25})

    def test_ajimee_style_fields(self):
        raw = json.loads(DATASET.read_text(encoding="utf-8").splitlines()[0])
        for k in ("index", "input", "expected_output"):
            self.assertIn(k, raw)
        self.assertEqual(raw["input"], to_katakana(raw["reading"]))
        self.assertEqual(to_hiragana(raw["input"]), raw["reading"])
        self.assertIsInstance(raw["expected_output"], list)

    def test_core_is_ajimee_sized_and_two_balanced_axes(self):
        core = select_subset(self.items, "core")
        self.assertEqual(len(core), 200)
        self.assertEqual(Counter(i.tier for i in core), {"common_reading": 100, "rare_reading": 100})
        self.assertEqual(Counter(i.n_chars for i in core), {2: 80, 3: 60, 4: 30, 5: 20, 6: 10})
        for t in ("common_reading", "rare_reading"):
            self.assertEqual(Counter(i.n_chars for i in core if i.tier == t), {2: 40, 3: 30, 4: 15, 5: 10, 6: 5})

    def test_reading_semantics(self):
        for it in self.items:
            for s in it.segments:
                self.assertTrue(is_hiragana(s.target_reading))
                self.assertNotEqual(s.target_reading, s.alt_reading)
                self.assertEqual(s.borrow_word.surface, s.kanji + s.borrow_word.delete_chars)

    def test_table_is_verified_subset_of_raw(self):
        kept = {l.split("\t")[0] for l in (ROOT / "data/kanji_readings.tsv").read_text(encoding="utf-8").splitlines()[1:]}
        for it in self.items:
            for s in it.segments:
                self.assertIn(s.kanji, kept)

    def test_no_target_string_leaks_into_filler(self):
        """Neither teaching templates nor filler may spell any item (taught or decoy) by accident."""
        targets = [i.target for i in self.items]
        stream = DistractorStream(123)
        text = "".join(surface_of(next(stream)) for _ in range(20000))
        text += "".join(surface_of(t) if False else "".join(s for _, s in t) for t in TEACH_TEMPLATES)
        for t in targets:
            self.assertNotIn(t, text)

    def test_distractor_is_diverse_and_deterministic(self):
        import zlib
        a = "".join(surface_of(s) for _, s in zip(range(3000), DistractorStream(5)))
        b = "".join(surface_of(s) for _, s in zip(range(3000), DistractorStream(5)))
        self.assertEqual(a, b)
        ratio = len(zlib.compress(a.encode())) / len(a.encode())
        self.assertGreater(ratio, 0.10)  # measured 0.12; v1 filler compressed to 0.016 (10 repeated sentences)

    def test_teach_sentence_hides_nothing_but_adds_no_reading(self):
        commits, text = teach_sentence(TEACH_TEMPLATES[0], [("はん", "半"), ("ぜつ", "舌")], "半舌")
        self.assertIn("半舌", text)
        self.assertNotIn("はんぜつ", text)
        self.assertTrue(all(r for r, _ in commits))


if __name__ == "__main__":
    unittest.main()
