# Session Summary — Final

**Дата:** 2026-03-28
**Проект:** E:\Диплом_Claude
**Ветка:** main
**Всего коммитов:** 26

---

## Что сделано в последней сессии (после v6.15)

### 1. track_structure_analysis (`9447b53`)

**Скрипт:** `scripts/run_segment_structure_analysis.py`

Структурный анализ всего корпуса E:\Диплом\data\self_made\ через librosa:

| метрика | значение |
|---------|----------|
| Файлов найдено | 466 |
| Проанализировано | **466** |
| Ошибок | **0** |
| Время анализа | 278s |
| Среднее dynamic_range_db | 7.69 dB |
| Макс dynamic_range_db | 23.21 dB (dance, 41-мин запись) |

Вычисленные поля: `intro_end_sec`, `drop_sec`, `outro_start_sec`, `peak_energy_sec`,
`energy_profile` (dynamic=230, stable=160, rising=57, falling=19),
`chorus_count`, `avg_rms`, `max_rms`, `dynamic_range_db`, `genre_folder`.

**Артефакты:**
- `outputs/tables/track_structure_map.csv` — 466 треков
- `outputs/tables/track_structure_top20.csv` — топ-20 по DR

---

### 2. structure_aware v1 (`cb9f47a`)

**Скрипт:** `scripts/run_structure_aware_transitions.py`

Подход: изменить `entry_t` в route_df на `drop_sec` для B-треков.

| метрика | v1 | v6.15 seed54 |
|---------|----|--------------|
| drop applied | 4/7 | — |
| WAV duration | **216s** | 291s |
| precue | 5/7 | 7/7 |
| continuity | PASS | PASS |

**Вывод:** drop-entry сдвигает cursor_B вперёд → body укорачивается → WAV -75s.
Mos Elian (step 5) пропущен: `drop=81.5 ≥ next_exit=80.3` (bridge safety violation).

---

### 3. structure_aware v2 — smart drop (`d25a008`) ← **ЛУЧШИЙ РЕЗУЛЬТАТ**

**Скрипт:** `scripts/run_structure_aware_v2.py`

Подход: `entry_t` в route_df **не меняется** — только меняется откуда читается
`b_seg` в xfade. Cursor и body остаются как в v6.15.

```python
# v2: только чтение аудио от drop_sec
b_read_from = drop_sec if drop_applies else entry_t
b_seg = read(path, b_read_from, b_heard)   # слышим drop в xfade
set_cursor(B, entry_t + b_heard)            # cursor от entry_t (неизменён)
body_start = entry_t + b_heard              # body полная длина
```

| метрика | **v2** | v1 | v6.15 seed54 |
|---------|--------|----|--------------|
| drop applied | **5/7** | 4/7 | — |
| precue applied | **7/7** | 5/7 | 7/7 |
| dwell pass | 6/6 | 6/6 | 6/6 |
| too_short_bridge | 0 | 0 | 0 |
| continuity | **PASS** | PASS | PASS |
| WAV duration | **291s** | 216s | 291s |
| WAV size | 49.0 MB | 36.3 MB | 49.0 MB |

**Per-step drop (v2):**

| step | B-трек | entry_t | drop_sec | applied |
|------|--------|---------|----------|---------|
| 1 | Atilla — В самолете | 21.1s | 48.9s | ✓ |
| 2 | commonvoice — Weeping Dryads | 36.3s | 23.5s | ✗ (drop < entry) |
| 3 | Samus — Together Forever | 45.0s | 67.3s | ✓ |
| 4 | Berner — Miss Me | 30.5s | 55.6s | ✓ |
| 5 | Mos Elian — Модуль | 38.2s | 81.5s | ✓ (v1: небезопасно, v2: OK) |
| 6 | JJ — My Life | 41.6s | 12.5s | ✗ (drop < entry) |
| 7 | alt-J — Intro | 34.0s | 81.4s | ✓ |

**Музыкальный эффект:** в fade-in слышен drop трека. Body начинается с
`entry_t + b_heard`, до которого drop ещё не наступил → drop звучит второй раз
в body (DJ «drop tease» техника).

---

## Итоговое состояние проекта

### Production candidate

| параметр | значение |
|----------|----------|
| Seed | **54** |
| Anchor | Tommee Profitt — In The End (Mellen Gi Remix-Slowed Down) |
| Версия пайплайна | v6.15 + structure_aware_v2 |
| WAV duration | ~291s |
| Precue coverage | **7/7** |
| Dwell coverage | **6/6** |
| Continuity | **PASS** |
| WAV файл | `selfmade_transition_structure_v2_precue_subtle.wav` |

### Архитектурные слои (финал)

| слой | версия | описание |
|------|--------|----------|
| Continuity | v3 | cursors[path] монотонно растут |
| Dwell optimizer | v4 + v6.6 | per-transition pre/post_roll + too_short fix |
| OLA seam | v5 | 10ms cosine-tapered стыки body |
| Style engine | v6.1 expressive | asymmetric_expressive + log_strong + v2_duck80 |
| Pre-cue duck | v6.2+ | -1.5dB / 0.5s при eff_pre ≥ 2.0s |
| Route optimizer | v6.7 | multi-seed scan, seed=54 |
| Vocal detection | v6.9+ | hr > 0.85 → downgrade |
| **Structure-aware drop** | **v2** | **drop-based xfade read, cursor unchanged** |

### Корпус

| жанр | треков |
|------|--------|
| rap | 157 |
| elecronik | 83 |
| chill | 77 |
| energy | 71 |
| dance | 58 |
| sad | 15 |
| funny | 5 |
| **ИТОГО** | **466** |

---

## Git log (последние 10 коммитов)

```
d25a008 feat: structure_aware_v2 smart drop — drop=5/7, dur=291s, cont=PASS
cb9f47a feat: structure_aware_transitions — drop=4/7, duration 291s→216s, cont=PASS
9447b53 feat: track_structure_analysis — 466 tracks, 0 errors, avg DR=7.7dB
7508368 feat: v6.15 full benchmark + final reports — seed=54 production winner (7/7 precue)
2cd5732 feat: add v6.13 seed sweep for full precue coverage (seeds 43-60)
8f4049e feat: add v6.12 fade_trim experiment (seed=43)
b2f4354 feat: add v6.11 vocal-final with optimised hr threshold=0.85
f8ec2af feat: add v6.10 HR threshold sweep analysis
56246d2 feat: add v6.9 vocal-aware style selection (seed=43)
94cd020 docs: experiment summary v6.0-v6.8 — production candidate v6.8 seed=43
```

**Git status:** `nothing to commit, working tree clean`
**Remote:** up to date with `origin/main`
**Всего коммитов:** 26

---

*Сгенерировано: 2026-03-28. Проект технически готов к защите.*
