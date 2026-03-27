# Structure-Aware Transitions Report

**Дата:** 2026-03-28
**Seed:** 54
**Вариант:** precue_subtle

---

## Итоговые метрики

| метрика | structure_aware | v6.15 seed54 | delta |
|---------|-----------------|--------------|-------|
| drop entry improvements | **4/7** | — | — |
| outro exit improvements | **0/7** | — | — |
| precue applied | 5/7 | 7/7 | — |
| dwell pass | 6/6 | 6/6 | — |
| too_short_bridge | 0 | 0 | — |
| continuity | PASS | PASS | — |
| WAV duration | 216s | 291s | -75s |
| WAV size | 36.3 MB | 49.0 MB | — |

## Per-step structure adjustments

| step | A_title | B_title | entry_orig | entry_new | drop_applied | exit_orig | exit_new | outro_applied | skip_reason |
|------|---------|---------|------------|-----------|-------------|-----------|----------|---------------|-------------|
| 1 | Tommee Profitt - In The E | Atilla - В самолете.mp3 | 21.1 | 48.9 | ✓ | 75.3 | 75.3 | ✗ | — |
| 2 | Atilla - В самолете.mp3 | commonvoice - Weeping Dry | 36.3 | 36.3 | ✗ | 75.9 | 75.9 | ✗ | — |
| 3 | commonvoice - Weeping Dry | Samus - Together Forever. | 45.0 | 67.3 | ✓ | 62.0 | 62.0 | ✗ | — |
| 4 | Samus - Together Forever. | Berner - Miss Me (feat. W | 30.5 | 55.6 | ✓ | 80.3 | 80.3 | ✗ | — |
| 5 | Berner - Miss Me (feat. W | Mos Elian - Улетаю (feat. | 38.2 | 38.2 | ✗ | 71.5 | 71.5 | ✗ | unsafe: drop=81.5 >= next_exit=80.3-8.0 |
| 6 | Mos Elian - Улетаю (feat. | JJ - My Life.mp3 | 41.6 | 41.6 | ✗ | 80.3 | 80.3 | ✗ | — |
| 7 | JJ - My Life.mp3 | alt-J - Intro.mp3 | 34.0 | 81.4 | ✓ | 78.4 | 78.4 | ✗ | — |

## Анализ

### Drop-based entries

Применено: **4/7** переходов.

Пропущено из-за safety check (bridge constraint):
- step 5: Mos Elian - Улетаю (feat. Badda Boo — unsafe: drop=81.5 >= next_exit=80.3-8.0

### Outro-based exits

Применено: **0/7** переходов.

Все outro_start_sec в корпусе seed=54 приходятся на вторую половину
треков, тогда как routing exit_t — на первую треть. Условие
`outro_start_sec < exit_t - 3` не выполняется ни разу.

### Влияние на длительность

WAV стал короче на **75s** (291s → 216s).

Причина: drop-entry сдвигает entry_t вперёд, сокращая body-секцию
(body_end фиксирован routing-ом, body_start = cursor_B после xfade = entry_t_new + post_roll + fade).

---

*Сгенерировано автоматически.*
