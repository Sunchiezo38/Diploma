# selfmade_transition_v2_runtime_log

**Дата:** 2026-03-27 15:19  **Итог:** `READY`  **Elapsed:** 294s

## Статус

- **bundle**: OK (60/60, self_made only)
- **anchor**: OK: [chill] 7Б - Молодые ветра.mp3
- **route**: OK (7 переходов, mode=smooth)
- **csv**: OK
- **wav**: OK (45.2 MB, ~268s)

## Transition policy: old vs new

| step | old_type | old_fade | new_type | new_fade | reason |
|------|----------|----------|----------|----------|--------|
| 1 | micro_xfade | 1.0s | short_xfade | 4.0s | default_smooth |
| 2 | micro_xfade | 1.0s | micro_xfade | 3.0s | tempo_mismatch_12pct |
| 3 | micro_xfade | 1.0s | short_xfade | 4.0s | default_smooth |
| 4 | short_xfade | 4.2s | short_xfade | 4.0s | default_smooth |
| 5 | micro_xfade | 1.0s | micro_xfade | 3.0s | tempo_mismatch_12pct |
| 6 | cut | 0.2s | micro_xfade | 3.0s | tempo_mismatch_12pct |
| 7 | short_xfade | 4.2s | long_xfade | 6.0s | high_score_smooth |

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
