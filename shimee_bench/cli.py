"""Command line interface:  python -m shimee_bench {run,validate,estimate,report} ..."""

import argparse
import json
import os
from pathlib import Path
import shlex
import sys
from typing import List, Optional

from . import __version__
from .metrics import build_report, render_markdown
from .plan import METHODS
from .runner import PROFILES, PROTOCOL_VERSION, RunConfig, estimate_cost, run_benchmark
from .schema import load_dataset, select_subset, validate_items

DEFAULT_DATASET = Path("data/shimee_v2.jsonl")
ADAPTERS = ("null", "toy_history", "toy_history_gen", "context_copy", "shortcut_cheat", "openai", "anthropic", "command")


def _config(a: argparse.Namespace) -> RunConfig:
    cps = tuple(int(x) for x in a.checkpoints.split(",")) if a.checkpoints else PROFILES[a.profile]
    methods = tuple(x.strip().upper() for x in a.methods.split(","))
    for m in methods:
        if m not in METHODS:
            raise SystemExit(f"unknown method: {m}")
    return RunConfig(methods=methods, checkpoints=cps, rounds=a.rounds, session_size=a.session_size,
                     n_decoys=a.decoys, seed=a.seed, workers=a.workers)


def _add_protocol_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    p.add_argument("--subset", default="core", help="core (200 items: 100 + 100, AJIMEE-sized) or full (800 items)")
    p.add_argument("--methods", default="A,B,C")
    p.add_argument("--profile", default="standard", choices=sorted(PROFILES))
    p.add_argument("--checkpoints", default=None, help="comma-separated distances in characters, overrides --profile")
    p.add_argument("--rounds", type=int, default=1, help="teaching repetitions (>1 adds an acquisition curve)")
    p.add_argument("--session-size", type=int, default=10)
    p.add_argument("--decoys", type=int, default=5)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--workers", type=int, default=1, help="parallel probes (thread-safe adapters only, e.g. LLM APIs)")


def _build_adapter(a: argparse.Namespace):
    from .adapters import (AnthropicAdapter, CommandAdapter, ContextCopyIME, NullIME, OpenAICompatAdapter,
                           ShortcutCheatIME, ToyHistoryIME)

    k = a.adapter
    if k == "null":
        return NullIME()
    if k == "toy_history":
        return ToyHistoryIME(generalize=False, capacity=a.toy_capacity)
    if k == "toy_history_gen":
        return ToyHistoryIME(generalize=True, capacity=a.toy_capacity)
    if k == "context_copy":
        return ContextCopyIME(max_context_chars=a.max_context_chars)
    if k == "shortcut_cheat":
        return ShortcutCheatIME()
    extra = json.loads(a.extra_body) if a.extra_body else None
    if k in ("openai", "anthropic"):
        key = a.api_key or os.environ.get("SHIMEE_API_KEY") or os.environ.get(
            "ANTHROPIC_API_KEY" if k == "anthropic" else "OPENAI_API_KEY")
        if not key or not a.model:
            raise SystemExit("--model and an API key (--api-key or env SHIMEE_API_KEY / OPENAI_API_KEY / ANTHROPIC_API_KEY) are required")
        base = a.base_url or ("https://api.anthropic.com" if k == "anthropic" else None)
        if not base:
            raise SystemExit("--base-url is required for the openai adapter (e.g. https://api.openai.com/v1)")
        cls = AnthropicAdapter if k == "anthropic" else OpenAICompatAdapter
        return cls(base, key, a.model, max_context_chars=a.max_context_chars or 100_000,
                   max_tokens=a.max_tokens, extra_body=extra)
    if k == "command":
        if not a.command:
            raise SystemExit('--command is required, e.g. --command "python examples/toy_wrapper.py"')
        return CommandAdapter(shlex.split(a.command))
    raise SystemExit(f"unknown adapter {k}")


def cmd_run(a: argparse.Namespace) -> int:
    all_items = load_dataset(a.dataset)
    items = select_subset(all_items, a.subset)
    cfg = _config(a)
    adapter = _build_adapter(a)
    out = a.out or Path("results") / f"{adapter.name.replace(':', '_').replace('/', '_').replace('(', '_').replace(')', '').replace('=', '-').replace(',', '_')}"
    try:
        def prog(n: int, total: int, sid: str) -> None:
            print(f"\r[{n}/{total}] {sid}", end="", file=sys.stderr, flush=True)

        run = run_benchmark(adapter, items, cfg, out_dir=out, resume=a.resume, progress=prog, decoy_pool=all_items)
        print(file=sys.stderr)
        rep = build_report(run, items, cfg.digest_fields(), adapter.describe(),
                           {"protocol_version": PROTOCOL_VERSION, "dataset": str(a.dataset), "subset": a.subset},
                           lookup_items=all_items)
    finally:
        adapter.close()
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    md = render_markdown(rep)
    (out / "report.md").write_text(md, encoding="utf-8")
    print(md)
    print(f"saved -> {out}/report.json, report.md, sessions/ (raw per-probe outputs)")
    return 0 if rep["valid"] else 2


def cmd_validate(a: argparse.Namespace) -> int:
    items = load_dataset(a.dataset)
    stats = validate_items(items)
    print(json.dumps(stats, ensure_ascii=False))
    core = select_subset(items, "core")
    print(f"core subset: {len(core)} items")
    if a.deep:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from scripts.generate_dataset import KnownWordFilter  # needs dev extras

        flt = KnownWordFilter()
        bad = []
        for it in items:
            why = flt.is_known(it.target, [s.target_reading for s in it.segments])
            if why:
                bad.append((it.id, it.target, why))
        print(f"deep check (JMdict/Sudachi): {len(bad)} known-word collisions")
        for b in bad[:20]:
            print("  ", b)
        return 1 if bad else 0
    return 0


def cmd_estimate(a: argparse.Namespace) -> int:
    items = select_subset(load_dataset(a.dataset), a.subset)
    print(json.dumps(estimate_cost(len(items), _config(a)), ensure_ascii=False, indent=2))
    return 0


def cmd_report(a: argparse.Namespace) -> int:
    meta = json.loads((a.dir / "run_meta.json").read_text(encoding="utf-8"))
    sessions = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((a.dir / "sessions").glob("*.json"))]
    all_items = load_dataset(a.dataset)
    items = select_subset(all_items, a.subset)
    rep = build_report({"digest": meta["digest"], "sessions": sessions}, items, meta["config"], meta["adapter"],
                       {"protocol_version": PROTOCOL_VERSION, "dataset": str(a.dataset), "subset": a.subset},
                       lookup_items=all_items)
    print(render_markdown(rep))
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="shimee-bench", description=f"SHIMEE-Bench {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="evaluate an IME / LLM")
    r.add_argument("--adapter", required=True, choices=ADAPTERS)
    _add_protocol_args(r)
    r.add_argument("--out", type=Path, default=None)
    r.add_argument("--resume", action="store_true", help="continue an interrupted run (same configuration only)")
    r.add_argument("--model")
    r.add_argument("--base-url")
    r.add_argument("--api-key")
    r.add_argument("--max-context-chars", type=int, default=None)
    r.add_argument("--max-tokens", type=int, default=256)
    r.add_argument("--extra-body", default=None, help="JSON merged into the request body (provider-specific options)")
    r.add_argument("--command", default=None, help="wrapper command for the 'command' adapter")
    r.add_argument("--toy-capacity", type=int, default=20_000)
    r.set_defaults(fn=cmd_run)

    v = sub.add_parser("validate", help="validate the dataset")
    v.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    v.add_argument("--deep", action="store_true", help="re-check against JMdict/Sudachi (needs the dev extras)")
    v.set_defaults(fn=cmd_validate)

    e = sub.add_parser("estimate", help="estimate number of calls and context size of a run")
    _add_protocol_args(e)
    e.set_defaults(fn=cmd_estimate)

    rp = sub.add_parser("report", help="re-render a report from saved sessions")
    rp.add_argument("dir", type=Path)
    rp.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    rp.add_argument("--subset", default="core")
    rp.set_defaults(fn=cmd_report)

    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
