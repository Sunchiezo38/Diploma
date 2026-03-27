# selfmade_transition_v4_report

**Дата:** 2026-03-27 16:25  **Статус:** `READY`  **Elapsed:** 37s

## Dwell fix summary

| Трек | raw_dwell | body_v3 | body_v4 | bridge_only | reason |
|------|-----------|---------|---------|-------------|--------|
| slowme - empty.mp3 | 64.9s | 51.7s | 51.7s | False | ok_with_defaults |
| M4ND4RIN BE4TS PRODUCTIO | 10.0s | 0.0s | 5.4s | False | adjusted_post=2.0s_pre_next=1.0s_body=5. |
| Lee Tonya - Тебе.mp3 | 2.0s | 0.0s | 0.0s | True | unavoidable_bridge_raw_dwell=2.04s |
| Meimuna - Voyage Voyage. | 52.5s | 41.2s | 41.2s | False | ok_with_defaults |
| KXLLSWXTCH - WASTE.mp3 | 23.6s | 13.4s | 13.4s | False | ok_with_defaults |
| alt-J - Intro.mp3 | 8.3s | 0.0s | 5.1s | False | adjusted_post=2.0s_pre_next=1.0s_body=5. |

## Статус

| Шаг | Статус |
|-----|--------|
| bundle | OK (60/60, self_made only, cache reused) |
| anchor | OK: [chill] 7Б - Молодые ветра.mp3 |
| route | OK (7 transitions, mode=smooth) |
| dwell | OK (5/6 pass, 1 unavoidable) |
| csv | OK |
| wav | OK (41.1 MB, ~244s) |
| continuity | PASS |
| dwell_checks | OK (5/6 pass, 1 unavoidable) |

## Route

| Переходов | 7 |  route_mode | smooth |

### Треки

1. `7Б - Молодые ветра.mp3`
2. `slowme - empty.mp3`
3. `M4ND4RIN BE4TS PRODUCTION - Поговори с тишиной.mp3`
4. `Lee Tonya - Тебе.mp3`
5. `Meimuna - Voyage Voyage.mp3`
6. `KXLLSWXTCH - WASTE.mp3`
7. `alt-J - Intro.mp3`
8. `JJ - My Life.mp3`

## Transition diagnostics

| # | A | B | old | new | eff_pre | post_used | reason |
|---|---|---|-----|-----|---------|-----------|--------|
| 1 | 7Б - Молодые вет | slowme - empty.m | micro_xfade/1.0s | short_xfade/4.0s | 6.0s | 6.0s | default_smooth |
| 2 | slowme - empty.m | M4ND4RIN BE4TS P | micro_xfade/1.0s | micro_xfade/3.0s | 6.0s | 2.0s | tempo_mismatch_12pct |
| 3 | M4ND4RIN BE4TS P | Lee Tonya - Тебе | micro_xfade/1.0s | short_xfade/4.0s | 1.0s | 6.0s | default_smooth |
| 4 | Lee Tonya - Тебе | Meimuna - Voyage | short_xfade/4.2s | short_xfade/4.0s | 0.0s | 6.0s | default_smooth |
| 5 | Meimuna - Voyage | KXLLSWXTCH - WAS | micro_xfade/1.0s | micro_xfade/3.0s | 6.0s | 6.0s | tempo_mismatch_12pct |
| 6 | KXLLSWXTCH - WAS | alt-J - Intro.mp | cut/0.2s | micro_xfade/3.0s | 6.0s | 2.0s | tempo_mismatch_12pct |
| 7 | alt-J - Intro.mp | JJ - My Life.mp3 | short_xfade/4.2s | long_xfade/6.0s | 1.0s | 6.0s | high_score_smooth |