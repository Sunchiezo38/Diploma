# selfmade_transition_v6_2_report

**Дата:** 2026-03-27 22:44  **Статус:** `READY`  **Elapsed:** 55s

**scipy:** available

## Fix: RuntimeWarning в _phrase_fade_v2

Исправлено: `np.clip(cos, 0, 1) ** a_pow` — больше нет NaN от отрицательной float32 base на t=0/1.

## Pre-cue profiles

| variant | duck_db | ramp_sec | apply_condition |
|---------|---------|----------|-----------------|
| baseline_expressive | 0.0 dB | 0.0s | never |
| precue_subtle | -1.5 dB | 0.5s | eff_pre_ge_2 |
| precue_firm | -3.0 dB | 1.0s | eff_pre_ge_2_score2_ge_1_10 |

## Variant results

| variant | continuity | dwell | seam | n_precue_applied | precue_steps | style_counts |
|---------|-----------|-------|------|------------------|-------------|-------------|
| **baseline_expressive** | PASS | 5/6 | 10 OLA | 0/7 | [] | {'phrase_fade': 3, 'filter_fade': 2, 'bass_swap': 1, 'single_phrase_blend': 1} |
| **precue_subtle** | PASS | 5/6 | 10 OLA | 4/7 | [1, 2, 5, 6] | {'phrase_fade': 3, 'filter_fade': 2, 'bass_swap': 1, 'single_phrase_blend': 1} |
| **precue_firm** | PASS | 5/6 | 10 OLA | 1/7 | [1] | {'phrase_fade': 3, 'filter_fade': 2, 'bass_swap': 1, 'single_phrase_blend': 1} |

## Pre-cue comparison per step

| step | A | B | eff_pre | style | baseline | subtle | firm | note |
|------|---|---|---------|-------|----------|--------|------|------|
| 1 | 7Б - Молод | slowme - e | 6.0s | phrase_fade | no | yes (-1.5dB) | yes (-3.0dB) | ok |
| 2 | slowme - e | M4ND4RIN B | 6.0s | filter_fade | no | yes (-1.5dB) | no | ok |
| 3 | M4ND4RIN B | Lee Tonya  | 1.0s | phrase_fade | no | no | no | cursor-clamped: precue not applied |
| 4 | Lee Tonya  | Meimuna -  | 0.0s | phrase_fade | no | no | no | cursor-clamped: precue not applied |
| 5 | Meimuna -  | KXLLSWXTCH | 6.0s | filter_fade | no | yes (-1.5dB) | no | ok |
| 6 | KXLLSWXTCH | alt-J - In | 6.0s | bass_swap | no | yes (-1.5dB) | no | main candidate: bass_swap+energy_jump=0.182 |
| 7 | alt-J - In | JJ - My Li | 1.0s | single_phrase_blend | no | no | no | cursor-clamped: precue not applied; artistic candidate: single_phrase_blend but clamped |

## Status

| key | value |
|-----|-------|
| bundle | OK (60/60) |
| anchor | OK: [chill] 7Б - Молодые ветра.mp3 |
| route | OK (7 transitions, mode=smooth) |
| dwell | OK (5/6 pass) |
| csv_shared | OK |
| wav_baseline_expressive | OK (41.7 MB, ~248s, continuity=PASS, precue=0/7) |
| wav_precue_subtle | OK (41.7 MB, ~248s, continuity=PASS, precue=4/7) |
| wav_precue_firm | OK (41.7 MB, ~248s, continuity=PASS, precue=1/7) |
| comparison | OK |
| variant_summary | OK |