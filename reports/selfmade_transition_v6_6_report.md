# selfmade_transition_v6_6_report

**Дата:** 2026-03-27 23:32  **Статус:** `PARTIAL`  **Elapsed:** 42s

**scipy:** available

## Fix: too_short_bridge

Если `raw_dwell < (MIN_POST_ROLL + MIN_PRE_ROLL + fade_sec) * rate_b`,
dwell_analysis устанавливает `post_roll[i]=MIN_POST_ROLL`, `pre_roll[i+1]=MIN_PRE_ROLL`.
Это предотвращает избыточное продвижение cursor за exit_t следующего шага.

## Too-short bridges detected

| step | track | raw_dwell | post_roll | pre_next | reason |
|------|-------|-----------|-----------|----------|--------|
| 3 | Lee Tonya - Тебе.mp3 | 2.043s | 2.0s | 1.0s | too_short_bridge_raw_dwell=2.04s |

## Step 4 before vs after fix

| metric | v6.4 (bug) | v6.6 (fix) |
|--------|-----------|-----------|
| post_roll step3 Lee Tonya | 6.0s | 2.0s |
| pre_roll step4 Lee Tonya | 6.0s | 1.0s |
| step4 eff_pre | 0.0s | 0.0s |
| step4 clamp_sec | 13.54s | ~4.37s |
| note | cursor > exit_t (unavoidable) | cursor > exit_t (unavoidable) |

## Transitions

| step | style | fade | eff_pre | score2 | precue |
|------|-------|------|---------|--------|--------|
| 1 | phrase_fade | 5.0s | 6.0s | 1.130 | YES (-1.5dB) |
| 2 | filter_fade | 4.0s | 6.0s | 1.047 | YES (-1.5dB) |
| 3 | phrase_fade | 5.0s | 1.0s | 1.105 | no |
| 4 | phrase_fade | 5.0s | 0.0s | 1.065 | no |
| 5 | filter_fade | 4.0s | 6.0s | 1.011 | YES (-1.5dB) |
| 6 | bass_swap | 5.0s | 6.0s | 0.974 | YES (-1.5dB) |
| 7 | single_phrase_blend | 8.5s | 1.0s | 1.286 | no |

## Status

| key | value |
|-----|-------|
| bundle | OK (60/60) |
| anchor | OK: [chill] 7Б - Молодые ветра.mp3 |
| route | OK (7 transitions, mode=smooth) |
| dwell | OK (5/6 pass, 1 too_short_bridge fixed) |
| csv_shared | OK |
| wav | OK (41.0 MB, ~244s, continuity=PASS, precue=4/7) |
| continuity | PASS |
| precue_applied | 4/7 steps |