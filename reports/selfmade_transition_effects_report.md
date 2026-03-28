# DJ Effects Engine Report

**Дата:** 2026-03-28
**Seed:** 54

---

## Итог

| метрика | with_effects | structure_v2 | v6.15 |
|---------|-------------|-------------|-------|
| эффектов применено | **5/7** | — | — |
| drop_v2 | 5/7 | 5/7 | — |
| precue | 7/7 | 7/7 | 7/7 |
| dwell | 6/6 | 6/6 | 6/6 |
| continuity | **PASS** | PASS | PASS |
| WAV duration | **291s** | 291s | 291s |
| WAV size | 49.0 MB | 49.0 MB | 49.0 MB |

## Эффекты по шагам

| step | A | B | ej | s2 | bpm_diff | style | effect | drop |
|------|---|---|----|----|----------|-------|--------|------|
| 1 | Tommee Profitt - In  | Atilla - В самолете. | 0.075 | 1.212 | 8 | phrase_fade | **vinyl_scratch** | ✓ |
| 2 | Atilla - В самолете. | commonvoice - Weepin | 0.115 | 0.949 | 0 | phrase_fade | **impact** | ✗ |
| 3 | commonvoice - Weepin | Samus - Together For | 0.049 | 1.206 | 8 | phrase_fade | **—** | ✓ |
| 4 | Samus - Together For | Berner - Miss Me (fe | 0.154 | 1.086 | 10 | filter_fade | **whoosh** | ✓ |
| 5 | Berner - Miss Me (fe | Mos Elian - Улетаю ( | 0.013 | 0.995 | 10 | phrase_fade | **—** | ✓ |
| 6 | Mos Elian - Улетаю ( | JJ - My Life.mp3 | 0.146 | 0.885 | 8 | filter_fade | **whoosh** | ✗ |
| 7 | JJ - My Life.mp3 | alt-J - Intro.mp3 | 0.025 | 1.314 | 0 | phrase_fade | **riser** | ✓ |

## choose_effect routing

| условие | триггер | эффект |
|---------|---------|--------|
| energy_jump > 0.25 | impact @ start_of_b | мощный удар |
| score2 >= 1.20 AND bpm_diff < 8 | riser @ end_of_a | нарастание |
| style == filter_fade | whoosh @ between | свист перехода |
| bpm_diff > 15 | drum_roll @ end_of_a | нарастающий ролл |

---

*Сгенерировано автоматически.*
