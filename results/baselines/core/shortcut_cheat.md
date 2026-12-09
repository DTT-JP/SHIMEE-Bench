# SHIMEE-Bench report: shortcut_cheat

- SHIMEE Score: **10.00** / 100  (95% CI 9.77-10.17, valid run: True)
- dataset: data/shimee_v2.jsonl / subset: core / items: 200 / sessions: 60 / probes: 4500
- config: {'methods': ('A', 'B', 'C'), 'checkpoints': (0, 1000, 5000, 20000), 'rounds': 1, 'session_size': 10, 'n_decoys': 5, 'seed': 1, 'n_best': 5}

## Two axes (like AJIMEE-Bench's two 100-item settings; overall = mean of the axes)

| axis | items | score | 95% CI | method A | method B | method C |
|---|---|---|---|---|---|---|
| common_reading | 100 | 9.67 | 6.94-12.21 | 10.0 | 9.0 | 10.0 |
| rare_reading | 100 | 10.33 | 7.62-12.96 | 10.0 | 11.0 | 10.0 |

## Warnings

- leak_rate >= 10%: the system outputs taught words for unrelated readings (over-recall); accuracy is not evidence of reading-aware learning

## Controls (read these before trusting the score)

| control | value | n | 95% CI |
|---|---|---|---|
| prior_hit_rate | 0.000 | 600 | 0.000-0.006 |
| decoy_prior_hit_rate | 0.000 | 1200 | 0.000-0.003 |
| leak_rate | 1.000 | 1200 | 0.997-1.000 |
| error_rate | 0.000 | 4500 | -0.000-0.001 |
| chance_level (reading-agnostic guesser) | 0.100 | | |

## Retention: acc@1 by method and distance (characters of unrelated text typed since teaching)

| method | 0 | 1000 | 5000 | 20000 | mean |
|---|---|---|---|---|---|
| A | 0.100 | 0.100 | 0.100 | 0.100 | 0.100 |
| B | 0.100 | 0.100 | 0.100 | 0.100 | 0.100 |
| C | 0.100 | 0.100 | 0.100 | 0.100 | 0.100 |

## acc@5 / CER (top-1) by method and distance

| method | 0 | 1000 | 5000 | 20000 |
|---|---|---|---|---|
| A | 0.500 / 0.900 | 0.500 / 0.900 | 0.500 / 0.900 | 0.500 / 0.900 |
| B | 0.500 / 0.900 | 0.500 / 0.900 | 0.500 / 0.900 | 0.500 / 0.900 |
| C | 0.500 / 0.900 | 0.500 / 0.900 | 0.500 / 0.900 | 0.500 / 0.900 |

## Breakdown (mean acc@1 over all checkpoints)

- by tier: common_reading=0.097 (n=1200), rare_reading=0.103 (n=1200)
- by kanji count: 2=0.100 (n=960), 3=0.100 (n=720), 4=0.100 (n=360), 5=0.100 (n=240), 6=0.100 (n=120)
- method C by strictness: strict=0.138 (n=232), non_strict=0.085 (n=568)
