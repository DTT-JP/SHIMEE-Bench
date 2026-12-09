#!/usr/bin/env python3
"""
Template for wrapping a REAL IME. Fill in the three TODOs, then run:

    python -m shimee_bench run --adapter command --command "python examples/wrapper_template.py"

Rules (details: docs/IME_WRAPPER.md):
  * one JSON object per line in, exactly one JSON object per line out, flush after every line
  * never print anything else on stdout (use stderr for logs)
  * reset must give a clean user profile: no learned history, no user-dictionary entries
  * convert must NOT change the IME's learning state; only commit does
"""
import json
import sys


class MyIME:
    uses_left_context = False  # True if your IME reads the text before the cursor
    learns_from_commit = True  # False for IMEs that never learn from user selections

    def reset(self) -> None:
        raise NotImplementedError  # TODO 1: clear learning data / start a fresh engine instance

    def convert(self, reading_hira: str, left_context: str, n_best: int):
        raise NotImplementedError  # TODO 2: return candidate strings, best first

    def commit(self, reading_hira: str, surface: str) -> bool:
        raise NotImplementedError  # TODO 3: select `surface` for `reading_hira` and notify the IME.
        # Return False if `surface` is not among the IME's candidates (user could not have picked it).


def main() -> None:
    ime = MyIME()
    for line in sys.stdin:
        m = json.loads(line)
        op = m["op"]
        try:
            if op == "hello":
                out = {"ok": True, "name": "MyIME", "uses_left_context": ime.uses_left_context,
                       "learns_from_commit": ime.learns_from_commit}
            elif op == "reset":
                ime.reset()
                out = {"ok": True}
            elif op == "commit":
                out = {"ok": bool(ime.commit(m["reading"], m["surface"]))}
            elif op == "convert":
                out = {"candidates": ime.convert(m["reading"], m.get("left_context", ""), m.get("n_best", 5))}
            elif op == "bye":
                print(json.dumps({"ok": True}), flush=True)
                return
            else:
                out = {"error": f"unknown op {op}"}
        except Exception as exc:  # noqa: BLE001
            out = {"error": f"{type(exc).__name__}: {exc}"}
        print(json.dumps(out, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
