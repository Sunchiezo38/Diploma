# selfmade_transition_v5_report

**Дата:** 2026-03-27 16:46  **Статус:** `READY`  **Elapsed:** 38s

## Seam fix (v5 vs v4)

| Seam | v4 artifact | v5 fix |
|------|------------|--------|
| trans_b -> body start | 20ms gap + 25ms linear fade-in from 0 | 10ms OLA stitch |
| body end -> trans_a | 20ms gap + 25ms linear fade-out to 0   | 10ms OLA stitch |

## Seam interventions

| step | type | track | orig_pos | risk |
|------|------|-------|----------|------|
| 1 | trans_b_to_body | slowme - empty.mp3 | 25.326s | medium |
| 1 | body_to_trans_a | slowme - empty.mp3 | 74.846s | medium |
| 2 | trans_b_to_body | M4ND4RIN BE4TS PRODUCT | 50.188s | high |
| 2 | body_to_trans_a | M4ND4RIN BE4TS PRODUCT | 54.923s | medium |
| 4 | trans_b_to_body | Meimuna - Voyage Voyag | 33.942s | medium |
| 4 | body_to_trans_a | Meimuna - Voyage Voyag | 71.753s | medium |
| 5 | trans_b_to_body | KXLLSWXTCH - WASTE.mp3 | 51.78s | medium |
| 5 | body_to_trans_a | KXLLSWXTCH - WASTE.mp3 | 62.918s | medium |
| 6 | trans_b_to_body | alt-J - Intro.mp3 | 44.431s | high |
| 6 | body_to_trans_a | alt-J - Intro.mp3 | 48.267s | medium |

## Dwell summary

| track | raw_dwell | body_sec | bridge_only | pass |
|-------|-----------|----------|-------------|------|
| slowme - empty.mp3 | 64.9s | 51.7s | False | True |
| M4ND4RIN BE4TS PRODUCT | 10.0s | 5.4s | False | True |
| Lee Tonya - Тебе.mp3 | 2.0s | 0.0s | True | False |
| Meimuna - Voyage Voyag | 52.5s | 41.2s | False | True |
| KXLLSWXTCH - WASTE.mp3 | 23.6s | 13.4s | False | True |
| alt-J - Intro.mp3 | 8.3s | 5.1s | False | True |

## Status

| step | value |
|------|-------|
| bundle | OK (60/60, self_made only, cache reused) |
| anchor | OK: [chill] 7Б - Молодые ветра.mp3 |
| route | OK (7 transitions, mode=smooth) |
| dwell | OK (5/6 pass, 1 unavoidable) |
| csv | OK |
| wav | OK (41.1 MB, ~244s) |
| continuity | PASS |
| dwell_checks | OK (5/6 pass, 1 unavoidable) |
| seam_fix | OK (10 OLA stitches, 2 high-risk) |

## Tracks

1. `7Б - Молодые ветра.mp3`
2. `slowme - empty.mp3`
3. `M4ND4RIN BE4TS PRODUCTION - Поговори с тишиной.mp3`
4. `Lee Tonya - Тебе.mp3`
5. `Meimuna - Voyage Voyage.mp3`
6. `KXLLSWXTCH - WASTE.mp3`
7. `alt-J - Intro.mp3`
8. `JJ - My Life.mp3`