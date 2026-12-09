# SHIMEE-Bench report: shortcut_cheat

- SHIMEE Score: **10.00** / 100  (95% CI 9.96-10.05, valid run: True)
- dataset: data/shimee_v2.jsonl / subset: full / items: 800 / sessions: 240 / probes: 18000
- config: {'methods': ('A', 'B', 'C'), 'checkpoints': (0, 1000, 5000, 20000), 'rounds': 1, 'session_size': 10, 'n_decoys': 5, 'seed': 1, 'n_best': 5}

## Two axes (like AJIMEE-Bench's two 100-item settings; overall = mean of the axes)

| axis | items | score | 95% CI | method A | method B | method C |
|---|---|---|---|---|---|---|
| common_reading | 400 | 10.00 | 8.85-11.17 | 10.5 | 11.2 | 8.2 |
| rare_reading | 400 | 10.00 | 8.86-11.2 | 9.5 | 8.8 | 11.8 |

## Warnings

- leak_rate >= 10%: the system outputs taught words for unrelated readings (over-recall); accuracy is not evidence of reading-aware learning

## Controls (read these before trusting the score)

| control | value | n | 95% CI |
|---|---|---|---|
| prior_hit_rate | 0.000 | 2400 | 0.000-0.002 |
| decoy_prior_hit_rate | 0.000 | 4800 | 0.000-0.001 |
| leak_rate | 1.000 | 4800 | 0.999-1.000 |
| error_rate | 0.000 | 18000 | -0.000-0.000 |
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

- by tier: common_reading=0.100 (n=4800), rare_reading=0.100 (n=4800)
- by kanji count: 2=0.100 (n=3600), 3=0.100 (n=2400), 4=0.100 (n=1800), 5=0.100 (n=1200), 6=0.100 (n=600)
- method C by strictness: strict=0.101 (n=952), non_strict=0.100 (n=2248)
