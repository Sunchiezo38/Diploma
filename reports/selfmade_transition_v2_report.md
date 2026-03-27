# selfmade_transition_v2_report

**Дата:** 2026-03-27 15:19  
**Статус:** `READY`  
**Elapsed:** 294s

## Ключевые параметры v2

| Параметр | v1 (baseline) | v2 (transition-aware) |
|----------|--------------|----------------------|
| max_sec_analysis | 45s | **90s** |
| pre_roll / post_roll | 12s / 12s | **6s / 6s** |
| cut threshold (energy_jump) | 0.085 | **0.20** |
| micro_xfade threshold (stretch_dev) | 0.04 | **0.12** |
| smooth mode cut allowed | yes | **no** |
| long_xfade in smooth | 6s (rare) | **6-8s (common)** |
| intro_heard_sec | 10s | **25s** |

## Статус

| Шаг | Статус |
|-----|--------|
| bundle | OK (60/60, self_made only) |
| anchor | OK: [chill] 7Б - Молодые ветра.mp3 |
| route | OK (7 переходов, mode=smooth) |
| csv | OK |
| wav | OK (45.2 MB, ~268s) |

## Route

| Метрика | Значение |
|---------|---------|
| Переходов | 7 |
| route_mode | smooth |
| mean score2 | 1.0884 |
| mean energy_jump | 0.0428 |
| mean key_distance | 0.8571 |
| mean stretch_ratio | 0.9612 |

### Треки маршрута

1. `7Б - Молодые ветра.mp3`
2. `slowme - empty.mp3`
3. `M4ND4RIN BE4TS PRODUCTION - Поговори с тишиной.mp3`
4. `Lee Tonya - Тебе.mp3`
5. `Meimuna - Voyage Voyage.mp3`
6. `KXLLSWXTCH - WASTE.mp3`
7. `alt-J - Intro.mp3`
8. `JJ - My Life.mp3`

## Transition diagnostics

| # | A | B | old | new | fade | reason | vocal_risk |
|---|---|---|-----|-----|------|--------|------------|
| 1 | 7Б - Молодые ветра.m | slowme - empty.mp3 | micro_xfade/1.0s | short_xfade/4.0s | 4.0s | default_smooth | True |
| 2 | slowme - empty.mp3 | M4ND4RIN BE4TS PRODU | micro_xfade/1.0s | micro_xfade/3.0s | 3.0s | tempo_mismatch_12pct | True |
| 3 | M4ND4RIN BE4TS PRODU | Lee Tonya - Тебе.mp3 | micro_xfade/1.0s | short_xfade/4.0s | 4.0s | default_smooth | True |
| 4 | Lee Tonya - Тебе.mp3 | Meimuna - Voyage Voy | short_xfade/4.2s | short_xfade/4.0s | 4.0s | default_smooth | True |
| 5 | Meimuna - Voyage Voy | KXLLSWXTCH - WASTE.m | micro_xfade/1.0s | micro_xfade/3.0s | 3.0s | tempo_mismatch_12pct | True |
| 6 | KXLLSWXTCH - WASTE.m | alt-J - Intro.mp3 | cut/0.2s | micro_xfade/3.0s | 3.0s | tempo_mismatch_12pct | True |
| 7 | alt-J - Intro.mp3 | JJ - My Life.mp3 | short_xfade/4.2s | long_xfade/6.0s | 6.0s | high_score_smooth | True |

## WAV
- `E:\Диплом_Claude\outputs\renders\selfmade_transition_v2.wav`  (45.2 MB)

## Лог

```
[15:14:50] === PRE-CHECK ===
[15:14:50]   SELF_MADE_INDEX: E:\Диплом\data\registry\self_made_inspect_v1\index_selfmade.csv  exists=True
[15:14:50]   max_sec_analysis: 90.0s  (v1 was 45s)
[15:14:50]   pre_roll/post_roll: 6s/6s  (v1 was 12s/12s)
[15:14:50] === STEP 1: load_registry_bundle ===
[15:19:08]   pool_df: 60 треков  ok_df: 60
[15:19:08]   datasets: {'self_made': 60}
[15:19:08] === STEP 2: anchor ===
[15:19:08]   [chill] 7Б - Молодые ветра.mp3
[15:19:08]   dataset: self_made  tempo: 107.7  energy: 0.142
[15:19:08] === STEP 3: run_selected_anchor_baseline ===
[15:19:36]   route_len:  7 переходов
[15:19:36]   route_mode: smooth
[15:19:36]   mean_score2: 1.0884
[15:19:36]   exit_t values:  [69.2, 80.6, 55.8, 44.3, 77.3, 67.9, 49.0]
[15:19:36]   entry_t values: [15.7, 45.8, 42.2, 24.8, 44.3, 40.7, 40.1]
[15:19:36] === STEP 4: transition policy preview ===
[15:19:36]   old policy types: {'micro_xfade': 4, 'short_xfade': 2, 'cut': 1}
[15:19:36]   new policy types: {'short_xfade': 3, 'micro_xfade': 3, 'long_xfade': 1}
[15:19:36] === STEP 5: save CSV artifacts ===
[15:19:36]   route/summary/candidates saved
[15:19:36] === STEP 6: WAV render (musical v2) ===
[15:19:36]   rendering 7 transitions -> E:\Диплом_Claude\outputs\renders\selfmade_transition_v2.wav
[15:19:44]   WAV: 45.2 MB, ~268s
[15:19:44]   body segments rendered: 3
[15:19:44] === STEP 7: save report ===
```

---
*2026-03-27 15:19*
