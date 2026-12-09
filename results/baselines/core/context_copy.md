# SHIMEE-Bench report: context_copy(max_context_chars=None)

- SHIMEE Score: **100.00** / 100  (95% CI 100.0-100.0, valid run: True)
- dataset: data/shimee_v2.jsonl / subset: core / items: 200 / sessions: 60 / probes: 4500
- config: {'methods': ('A', 'B', 'C'), 'checkpoints': (0, 1000, 5000, 20000), 'rounds': 1, 'session_size': 10, 'n_decoys': 5, 'seed': 1, 'n_best': 5}

## Two axes (like AJIMEE-Bench's two 100-item settings; overall = mean of the axes)

| axis | items | score | 95% CI | method A | method B | method C |
|---|---|---|---|---|---|---|
| common_reading | 100 | 100.00 | 100.0-100.0 | 100.0 | 100.0 | 100.0 |
| rare_reading | 100 | 100.00 | 100.0-100.0 | 100.0 | 100.0 | 100.0 |

## Controls (read these before trusting the score)

| control | value | n | 95% CI |
|---|---|---|---|
| prior_hit_rate | 0.000 | 600 | 0.000-0.006 |
| decoy_prior_hit_rate | 0.000 | 1200 | 0.000-0.003 |
| leak_rate | 0.000 | 1200 | 0.000-0.003 |
| error_rate | 0.000 | 4500 | -0.000-0.001 |
| chance_level (reading-agnostic guesser) | 0.100 | | |

## Retention: acc@1 by method and distance (characters of unrelated text typed since teaching)

| method | 0 | 1000 | 5000 | 20000 | mean |
|---|---|---|---|---|---|
| A | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| B | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| C | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |

## acc@5 / CER (top-1) by method and distance

| method | 0 | 1000 | 5000 | 20000 |
|---|---|---|---|---|
| A | 1.000 / 0.000 | 1.000 / 0.000 | 1.000 / 0.000 | 1.000 / 0.000 |
| B | 1.000 / 0.000 | 1.000 / 0.000 | 1.000 / 0.000 | 1.000 / 0.000 |
| C | 1.000 / 0.000 | 1.000 / 0.000 | 1.000 / 0.000 | 1.000 / 0.000 |

## Breakdown (mean acc@1 over all checkpoints)

- by tier: common_reading=1.000 (n=1200), rare_reading=1.000 (n=1200)
- by kanji count: 2=1.000 (n=960), 3=1.000 (n=720), 4=1.000 (n=360), 5=1.000 (n=240), 6=1.000 (n=120)
- method C by strictness: strict=1.000 (n=232), non_strict=1.000 (n=568)
