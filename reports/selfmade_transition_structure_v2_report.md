# Structure-Aware v2 Report — Smart Drop

**Дата:** 2026-03-28
**Seed:** 54
**Вариант:** precue_subtle

---

## Сравнение: v2 vs v1 vs v6.15

| метрика | v2 (smart drop) | v1 (entry_t shift) | v6.15 seed54 |
|---------|-----------------|--------------------|--------------|
| drop applied | **5/7** | 4/7 | — |
| precue applied | 7/7 | 5/7 | 7/7 |
| dwell pass | 6/6 | 6/6 | 6/6 |
| too_short_bridge | 0 | 0 | 0 |
| continuity | **PASS** | PASS | PASS |
| WAV duration | **291s** | 216s | 291s |
| WAV size | 49.0 MB | 36.3 MB | 49.0 MB |

## Механика v2

В отличие от v1 (изменение `entry_t` в route_df), v2 только меняет
ОТКУДА читается b_seg в xfade, оставляя cursor_B и body нетронутыми:

```python
# v1: изменяет entry_t → cursor сдвигается → body укорачивается
entry_t = drop_sec  # меняет route_df

# v2: cursor и body как в v6.15, только аудио xfade от drop
b_read_from = drop_sec    # только чтение аудио
b_seg = read(path, b_read_from, b_heard)  # слышим drop в xfade
set_cursor(B, entry_t + b_heard)          # cursor от entry_t (неизменён)
body_start = cursor = entry_t + b_heard   # body полная длина
```

**Музыкальный эффект:** body играет content от entry_t+b_heard, который
может включать drop снова. Слушатель слышит drop в xfade (fade-in),
затем body проигрывает трек начиная с entry_t+b_heard — drop может
прозвучать дважды (DJ «drop tease» техника).

## Per-step детали

| step | B_track | entry_t | drop_sec | b_read_from | drop_applied | precue |
|------|---------|---------|----------|-------------|-------------|--------|
| 1 | Atilla - В самолете.mp3 | 21.1s | 48.9s | 48.9s | ✓ | ✓ |
| 2 | commonvoice - Weeping Dryads | 36.3s | 36.3s | 36.3s | ✗ | ✓ |
| 3 | Samus - Together Forever.mp3 | 45.0s | 67.3s | 67.3s | ✓ | ✓ |
| 4 | Berner - Miss Me (feat. Wiz  | 30.5s | 55.6s | 55.6s | ✓ | ✓ |
| 5 | Mos Elian - Улетаю (feat. Ba | 38.2s | 81.5s | 81.5s | ✓ | ✓ |
| 6 | JJ - My Life.mp3 | 41.6s | 41.6s | 41.6s | ✗ | ✓ |
| 7 | alt-J - Intro.mp3 | 34.0s | 81.4s | 81.4s | ✓ | ✓ |

---

*Сгенерировано автоматически.*
