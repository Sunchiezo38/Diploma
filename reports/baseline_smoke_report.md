# baseline_smoke_report

**Дата:** 2026-03-27 03:57  
**Статус:** `READY`

## Параметры

| Параметр | Значение |
|----------|---------|
| limit_tracks | 80 |
| max_sec_analysis | 60.0s |
| anchor_seed | 42 |
| n_route_tracks | 8 |
| prefer_self_made | False |
| LIBRARY_DB | E:\Диплом\data\library.db |

## Статус шагов

| Шаг | Статус |
|-----|--------|
| bundle | ✓ OK (80/80 треков) |
| anchor | ✓ OK: [unmixdb] 8.ALW042_PeterClamat_DaheimundUnterwegs_Captain_Khorgh.excerpt40.mp3 |
| route | ✓ OK (7 переходов, mode=smooth) |
| csv | ✓ OK |
| wav | ✓ OK (35.1 MB, ~208s) |

## Anchor

- Жанр: `unmixdb`
- Трек: `8.ALW042_PeterClamat_DaheimundUnterwegs_Captain_Khorgh.excerpt40.mp3`
- Путь: `E:\Диплом\data\raw\unmixdb\mixotic-set281-excerpts\mixotic-set281-excerpts\refsongs\8.ALW042_PeterClamat_DaheimundUnterwegs_Captain_Khorgh.excerpt40.mp3`
- Tempo: 117.5 BPM  Energy: 0.067

## Route

| Метрика | Значение |
|---------|---------|
| Переходов | 7 |
| route_mode | smooth |
| mean score2 | 1.2943 |
| mean energy_jump | 0.0208 |
| mean key_distance | 0.4286 |
| mean stretch_ratio | 0.9938 |

### Треки в маршруте

1. `8.ALW042_PeterClamat_DaheimundUnterwegs_Captain_Khorgh.excerpt40.mp3`
2. `[DigitalDiamonds040L]_03_Trilingo_-_Kalix.excerpt40.mp3`
3. `[DigitalDiamonds030L]_09_Quite-K_-_Vasya_Exhale_(Alic_Remix).excerpt40.mp3`
4. `[DigitalDiamonds030L]_02_Mammal_Footwork_-_Feathers.excerpt40.mp3`
5. `brq101_nico_grubert_-_echoes_-_04_limbo_chicks.excerpt40.mp3`
6. `1.ALW042_PeterClamat_DaheimundUnterwegs_ChristmasTimer.excerpt40.mp3`
7. `[DigitalDiamonds030L]_08_Possessed_By_Food_-_Meta.excerpt40.mp3`
8. `[DigitalDiamonds033]_A2_Trilingo_-_Mateo.excerpt40.mp3`

## WAV

- Путь: `E:\Диплом_Claude\outputs\renders\baseline_smoke.wav`
- Размер: 35.1 MB

## Лог

```
[03:56:45] === STEP 1: load_registry_bundle ===
[03:56:45]   LIBRARY_DB  = E:\Диплом\data\library.db  exists=True
[03:56:45]   prefer_self_made = False  (smoke: только DB)
[03:56:45]   limit_tracks = 80  max_sec_analysis = 60.0s
[03:56:47]   pool_df: 80 треков
[03:56:47]   ok_df:   80 треков (без ошибок анализа)
[03:56:47]   cache:   E:\Диплом_Claude\data\registry\notebook_clean_v1_cache\analyses.pkl
[03:56:47] === STEP 2: anchor selection ===
[03:56:47]   anchor: [unmixdb] 8.ALW042_PeterClamat_DaheimundUnterwegs_Captain_Khorgh.excerpt40.mp3
[03:56:47]   path:   E:\Диплом\data\raw\unmixdb\mixotic-set281-excerpts\mixotic-set281-excerpts\refsongs\8.ALW042_PeterClamat_DaheimundUnterwegs_Captain_Khorgh.excerpt40.mp3
[03:56:47]   tempo:  117.5  energy: 0.067
[03:56:47] === STEP 3: run_selected_anchor_baseline ===
[03:57:24]   route_len:    7 переходов
[03:57:24]   candidates:   7
[03:57:24]   route_mode:   smooth
[03:57:24]   mean_score2:  1.2943
[03:57:24] === STEP 4: save CSV artifacts ===
[03:57:24]   route CSV:      E:\Диплом_Claude\outputs\tables\baseline_smoke_route.csv  (7 строк)
[03:57:24]   summary CSV:    E:\Диплом_Claude\outputs\tables\baseline_smoke_summary.csv
[03:57:24]   candidates CSV: E:\Диплом_Claude\outputs\tables\baseline_smoke_candidates.csv  (7 строк)
[03:57:24] === STEP 5: WAV render ===
[03:57:24]   ffmpeg available: True
[03:57:24]   rendering 7 transitions -> E:\Диплом_Claude\outputs\renders\baseline_smoke.wav
[03:57:31]   WAV saved: E:\Диплом_Claude\outputs\renders\baseline_smoke.wav  (35.1 MB, ~208s)
[03:57:31]   render log: E:\Диплом_Claude\outputs\tables\baseline_smoke_render_log.csv
[03:57:31] === STEP 6: save report ===
```

---
*Сгенерировано: 2026-03-27 03:57*
