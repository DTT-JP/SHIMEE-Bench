"""
LLM-as-IME adapters (stdlib only; no third-party HTTP client required).

  OpenAICompatAdapter : POST {base_url}/chat/completions   (Authorization: Bearer <key>)
  AnthropicAdapter    : POST {base_url}/v1/messages        (x-api-key, anthropic-version: 2023-06-01)

The model only ever sees (a) the text written so far and (b) the reading to convert.
Nothing tells it which words were "learned": it has to use the left context on its own.
Stateless => the harness may call convert() concurrently (thread_safe = True).
"""

import json
import re
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from ..kana import to_katakana
from .base import IMEAdapter

PROMPT_VERSION = "p1"

SYSTEM_PROMPT = (
    "あなたは日本語入力システム(IME)のかな漢字変換エンジンです。"
    "ユーザーが入力した読みを、直前までの文章に続く自然な漢字かな交じりの文字列に変換します。"
    "変換候補を、最も適切なものから順に最大{n}個、JSON配列(文字列のリスト)だけで出力してください。"
    "説明・前置き・コードブロックは出力しないでください。"
    '例: ["候補1","候補2"]'
)

USER_TEMPLATE = "【ここまでに入力された文章】\n{context}\n\n【今入力された読み(カタカナ)】\n{reading}"


def build_prompt(reading_hira: str, left_context: str, n_best: int) -> Dict[str, str]:
    return {
        "system": SYSTEM_PROMPT.format(n=n_best),
        "user": USER_TEMPLATE.format(context=left_context if left_context else "(なし)", reading=to_katakana(reading_hira)),
    }


def parse_candidates(text: str, n_best: int) -> List[str]:
    """Extract a candidate list from a model reply (JSON array preferred; line fallback)."""
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.S).strip()
    m = re.search(r"\[.*\]", t, flags=re.S)
    if m:
        try:
            arr = json.loads(m.group(0))
            out = [str(x).strip() for x in arr if isinstance(x, (str, int, float)) and str(x).strip()]
            if out:
                return out[:n_best]
        except json.JSONDecodeError:
            pass
    lines = [re.sub(r"^[\-\*\d\.\)\s「」\"']+|[「」\"']+$", "", ln).strip() for ln in t.splitlines()]
    return [ln for ln in lines if ln][:n_best]


class _HTTPLLMAdapter(IMEAdapter):
    uses_left_context = True
    learns_from_commit = False
    thread_safe = True

    def __init__(self, base_url: str, api_key: str, model: str, max_context_chars: int = 100_000,
                 timeout: float = 120.0, retries: int = 5, max_tokens: int = 256,
                 extra_body: Optional[Dict[str, Any]] = None):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.max_context_chars = max_context_chars
        self.timeout = timeout
        self.retries = retries
        self.max_tokens = max_tokens
        self.extra_body = extra_body or {}
        self.name = f"{self.kind}:{model}"

    kind = "llm"

    def _request(self, prompt: Dict[str, str]) -> str:
        raise NotImplementedError

    def _post(self, url: str, headers: Dict[str, str], body: Dict[str, Any]) -> Dict[str, Any]:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        last: Optional[Exception] = None
        for attempt in range(self.retries + 1):
            req = urllib.request.Request(url, data=data, method="POST",
                                         headers={"Content-Type": "application/json", **headers})
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                last = e
                retryable = e.code in (408, 409, 429, 500, 502, 503, 504, 529)
                detail = e.read().decode("utf-8", "replace")[:500]
                e.close()
                if not retryable:
                    raise RuntimeError(f"HTTP {e.code}: {detail}") from e
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                last = e
            time.sleep(min(2 ** attempt, 30) * 0.5)
        raise RuntimeError(f"request failed after {self.retries + 1} attempts: {last}")

    def convert(self, reading: str, left_context: str = "", n_best: int = 5) -> List[str]:
        ctx = left_context[-self.max_context_chars:] if self.max_context_chars else left_context
        return parse_candidates(self._request(build_prompt(reading, ctx, n_best)), n_best)

    def describe(self) -> Dict[str, Any]:
        d = super().describe()
        d.update(model=self.model, base_url=self.base_url, prompt_version=PROMPT_VERSION,
                 max_context_chars=self.max_context_chars, max_tokens=self.max_tokens)
        return d


class OpenAICompatAdapter(_HTTPLLMAdapter):
    kind = "openai"

    def _request(self, prompt: Dict[str, str]) -> str:
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": prompt["system"]},
                         {"role": "user", "content": prompt["user"]}],
            "temperature": 0,
            "max_tokens": self.max_tokens,
            **self.extra_body,
        }
        r = self._post(f"{self.base_url}/chat/completions", {"Authorization": f"Bearer {self.api_key}"}, body)
        return r["choices"][0]["message"].get("content") or ""


class AnthropicAdapter(_HTTPLLMAdapter):
    kind = "anthropic"

    def __init__(self, *args: Any, anthropic_version: str = "2023-06-01", **kw: Any):
        kw.setdefault("max_tokens", 256)
        super().__init__(*args, **kw)
        self.anthropic_version = anthropic_version

    def _request(self, prompt: Dict[str, str]) -> str:
        body = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": prompt["system"],
            "messages": [{"role": "user", "content": prompt["user"]}],
            "temperature": 0,
            **self.extra_body,
        }
        r = self._post(f"{self.base_url}/v1/messages",
                       {"x-api-key": self.api_key, "anthropic-version": self.anthropic_version}, body)
        return "".join(b.get("text", "") for b in r.get("content", []) if b.get("type") == "text")
