# selfmade_transition_v3_report

**Дата:** 2026-03-27 15:47  **Статус:** `READY`  **Elapsed:** 37s

## Continuity fix summary

| Bug | v2 | v3 fix |
|-----|-----|--------|
| body_start formula | `entry_t + post_roll*rate` | `cursor[B]` |
| outro_start formula | `entry_t + post_roll*rate` | `cursor[last_B]` |
| consecutive trans A-start | `exit_t - pre_roll*rate` | `max(ideal, cursor)` |

## Статус

| Шаг | Статус |
|-----|--------|
| bundle | OK (60/60, self_made only, cache reused) |
| anchor | OK: [chill] 7Б - Молодые ветра.mp3 |
| route | OK (7 transitions, mode=smooth) |
| csv | OK |
| wav | OK (41.1 MB, ~244s) |
| continuity | PASS |

## Route

| Переходов | 7 |  route_mode | smooth |
| mean_score2 | 1.0884 |  |  |

### Треки

1. `7Б - Молодые ветра.mp3`
2. `slowme - empty.mp3`
3. `M4ND4RIN BE4TS PRODUCTION - Поговори с тишиной.mp3`
4. `Lee Tonya - Тебе.mp3`
5. `Meimuna - Voyage Voyage.mp3`
6. `KXLLSWXTCH - WASTE.mp3`
7. `alt-J - Intro.mp3`
8. `JJ - My Life.mp3`

## Transition diagnostics

| # | A | B | old | new | eff_pre | reason | clamped |
|---|---|---|-----|-----|---------|--------|---------|
| 1 | 7Б - Молодые ветра | slowme - empty.mp3 | micro_xfade/1.0s | short_xfade/4.0s | 6.0s | default_smooth | False |
| 2 | slowme - empty.mp3 | M4ND4RIN BE4TS PRO | micro_xfade/1.0s | micro_xfade/3.0s | 6.0s | tempo_mismatch_12pct | False |
| 3 | M4ND4RIN BE4TS PRO | Lee Tonya - Тебе.m | micro_xfade/1.0s | short_xfade/4.0s | 2.41s | default_smooth | True |
| 4 | Lee Tonya - Тебе.m | Meimuna - Voyage V | short_xfade/4.2s | short_xfade/4.0s | 0.0s | default_smooth | True |
| 5 | Meimuna - Voyage V | KXLLSWXTCH - WASTE | micro_xfade/1.0s | micro_xfade/3.0s | 6.0s | tempo_mismatch_12pct | True |
| 6 | KXLLSWXTCH - WASTE | alt-J - Intro.mp3 | cut/0.2s | micro_xfade/3.0s | 6.0s | tempo_mismatch_12pct | True |
| 7 | alt-J - Intro.mp3 | JJ - My Life.mp3 | short_xfade/4.2s | long_xfade/6.0s | 2.11s | high_score_smooth | True |

## Continuity segments

| step | kind | track | orig_start | orig_end | heard | mono_ok | rewind |
|------|------|-------|-----------|---------|-------|---------|--------|
| 1 | intro | 7Б - Молодые ветра.mp3 | 38.219 | 63.219 | 25.05s | True | 0.0 |
| 2 | trans_a | 7Б - Молодые ветра.mp3 | 63.219 | 73.219 | 10.0s | True | 0.0 |
| 3 | trans_b | slowme - empty.mp3 | 15.743 | 25.326 | 10.0s | True | 0.0 |
| 4 | body | slowme - empty.mp3 | 25.326 | 74.846 | 51.725s | True | 0.0 |
| 5 | trans_a | slowme - empty.mp3 | 74.846 | 83.471 | 9.0s | True | 0.0 |
| 6 | trans_b | M4ND4RIN BE4TS PRODUCT | 45.813 | 53.688 | 9.0s | True | 0.0 |
| 7 | trans_a | M4ND4RIN BE4TS PRODUCT | 53.688 | 59.298 | 6.411s | True | 0.0 |
| 8 | trans_b | Lee Tonya - Тебе.mp3 | 42.214 | 51.381 | 10.0s | True | 0.0 |
| 9 | trans_a | Lee Tonya - Тебе.mp3 | 51.381 | 55.047 | 4.0s | True | 0.0 |
| 10 | trans_b | Meimuna - Voyage Voyag | 24.776 | 33.942 | 10.0s | True | 0.0 |
| 11 | body | Meimuna - Voyage Voyag | 33.942 | 71.753 | 41.302s | True | 0.0 |
| 12 | trans_a | Meimuna - Voyage Voyag | 71.753 | 80.003 | 9.0s | True | 0.0 |
| 13 | trans_b | KXLLSWXTCH - WASTE.mp3 | 44.28 | 51.78 | 9.0s | True | 0.0 |
| 14 | body | KXLLSWXTCH - WASTE.mp3 | 51.78 | 62.918 | 13.426s | True | 0.0 |
| 15 | trans_a | KXLLSWXTCH - WASTE.mp3 | 62.918 | 70.418 | 9.0s | True | 0.0 |
| 16 | trans_b | alt-J - Intro.mp3 | 40.681 | 47.431 | 9.0s | True | 0.0 |
| 17 | trans_a | alt-J - Intro.mp3 | 47.431 | 53.517 | 8.115s | True | 0.0 |
| 18 | trans_b | JJ - My Life.mp3 | 40.054 | 49.054 | 12.0s | True | 0.0 |
| 19 | outro | JJ - My Life.mp3 | 49.054 | 60.304 | 15.0s | True | 0.0 |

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
