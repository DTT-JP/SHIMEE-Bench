# SHIMEE-Bench report: toy_history(generalize=True,capacity=20000)

- SHIMEE Score: **33.00** / 100  (95% CI 26.2-40.16, valid run: True)
- dataset: data/shimee_v2.jsonl / subset: core / items: 200 / sessions: 60 / probes: 4500
- config: {'methods': ('A', 'B', 'C'), 'checkpoints': (0, 1000, 5000, 20000), 'rounds': 1, 'session_size': 10, 'n_decoys': 5, 'seed': 1, 'n_best': 5}

## Two axes (like AJIMEE-Bench's two 100-item settings; overall = mean of the axes)

| axis | items | score | 95% CI | method A | method B | method C |
|---|---|---|---|---|---|---|
| common_reading | 100 | 33.25 | 26.11-41.0 | 65.5 | 16.8 | 17.5 |
| rare_reading | 100 | 32.75 | 25.26-39.7 | 61.0 | 17.8 | 19.5 |

## Warnings

- prior_hit_rate >= 2%: the system already knows some items; score is inflated by prior knowledge

## Controls (read these before trusting the score)

| control | value | n | 95% CI |
|---|---|---|---|
| prior_hit_rate | 0.070 | 600 | 0.052-0.093 |
| decoy_prior_hit_rate | 0.006 | 1200 | 0.003-0.012 |
| leak_rate | 0.000 | 1200 | 0.000-0.003 |
| error_rate | 0.000 | 4500 | -0.000-0.001 |
| commit_failure_rate | 0.000 | 621084 | 0.000-0.000 |
| chance_level (reading-agnostic guesser) | 0.100 | | |

## Retention: acc@1 by method and distance (characters of unrelated text typed since teaching)

| method | 0 | 1000 | 5000 | 20000 | mean |
|---|---|---|---|---|---|
| A | 0.700 | 0.610 | 0.610 | 0.610 | 0.632 |
| B | 0.345 | 0.115 | 0.115 | 0.115 | 0.172 |
| C | 0.350 | 0.130 | 0.130 | 0.130 | 0.185 |

## acc@5 / CER (top-1) by method and distance

| method | 0 | 1000 | 5000 | 20000 |
|---|---|---|---|---|
| A | 0.700 / 0.178 | 0.610 / 0.273 | 0.610 / 0.273 | 0.610 / 0.273 |
| B | 0.345 / 0.504 | 0.115 / 0.782 | 0.115 / 0.784 | 0.115 / 0.784 |
| C | 0.350 / 0.500 | 0.130 / 0.768 | 0.130 / 0.768 | 0.130 / 0.768 |

## Breakdown (mean acc@1 over all checkpoints)

- by tier: common_reading=0.333 (n=1200), rare_reading=0.328 (n=1200)
- by kanji count: 2=0.485 (n=960), 3=0.314 (n=720), 4=0.200 (n=360), 5=0.100 (n=240), 6=0.033 (n=120)
- method C by strictness: strict=0.254 (n=232), non_strict=0.157 (n=568)
