# selfmade_transition_v6_5_cursor_analysis_report

**Дата:** 2026-03-27 23:14  **Статус:** `READY`  **Elapsed:** 29s


## Вопрос

Почему steps 3 и 4 cursor-clamped?

Что именно блокирует pre-roll на этих шагах?


## Ответ: механизм cursor-clamp

Курсор `cursors[path]` монотонно возрастает — он фиксирует крайнюю правую позицию,
до которой трек уже был воспроизведён. Если на следующем шаге тот же трек
нужен как A-сторона, а ideal_a_start < cursor, используется cursor: eff_pre сокращается.


## Все шаги: summary

| step | A | B | eff_pre | clamp_sec | cursor_before | ideal_start | style | clamped |
|------|---|---|---------|-----------|---------------|-------------|-------|---------|
| 1 | 7Б - Молодые вет | slowme - empty.m | 6.00s | 0.00s | 63.22s | 63.22s | phrase_fade | no |
| 2 | slowme - empty.m | M4ND4RIN BE4TS P | 6.00s | 0.00s | 26.29s | 74.85s | filter_fade | no |
| 3 | M4ND4RIN BE4TS P | Lee Tonya - Тебе | 1.00s | 0.00s | 51.06s | 54.92s | phrase_fade | no |
| 4 | Lee Tonya - Тебе | Meimuna - Voyage | 0.00s | 13.54s | 52.30s | 38.76s | phrase_fade | **YES** |
| 5 | Meimuna - Voyage | KXLLSWXTCH - WAS | 6.00s | 0.00s | 34.86s | 71.75s | filter_fade | no |
| 6 | KXLLSWXTCH - WAS | alt-J - Intro.mp | 6.00s | 0.00s | 52.61s | 62.92s | bass_swap | no |
| 7 | alt-J - Intro.mp | JJ - My Life.mp3 | 1.00s | 0.00s | 45.93s | 48.27s | single_phrase_blend | no |

## Детальный разбор clamped шагов

### Step 4: Lee Tonya - Тебе.mp3 → Meimuna - Voyage Voyage.mp3

- **exit_t**: 44.257s  **entry_t**: 24.776s
- **rate_a**: 0.9167  (playback speedup factor)
- **pre_roll_used**: 6.0s
- **ideal_a_start**: 38.757s  (= exit_t - pre_roll * rate_a)
- **cursor_a_before**: 52.297s  ← курсор уже здесь
- **clamp_sec**: 13.540s  (cursor опережает ideal на столько)
- **a_start** (used): 52.297s
- **eff_pre** (actual): 0.000s  (вместо 6.0s)
- **Причина clamp**: step3_used_Lee Tonya - Тебе_as_B (post_roll=6.0s+fade=4.0s)

- **Это bridge-трек**: raw_dwell=52.477s
- **body_available**: 40.248s

## Вывод

| step | причина |
|------|---------|
| 4 (Lee Tonya - Тебе.mp3) | step3_used_Lee Tonya - Тебе_as_B (post_roll=6.0s+fade=4.0s) |

## Возможные решения (не реализованы в v6.5)

| Подход | Эффект | Риск |
|--------|--------|------|
| Уменьшить post_roll шага, предшествующего clamped | Освободить pre-roll следующего шага | Короткий body у bridge-трека |
| Уменьшить fade_sec на clamped шаге | Нужен меньший eff_pre | Короче crossfade |
| Route-layer: заменить bridge-трек с коротким raw_dwell | Убрать constraint | Нарушает стабильность маршрута |
| Принять как render-layer constraint | Ничего не менять | Нет |

## Status

| key | value |
|-----|-------|
| bundle | OK (60/60) |
| anchor | OK: 7Б - Молодые ветра.mp3 |
| route | OK (7 transitions) |
| dwell | OK (5/6 pass) |
| cursor_sim | OK (7 steps, 1 clamped) |
| route_csv | OK |
| cursor_csv | OK |
| dwell_csv | OK |