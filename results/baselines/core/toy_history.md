# SHIMEE-Bench report: toy_history(generalize=False,capacity=20000)

- SHIMEE Score: **28.58** / 100  (95% CI 23.29-33.72, valid run: True)
- dataset: data/shimee_v2.jsonl / subset: core / items: 200 / sessions: 60 / probes: 4500
- config: {'methods': ('A', 'B', 'C'), 'checkpoints': (0, 1000, 5000, 20000), 'rounds': 1, 'session_size': 10, 'n_decoys': 5, 'seed': 1, 'n_best': 5}

## Two axes (like AJIMEE-Bench's two 100-item settings; overall = mean of the axes)

| axis | items | score | 95% CI | method A | method B | method C |
|---|---|---|---|---|---|---|
| common_reading | 100 | 24.33 | 19.86-29.35 | 67.0 | 3.0 | 3.0 |
| rare_reading | 100 | 32.83 | 26.36-38.83 | 82.0 | 7.0 | 9.5 |

## Warnings

- prior_hit_rate >= 2%: the system already knows some items; score is inflated by prior knowledge

## Controls (read these before trusting the score)

| control | value | n | 95% CI |
|---|---|---|---|
| prior_hit_rate | 0.070 | 600 | 0.052-0.093 |
| decoy_prior_hit_rate | 0.007 | 1200 | 0.003-0.013 |
| leak_rate | 0.000 | 1200 | 0.000-0.003 |
| error_rate | 0.000 | 4500 | -0.000-0.001 |
| commit_failure_rate | 0.000 | 621084 | 0.000-0.000 |
| chance_level (reading-agnostic guesser) | 0.100 | | |

## Retention: acc@1 by method and distance (characters of unrelated text typed since teaching)

| method | 0 | 1000 | 5000 | 20000 | mean |
|---|---|---|---|---|---|
| A | 0.760 | 0.740 | 0.740 | 0.740 | 0.745 |
| B | 0.050 | 0.050 | 0.050 | 0.050 | 0.050 |
| C | 0.070 | 0.060 | 0.060 | 0.060 | 0.062 |

## acc@5 / CER (top-1) by method and distance

| method | 0 | 1000 | 5000 | 20000 |
|---|---|---|---|---|
| A | 0.760 / 0.117 | 0.740 / 0.131 | 0.740 / 0.131 | 0.740 / 0.131 |
| B | 0.050 / 0.881 | 0.050 / 0.884 | 0.050 / 0.884 | 0.050 / 0.884 |
| C | 0.070 / 0.837 | 0.060 / 0.851 | 0.060 / 0.851 | 0.060 / 0.851 |

## Breakdown (mean acc@1 over all checkpoints)

- by tier: common_reading=0.243 (n=1200), rare_reading=0.328 (n=1200)
- by kanji count: 2=0.385 (n=960), 3=0.281 (n=720), 4=0.214 (n=360), 5=0.133 (n=240), 6=0.042 (n=120)
- method C by strictness: strict=0.069 (n=232), non_strict=0.060 (n=568)
