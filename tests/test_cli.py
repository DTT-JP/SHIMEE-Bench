"""End-to-end through the real CLI (the path users take), including decoys drawn outside the subset."""
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import tempfile
import unittest

from shimee_bench.cli import main

from .helpers import DATASET


def cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue()


class TestCLI(unittest.TestCase):
    def test_run_core_end_to_end_and_report_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            code, text = cli("run", "--adapter", "context_copy", "--subset", "core", "--profile", "quick",
                             "--methods", "A", "--dataset", str(DATASET), "--out", d)
            self.assertEqual(code, 0)
            rep = json.loads((Path(d) / "report.json").read_text(encoding="utf-8"))
            self.assertEqual(rep["shimee_score"], 100.0)
            self.assertEqual({a["n_items"] for a in rep["axes"].values()}, {100})
            self.assertEqual(rep["counts"]["items"], 200)
            self.assertEqual(rep["counts"]["sessions"], 20)  # 1 method x 20 groups of 10
            self.assertIn("Two axes", text)
            code2, text2 = cli("report", d, "--subset", "core", "--dataset", str(DATASET))
            self.assertEqual(code2, 0)
            self.assertIn("100.00", text2)

    def test_decoys_come_from_outside_the_subset_when_needed(self):
        with tempfile.TemporaryDirectory() as d:
            cli("run", "--adapter", "null", "--subset", "core", "--profile", "quick", "--methods", "A",
                "--dataset", str(DATASET), "--out", d)
            sess = [json.loads(p.read_text(encoding="utf-8")) for p in (Path(d) / "sessions").glob("*.json")]
            self.assertEqual({len(s["decoy_ids"]) for s in sess}, {5})
            core_ids = {i for s in sess for i in s["item_ids"]}
            self.assertTrue(any(x not in core_ids for s in sess for x in s["decoy_ids"]))

    def test_invalid_run_exits_nonzero(self):
        # command adapter pointing at a wrapper that errors on convert -> error_rate 1.0 -> exit code 2
        import sys, textwrap
        with tempfile.TemporaryDirectory() as d:
            w = Path(d) / "bad.py"
            w.write_text(textwrap.dedent("""
                import json, sys
                for line in sys.stdin:
                    m = json.loads(line)
                    if m["op"] == "hello": out = {"ok": True, "name": "bad", "uses_left_context": False, "learns_from_commit": False}
                    elif m["op"] == "convert": out = {"error": "boom"}
                    elif m["op"] == "bye": print(json.dumps({"ok": True}), flush=True); break
                    else: out = {"ok": True}
                    print(json.dumps(out), flush=True)
            """), encoding="utf-8")
            code, _ = cli("run", "--adapter", "command", "--command", f"{sys.executable} {w}", "--subset", "core",
                          "--profile", "quick", "--methods", "A", "--dataset", str(DATASET), "--out", str(Path(d) / "o"))
            self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
