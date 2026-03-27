# selfmade_transition_v6_4_report

**Дата:** 2026-03-27 23:07  **Статус:** `PARTIAL`  **Elapsed:** 39s

**scipy:** available

## Decision rationale

Финальный production candidate выбран по failure_escalation_sheet и profile_decision_sheet.

precue_subtle (-1.5 dB / 0.5s) — наиболее безопасный вариант:

  - 4/7 шагов получают duck (steps 1,2,5,6, все с eff_pre=6.0s)

  - Step 6 (bass_swap, energy_jump=0.182) — главный кандидат

  - Steps 3,4,7 cursor-clamped — идентичны baseline_expressive

  - Не проходит порог 'too audible' при прослушивании (документация)


## Profile

| Parameter | Value |
|-----------|-------|
| variant | precue_subtle |
| duck_db | -1.5 dB |
| duck_ramp_sec | 0.5s |
| apply_condition | eff_pre_ge_2 |
| phrase_curve | asymmetric_expressive |
| filter_curve | log_strong |
| bass_swap_mode | v2_duck80 |
| single_phrase_min_eff_pre | 0.8s |

## Result

| Metric | Value |
|--------|-------|
| continuity | PASS |
| dwell | OK (5/6 pass) |
| precue_applied | 4/7 steps |
| style_counts | {'phrase_fade': 3, 'filter_fade': 2, 'bass_swap': 1, 'single_phrase_blend': 1} |
| WAV | OK (41.7 MB, ~248s, continuity=PASS, precue=4/7) |

## Transitions

| step | style | fade | eff_pre | score2 | precue |
|------|-------|------|---------|--------|--------|
| 1 | phrase_fade | 5.0s | 6.0s | 1.130 | YES (-1.5dB) |
| 2 | filter_fade | 4.0s | 6.0s | 1.047 | YES (-1.5dB) |
| 3 | phrase_fade | 5.0s | 1.0s | 1.105 | no |
| 4 | phrase_fade | 5.0s | 0.0s | 1.065 | no |
| 5 | filter_fade | 4.0s | 6.0s | 1.011 | YES (-1.5dB) |
| 6 | bass_swap | 5.0s | 6.0s | 0.974 | YES (-1.5dB) |
| 7 | single_phrase_blend | 8.5s | 1.0s | 1.286 | no |

## Status

| key | value |
|-----|-------|
| bundle | OK (60/60) |
| anchor | OK: [chill] 7Б - Молодые ветра.mp3 |
| route | OK (7 transitions, mode=smooth) |
| dwell | OK (5/6 pass) |
| csv_shared | OK |
| wav | OK (41.7 MB, ~248s, continuity=PASS, precue=4/7) |
| continuity | PASS |
| precue_applied | 4/7 steps |