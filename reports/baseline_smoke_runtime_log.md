# baseline_smoke_runtime_log

**Дата:** 2026-03-27 03:57
**Скрипт:** `scripts/run_baseline_smoke.py`
**Итог:** `READY`

## Параметры запуска

| Параметр | Значение |
|----------|---------|
| limit_tracks | 80 |
| max_sec_analysis | 60.0 s |
| anchor_seed | 42 |
| n_route_tracks | 8 |
| topn | 15 |
| min_keep | 5 |
| retrieval_k | 160 |
| prefer_self_made | False |
| reuse_cache | True |
| LIBRARY_DB | E:\Диплом\data\library.db |

## Тайминг

| Шаг | Старт | Конец | Длительность |
|-----|-------|-------|-------------|
| load_registry_bundle | 03:56:45 | 03:56:47 | ~2 с (кэш) |
| resolve_anchor | 03:56:47 | 03:56:47 | < 1 с |
| run_selected_anchor_baseline | 03:56:47 | 03:57:24 | ~37 с |
| save CSV artifacts | 03:57:24 | 03:57:24 | < 1 с |
| WAV render | 03:57:24 | 03:57:31 | ~7 с |
| save report | 03:57:31 | 03:57:31 | < 1 с |
| **Итого** | 03:56:45 | 03:57:31 | **~46 с** |

> Кэш `analyses.pkl` загружен за 2 с — холодный анализ 80 треков занял ~3.5 мин при первом запуске.

## Результаты по шагам

### STEP 1 — load_registry_bundle: OK

- pool_df: **80 треков**
- ok_df: **80 треков** (0 ошибок анализа)
- Кэш: `E:\Диплом_Claude\data\registry\notebook_clean_v1_cache\analyses.pkl`
- Источник: `E:\Диплом\data\library.db` (только DB, prefer_self_made=False)

### STEP 2 — resolve_anchor: OK

- Жанр: `unmixdb`
- Трек: `8.ALW042_PeterClamat_DaheimundUnterwegs_Captain_Khorgh.excerpt40.mp3`
- Tempo: **117.5 BPM**  Energy: **0.067**
- Путь: `E:\Диплом\data\raw\unmixdb\mixotic-set281-excerpts\...\refsongs\`

### STEP 3 — run_selected_anchor_baseline: OK

| Метрика | Значение |
|---------|---------|
| route_len | **7 переходов** |
| candidates | 7 |
| route_mode | smooth |
| mean score2 | 1.2943 |
| mean energy_jump | 0.0208 |
| mean key_distance | 0.4286 |
| mean stretch_ratio | 0.9938 |

**Маршрут (8 треков):**

1. `8.ALW042_PeterClamat_DaheimundUnterwegs_Captain_Khorgh.excerpt40.mp3` ← anchor
2. `[DigitalDiamonds040L]_03_Trilingo_-_Kalix.excerpt40.mp3`
3. `[DigitalDiamonds030L]_09_Quite-K_-_Vasya_Exhale_(Alic_Remix).excerpt40.mp3`
4. `[DigitalDiamonds030L]_02_Mammal_Footwork_-_Feathers.excerpt40.mp3`
5. `brq101_nico_grubert_-_echoes_-_04_limbo_chicks.excerpt40.mp3`
6. `1.ALW042_PeterClamat_DaheimundUnterwegs_ChristmasTimer.excerpt40.mp3`
7. `[DigitalDiamonds030L]_08_Possessed_By_Food_-_Meta.excerpt40.mp3`
8. `[DigitalDiamonds033]_A2_Trilingo_-_Mateo.excerpt40.mp3`

### STEP 4 — save CSV artifacts: OK

| Файл | Строк |
|------|-------|
| `outputs/tables/baseline_smoke_route.csv` | 7 |
| `outputs/tables/baseline_smoke_summary.csv` | — |
| `outputs/tables/baseline_smoke_candidates.csv` | 7 |

### STEP 5 — WAV render: OK

- ffmpeg: доступен (`C:\ProgramData\chocolatey\bin\ffmpeg.exe`)
- Выход: `outputs/renders/baseline_smoke.wav`
- Размер: **35.1 MB**
- Длительность: **~208 с** (~3.5 мин)
- render_cfg: sr=44100, pre_roll=12 с, post_roll=12 с, fade=4 с, target_peak=0.98
- Лог рендера: `outputs/tables/baseline_smoke_render_log.csv`
- Скорости: `outputs/tables/baseline_smoke_rates.csv`

### STEP 6 — save report: OK

- `reports/baseline_smoke_report.md`
- `outputs/tables/baseline_smoke_status.csv`

## Артефакты

| Файл | Создан |
|------|--------|
| `outputs/tables/baseline_smoke_route.csv` | + |
| `outputs/tables/baseline_smoke_summary.csv` | + |
| `outputs/tables/baseline_smoke_candidates.csv` | + |
| `outputs/tables/baseline_smoke_status.csv` | + |
| `outputs/tables/baseline_smoke_render_log.csv` | + |
| `outputs/tables/baseline_smoke_rates.csv` | + |
| `reports/baseline_smoke_report.md` | + |
| `reports/baseline_smoke_runtime_log.md` | + |
| `outputs/renders/baseline_smoke.wav` | + |

## Исправленные баги в ходе запуска

| Баг | Причина | Исправление |
|-----|---------|-------------|
| `UnicodeEncodeError '\u2192'` | Стрелка → в print() на cp1251 терминале | Заменена на `->` |
| `UnicodeEncodeError '\u2713'` | Символ ✓ в финальном print() | Заменён на `+` / `x` |

---
*Сгенерировано: 2026-03-27 03:57*
