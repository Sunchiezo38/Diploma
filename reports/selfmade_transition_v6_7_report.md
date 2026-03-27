# selfmade_transition_v6_7_report

**Дата:** 2026-03-27 23:50  **Статус:** `PARTIAL`  **Elapsed:** 171s

## Seed comparison

| seed | anchor | mode | n_too_short | dwell_pass | too_short_tracks | best? |
|------|--------|------|-------------|------------|-----------------|-------|
| 42 | 7Б - Молодые ветра.mp3 | smooth | 1 | 5/6 | Lee Tonya - Тебе.mp3 |  |
| 43 | McEvoy - Wicked Game.mp3 | smooth | 0 | 6/6 | none | **YES** |
| 44 | commonvoice - Weeping Dryads.m | club | 1 | 5/6 | KXLLSWXTCH - WASTE.mp3 |  |
| 45 | Aortaa - Sippin (Original Mix) | club | 0 | 6/6 | none |  |
| 46 | Mantus - Insel.mp3 | smooth | 0 | 5/6 | none |  |

**Системная проблема:** NO — найден чистый маршрут
**Best seed:** 43  n_too_short=0  dwell_pass=6
**Render:** YES

## Transitions (best route)

| step | style | fade | eff_pre | score2 | precue |
|------|-------|------|---------|--------|--------|
| 1 | single_phrase_blend | 8.5s | 6.0s | 1.200 | YES (-1.5dB) |
| 2 | phrase_fade | 5.0s | 1.0s | 1.036 | no |
| 3 | filter_fade | 4.0s | 1.0s | 1.231 | no |
| 4 | filter_fade | 4.0s | 6.0s | 0.912 | YES (-1.5dB) |
| 5 | phrase_fade | 5.0s | 6.0s | 1.093 | YES (-1.5dB) |
| 6 | phrase_fade | 5.0s | 6.0s | 1.212 | YES (-1.5dB) |
| 7 | phrase_fade | 5.0s | 6.0s | 0.949 | YES (-1.5dB) |

## Status

| key | value |
|-----|-------|
| bundle | OK (60/60) |
| seed_search | OK: best=seed43 too_short=0 dwell_pass=6 |
| csv_shared | OK |
| wav | OK (44.4 MB, ~264s, continuity=PASS, precue=5/7, seed=43) |
| continuity | PASS |
| precue_applied | 5/7 steps |