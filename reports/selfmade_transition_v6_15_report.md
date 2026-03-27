# selfmade_transition_v6_15_report

**Дата:** 2026-03-28 01:58  **Elapsed:** 155s
**Seeds:** [43, 45, 49, 54]

## Benchmark results

| seed | anchor | genre | tempo | dwell | too_short | precue | continuity | vocal_dg | avg_score2 | duration |
|------|--------|-------|-------|-------|-----------|--------|------------|----------|------------|----------|
| 43 | McEvoy - Wicked Game.mp3 | chill | 112.3 | 6/6 | 0 | **5/7** | PASS | 1/7 | 1.0906 | 264s |
| 45 | Aortaa - Sippin (Original Mi | chill | 123.0 | 6/6 | 0 | **6/7** | PASS | 0/7 | 1.1224 | 200s |
| 49 | Gruppa Skryptonite - Берегом | chill | 136.0 | 5/6 | 0 | **6/7** | PASS | 4/7 | 1.0819 | 255s |
| 54 | Tommee Profitt - In The End  | chill | 152.0 | 6/6 | 0 | **7/7** | PASS | 4/7 | 1.0925 | 291s |

## Best seed by overall metrics

**Seed 54** — highest precue coverage + dwell pass + zero too_short

- precue: 7/7 (eff_pre >= 2.0s на всех шагах)
- dwell: 6/6
- too_short: 0
- continuity: PASS
- avg_score2: 1.0925

Anchor: Tommee Profitt - In The End (Mellen Gi Remix-Slowed Down).mp3 [chill]  tempo=152.0 BPM

## Status

- seed=43 [OK]: PASS  precue=5/7  dwell=6/6
- seed=45 [OK]: PASS  precue=6/7  dwell=6/6
- seed=49 [OK]: PASS  precue=6/7  dwell=5/6
- seed=54 [OK]: PASS  precue=7/7  dwell=6/6