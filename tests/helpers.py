from pathlib import Path

from shimee_bench.schema import load_dataset, select_subset

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data" / "shimee_v2.jsonl"


def core(n=None):
    items = select_subset(load_dataset(DATASET), "core")
    return items[:n] if n else items
