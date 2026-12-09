# SHIMEE-Bench report: toy_history(generalize=True,capacity=20000)

- SHIMEE Score: **31.13** / 100  (95% CI 27.53-35.05, valid run: True)
- dataset: data/shimee_v2.jsonl / subset: full / items: 800 / sessions: 240 / probes: 18000
- config: {'methods': ('A', 'B', 'C'), 'checkpoints': (0, 1000, 5000, 20000), 'rounds': 1, 'session_size': 10, 'n_decoys': 5, 'seed': 1, 'n_best': 5}

## Two axes (like AJIMEE-Bench's two 100-item settings; overall = mean of the axes)

| axis | items | score | 95% CI | method A | method B | method C |
|---|---|---|---|---|---|---|
| common_reading | 400 | 31.88 | 27.96-36.11 | 65.1 | 14.7 | 15.9 |
| rare_reading | 400 | 30.39 | 26.11-34.72 | 56.3 | 17.2 | 17.6 |

## Warnings

- prior_hit_rate >= 2%: the system already knows some items; score is inflated by prior knowledge

## Controls (read these before trusting the score)

| control | value | n | 95% CI |
|---|---|---|---|
| prior_hit_rate | 0.045 | 2400 | 0.037-0.054 |
| decoy_prior_hit_rate | 0.019 | 4800 | 0.015-0.023 |
| leak_rate | 0.000 | 4800 | 0.000-0.001 |
| error_rate | 0.000 | 18000 | -0.000-0.000 |
| commit_failure_rate | 0.000 | 2484901 | 0.000-0.000 |
| chance_level (reading-agnostic guesser) | 0.100 | | |

## Retention: acc@1 by method and distance (characters of unrelated text typed since teaching)

| method | 0 | 1000 | 5000 | 20000 | mean |
|---|---|---|---|---|---|
| A | 0.682 | 0.583 | 0.581 | 0.581 | 0.607 |
| B | 0.296 | 0.115 | 0.114 | 0.114 | 0.160 |
| C | 0.319 | 0.119 | 0.116 | 0.116 | 0.168 |

## acc@5 / CER (top-1) by method and distance

| method | 0 | 1000 | 5000 | 20000 |
|---|---|---|---|---|
| A | 0.682 / 0.193 | 0.583 / 0.285 | 0.581 / 0.286 | 0.581 / 0.286 |
| B | 0.296 / 0.537 | 0.115 / 0.767 | 0.114 / 0.769 | 0.114 / 0.769 |
| C | 0.319 / 0.501 | 0.119 / 0.771 | 0.116 / 0.773 | 0.116 / 0.773 |

## Breakdown (mean acc@1 over all checkpoints)

- by tier: common_reading=0.319 (n=4800), rare_reading=0.304 (n=4800)
- by kanji count: 2=0.482 (n=3600), 3=0.300 (n=2400), 4=0.184 (n=1800), 5=0.151 (n=1200), 6=0.037 (n=600)
- method C by strictness: strict=0.210 (n=952), non_strict=0.149 (n=2248)
