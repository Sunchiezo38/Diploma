# selfmade_transition_v6_8_report

**Дата:** 2026-03-28 00:00  **Статус:** `READY`  **Elapsed:** 50s

**Anchor:** seed=43 — OK: [chill] McEvoy - Wicked Game.mp3

**scipy:** available

## Variant comparison

| step | A | B | score2 | eff_pre | baseline style | precue style | precue applied |
|------|---|---|--------|---------|----------------|--------------|----------------|
| 1 | McEvoy - Wicked Ga | Ma Ria - MORE.mp3 | 1.200 | 6.0s | single_phrase_blend | single_phrase_blend | YES (-1.5dB) |
| 2 | Ma Ria - MORE.mp3 | PHARAOH - Без ключ | 1.036 | 1.0s | phrase_fade | phrase_fade | no |
| 3 | PHARAOH - Без ключ | Mantus - Insel.mp3 | 1.231 | 1.0s | filter_fade | filter_fade | no |
| 4 | Mantus - Insel.mp3 | rubchanskii - When | 0.912 | 6.0s | filter_fade | filter_fade | YES (-1.5dB) |
| 5 | rubchanskii - When | Tommee Profitt - I | 1.093 | 6.0s | phrase_fade | phrase_fade | YES (-1.5dB) |
| 6 | Tommee Profitt - I | Atilla - В самолет | 1.212 | 6.0s | phrase_fade | phrase_fade | YES (-1.5dB) |
| 7 | Atilla - В самолет | commonvoice - Weep | 0.949 | 6.0s | phrase_fade | phrase_fade | YES (-1.5dB) |

## Per-variant summary

| variant | continuity | precue_applied | WAV |
|---------|-----------|----------------|-----|
| baseline_expressive | PASS | 0/7 | OK (44.4 MB, ~264s, continuity=PASS, precue=0/7) |
| precue_subtle | PASS | 5/7 | OK (44.4 MB, ~264s, continuity=PASS, precue=5/7) |

## Dwell

dwell: OK (6/6 pass, too_short=0)

## Status

| key | value |
|-----|-------|
| bundle | OK (60/60) |
| anchor | OK: [chill] McEvoy - Wicked Game.mp3 |
| route | OK (7 transitions, mode=smooth) |
| dwell | OK (6/6 pass, too_short=0) |
| csv_shared | OK |
| wav_baseline_expressive | OK (44.4 MB, ~264s, continuity=PASS, precue=0/7) |
| continuity_baseline_expressive | PASS |
| wav_precue_subtle | OK (44.4 MB, ~264s, continuity=PASS, precue=5/7) |
| continuity_precue_subtle | PASS |