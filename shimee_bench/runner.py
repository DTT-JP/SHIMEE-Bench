"""
Execution of the protocol against an adapter.

Session timeline (one learning method per session; `n` taught words + `d` decoys):

  1. baseline   probe every word with EMPTY left context           (prior knowledge)
  2. teach      for round in 1..R: for every word (shuffled): the user types a natural sentence
                containing the word, entering the word with the session's method
                (A: target readings, B: alternate readings, C: longer word + deleted tail)
                -> acq<r> probe after rounds < R
  3. retention  probe at each checkpoint c: after c characters of unrelated, fully-committed filler
                text have been typed since teaching ended  (c = 0 is "immediately after")

Every probe sends the *whole document so far* as left context (adapters decide what to use).
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
import hashlib
import json
from pathlib import Path
import random
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from .adapters.base import IMEAdapter
from .corpus import TEACH_TEMPLATES, DistractorStream, surface_of, teach_sentence
from .plan import Session, plan_sessions
from .schema import Item

PROFILES = {
    "quick": (0, 1_000, 5_000),
    "standard": (0, 1_000, 5_000, 20_000),
    "long": (0, 1_000, 5_000, 20_000, 50_000, 100_000),
}
PROTOCOL_VERSION = "2.0"


@dataclass(frozen=True)
class RunConfig:
    methods: Tuple[str, ...] = ("A", "B", "C")
    checkpoints: Tuple[int, ...] = PROFILES["standard"]
    rounds: int = 1
    session_size: int = 10
    n_decoys: int = 5
    seed: int = 1
    n_best: int = 5
    workers: int = 1

    def digest_fields(self) -> Dict[str, Any]:
        d = asdict(self)
        d.pop("workers")  # does not change results
        return d


def word_commits(item: Item, method: str) -> List[Tuple[str, str]]:
    if method == "A":
        return [(s.target_reading, s.kanji) for s in item.segments]
    if method == "B":
        return [(s.alt_reading, s.kanji) for s in item.segments]
    if method == "C":
        return [(s.borrow_word.reading, s.borrow_word.surface) for s in item.segments]
    raise ValueError(method)


def _rng(*parts: Any) -> random.Random:
    return random.Random(":".join(str(p) for p in parts))


def _probe(adapter: IMEAdapter, items: Sequence[Tuple[Item, str]], left: str, cfg: RunConfig,
           order_rng: random.Random) -> List[Dict[str, Any]]:
    order = list(items)
    order_rng.shuffle(order)

    def one(pair: Tuple[Item, str]) -> Dict[str, Any]:
        it, role = pair
        try:
            cands = adapter.convert(it.reading, left, cfg.n_best)
            err = None
        except Exception as exc:  # noqa: BLE001
            cands, err = [], f"{type(exc).__name__}: {exc}"[:300]
        return {"item_id": it.id, "role": role, "candidates": list(cands)[: cfg.n_best], "error": err}

    if cfg.workers > 1 and adapter.thread_safe and len(order) > 1:
        with ThreadPoolExecutor(max_workers=cfg.workers) as ex:
            return list(ex.map(one, order))
    return [one(p) for p in order]


def run_session(adapter: IMEAdapter, s: Session, cfg: RunConfig) -> Dict[str, Any]:
    adapter.reset()
    doc: List[str] = []
    stats = {"commits": 0, "commit_failures": 0, "doc_chars": 0}
    records: List[Dict[str, Any]] = []
    probes = [(i, "taught") for i in s.items] + [(i, "decoy") for i in s.decoys]

    def left() -> str:
        return "".join(doc) if adapter.uses_left_context else ""

    def do_commits(pairs: List[Tuple[str, str]]) -> None:
        if adapter.learns_from_commit and pairs:
            stats["commits"] += len(pairs)
            stats["commit_failures"] += adapter.commit_batch(pairs)

    def add_probe(phase: str, cp: int, distance: int, left_ctx: str) -> None:
        for r in _probe(adapter, probes, left_ctx, cfg, _rng(cfg.seed, s.sid, phase, cp)):
            r.update(phase=phase, cp=cp, distance=distance)
            records.append(r)

    add_probe("baseline", 0, 0, "")

    trng = _rng(cfg.seed, s.sid, "teach")
    for rnd in range(1, cfg.rounds + 1):
        order = list(s.items)
        trng.shuffle(order)
        for it in order:
            tpl = TEACH_TEMPLATES[trng.randrange(len(TEACH_TEMPLATES))]
            commits, text = teach_sentence(tpl, word_commits(it, s.method), it.target)
            doc.append(text)
            do_commits(commits)
        if rnd < cfg.rounds:
            add_probe(f"acq{rnd}", 0, 0, left())

    stream = DistractorStream(cfg.seed * 7919 + s.group)
    fed = 0
    for cp in sorted(set(cfg.checkpoints)):
        batch: List[Tuple[str, str]] = []
        while fed < cp:
            sent = next(stream)
            text = surface_of(sent)
            doc.append(text)
            fed += len(text)
            batch.extend((r, sf) for r, sf in sent if r)
        do_commits(batch)
        add_probe("retention", cp, fed, left())

    stats["doc_chars"] = sum(len(x) for x in doc)
    return {
        "sid": s.sid, "method": s.method, "group": s.group,
        "item_ids": [i.id for i in s.items], "decoy_ids": [i.id for i in s.decoys],
        "stats": stats, "records": records,
    }


def config_digest(cfg: RunConfig, sessions: Sequence[Session], adapter_name: str) -> str:
    payload = json.dumps({"cfg": cfg.digest_fields(),
                          "sessions": [[s.sid, [i.id for i in s.items], [i.id for i in s.decoys]] for s in sessions],
                          "adapter": adapter_name, "protocol": PROTOCOL_VERSION}, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def run_benchmark(adapter: IMEAdapter, items: Sequence[Item], cfg: RunConfig, out_dir: Optional[Path] = None,
                  resume: bool = False, progress: Optional[Callable[[int, int, str], None]] = None,
                  decoy_pool: Optional[Sequence[Item]] = None) -> Dict[str, Any]:
    sessions = plan_sessions(items, cfg.methods, cfg.session_size, cfg.n_decoys, cfg.seed, decoy_pool)
    digest = config_digest(cfg, sessions, adapter.name)
    sess_dir: Optional[Path] = None
    if out_dir is not None:
        out_dir = Path(out_dir)
        sess_dir = out_dir / "sessions"
        sess_dir.mkdir(parents=True, exist_ok=True)
        meta_path = out_dir / "run_meta.json"
        if meta_path.exists():
            old = json.loads(meta_path.read_text(encoding="utf-8"))
            if old.get("digest") != digest:
                if not resume:
                    for p in sess_dir.glob("*.json"):
                        p.unlink()
                else:
                    raise RuntimeError("--resume: existing results were produced with a different configuration/dataset/adapter")
            elif not resume:
                for p in sess_dir.glob("*.json"):
                    p.unlink()
        meta_path.write_text(json.dumps({"digest": digest, "config": cfg.digest_fields(),
                                         "adapter": adapter.describe(), "n_items": len(items)},
                                        ensure_ascii=False, indent=2), encoding="utf-8")
    results = []
    for n, s in enumerate(sessions, 1):
        path = sess_dir / f"{s.sid}.json" if sess_dir else None
        if path and path.exists():
            results.append(json.loads(path.read_text(encoding="utf-8")))
        else:
            res = run_session(adapter, s, cfg)
            if path:
                path.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
            results.append(res)
        if progress:
            progress(n, len(sessions), s.sid)
    return {"digest": digest, "sessions": results}


def estimate_cost(n_items: int, cfg: RunConfig) -> Dict[str, Any]:
    from math import ceil

    n = cfg.session_size
    d = cfg.n_decoys
    sessions_per_method = ceil(n_items / n)
    per_session_queries = (n + d) * (1 + (cfg.rounds - 1) + len(set(cfg.checkpoints)))
    teach_chars = n * cfg.rounds * 28
    chars = 0
    for cp in set(cfg.checkpoints):
        chars += (n + d) * (teach_chars + cp)
    chars += (n + d) * teach_chars * max(0, cfg.rounds - 1)
    total_sessions = sessions_per_method * len(cfg.methods)
    return {
        "sessions": total_sessions,
        "queries": total_sessions * per_session_queries,
        "context_chars_sent_approx": total_sessions * chars,
        "note": "context chars are Japanese characters of left context only; tokens depend on your model's tokenizer",
    }
