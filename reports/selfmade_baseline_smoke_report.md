# selfmade_baseline_smoke_report

**Дата:** 2026-03-27 14:29  
**Статус:** `READY`

## Параметры

| Параметр | Значение |
|----------|---------|
| limit_tracks | 60 |
| max_sec_analysis | 45.0s |
| anchor_seed | 42 |
| n_route_tracks | 8 |
| self_made_only | True |
| selfmade_genres | [] (все) |
| SELF_MADE_INDEX | E:\Диплом\data\registry\self_made_inspect_v1\index_selfmade.csv |

## Статус шагов

| Шаг | Статус |
|-----|--------|
| precheck | OK: OK (465/799 файлов доступны) |
| bundle | OK: OK (60/60 треков, self_made only) |
| anchor | OK: OK: [chill] 7Б - Молодые ветра.mp3 |
| route | OK: OK (7 переходов, mode=smooth) |
| csv | OK: OK |
| diag | OK: OK: all route tracks are self_made |
| wav | OK: OK (33.5 MB, ~199s) |

## Anchor

- Жанр: `chill`
- Dataset: `self_made`
- Трек: `7Б - Молодые ветра.mp3`
- Путь: `E:\Диплом\data\self_made\chill\7Б - Молодые ветра.mp3`
- Tempo: 107.7 BPM  Energy: 0.110

## Route

| Метрика | Значение |
|---------|---------|
| Переходов | 7 |
| route_mode | smooth |
| mean score2 | 1.1588 |
| mean energy_jump | 0.0249 |
| mean key_distance | 0.5714 |
| mean stretch_ratio | 0.9891 |

**Datasets в route:** {'self_made': 8}

### Треки в маршруте

1. `7Б - Молодые ветра.mp3`
2. `McEvoy - Wicked Game.mp3`
3. `M4ND4RIN BE4TS PRODUCTION - Поговори с тишиной.mp3`
4. `Meimuna - Voyage Voyage.mp3`
5. `BATO - Many Lies.mp3`
6. `AFELIA - Глупо.mp3`
7. `Dan Korshunov - На Заре (Phonk Remix).mp3`
8. `ROMANTICA - CRIMEWAVE.mp3`

## WAV

- Путь: `E:\Диплом_Claude\outputs\renders\selfmade_baseline_smoke.wav`
- Размер: 33.5 MB

## Лог

```
[14:26:04] === PRE-CHECK ===
[14:26:04]   SELF_MADE_INDEX: E:\Диплом\data\registry\self_made_inspect_v1\index_selfmade.csv  exists=True
[14:26:04]   LIBRARY_DB:      E:\Диплом\data\library.db  exists=True
[14:26:04]   index: 799 треков, из них существуют: 465
[14:26:04]   genres: {'energy': 208, 'rap': 169, 'elecronik': 101, 'sad': 96, 'funny': 86, 'chill': 77, 'dance': 62}
[14:26:04] === STEP 1: load_registry_bundle (self-made only) ===
[14:26:04]   self_made_only = True  |  selfmade_genres = [] (все жанры)
[14:26:04]   limit_tracks = 60  max_sec_analysis = 45.0s
[14:26:04]   SELF_MADE_INDEX = E:\Диплом\data\registry\self_made_inspect_v1\index_selfmade.csv
[14:28:31]   pool_df: 60 треков
[14:28:31]   ok_df:   60 треков (без ошибок анализа)
[14:28:31]   cache:   E:\Диплом_Claude\data\registry\selfmade_smoke_v1_cache\analyses.pkl
[14:28:31]   datasets in pool: {'self_made': 60}
[14:28:31]   OK: все треки self_made
[14:28:31] === STEP 2: anchor selection ===
[14:28:31]   anchor:  [chill] 7Б - Молодые ветра.mp3
[14:28:31]   path:    E:\Диплом\data\self_made\chill\7Б - Молодые ветра.mp3
[14:28:31]   dataset: self_made
[14:28:31]   tempo:   107.7  energy: 0.110
[14:28:31] === STEP 3: run_selected_anchor_baseline ===
[14:29:00]   route_len:  7 переходов
[14:29:00]   candidates: 9
[14:29:00]   route_mode: smooth
[14:29:00]   mean_score2: 1.1588
[14:29:00] === STEP 4: save CSV artifacts ===
[14:29:00]   route CSV:      E:\Диплом_Claude\outputs\tables\selfmade_baseline_smoke_route.csv  (7 строк)
[14:29:00]   summary CSV:    E:\Диплом_Claude\outputs\tables\selfmade_baseline_smoke_summary.csv
[14:29:00]   candidates CSV: E:\Диплом_Claude\outputs\tables\selfmade_baseline_smoke_candidates.csv  (9 строк)
[14:29:00] === STEP 5: dataset diagnostics ===
[14:29:00]   pool (first 3 paths):
[14:29:00]     E:\Диплом\data\self_made\chill\7Б - Молодые ветра.mp3
[14:29:00]     E:\Диплом\data\self_made\chill\AFELIA - Глупо.mp3
[14:29:00]     E:\Диплом\data\self_made\chill\ALBLAK 52 - Спокойной ночи.mp3
[14:29:00]   route (first 3 paths):
[14:29:00]     E:\Диплом\data\self_made\chill\7Б - Молодые ветра.mp3
[14:29:00]     E:\Диплом\data\self_made\chill\McEvoy - Wicked Game.mp3
[14:29:00]     E:\Диплом\data\self_made\chill\M4ND4RIN BE4TS PRODUCTION - Поговори с тишиной.mp3
[14:29:00]   datasets in route: {'self_made': 8}
[14:29:00]   OK: все треки в route — self_made
[14:29:00] === STEP 6: WAV render ===
[14:29:00]   ffmpeg available: True
[14:29:00]   rendering 7 transitions -> E:\Диплом_Claude\outputs\renders\selfmade_baseline_smoke.wav
[14:29:06]   WAV saved: E:\Диплом_Claude\outputs\renders\selfmade_baseline_smoke.wav  (33.5 MB, ~199s)
[14:29:06]   render log: E:\Диплом_Claude\outputs\tables\selfmade_baseline_smoke_render_log.csv
[14:29:06] === STEP 7: save report ===
```

---
*Сгенерировано: 2026-03-27 14:29*
