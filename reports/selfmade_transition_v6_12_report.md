# selfmade_transition_v6_12_report

**Дата:** 2026-03-28 01:32  **Статус:** `READY`  **Elapsed:** 93s

**Anchor:** seed=43 — OK: [chill] McEvoy - Wicked Game.mp3

## Fade trim rule

- Condition: `eff_pre < 2.0s AND fade_sec > 4.0s`
- Action: `fade_sec = max(3.0, fade_sec - 1.0)`
- Hypothesis: reducing fade frees eff_pre for constrained steps

## Per-step comparison: baseline vs fade_trimmed

| step | A_title | eff_pre_B | eff_pre_T | fade_B | fade_T | trim | precue_B | precue_T |
|------|---------|-----------|-----------|--------|--------|------|----------|----------|
| 1 | McEvoy - Wicked Game.m | 6.0 | 6.0 | 7.0 | 7.0 | no | YES | YES |
| 2 | Ma Ria - MORE.mp3 | 1.0 | 1.0 | 5.0 | 4.0 | **YES** | no | no |
| 3 | PHARAOH - Без ключа.mp | 1.0 | 1.0 | 3.0 | 3.0 | no | no | no |
| 4 | Mantus - Insel.mp3 | 6.0 | 6.0 | 4.0 | 4.0 | no | YES | YES |
| 5 | rubchanskii - When You | 6.0 | 6.0 | 6.0 | 6.0 | no | YES | YES |
| 6 | Tommee Profitt - In Th | 6.0 | 6.0 | 5.0 | 5.0 | no | YES | YES |
| 7 | Atilla - В самолете.mp | 6.0 | 6.0 | 5.0 | 5.0 | no | YES | YES |

## Summary

| metric | value |
|--------|-------|
| trim_steps      | 1/7 |
| eff_pre_changed | 0/7 |
| precue_baseline | 5/7 |
| precue_trimmed  | 5/7 |
| continuity_baseline | PASS |
| continuity_fade_trimmed | PASS |
| dwell | OK (6/6 pass, too_short=0) |

## Conclusion

If `eff_pre_changed = 0/7`: trim does NOT free eff_pre.
Reason: eff_pre is cursor-determined. Body end = `exit_t - pre_roll * rate`
is independent of fade_sec. Cursor lands at body end in both variants.
Trim only changes fade crossfade duration, not the audio window available for precue.

## Status

| key | value |
|-----|-------|
| bundle | OK (60/60) |
| anchor | OK: [chill] McEvoy - Wicked Game.mp3 |
| route | OK (7 transitions) |
| dwell | OK (6/6 pass, too_short=0) |
| csv_shared | OK |
| wav_baseline | OK (44.4 MB, ~264s, continuity=PASS, precue=5/7, trim=0/7) |
| continuity_baseline | PASS |
| wav_fade_trimmed | OK (44.4 MB, ~264s, continuity=PASS, precue=5/7, trim=1/7) |
| continuity_fade_trimmed | PASS |
| trim_steps | 1/7 |
| precue_baseline | 5/7 |
| precue_trimmed | 5/7 |
| eff_pre_changed | 0/7 |