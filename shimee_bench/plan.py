"""Deterministic session planning. Items are packed into kanji-disjoint groups."""

from dataclasses import dataclass
import random
from typing import List, Optional, Sequence

from .schema import Item

METHODS = ("A", "B", "C")


@dataclass
class Session:
    sid: str
    method: str
    group: int
    items: List[Item]  # taught in this session (and probed)
    decoys: List[Item]  # never taught; probed to detect over-recall / prior knowledge


def _pack(bucket: List[Item], session_size: int, rng: random.Random, attempts: int = 2000):
    """Split `bucket` into ceil(N/size) balanced, kanji-disjoint groups (random restarts).
    Falls back to greedy first-fit (possibly ragged) if no balanced packing is found."""
    n_bins = -(-len(bucket) // session_size)
    cap = -(-len(bucket) // n_bins)
    for _ in range(attempts):
        order = list(bucket)
        rng.shuffle(order)
        bins: List[List[Item]] = [[] for _ in range(n_bins)]
        kanji: List[set] = [set() for _ in range(n_bins)]
        ok = True
        for it in order:
            ks = set(it.target)
            fits = [b for b in range(n_bins) if len(bins[b]) < cap and not (ks & kanji[b])]
            if not fits:
                ok = False
                break
            b = min(fits, key=lambda x: len(bins[x]))
            bins[b].append(it)
            kanji[b] |= ks
        if ok:
            return list(zip(bins, kanji))
    bins, kanji = [], []
    for it in bucket:
        ks = set(it.target)
        for b, kb in zip(bins, kanji):
            if len(b) < session_size and not (ks & kb):
                b.append(it)
                kb |= ks
                break
        else:
            bins.append([it])
            kanji.append(set(ks))
    return list(zip(bins, kanji))


def plan_groups(items: Sequence[Item], session_size: int, n_decoys: int, seed: int,
                decoy_pool: Optional[Sequence[Item]] = None):
    """Return [(group_items, decoys)] — independent of the learning method, so that methods
    are compared on identical groups and identical filler.

    Every group (and its decoys) has words of the SAME kanji count. Otherwise a system that
    ignores readings could pick the taught word by length alone (measured: ~2x chance).
    Words inside a group share no kanji, so every probe has exactly one right answer.
    """
    rng = random.Random(seed)
    order = list(items)
    rng.shuffle(order)
    # decoys are never scored, so they may come from the whole dataset (not only the evaluated subset)
    pool_all = sorted(decoy_pool, key=lambda i: i.id) if decoy_pool is not None else order
    out = []
    g = 0
    for n_chars in sorted({i.n_chars for i in order}):
        bucket = [i for i in order if i.n_chars == n_chars]
        packed = _pack(bucket, session_size, rng)
        for b, kb in packed:
            in_group = {i.id for i in b}
            pool = [i for i in pool_all if i.n_chars == n_chars and i.id not in in_group and not (set(i.target) & kb)]
            drng = random.Random(seed * 1_000_003 + g)
            drng.shuffle(pool)
            decoys: List[Item] = []
            dk: set = set()
            for cand in pool:
                if len(decoys) >= n_decoys:
                    break
                if not (set(cand.target) & dk):
                    decoys.append(cand)
                    dk |= set(cand.target)
            out.append((b, decoys))
            g += 1
    return out


def plan_sessions(items: Sequence[Item], methods: Sequence[str], session_size: int = 10,
                  n_decoys: int = 5, seed: int = 1, decoy_pool: Optional[Sequence[Item]] = None) -> List[Session]:
    groups = plan_groups(items, session_size, n_decoys, seed, decoy_pool)
    sessions = []
    for m in methods:
        if m not in METHODS:
            raise ValueError(f"unknown method {m}")
        for g, (b, d) in enumerate(groups):
            sessions.append(Session(sid=f"{m}-{g:03d}", method=m, group=g, items=b, decoys=d))
    return sessions
