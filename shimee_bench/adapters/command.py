"""
Subprocess adapter: drive ANY real IME through a small JSON-Lines wrapper program.

The wrapper is a long-running process that reads one JSON object per line on stdin and answers
with exactly one JSON object per line on stdout. See docs/IME_WRAPPER.md and examples/.

  -> {"op":"hello"}
  <- {"ok":true,"name":"MyIME 1.2","uses_left_context":false,"learns_from_commit":true}
  -> {"op":"reset"}                                   <- {"ok":true}
  -> {"op":"commit","reading":"はん","surface":"半"}  <- {"ok":true}      (ok:false = not selectable)
  -> {"op":"convert","reading":"はんぜつ","reading_katakana":"ハンゼツ","left_context":"...","n_best":5}
                                                       <- {"candidates":["半舌","反舌"]}
  -> {"op":"bye"}                                     (wrapper should exit)
"""

import json
import subprocess
import threading
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..kana import to_katakana
from .base import IMEAdapter


class CommandAdapter(IMEAdapter):
    thread_safe = False

    def __init__(self, command: Sequence[str], timeout: float = 120.0):
        self.command = list(command)
        self.timeout = timeout
        self._lock = threading.Lock()
        self._proc = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      text=True, encoding="utf-8", bufsize=1)
        hello = self._call({"op": "hello"})
        self.name = f"command:{hello.get('name', self.command[0])}"
        self.uses_left_context = bool(hello.get("uses_left_context", True))
        self.learns_from_commit = bool(hello.get("learns_from_commit", True))
        self._hello = hello

    def _call(self, msg: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            assert self._proc.stdin and self._proc.stdout
            self._proc.stdin.write(json.dumps(msg, ensure_ascii=False) + "\n")
            self._proc.stdin.flush()
            line = self._proc.stdout.readline()
            if not line:
                raise RuntimeError(f"wrapper exited unexpectedly (return code {self._proc.poll()})")
            resp = json.loads(line)
        if resp.get("error"):
            raise RuntimeError(f"wrapper error: {resp['error']}")
        return resp

    def reset(self) -> None:
        self._call({"op": "reset"})

    def convert(self, reading: str, left_context: str = "", n_best: int = 5) -> List[str]:
        r = self._call({"op": "convert", "reading": reading, "reading_katakana": to_katakana(reading),
                        "left_context": left_context, "n_best": n_best})
        return [str(c) for c in r.get("candidates", [])][:n_best]

    def commit(self, reading: str, surface: str) -> bool:
        return bool(self._call({"op": "commit", "reading": reading, "surface": surface}).get("ok", True))

    def close(self) -> None:
        try:
            if self._proc.poll() is None:
                self._call({"op": "bye"})
        except Exception:  # noqa: BLE001
            pass
        finally:
            for stream in (self._proc.stdin, self._proc.stdout):
                try:
                    if stream:
                        stream.close()
                except Exception:  # noqa: BLE001
                    pass
            try:
                self._proc.wait(timeout=5)
            except Exception:  # noqa: BLE001
                self._proc.kill()

    def describe(self) -> Dict[str, Any]:
        d = super().describe()
        d.update(command=self.command, wrapper=self._hello)
        return d
