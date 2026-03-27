# selfmade_transition_v6_1_report

**Дата:** 2026-03-27 18:32  **Статус:** `READY`  **Elapsed:** 55s

**scipy:** available

## Style improvements (v2 vs v6)

| Style | v6 implementation | v6.1 implementation |
|-------|------------------|---------------------|
| phrase_fade | symmetric cosine S-curve | **asymmetric power-curve** (A^pow<1 stays loud, B^pow>1 enters gradually) |
| filter_fade | linear HPF sweep | **log-curve**: hold highs for 40/60/75%, fast cosine sweep to bass |
| bass_swap | swap at 50%, no pre-duck | **swap at 65/72/78%**, pre-duck A bass, cleaner low-end |
| single_phrase_blend | requires eff_pre≥2.0s | **profile-controlled**: balanced≥2.0, expressive≥0.8, bold≥0.5 |

## Variant profiles

| variant | phrase_curve | filter_curve | bass_swap_mode | blend_min_eff_pre |
|---------|-------------|-------------|----------------|-------------------|
| balanced | asymmetric_gentle | log_moderate | v2_duck70 | 2.0s |
| expressive | asymmetric_expressive | log_strong | v2_duck80 | 0.8s |
| bold | asymmetric_bold | log_extreme | v2_full_control | 0.5s |

## Variant results

| variant | continuity | dwell | seam | style_counts | verdict |
|---------|-----------|-------|------|-------------|---------|
| **balanced** | PASS | 5/6 | 10 OLA | {'phrase_fade': 4, 'filter_fade': 2, 'bass_swap': 1} | **SAFE** |
| **expressive** | PASS | 5/6 | 10 OLA | {'phrase_fade': 3, 'filter_fade': 2, 'bass_swap': 1, 'single_phrase_blend': 1} | **EXPRESSIVE** |
| **bold** | PASS | 5/6 | 10 OLA | {'phrase_fade': 3, 'filter_fade': 2, 'bass_swap': 1, 'single_phrase_blend': 1} | **EXPRESSIVE** |

## Style assignments per variant

| step | A | B | balanced | expressive | bold | eff_pre | note |
|------|---|---|----------|-----------|------|---------|------|
| 1 | 7Б - Молодые | slowme - emp | phrase_fade | phrase_fade | phrase_fade | 6.0s |  |
| 2 | slowme - emp | M4ND4RIN BE4 | filter_fade | filter_fade | filter_fade | 6.0s |  |
| 3 | M4ND4RIN BE4 | Lee Tonya -  | phrase_fade | phrase_fade | phrase_fade | 1.0s |  |
| 4 | Lee Tonya -  | Meimuna - Vo | phrase_fade | phrase_fade | phrase_fade | 0.0s |  |
| 5 | Meimuna - Vo | KXLLSWXTCH - | filter_fade | filter_fade | filter_fade | 6.0s |  |
| 6 | KXLLSWXTCH - | alt-J - Intr | bass_swap | bass_swap | bass_swap | 6.0s |  |
| 7 | alt-J - Intr | JJ - My Life | phrase_fade | single_phrase_blend | single_phrase_blend | 1.0s | expressive→single_phrase_blend, bold→single_phrase_blend |

## Status

| key | value |
|-----|-------|
| bundle | OK (60/60) |
| anchor | OK: [chill] 7Б - Молодые ветра.mp3 |
| route | OK (7 transitions, mode=smooth) |
| dwell | OK (5/6 pass) |
| csv_shared | OK |
| wav_balanced | OK (41.2 MB, ~245s, continuity=PASS) |
| wav_expressive | OK (41.7 MB, ~248s, continuity=PASS) |
| wav_bold | OK (41.8 MB, ~249s, continuity=PASS) |
| comparison | OK |
| variant_summary | OK |