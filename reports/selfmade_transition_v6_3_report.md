# selfmade_transition_v6_3_report

**Дата:** 2026-03-27 22:57  **Статус:** `READY`  **Elapsed:** 48s

**scipy:** available

## Experiment: score2 threshold tuning

v6.3 снижает score2 порог для precue_firm с 1.10 → 0.90.

Цель: step 6 (bass_swap, score2=0.974) должен получить firm duck.

## Pre-cue profiles

| variant | duck_db | ramp_sec | apply_condition |
|---------|---------|----------|-----------------|
| precue_subtle | -1.5 dB | 0.5s | eff_pre_ge_2 |
| precue_firm_relaxed | -3.0 dB | 1.0s | eff_pre_ge_2_score2_ge_0_90 |

## Variant results

| variant | continuity | dwell | seam | n_precue_applied | precue_steps | style_counts |
|---------|-----------|-------|------|------------------|-------------|-------------|
| **precue_subtle** | PASS | 5/6 | 10 OLA | 4/7 | [1, 2, 5, 6] | {'phrase_fade': 3, 'filter_fade': 2, 'bass_swap': 1, 'single_phrase_blend': 1} |
| **precue_firm_relaxed** | PASS | 5/6 | 10 OLA | 4/7 | [1, 2, 5, 6] | {'phrase_fade': 3, 'filter_fade': 2, 'bass_swap': 1, 'single_phrase_blend': 1} |

## Pre-cue comparison per step (subtle vs firm_relaxed)

| step | style | score2 | eff_pre | subtle | firm_relaxed | note |
|------|-------|--------|---------|--------|--------------|------|
| 1 | phrase_fade | 1.1299 | 6.0s | yes (-1.5dB) | yes (-3.0dB) | SAME — ok |
| 2 | filter_fade | 1.0466 | 6.0s | yes (-1.5dB) | yes (-3.0dB) | SAME — ok |
| 3 | phrase_fade | 1.1048 | 1.0s | no | no | SAME — cursor-clamped: precue not applied |
| 4 | phrase_fade | 1.0651 | 0.0s | no | no | SAME — cursor-clamped: precue not applied |
| 5 | filter_fade | 1.0113 | 6.0s | yes (-1.5dB) | yes (-3.0dB) | SAME — ok |
| 6 | bass_swap | 0.9744 | 6.0s | yes (-1.5dB) | yes (-3.0dB) | SAME — main candidate: bass_swap+energy_jump=0.182 score2=0.974 |
| 7 | single_phrase_blend | 1.2864 | 1.0s | no | no | SAME — cursor-clamped: precue not applied; artistic: single_phrase_blend clamped |

## Status

| key | value |
|-----|-------|
| bundle | OK (60/60) |
| anchor | OK: [chill] 7Б - Молодые ветра.mp3 |
| route | OK (7 transitions, mode=smooth) |
| dwell | OK (5/6 pass) |
| csv_shared | OK |
| wav_precue_subtle | OK (41.7 MB, ~248s, continuity=PASS, precue=4/7) |
| wav_precue_firm_relaxed | OK (41.7 MB, ~248s, continuity=PASS, precue=4/7) |
| comparison | OK |
| variant_summary | OK |