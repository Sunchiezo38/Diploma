# selfmade_transition_v3_runtime_log

**Дата:** 2026-03-27 15:47  **Итог:** `READY`  **Elapsed:** 37s

## Статус

- **bundle**: OK (60/60, self_made only, cache reused)
- **anchor**: OK: [chill] 7Б - Молодые ветра.mp3
- **route**: OK (7 transitions, mode=smooth)
- **csv**: OK
- **wav**: OK (41.1 MB, ~244s)
- **continuity**: PASS

## v1 vs v3 transitions

| step | old_type | new_type | eff_pre | cursor_clamped |
|------|----------|----------|---------|----------------|
| 1 | micro_xfade/1.0s | short_xfade/4.0s | 6.0s | False |
| 2 | micro_xfade/1.0s | micro_xfade/3.0s | 6.0s | True |
| 3 | micro_xfade/1.0s | short_xfade/4.0s | 2.41s | True |
| 4 | short_xfade/4.2s | short_xfade/4.0s | 0.0s | True |
| 5 | micro_xfade/1.0s | micro_xfade/3.0s | 6.0s | True |
| 6 | cut/0.2s | micro_xfade/3.0s | 6.0s | True |
| 7 | short_xfade/4.2s | long_xfade/6.0s | 2.11s | True |

## Лог
```
[15:47:00] === PRE-CHECK ===
[15:47:00]   SELF_MADE_INDEX: E:\Диплом\data\registry\self_made_inspect_v1\index_selfmade.csv  exists=True
[15:47:00]   Reusing analysis cache: selfmade_v2_cache (max_sec=90s)
[15:47:00]   Continuity fix: cursor-based body/outro/consecutive-transition start
[15:47:00] === STEP 1: load bundle (reuse v2 cache) ===
[15:47:01]   ok_df: 60  datasets: {'self_made': 60}
[15:47:01] === STEP 2: anchor ===
[15:47:01]   [chill] 7Б - Молодые ветра.mp3  tempo=107.7  energy=0.142
[15:47:01] === STEP 3: route ===
[15:47:28]   7 transitions, mode=smooth
[15:47:28]   exit_t:  [69.2, 80.6, 55.8, 44.3, 77.3, 67.9, 49.0]
[15:47:28]   entry_t: [15.7, 45.8, 42.2, 24.8, 44.3, 40.7, 40.1]
[15:47:28] === STEP 4: policy preview ===
[15:47:28]   v1 policy: {'micro_xfade': 4, 'short_xfade': 2, 'cut': 1}
[15:47:28]   v3 policy: {'short_xfade': 3, 'micro_xfade': 3, 'long_xfade': 1}
[15:47:28] === STEP 5: save CSV ===
[15:47:28] === STEP 6: render v3 (cursor-based) ===
[15:47:28]   rendering 7 transitions -> E:\Диплом_Claude\outputs\renders\selfmade_transition_v3.wav
[15:47:32]   [no-body] step 2 B=M4ND4RIN BE4TS PRODUCTION: body_start=53.7 body_end=50.5 diff=-3.1s
[15:47:32]   [cursor-clamp] step 3 A=M4ND4RIN BE4TS PRODUCTION: ideal=50.5 clamped=53.7 eff_pre=2.4s
[15:47:33]   [no-body] step 3 B=Lee Tonya - Тебе.mp3: body_start=51.4 body_end=38.8 diff=-12.6s
[15:47:33]   [cursor-clamp] step 4 A=Lee Tonya - Тебе.mp3: ideal=38.8 clamped=51.4 eff_pre=0.0s
[15:47:35]   [no-body] step 6 B=alt-J - Intro.mp3: body_start=47.4 body_end=44.5 diff=-2.9s
[15:47:36]   [cursor-clamp] step 7 A=alt-J - Intro.mp3: ideal=44.5 clamped=47.4 eff_pre=2.1s
[15:47:37]   WAV: 41.1 MB, ~244s
[15:47:37]   body segments: 3
[15:47:37] === STEP 7: acceptance checks ===
[15:47:37]   total segments:     19
[15:47:37]   monotonic_ok=False: 0
[15:47:37]   rewind_sec > 0.05s: 0
[15:47:37]   body segments:      3
[15:47:37]   CONTINUITY: PASS - no rewinds, all monotonic
[15:47:37] === STEP 8: save report ===
```

---
*2026-03-27 15:47*
