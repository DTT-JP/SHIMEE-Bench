#!/usr/bin/env python3
"""
Reference wrapper: exposes the in-repo ToyHistoryIME through the JSON-Lines protocol.
Use it to check that your own wrapper behaves the same way:

    python -m shimee_bench run --adapter command --command "python examples/toy_wrapper.py"
    python -m shimee_bench run --adapter command --command "python examples/toy_wrapper.py --generalize"
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from shimee_bench.adapters.reference import ToyHistoryIME  # noqa: E402


def main() -> None:
    ime = ToyHistoryIME(generalize="--generalize" in sys.argv)
    for line in sys.stdin:
        msg = json.loads(line)
        op = msg["op"]
        if op == "hello":
            out = {"ok": True, "name": ime.name, "uses_left_context": False, "learns_from_commit": True}
        elif op == "reset":
            ime.reset()
            out = {"ok": True}
        elif op == "commit":
            out = {"ok": ime.commit(msg["reading"], msg["surface"])}
        elif op == "convert":
            out = {"candidates": ime.convert(msg["reading"], msg.get("left_context", ""), msg.get("n_best", 5))}
        elif op == "bye":
            print(json.dumps({"ok": True}), flush=True)
            return
        else:
            out = {"error": f"unknown op {op}"}
        print(json.dumps(out, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
