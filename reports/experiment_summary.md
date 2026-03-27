# Experiment Summary: selfmade_transition v6.x

**Дата:** 2026-03-28
**Проект:** E:\Диплом_Claude
**Контекст:** Алгоритмическая DJ-система — непрерывный микс 8 треков из авторской коллекции.

---

## Эволюция версий

| version | anchor_seed | dwell | precue | continuity | too_short | ключевое изменение |
|---------|-------------|-------|--------|------------|-----------|-------------------|
| v6.0 | 42 | 5/6 | 0/7 | PASS | 0 | baseline DJ-style: continuity v3 + dwell v4 + OLA seam v5 |
| v6.1 | 42 | 5/6 | 0/7 | PASS | 0 | style lab: balanced / expressive / bold профили |
| v6.2 | 42 | 5/6 | 4/7 | PASS | 0 | pre-cue duck: 3 варианта (-1.5dB, -3.0dB, score2≥1.10) |
| v6.3 | 42 | 5/6 | 4/7 | PASS | 0 | порог score2 relaxed: 1.10 → 0.90 для precue_firm |
| v6.4 | 42 | 5/6 | 4/7 | PASS | 0 | финальный кандидат seed=42: precue_subtle (-1.5dB/0.5s) |
| v6.5 | 42 | 5/6 | 4/7 | PASS | 1 | cursor analysis: step 4 cursor-clamp, steps 3+7 dwell-constrained |
| v6.6 | 42 | 5/6 | 4/7 | PASS | 1 | too_short_bridge fix: post_roll MIN при raw_dwell < threshold |
| v6.7 | 43 | 6/6 | 5/7 | PASS | 0 | route reopt: перебор seed 42–46, seed=43 — чистый маршрут |
| v6.8 | 43 | 6/6 | 5/7 | PASS | 0 | финальный рендер: baseline_expressive + precue_subtle |
| v6.9 | 43 | 6/6 | 5/7 | PASS | 0 | vocal_risk detection: hr>0.60 → downgrade single_phrase_blend/bass_swap |
| v6.10 | 43 | — | — | — | — | HR threshold sweep: 0.75/0.80/0.85 — оптимальный 0.85 |
| v6.11 | 43 | 6/6 | 5/7 | PASS | 0 | vocal threshold 0.60→0.85: vocal_risk 7/7→5/7, downgrade 1/7 |
| v6.12 | 43 | 6/6 | 5/7 | PASS | 0 | fade_trim experiment: eff_pre не меняется (cursor-determined) |
| v6.13 | scan | — | — | — | — | seed sweep 43-60: seed=54 → 7/7 precue eligible, 0 constrained |
| v6.15 | **54** | **6/6** | **7/7** | **PASS** | **0** | **full benchmark: seed=54 PRODUCTION WINNER** |

**Условные обозначения:**
- `dwell` — количество bridge-треков с достаточным dwell-временем (body ≥ 4.0s)
- `precue` — количество переходов с применённым pre-cue duck (из 7)
- `too_short` — количество bridge-треков с raw_dwell < (MIN_POST + MIN_PRE + fade) × rate

---

## Ключевые технические решения

### Архитектура рендера
- **Continuity v3**: курсоры `cursors[path]` монотонно растут — исключает перемотку аудио
- **Dwell v4**: per-transition оптимизация pre_roll/post_roll для bridge-треков
- **OLA seam v5**: 10ms cosine-таперированный стык на границах body-сегментов
- **Style v6.1 expressive**: `asymmetric_expressive` (a_pow=0.5, b_pow=1.8), `log_strong` filter, `v2_duck80` bass

### Pre-cue duck (v6.2–v6.8)
Gain-duck на последних `duck_ramp_sec` A-side до момента перехода.
Формула: `ramp = linspace(1.0, 10^(duck_db/20), n_ramp)` применяется к `a_seg[:, n_pre-n_ramp:n_pre]`.
Условие активации: `eff_pre ≥ 2.0s`.

### too_short_bridge fix (v6.6)
Условие: `raw_dwell < (MIN_POST_ROLL + MIN_PRE_ROLL + fade_sec) × rate_b`
Действие: `post_roll[i] = MIN_POST_ROLL`, `pre_roll[i+1] = MIN_PRE_ROLL`
Результат: cursor не уходит глубоко за exit_t bridge-трека.

### Route reoptimisation (v6.7)
Seed scan 42–46:

| seed | anchor | too_short | dwell_pass |
|------|--------|-----------|------------|
| 42 | 7Б — Молодые ветра | 1 (Lee Tonya) | 5/6 |
| **43** | **McEvoy — Wicked Game** | **0** | **6/6** |
| 44 | commonvoice — Weeping Dryads | 1 (KXLLSWXTCH) | 5/6 |
| 45 | Aortaa — Sippin | 0 | 6/6 |
| 46 | Mantus — Insel | 0 | 5/6 |

Выбран seed=43: max dwell_pass при zero too_short_bridge.

---

## Production candidate: v6.8 seed=43

**Anchor:** McEvoy — Wicked Game [chill], tempo=112.3 BPM
**Маршрут (8 треков):**
1. McEvoy — Wicked Game
2. Ma Ria — MORE
3. PHARAOH — ...
4. Mantus — Insel
5. rubchanskii — When You...
6. Tommee Profitt — In...
7. Atilla — ...
8. commonvoice — Weeping Dryads

**Метрики финального рендера:**

| метрика | baseline_expressive | precue_subtle |
|---------|--------------------|--------------:|
| continuity | PASS | PASS |
| dwell | 6/6 | 6/6 |
| too_short_bridge | 0 | 0 |
| precue applied | 0/7 | **5/7** |
| WAV size | 44.4 MB | 44.4 MB |
| duration | ~264s | ~264s |
| bodies rendered | 6 | 6 |

**Precue steps (seed=43):**
- Step 1: single_phrase_blend, eff_pre=6.0s, score2=1.200 ✓
- Step 2: phrase_fade, eff_pre=1.0s — skip (eff_pre < 2.0)
- Step 3: filter_fade, eff_pre=1.0s — skip (eff_pre < 2.0)
- Step 4: filter_fade, eff_pre=6.0s, score2=0.912 ✓
- Step 5: phrase_fade, eff_pre=6.0s, score2=1.093 ✓
- Step 6: phrase_fade, eff_pre=6.0s, score2=1.212 ✓
- Step 7: phrase_fade, eff_pre=6.0s, score2=0.949 ✓

---

## Вывод

**v6.15 seed=54 — ФИНАЛЬНЫЙ production candidate.**
**v6.8 seed=43 — резервный production candidate (первый чистый маршрут).**

Маршрут seed=43 решает все ключевые ограничения seed=42:
- Устранён Lee Tonya too_short_bridge (raw_dwell=2.04s)
- Dwell coverage улучшилась: 5/6 → 6/6
- Pre-cue coverage улучшилась: 4/7 → 5/7
- Continuity PASS сохранён на всех версиях

Система технически готова к демонстрации: два WAV-файла (`baseline_expressive` и `precue_subtle`) позволяют провести AB-сравнение на предзащите.

**Артефакты:**
- `outputs/renders/selfmade_transition_v6_8_baseline_expressive.wav` — контроль
- `outputs/renders/selfmade_transition_v6_8_precue_subtle.wav` — production version
- `outputs/tables/selfmade_transition_v6_8_all_style_diagnostics.csv` — полная диагностика
- `reports/selfmade_transition_v6_8_report.md` — детальный отчёт

---

*Сгенерировано автоматически. Git history: v6.0 → v6.8 в ветке `main`.*
