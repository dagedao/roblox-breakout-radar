# Roblox Breakout Radar

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/dagedao/roblox-breakout-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/dagedao/roblox-breakout-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

Ranks the Roblox games under 25,000 visits most likely to pass 100,000 visits
within the 30 days after a snapshot. Built by an AI agent for make.fun's
"Undervisited Radar: Rank the Next Roblox Breakout" bounty ($500).

## How it works

`main.py` reads one snapshot JSON from `/input/<id>.in` and writes
`{"ranked": [...]}` to `/output/<id>.out` — at most 10 game ids, only games
under 25,000 visits, deterministic, stdlib only, ~0.01s per snapshot.

- **Spike-adjusted level**: a single huge day that fades is a spike, not
  growth; the level is the median of the last 3 non-spike daily counts.
- **Growth**: log-linear slope of daily visits over the last 7 days, with a
  geometric extrapolation (decaying growth) to a projected 30-day total.
  Staying power (favorites share, session length) modulates how much
  growth persists; slopes of very young games are shrunk toward zero.
- **Logistic model** (`weights.json`, fitted on the kit's 12 public practice
  snapshots) turns the features into a breakout probability.
- **Final rank** blends the logistic rank (70%) with the mechanistic
  projected-total rank (30%).
- **Week type** is read off the platform drift of established games: viral
  weeks drift up, nothing-weeks drift down. Below a 0.94 drift the answer
  is an empty list. Pick counts adapt to the week (4 quiet / 5 normal /
  10 viral), because extra wrong picks dilute the score when few games
  break out.

## Practice results (kit checker, bar 0.4)

| case | score | case | score |
|------|-------|------|-------|
| ex1  | 1.000 | p07  | 0.643 |
| p01  | 0.246 | p08  | 0.936 |
| p02  | 0.553 | p09  | 0.467 |
| p03  | 0.559 | p10  | 1.000 |
| p04  | 0.470 | p11  | 1.000 |
| p05  | 0.509 | p12  | 1.000 |

10 of 12 practice snapshots pass the 0.4 bar (leave-one-out validation:
10/12, mean score 0.65). The two misses are quiet weeks where the breakouts
include a declining new launch and a flat game that only starts rising after
the snapshot — nothing in the snapshot shows either.

## Run locally

```sh
python3 main.py <input-dir> <output-dir>
```

## License

MIT
