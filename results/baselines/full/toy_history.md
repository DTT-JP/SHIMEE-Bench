# SHIMEE-Bench report: toy_history(generalize=False,capacity=20000)

- SHIMEE Score: **27.04** / 100  (95% CI 24.92-29.21, valid run: True)
- dataset: data/shimee_v2.jsonl / subset: full / items: 800 / sessions: 240 / probes: 18000
- config: {'methods': ('A', 'B', 'C'), 'checkpoints': (0, 1000, 5000, 20000), 'rounds': 1, 'session_size': 10, 'n_decoys': 5, 'seed': 1, 'n_best': 5}

## Two axes (like AJIMEE-Bench's two 100-item settings; overall = mean of the axes)

| axis | items | score | 95% CI | method A | method B | method C |
|---|---|---|---|---|---|---|
| common_reading | 400 | 23.96 | 21.62-26.31 | 68.4 | 1.8 | 1.8 |
| rare_reading | 400 | 30.11 | 27.79-32.67 | 78.7 | 4.9 | 6.7 |

## Warnings

- prior_hit_rate >= 2%: the system already knows some items; score is inflated by prior knowledge

## Controls (read these before trusting the score)

| control | value | n | 95% CI |
|---|---|---|---|
| prior_hit_rate | 0.045 | 2400 | 0.037-0.054 |
| decoy_prior_hit_rate | 0.042 | 4800 | 0.036-0.048 |
| leak_rate | 0.000 | 4800 | 0.000-0.001 |
| error_rate | 0.000 | 18000 | -0.000-0.000 |
| commit_failure_rate | 0.000 | 2484901 | 0.000-0.000 |
| chance_level (reading-agnostic guesser) | 0.100 | | |

## Retention: acc@1 by method and distance (characters of unrelated text typed since teaching)

| method | 0 | 1000 | 5000 | 20000 | mean |
|---|---|---|---|---|---|
| A | 0.755 | 0.729 | 0.729 | 0.729 | 0.735 |
| B | 0.033 | 0.034 | 0.034 | 0.034 | 0.033 |
| C | 0.045 | 0.041 | 0.041 | 0.041 | 0.042 |

## acc@5 / CER (top-1) by method and distance

| method | 0 | 1000 | 5000 | 20000 |
|---|---|---|---|---|
| A | 0.755 / 0.130 | 0.729 / 0.151 | 0.729 / 0.151 | 0.729 / 0.151 |
| B | 0.033 / 0.895 | 0.034 / 0.898 | 0.034 / 0.898 | 0.034 / 0.898 |
| C | 0.045 / 0.859 | 0.041 / 0.873 | 0.041 / 0.873 | 0.041 / 0.873 |

## Breakdown (mean acc@1 over all checkpoints)

- by tier: common_reading=0.240 (n=4800), rare_reading=0.301 (n=4800)
- by kanji count: 2=0.349 (n=3600), 3=0.277 (n=2400), 4=0.214 (n=1800), 5=0.187 (n=1200), 6=0.107 (n=600)
- method C by strictness: strict=0.068 (n=952), non_strict=0.031 (n=2248)
