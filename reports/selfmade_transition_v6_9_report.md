# selfmade_transition_v6_9_report

**Дата:** 2026-03-28 00:25  **Статус:** `PARTIAL`  **Elapsed:** 44s

**Anchor:** seed=43 — OK: [chill] McEvoy - Wicked Game.mp3

## Vocal downgrade rules

- `harmonic_ratio > 0.60` => `vocal_risk = True`
- `vocal_risk + single_phrase_blend` => downgrade to `phrase_fade`
- `vocal_risk + bass_swap`           => downgrade to `filter_fade`

## Per-step vocal analysis

| step | A_title | hr_a | vocal_risk | style_original | chosen_style | downgraded | precue |
|------|---------|------|------------|----------------|--------------|------------|--------|
| 1 | McEvoy - Wicked Game.m | 0.892 | YES | single_phrase_blend    | phrase_fade            | YES | YES (-1.5dB) |
| 2 | Ma Ria - MORE.mp3 | 0.858 | YES | phrase_fade            | phrase_fade            | no | no |
| 3 | PHARAOH - Без ключа.mp | 0.763 | YES | filter_fade            | filter_fade            | no | no |
| 4 | Mantus - Insel.mp3 | 0.862 | YES | filter_fade            | filter_fade            | no | YES (-1.5dB) |
| 5 | rubchanskii - When You | 0.759 | YES | phrase_fade            | phrase_fade            | no | YES (-1.5dB) |
| 6 | Tommee Profitt - In Th | 0.876 | YES | phrase_fade            | phrase_fade            | no | YES (-1.5dB) |
| 7 | Atilla - В самолете.mp | 0.882 | YES | phrase_fade            | phrase_fade            | no | YES (-1.5dB) |

## Summary

| metric | value |
|--------|-------|
| vocal_risk steps | 7/7 |
| vocal_downgraded | 1/7 steps |
| precue_applied   | 5/7 steps |
| continuity       | PASS |
| dwell            | OK (6/6 pass, too_short=0) |
| style_counts     | {'phrase_fade': 5, 'filter_fade': 2} |

## Status

| key | value |
|-----|-------|
| bundle | OK (60/60) |
| anchor | OK: [chill] McEvoy - Wicked Game.mp3 |
| route | OK (7 transitions) |
| dwell | OK (6/6 pass, too_short=0) |
| csv_shared | OK |
| wav | OK (44.4 MB, ~264s, continuity=PASS, precue=5/7, vocal_downgrade=1/7) |
| continuity | PASS |
| precue_applied | 5/7 steps |
| vocal_downgraded | 1/7 steps |