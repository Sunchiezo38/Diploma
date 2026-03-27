# Final Benchmark: selfmade_transition v6.x

**Дата:** 2026-03-28
**Скрипт:** `run_selfmade_transition_v6_15_full_benchmark.py`
**Корпус:** 60 авторских треков (self_made_inspect_v1)
**Seeds протестированы:** 43, 45, 49, 54

---

## Benchmark таблица

| seed | anchor | tempo | dwell | too_short | precue | continuity | vocal_dg | avg_score2 | duration |
|------|--------|-------|-------|-----------|--------|------------|----------|------------|----------|
| 43 | McEvoy - Wicked Game | 112.3 | 6/6 | 0 | 5/7 | PASS | 1/7 | 1.0906 | 264s |
| 45 | Aortaa - Sippin | 123.0 | 6/6 | 0 | **6/7** | PASS | 0/7 | **1.1224** | 200s |
| 49 | Gruppa Skryptonite | 136.0 | 5/6 | 0 | **6/7** | PASS | 4/7 | 1.0819 | 255s |
| **54** | **Tommee Profitt — In The End** | **152.0** | **6/6** | **0** | **7/7** | **PASS** | 4/7 | 1.0925 | **291s** |

**Условные обозначения:**
- `dwell` — число bridge-треков с body ≥ 4.0s (из N bridge)
- `too_short` — число bridge-треков с raw_dwell слишком малым для нормальных pre/post roll
- `precue` — число переходов с примененным pre-cue duck (-1.5dB / 0.5s), eff_pre ≥ 2.0s
- `vocal_dg` — число шагов с vocal downgrade (hr > 0.85 → single_phrase_blend/bass_swap заменён)
- `avg_score2` — среднее значение score2 по всем переходам маршрута

---

## Анализ по метрикам

### Precue coverage (приоритет #1)
| seed | precue | eff_pre ≥ 2.0s на всех шагах |
|------|--------|------------------------------|
| 43 | 5/7 | нет (steps 2-3 dwell-constrained) |
| 45 | 6/7 | нет (1 шаг constrained) |
| 49 | 6/7 | нет (1 шаг constrained) |
| **54** | **7/7** | **да** |

Только seed=54 обеспечивает precue duck на 100% переходов.

### Dwell quality
- seeds 43, 45, 54: 6/6 bridge-треков с достаточным dwell ✓
- seed 49: 5/6 (один bridge-трек с ограниченным body) ✗

### Route quality (avg_score2)
- seed=45: 1.1224 — наивысший (лучшее музыкальное сопряжение маршрута)
- seed=54: 1.0925 — второй
- seed=43: 1.0906 — третий
- seed=49: 1.0819 — наименьший

### Vocal downgrade
- seed=45: 0/7 — ни одного downgrade (все базовые стили уже безопасны)
- seed=43: 1/7 — один downgrade (McEvoy, hr=0.892)
- seed=54: 4/7 — четыре downgrade (высокий HR у всех треков seed=54)
- seed=49: 4/7 — четыре downgrade

---

## Рекомендация

### Лучший seed по совокупности метрик: **seed=54**

| критерий | seed=54 | комментарий |
|----------|---------|-------------|
| precue | **7/7** | единственный с полным покрытием |
| dwell | 6/6 | все bridge-треки с достаточным body |
| too_short | **0** | нет аномалий |
| continuity | **PASS** | нет перемотки |
| avg_score2 | 1.0925 | высокое музыкальное сопряжение |

**Anchor:** Tommee Profitt — In The End (Mellen Gi Remix-Slowed Down) [chill], 152.0 BPM
**WAV:** `selfmade_transition_v6_15_seed54_precue_subtle.wav` — 49.0 MB, ~291s

### Seed=45 как альтернатива
Если важен avg_score2 (1.1224, наивысший) и отсутствие vocal downgrade (0/7):
seed=45 (Aortaa — Sippin) — 6/7 precue, 6/6 dwell, avg_score2=1.1224.

---

## Технические параметры финального рендера (seed=54)

| параметр | значение |
|----------|----------|
| ANCHOR_SEED | 54 |
| VOCAL_HR_THRESHOLD | 0.85 |
| PRECUE duck_db | -1.5 dB |
| PRECUE duck_ramp_sec | 0.5s |
| PRE_ROLL_DEFAULT | 6.0s |
| POST_ROLL_DEFAULT | 6.0s |
| OLA_STITCH | 10ms cosine-tapered |
| Profile | asymmetric_expressive (a_pow=0.5, b_pow=1.8) |
| Filter curve | log_strong (hold=60%) |
| Bass swap mode | v2_duck80 (swap_pt=0.72) |
| WAV sample rate | 44100 Hz stereo |
| WAV duration | ~291s |
| WAV size | 49.0 MB |

---

## История ключевых решений (v6.0 → v6.15)

| версия | ключевое изменение | impact |
|--------|-------------------|--------|
| v6.0 | baseline DJ-pipeline (continuity v3, dwell v4, OLA v5) | continuity PASS |
| v6.2 | pre-cue duck (-1.5dB / 0.5s) | precue 4/7 |
| v6.6 | too_short_bridge fix (MIN_POST=2.0s при raw_dwell < threshold) | устранены аномалии |
| v6.7 | route reopt seed=42→43, 0 too_short | dwell 6/6 |
| v6.9 | vocal_risk detection (hr > 0.60, downgrade rules) | 1/7 downgrade |
| v6.11 | threshold hr: 0.60→0.85 (sweep v6.10) | vocal_risk 7/7→5/7 |
| v6.13 | seed sweep 43-60: seed=54 → 7/7 precue eligible | открыт seed=54 |
| v6.15 | full benchmark: seeds 43/45/49/54 | seed=54 = production winner |

---

*Сгенерировано: 2026-03-28. Данные: selfmade_transition_v6_15_benchmark.csv*
