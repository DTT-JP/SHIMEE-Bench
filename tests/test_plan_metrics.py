import unittest

from shimee_bench.metrics import cer, levenshtein, wilson
from shimee_bench.plan import plan_groups, plan_sessions

from .helpers import core


class TestPlan(unittest.TestCase):
    def test_groups_are_length_homogeneous_and_kanji_disjoint(self):
        items = core()
        groups = plan_groups(items, 10, 5, seed=1)
        self.assertEqual(sum(len(g) for g, _ in groups), len(items))
        for g, decoys in groups:
            self.assertEqual(len({i.n_chars for i in g}), 1)
            self.assertEqual({i.n_chars for i in decoys} - {g[0].n_chars}, set())
            ks = [c for i in g for c in i.target]
            self.assertEqual(len(ks), len(set(ks)))
            dk = {c for i in decoys for c in i.target}
            self.assertFalse(dk & set(ks))
            self.assertFalse({i.id for i in decoys} & {i.id for i in g})

    def test_core_with_full_decoy_pool_gives_clean_equal_sessions(self):
        from shimee_bench.schema import load_dataset
        from .helpers import DATASET
        groups = plan_groups(core(), 10, 5, seed=1, decoy_pool=load_dataset(DATASET))
        self.assertEqual(len(groups), 20)
        for g, decoys in groups:
            self.assertEqual(len(g), 10)
            self.assertEqual(len(decoys), 5)

    def test_methods_share_identical_groups(self):
        s = plan_sessions(core(), ("A", "B", "C"), 10, 5, 1)
        by = {}
        for x in s:
            by.setdefault(x.group, []).append((x.method, [i.id for i in x.items], [i.id for i in x.decoys]))
        for rows in by.values():
            self.assertEqual(len({(tuple(r[1]), tuple(r[2])) for r in rows}), 1)

    def test_plan_is_deterministic(self):
        a = [[i.id for i in x.items] for x in plan_sessions(core(), ("A",), 10, 5, 7)]
        b = [[i.id for i in x.items] for x in plan_sessions(core(), ("A",), 10, 5, 7)]
        self.assertEqual(a, b)


class TestMetrics(unittest.TestCase):
    def test_levenshtein_cer(self):
        self.assertEqual(levenshtein("半舌", "半舌"), 0)
        self.assertEqual(levenshtein("半舌", "反舌"), 1)
        self.assertAlmostEqual(cer("反舌", "半舌"), 0.5)
        self.assertEqual(cer("", "半舌"), 1.0)
        self.assertEqual(cer("あああああ", "半舌"), 1.0)

    def test_wilson(self):
        lo, hi = wilson(50, 100)
        self.assertAlmostEqual(lo, 0.404, places=2)
        self.assertAlmostEqual(hi, 0.596, places=2)
        self.assertEqual(wilson(0, 0), (0.0, 0.0))


if __name__ == "__main__":
    unittest.main()
