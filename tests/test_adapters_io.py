"""HTTP LLM adapters (against a local fake server), subprocess wrapper, resume."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import re
import sys
import tempfile
import threading
import unittest

from shimee_bench.adapters import AnthropicAdapter, CommandAdapter, OpenAICompatAdapter, ToyHistoryIME
from shimee_bench.adapters.llm import build_prompt, parse_candidates
from shimee_bench.adapters.reference import ContextCopyIME
from shimee_bench.metrics import build_report
from shimee_bench.runner import RunConfig, run_benchmark

from .helpers import ROOT, core


class FakeLLM(BaseHTTPRequestHandler):
    """Behaves like an ideal LLM-IME: reads the prompt, answers from the context."""

    log = []
    fail_first = {"n": 0}
    reader = ContextCopyIME()

    def log_message(self, *a):  # silence
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeLLM.log.append((self.path, {k.lower(): v for k, v in self.headers.items()}, body))
        if FakeLLM.fail_first["n"] > 0:
            FakeLLM.fail_first["n"] -= 1
            self.send_response(429)
            self.end_headers()
            return
        if self.path.endswith("/chat/completions"):
            user = body["messages"][1]["content"]
        else:
            user = body["messages"][0]["content"]
        ctx = re.search(r"【ここまでに入力された文章】\n(.*)\n\n【今入力された読み", user, re.S).group(1)
        kata = re.search(r"【今入力された読み\(カタカナ\)】\n(.*)$", user, re.S).group(1)
        hira = "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in kata)
        cands = FakeLLM.reader.convert(hira, ctx, 5)
        text = "```json\n" + json.dumps(cands, ensure_ascii=False) + "\n```"
        out = ({"choices": [{"message": {"content": text}}]} if self.path.endswith("/chat/completions")
               else {"content": [{"type": "text", "text": text}]})
        data = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def score(adapter, n=40, **kw):
    items = core(n)
    cfg = RunConfig(**{"checkpoints": (0, 1000), "methods": ("A", "B"), **kw})
    run = run_benchmark(adapter, items, cfg)
    return build_report(run, items, cfg.digest_fields(), adapter.describe(), {"dataset": "t", "subset": "core"})


class TestHTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), FakeLLM)
        cls.url = f"http://127.0.0.1:{cls.srv.server_port}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        FakeLLM.log.clear()
        FakeLLM.fail_first["n"] = 0

    def test_openai_compat_full_run_and_request_shape(self):
        a = OpenAICompatAdapter(self.url, "KEY", "m", retries=1)
        r = score(a, workers=4)
        self.assertEqual(r["shimee_score"], 100.0)
        path, headers, body = FakeLLM.log[0]
        self.assertEqual(path, "/chat/completions")
        self.assertEqual(headers["authorization"], "Bearer KEY")
        self.assertEqual([m["role"] for m in body["messages"]], ["system", "user"])
        self.assertEqual(body["temperature"], 0)

    def test_anthropic_request_shape(self):
        a = AnthropicAdapter(self.url, "KEY", "m", retries=1)
        r = score(a, workers=4)
        self.assertEqual(r["shimee_score"], 100.0)
        path, headers, body = FakeLLM.log[0]
        self.assertEqual(path, "/v1/messages")
        self.assertEqual(headers["x-api-key"], "KEY")
        self.assertEqual(headers["anthropic-version"], "2023-06-01")
        self.assertIn("system", body)
        self.assertEqual(body["messages"][0]["role"], "user")
        self.assertIn("max_tokens", body)

    def test_prompt_never_reveals_the_learning_protocol_or_answers(self):
        score(OpenAICompatAdapter(self.url, "K", "m"), n=20)
        banned = ["確定履歴", "削除", "学習", "target", "=>", "→"]
        for _, _, body in FakeLLM.log:
            txt = json.dumps(body, ensure_ascii=False)
            for b in banned:
                self.assertNotIn(b, txt)

    def test_retry_on_429_then_success(self):
        FakeLLM.fail_first["n"] = 2
        a = OpenAICompatAdapter(self.url, "K", "m", retries=3)
        import shimee_bench.adapters.llm as llm
        orig = llm.time.sleep
        llm.time.sleep = lambda s: None
        try:
            out = a.convert("はんぜつ", "先週、半舌の件で", 5)
        finally:
            llm.time.sleep = orig
        self.assertEqual(out[0], "半舌")

    def test_persistent_failure_is_recorded_not_fatal(self):
        FakeLLM.fail_first["n"] = 10 ** 6
        a = OpenAICompatAdapter(self.url, "K", "m", retries=0)
        r = score(a, n=10, methods=("A",))
        self.assertFalse(r["valid"])
        self.assertEqual(r["controls"]["error_rate"]["value"], 1.0)

    def test_context_truncation_is_the_adapters_job(self):
        a = OpenAICompatAdapter(self.url, "K", "m", max_context_chars=500)
        r = score(a, n=20, methods=("A",), checkpoints=(0, 5000))
        c = r["by_method"]["A"]["retention_curve"]
        self.assertEqual(c["0"]["acc@1"]["value"], 1.0)
        self.assertEqual(c["5000"]["acc@1"]["value"], 0.0)


class TestParsing(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_candidates('["半舌","反舌"]', 5), ["半舌", "反舌"])
        self.assertEqual(parse_candidates('答え: ["半舌"]', 5), ["半舌"])
        self.assertEqual(parse_candidates("1. 半舌\n2. 反舌", 1), ["半舌"])
        self.assertEqual(parse_candidates("", 5), [])

    def test_prompt_contains_katakana_reading_and_context(self):
        p = build_prompt("はんぜつ", "先週、半舌の件で", 5)
        self.assertIn("ハンゼツ", p["user"])
        self.assertIn("半舌", p["user"])
        self.assertIn("(なし)", build_prompt("はん", "", 5)["user"])


class TestCommandAndResume(unittest.TestCase):
    def test_wrapper_matches_in_process_adapter(self):
        wrapper = CommandAdapter([sys.executable, str(ROOT / "examples" / "toy_wrapper.py"), "--generalize"])
        try:
            self.assertFalse(wrapper.uses_left_context)
            a = score(wrapper, n=30)
        finally:
            wrapper.close()
        b = score(ToyHistoryIME(generalize=True), n=30)
        self.assertEqual(a["shimee_score"], b["shimee_score"])

    def test_resume_skips_finished_sessions_and_rejects_changed_config(self):
        class Counting(ContextCopyIME):
            calls = 0

            def reset(self):
                Counting.calls += 1

        items = core(30)
        cfg = RunConfig(checkpoints=(0,), methods=("A",))
        with tempfile.TemporaryDirectory() as d:
            run_benchmark(Counting(), items, cfg, out_dir=Path(d))
            first = Counting.calls
            self.assertGreater(first, 0)
            Counting.calls = 0
            run_benchmark(Counting(), items, cfg, out_dir=Path(d), resume=True)
            self.assertEqual(Counting.calls, 0)
            with self.assertRaises(RuntimeError):
                run_benchmark(Counting(), items, RunConfig(checkpoints=(0, 1000), methods=("A",)), out_dir=Path(d), resume=True)


if __name__ == "__main__":
    unittest.main()
