"""
The tests that matter: does the benchmark behave like a measuring instrument?

  floor      a system that learns nothing scores 0
  ceiling    a system that perfectly uses the context scores 100
  shortcut   a reading-agnostic cheat stays at chance AND is flagged by the leak control
  ordering   systems with more learning ability score higher
  retention  forgetting (context truncation / history eviction) shows up at the right distance
  methods    A/B/C separate history-learning systems that generalise differently
"""
import unittest

from shimee_bench.adapters.reference import ContextCopyIME, NullIME, ShortcutCheatIME, ToyHistoryIME
from shimee_bench.metrics import build_report
from shimee_bench.runner import RunConfig, run_benchmark

from .helpers import core


def evaluate(adapter, n=80, **kw):
    items = core(n)
    cfg = RunConfig(**{"checkpoints": (0, 1000, 5000), **kw})
    run = run_benchmark(adapter, items, cfg)
    return build_report(run, items, cfg.digest_fields(), adapter.describe(), {"dataset": "t", "subset": "core"})


class TestValidity(unittest.TestCase):
    def test_floor(self):
        r = evaluate(NullIME())
        self.assertEqual(r["shimee_score"], 0.0)
        self.assertTrue(r["valid"])

    def test_ceiling_and_clean_controls(self):
        r = evaluate(ContextCopyIME())
        self.assertEqual(r["shimee_score"], 100.0)
        self.assertEqual(r["controls"]["leak_rate"]["value"], 0.0)
        self.assertEqual(r["controls"]["prior_hit_rate"]["value"], 0.0)
        self.assertEqual(r["warnings"], [])

    def test_shortcut_cheat_stays_at_chance_and_is_flagged(self):
        r = evaluate(ShortcutCheatIME(), n=200)
        chance = r["controls"]["chance_level"]
        self.assertLess(r["shimee_score"] / 100, chance + 0.05)
        self.assertGreaterEqual(r["controls"]["leak_rate"]["value"], 0.9)
        self.assertTrue(any("leak_rate" in w for w in r["warnings"]))

    def test_context_window_forgetting_is_visible(self):
        r = evaluate(ContextCopyIME(max_context_chars=600))
        for m in "ABC":
            curve = r["by_method"][m]["retention_curve"]
            self.assertEqual(curve["0"]["acc@1"]["value"], 1.0)
            self.assertEqual(curve["1000"]["acc@1"]["value"], 0.0)
            self.assertEqual(curve["5000"]["acc@1"]["value"], 0.0)

    def test_history_capacity_forgetting_is_visible(self):
        big = evaluate(ToyHistoryIME(capacity=100_000), methods=("A",))
        small = evaluate(ToyHistoryIME(capacity=200), methods=("A",))
        self.assertGreater(big["by_method"]["A"]["retention_curve"]["5000"]["acc@1"]["value"], 0.5)
        self.assertLess(small["by_method"]["A"]["retention_curve"]["5000"]["acc@1"]["value"], 0.1)
        self.assertGreater(small["by_method"]["A"]["retention_curve"]["0"]["acc@1"]["value"], 0.5)

    def test_methods_separate_generalising_from_exact_history(self):
        exact = evaluate(ToyHistoryIME(generalize=False))["by_method"]
        gen = evaluate(ToyHistoryIME(generalize=True))["by_method"]
        self.assertGreater(exact["A"]["mean_acc@1"], 0.5)
        self.assertLess(exact["B"]["mean_acc@1"], 0.15)
        self.assertLess(exact["C"]["mean_acc@1"], 0.15)
        at0 = lambda d, m: d[m]["retention_curve"]["0"]["acc@1"]["value"]
        self.assertGreater(at0(gen, "B"), at0(exact, "B") + 0.15)
        self.assertGreater(at0(gen, "C"), at0(exact, "C") + 0.15)

    def test_ordering(self):
        scores = [evaluate(a)["shimee_score"] for a in
                  (NullIME(), ToyHistoryIME(generalize=False), ContextCopyIME())]
        self.assertLess(scores[0], scores[1])
        self.assertLess(scores[1], scores[2])

    def test_prior_knowledge_is_reported_not_hidden(self):
        r = evaluate(ToyHistoryIME())
        self.assertGreater(r["controls"]["prior_hit_rate"]["value"], 0.0)
        self.assertTrue(any("prior_hit_rate" in w for w in r["warnings"]))

    def test_two_axes_are_reported_and_headline_is_their_mean(self):
        r = evaluate(ToyHistoryIME(generalize=True), n=200)
        self.assertEqual(set(r["axes"]), {"common_reading", "rare_reading"})
        for ax in r["axes"].values():
            self.assertEqual(ax["n_items"], 100)
            self.assertLessEqual(ax["ci95"][0], ax["score"])
            self.assertGreaterEqual(ax["ci95"][1], ax["score"])
        mean = sum(a["score"] for a in r["axes"].values()) / 2
        self.assertAlmostEqual(r["shimee_score"], mean, places=2)

    def test_deterministic(self):
        a = evaluate(ToyHistoryIME(generalize=True), n=40)["shimee_score"]
        b = evaluate(ToyHistoryIME(generalize=True), n=40)["shimee_score"]
        self.assertEqual(a, b)

    def test_rounds_give_acquisition_curve(self):
        r = evaluate(ToyHistoryIME(generalize=False), n=40, rounds=3, checkpoints=(0, 1000))
        acq = r["by_method"]["A"]["acquisition_curve"]
        self.assertEqual(set(acq), {"acq1", "acq2", "acq3"})
        self.assertGreater(acq["acq1"]["value"], 0.5)
        self.assertGreaterEqual(acq["acq3"]["value"], acq["acq1"]["value"] - 0.05)

    def test_adapter_errors_invalidate_the_run(self):
        class Broken(NullIME):
            def convert(self, reading, left_context="", n_best=5):
                raise TimeoutError("boom")

        r = evaluate(Broken(), n=20)
        self.assertFalse(r["valid"])
        self.assertEqual(r["controls"]["error_rate"]["value"], 1.0)


if __name__ == "__main__":
    unittest.main()
