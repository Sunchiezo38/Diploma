# selfmade_transition_v6_report

**Дата:** 2026-03-27 17:16  **Статус:** `READY`  **Elapsed:** 39s

**scipy:** available

## Style assignments

| step | A | B | style | fade_base | fade_used | reason |
|------|---|---|-------|-----------|-----------|--------|
| 1 | 7Б - Молодые вет | slowme - empty.m | **phrase_fade** | 4.0s | 5.0s | default_smooth_score2=1.130 |
| 2 | slowme - empty.m | M4ND4RIN BE4TS P | **filter_fade** | 3.0s | 3.0s | tempo_mismatch_stretch_dev=0.131>0.12 |
| 3 | M4ND4RIN BE4TS P | Lee Tonya - Тебе | **phrase_fade** | 4.0s | 5.0s | constrained_eff_pre=1.0s_cursor_clamped |
| 4 | Lee Tonya - Тебе | Meimuna - Voyage | **phrase_fade** | 4.0s | 5.0s | constrained_eff_pre=0.0s_cursor_clamped |
| 5 | Meimuna - Voyage | KXLLSWXTCH - WAS | **filter_fade** | 3.0s | 3.0s | tempo_mismatch_stretch_dev=0.138>0.12 |
| 6 | KXLLSWXTCH - WAS | alt-J - Intro.mp | **bass_swap** | 3.0s | 5.0s | same_key(dist=0)_energy_jump=0.182>0.10 |
| 7 | alt-J - Intro.mp | JJ - My Life.mp3 | **phrase_fade** | 6.0s | 7.0s | constrained_eff_pre=1.0s_cursor_clamped |

## Status

| key | value |
|-----|-------|
| bundle | OK (60/60) |
| anchor | OK: [chill] 7Б - Молодые ветра.mp3 |
| route | OK (7 transitions, mode=smooth) |
| dwell | OK (5/6 pass) |
| csv | OK |
| wav | OK (41.4 MB, ~246s) |
| continuity | PASS |
| dwell_checks | OK (5/6 pass, 1 unavoidable) |
| seam_fix | OK (10 OLA stitches) |
| styles | OK {'phrase_fade': 4, 'filter_fade': 2, 'bass_swap': 1} |

## Tracks

1. `7Б - Молодые ветра.mp3`
2. `slowme - empty.mp3`
3. `M4ND4RIN BE4TS PRODUCTION - Поговори с тишиной.mp3`
4. `Lee Tonya - Тебе.mp3`
5. `Meimuna - Voyage Voyage.mp3`
6. `KXLLSWXTCH - WASTE.mp3`
7. `alt-J - Intro.mp3`
8. `JJ - My Life.mp3`

## Style notes

- **phrase_fade**: cosine S-curve (Hann) crossfade — softer, more musical entry/exit than linear
- **filter_fade**: B enters as highs-only (HPF@1500Hz), sweeps to full spectrum during fade
- **bass_swap**: B mids/highs enter first (equal-power), A bass stays until fade midpoint, then swaps
- **single_phrase_blend**: same S-curve as phrase_fade but +2s longer — most musical/slowest transition