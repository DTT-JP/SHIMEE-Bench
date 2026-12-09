"""
Metrics and report construction.

Headline  : SHIMEE Score = 100 x mean over (methods run) x (retention checkpoints) of acc@1,
            acc@1 = fraction of taught words whose TOP candidate equals the target exactly.
Diagnostics (always reported; they decide whether the headline is trustworthy):
  prior_hit_rate  top-1 == target BEFORE any teaching (the system already "knows" the item)
  leak_rate       top-1 for a never-taught decoy equals some word that WAS taught (over-recall)
  confusion_rate  top-1 for a taught word equals a *different* taught word
  chance_level    1 / words-per-session: what a reading-agnostic guesser would get
  error_rate      fraction of probes where the adapter raised/timed out (run invalid if > 1%)
Also: acc@5, character error rate (CER) of top-1 and best-of-5, Wilson 95% intervals.
"""

from collections import defaultdict
import math
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from .schema import Item


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def cer(candidate: str, target: str) -> float:
    return min(1.0, levenshtein(candidate, target) / max(1, len(target)))


def wilson(k: int, n: int, z: float = 1.96) -> Tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def _rate(k: int, n: int) -> Dict[str, Any]:
    lo, hi = wilson(k, n)
    return {"value": (k / n if n else 0.0), "k": k, "n": n, "ci95": [round(lo, 4), round(hi, 4)]}


def _mean(xs: Sequence[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _bootstrap_headline(flat: List[Dict[str, Any]], methods: Sequence[str], cps: Sequence[int],
                        n_boot: int = 1000, seed: int = 0, tiers: Sequence[str] = ()) -> List[float]:
    """Cluster bootstrap over session groups (words in one group share a document, so they are
    not independent). Returns the 95% interval of the headline score."""
    import random

    # cell[(group, method, cp, tier)] = [hits, n]; the score of a draw is the mean over tiers
    # of the mean over methods of the mean over checkpoints of acc@1
    cell: Dict[Tuple[int, str, int, str], List[int]] = defaultdict(lambda: [0, 0])
    groups = set()
    use = tuple(tiers) or tuple(sorted({r["item"].tier for r in flat}))
    for r in flat:
        if r["phase"] != "retention" or r["role"] != "taught" or r["item"].tier not in use:
            continue
        g = int(r["sid"].split("-")[1])
        groups.add(g)
        c = cell[(g, r["method"], r["cp"], r["item"].tier)]
        c[0] += r["top"] == r["item"].target
        c[1] += 1
    gl = sorted(groups)
    if not gl or not methods or not cps:
        return [0.0, 0.0]
    rng = random.Random(seed)
    vals = []
    for _ in range(n_boot):
        draw = [gl[rng.randrange(len(gl))] for _ in gl]
        per_t = []
        for t in use:
            per_m = []
            for m in methods:
                per_c = []
                for c in cps:
                    k = sum(cell[(g, m, c, t)][0] for g in draw)
                    n = sum(cell[(g, m, c, t)][1] for g in draw)
                    per_c.append(k / n if n else 0.0)
                per_m.append(sum(per_c) / len(per_c))
            per_t.append(sum(per_m) / len(per_m))
        vals.append(100.0 * sum(per_t) / len(per_t))
    vals.sort()
    return [round(vals[int(0.025 * n_boot)], 2), round(vals[int(0.975 * n_boot) - 1], 2)]


def build_report(run: Dict[str, Any], items: Sequence[Item], cfg: Dict[str, Any], adapter_info: Dict[str, Any],
                 meta: Dict[str, Any], lookup_items: Optional[Sequence[Item]] = None) -> Dict[str, Any]:
    """`items` = the evaluated subset; `lookup_items` = whole dataset (decoys may lie outside the subset)."""
    by_id = {i.id: i for i in (lookup_items if lookup_items is not None else items)}
    by_id.update({i.id: i for i in items})
    sessions = run["sessions"]
    methods = sorted({s["method"] for s in sessions})
    cps = sorted({r["cp"] for s in sessions for r in s["records"] if r["phase"] == "retention"})

    # flat view with per-session taught surfaces
    flat: List[Dict[str, Any]] = []
    for s in sessions:
        taught = {by_id[i].target for i in s["item_ids"]}
        for r in s["records"]:
            it = by_id[r["item_id"]]
            top = r["candidates"][0] if r["candidates"] else ""
            flat.append({**r, "method": s["method"], "sid": s["sid"], "item": it, "top": top, "taught_set": taught})

    total_probes = len(flat)
    errors = sum(1 for r in flat if r["error"])
    commits = sum(s["stats"]["commits"] for s in sessions)
    commit_fail = sum(s["stats"]["commit_failures"] for s in sessions)

    def taught_ret(m: str, c: int) -> List[Dict[str, Any]]:
        return [r for r in flat if r["method"] == m and r["phase"] == "retention" and r["cp"] == c and r["role"] == "taught"]

    def hit(r: Dict[str, Any]) -> bool:
        return r["top"] == r["item"].target

    def hit5(r: Dict[str, Any]) -> bool:
        return r["item"].target in r["candidates"]

    per_method: Dict[str, Any] = {}
    for m in methods:
        curve = {}
        for c in cps:
            rows = taught_ret(m, c)
            curve[str(c)] = {
                "acc@1": _rate(sum(hit(r) for r in rows), len(rows)),
                "acc@5": _rate(sum(hit5(r) for r in rows), len(rows)),
                "cer_top1": round(_mean([cer(r["top"], r["item"].target) if r["candidates"] else 1.0 for r in rows]), 4),
                "cer_best5": round(_mean([min([cer(x, r["item"].target) for x in r["candidates"]] or [1.0]) for r in rows]), 4),
                "confusion_rate": _rate(sum(1 for r in rows if not hit(r) and r["top"] in r["taught_set"]), len(rows)),
            }
        acq = {}
        for ph in sorted({r["phase"] for r in flat if r["phase"].startswith("acq")}):
            rows = [r for r in flat if r["method"] == m and r["phase"] == ph and r["role"] == "taught"]
            acq[ph] = _rate(sum(hit(r) for r in rows), len(rows))
        if cps and cfg.get("rounds", 1) > 1:
            rows = taught_ret(m, 0) if 0 in cps else []
            if rows:
                acq[f"acq{cfg['rounds']}"] = _rate(sum(hit(r) for r in rows), len(rows))
        per_method[m] = {
            "retention_curve": curve,
            "mean_acc@1": round(_mean([curve[str(c)]["acc@1"]["value"] for c in cps]), 4),
            "acquisition_curve": acq,
        }

    # controls
    base = [r for r in flat if r["phase"] == "baseline" and r["role"] == "taught"]
    ret_decoy = [r for r in flat if r["phase"] == "retention" and r["role"] == "decoy"]
    controls = {
        "prior_hit_rate": _rate(sum(hit(r) for r in base), len(base)),
        "decoy_prior_hit_rate": _rate(sum(1 for r in ret_decoy if hit(r)), len(ret_decoy)),
        "leak_rate": _rate(sum(1 for r in ret_decoy if r["top"] in r["taught_set"]), len(ret_decoy)),
        "chance_level": round(1.0 / max(1.0, _mean([len(s["item_ids"]) for s in sessions])), 4),
        "error_rate": _rate(errors, total_probes),
        "commit_failure_rate": _rate(commit_fail, commits) if commits else None,
    }

    # breakdowns of mean acc@1 over retention checkpoints
    def mean_acc(rows_by_cp: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
        rows = list(rows_by_cp)
        return _rate(sum(hit(r) for r in rows), len(rows))

    ret_all = [r for r in flat if r["phase"] == "retention" and r["role"] == "taught"]
    breakdown: Dict[str, Any] = {"by_tier": {}, "by_length": {}, "by_method_tier": {}, "method_C_by_strictness": {}}
    for t in sorted({r["item"].tier for r in ret_all}):
        breakdown["by_tier"][t] = mean_acc(r for r in ret_all if r["item"].tier == t)
    for n in sorted({r["item"].n_chars for r in ret_all}):
        breakdown["by_length"][str(n)] = mean_acc(r for r in ret_all if r["item"].n_chars == n)
    for m in methods:
        for t in sorted({r["item"].tier for r in ret_all}):
            breakdown["by_method_tier"][f"{m}/{t}"] = mean_acc(
                r for r in ret_all if r["method"] == m and r["item"].tier == t)
    if "C" in methods:
        for strict in (True, False):
            breakdown["method_C_by_strictness"]["strict" if strict else "non_strict"] = mean_acc(
                r for r in ret_all if r["method"] == "C" and r["item"].c_strict == strict)

    # the two evaluation axes (one per reading tier, 100 items each in the core set)
    tiers_present = sorted({r["item"].tier for r in ret_all})
    axes: Dict[str, Any] = {}
    for t in tiers_present:
        by_m = {}
        for m in methods:
            per_cp = []
            for c in cps:
                rows = [r for r in taught_ret(m, c) if r["item"].tier == t]
                per_cp.append(_mean([1.0 if hit(r) else 0.0 for r in rows]))
            by_m[m] = round(_mean(per_cp), 4)
        axes[t] = {
            "score": round(100.0 * _mean(list(by_m.values())), 2),
            "ci95": _bootstrap_headline(flat, methods, cps, tiers=(t,)),
            "n_items": len({r["item_id"] for r in ret_all if r["item"].tier == t}),
            "by_method": by_m,
        }
    score = _mean([a["score"] for a in axes.values()]) if axes else 0.0
    warnings: List[str] = []
    if controls["prior_hit_rate"]["value"] >= 0.02:
        warnings.append("prior_hit_rate >= 2%: the system already knows some items; score is inflated by prior knowledge")
    if controls["leak_rate"]["value"] >= 0.10:
        warnings.append("leak_rate >= 10%: the system outputs taught words for unrelated readings (over-recall); "
                        "accuracy is not evidence of reading-aware learning")
    if controls["error_rate"]["value"] > 0.01:
        warnings.append("error_rate > 1%: INVALID RUN (adapter errors/timeouts); fix and re-run")
    if controls["commit_failure_rate"] and controls["commit_failure_rate"]["value"] > 0.05:
        warnings.append("commit_failure_rate > 5%: the wrapper could not perform many of the user's selections")
    n_taught = len(ret_all)
    return {
        "benchmark": "SHIMEE-Bench", "protocol_version": meta.get("protocol_version"), "dataset": meta.get("dataset"),
        "subset": meta.get("subset"), "config": cfg, "adapter": adapter_info,
        "shimee_score": round(score, 2),
        "axes": axes,
        "shimee_score_ci95": _bootstrap_headline(flat, methods, cps),
        "valid": not any(w.startswith("error_rate") for w in warnings),
        "warnings": warnings, "controls": controls, "by_method": per_method, "breakdown": breakdown,
        "counts": {"sessions": len(sessions), "probes": total_probes, "items": len(items)},
    }


def render_markdown(rep: Dict[str, Any]) -> str:
    a = rep["adapter"]
    out = [f"# SHIMEE-Bench report: {a.get('name')}", "",
           f"- SHIMEE Score: **{rep['shimee_score']:.2f}** / 100  (95% CI {rep['shimee_score_ci95'][0]}-{rep['shimee_score_ci95'][1]}, "
           f"valid run: {rep['valid']})",
           f"- dataset: {rep['dataset']} / subset: {rep['subset']} / items: {rep['counts']['items']} / "
           f"sessions: {rep['counts']['sessions']} / probes: {rep['counts']['probes']}",
           f"- config: {rep['config']}", ""]
    if rep.get("axes"):
        out += ["## Two axes (like AJIMEE-Bench's two 100-item settings; overall = mean of the axes)", "",
                "| axis | items | score | 95% CI | " + " | ".join(f"method {m}" for m in next(iter(rep["axes"].values()))["by_method"]) + " |",
                "|---|---|---|---|" + "---|" * len(next(iter(rep["axes"].values()))["by_method"])]
        for t, ax in rep["axes"].items():
            cells = " | ".join(f"{100 * v:.1f}" for v in ax["by_method"].values())
            out.append(f"| {t} | {ax['n_items']} | {ax['score']:.2f} | {ax['ci95'][0]}-{ax['ci95'][1]} | {cells} |")
        out.append("")
    if rep["warnings"]:
        out += ["## Warnings", ""] + [f"- {w}" for w in rep["warnings"]] + [""]
    c = rep["controls"]
    out += ["## Controls (read these before trusting the score)", "",
            "| control | value | n | 95% CI |", "|---|---|---|---|"]
    for k in ("prior_hit_rate", "decoy_prior_hit_rate", "leak_rate", "error_rate"):
        v = c[k]
        out.append(f"| {k} | {v['value']:.3f} | {v['n']} | {v['ci95'][0]:.3f}-{v['ci95'][1]:.3f} |")
    if c["commit_failure_rate"]:
        v = c["commit_failure_rate"]
        out.append(f"| commit_failure_rate | {v['value']:.3f} | {v['n']} | {v['ci95'][0]:.3f}-{v['ci95'][1]:.3f} |")
    out += [f"| chance_level (reading-agnostic guesser) | {c['chance_level']:.3f} | | |", ""]
    cps = sorted({int(k) for m in rep["by_method"].values() for k in m["retention_curve"]})
    out += ["## Retention: acc@1 by method and distance (characters of unrelated text typed since teaching)", "",
            "| method | " + " | ".join(str(x) for x in cps) + " | mean |", "|---|" + "---|" * (len(cps) + 1)]
    for m, d in rep["by_method"].items():
        cells = [f"{d['retention_curve'][str(x)]['acc@1']['value']:.3f}" for x in cps]
        out.append(f"| {m} | " + " | ".join(cells) + f" | {d['mean_acc@1']:.3f} |")
    out += ["", "## acc@5 / CER (top-1) by method and distance", "",
            "| method | " + " | ".join(str(x) for x in cps) + " |", "|---|" + "---|" * len(cps)]
    for m, d in rep["by_method"].items():
        cells = [f"{d['retention_curve'][str(x)]['acc@5']['value']:.3f} / {d['retention_curve'][str(x)]['cer_top1']:.3f}" for x in cps]
        out.append(f"| {m} | " + " | ".join(cells) + " |")
    if any(d["acquisition_curve"] for d in rep["by_method"].values()):
        out += ["", "## Acquisition: acc@1 right after each teaching round", ""]
        for m, d in rep["by_method"].items():
            out.append(f"- {m}: " + ", ".join(f"{k}={v['value']:.3f}" for k, v in d["acquisition_curve"].items()))
    out += ["", "## Breakdown (mean acc@1 over all checkpoints)", ""]
    for key, title in (("by_tier", "tier"), ("by_length", "kanji count")):
        out.append(f"- by {title}: " + ", ".join(f"{k}={v['value']:.3f} (n={v['n']})" for k, v in rep["breakdown"][key].items()))
    if rep["breakdown"].get("method_C_by_strictness"):
        out.append("- method C by strictness: " + ", ".join(
            f"{k}={v['value']:.3f} (n={v['n']})" for k, v in rep["breakdown"]["method_C_by_strictness"].items()))
    return "\n".join(out) + "\n"
