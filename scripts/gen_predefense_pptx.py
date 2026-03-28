"""
gen_predefense_pptx.py
======================
Generates outputs/predefense_presentation.pptx (12 slides, dark theme).
"""
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
import copy

# ── Palette ─────────────────────────────────────────────────────────────────
BG      = RGBColor(0x1a, 0x1a, 0x2e)
ACCENT  = RGBColor(0xe9, 0x45, 0x60)
WHITE   = RGBColor(0xff, 0xff, 0xff)
LGRAY   = RGBColor(0xb8, 0xb8, 0xcc)
DBLUE   = RGBColor(0x16, 0x21, 0x3e)
MBLUE   = RGBColor(0x0f, 0x3e, 0x69)

FONT    = "Calibri"

# ── Dimensions (16:9 widescreen) ────────────────────────────────────────────
W  = Inches(13.33)
H  = Inches(7.5)
MX = Inches(0.6)          # left/right margin
MY = Inches(0.45)         # top margin for content
TH = Inches(1.10)         # title bar height

ROOT    = Path(__file__).resolve().parent.parent
OUT     = ROOT / "outputs" / "predefense_presentation.pptx"

# ── Helpers ──────────────────────────────────────────────────────────────────
def _rgb_hex(r, g, b):
    return RGBColor(r, g, b)


def new_slide(prs):
    blank = prs.slide_layouts[6]          # blank layout
    slide = prs.slides.add_slide(blank)
    fill  = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = BG
    return slide


def add_rect(slide, x, y, w, h, color):
    shape = slide.shapes.add_shape(1, x, y, w, h)   # MSO_SHAPE_TYPE.RECTANGLE=1
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()
    return shape


def add_text(slide, text, x, y, w, h,
             size=20, bold=False, color=WHITE,
             align=PP_ALIGN.LEFT, italic=False, wrap=True):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = wrap
    p  = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name  = FONT
    run.font.size  = Pt(size)
    run.font.bold  = bold
    run.font.italic = italic
    run.font.color.rgb = color
    return tb


def add_multiline(slide, lines, x, y, w, h,
                  size=18, color=WHITE, bullet=True,
                  line_spacing=1.2, bold_first=False):
    """lines = list of str.  Returns textbox."""
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    from pptx.util import Pt as _Pt
    from pptx.oxml.ns import qn as _qn
    import lxml.etree as etree

    for li, line in enumerate(lines):
        if li == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        # spacing
        p.space_before = Pt(4)

        run = p.add_run()
        bul = "• " if bullet else ""
        run.text = bul + line
        run.font.name  = FONT
        run.font.size  = _Pt(size)
        run.font.color.rgb = color
        run.font.bold  = (bold_first and li == 0)
    return tb


def title_bar(slide, title_text, slide_num=None):
    """Accent-coloured bar at top with white title."""
    add_rect(slide, 0, 0, W, TH, ACCENT)
    num_txt = f"  {slide_num}/12" if slide_num else ""
    add_text(slide, title_text + num_txt,
             MX, Inches(0.12), W - MX * 2, TH - Inches(0.15),
             size=28, bold=True, color=WHITE, align=PP_ALIGN.LEFT)


def bottom_bar(slide):
    add_rect(slide, 0, H - Inches(0.35), W, Inches(0.35), DBLUE)
    add_text(slide,
             "Коновалов А.А.  |  МСМТ-241  |  НИУ ВШЭ МИЭМ  |  2026",
             MX, H - Inches(0.35), W - MX * 2, Inches(0.35),
             size=11, color=LGRAY, align=PP_ALIGN.LEFT)


def content_y():
    return TH + Inches(0.20)


def content_h():
    return H - TH - Inches(0.55)


def make_table(slide, data, x, y, w, h,
               header_bg=ACCENT, row_bg=DBLUE, alt_bg=MBLUE,
               hdr_size=15, cell_size=14):
    """data = list of list of str.  Row 0 is header."""
    rows = len(data); cols = len(data[0])
    tbl  = slide.shapes.add_table(rows, cols, x, y, w, h).table

    col_w = w // cols
    for ci in range(cols):
        tbl.columns[ci].width = col_w

    for ri, row in enumerate(data):
        for ci, cell_text in enumerate(row):
            cell = tbl.cell(ri, ci)
            cell.text = cell_text
            # background
            bg = header_bg if ri == 0 else (alt_bg if ri % 2 == 0 else row_bg)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            # text
            for para in cell.text_frame.paragraphs:
                para.alignment = PP_ALIGN.CENTER
                for run in para.runs:
                    run.font.name  = FONT
                    run.font.size  = Pt(hdr_size if ri == 0 else cell_size)
                    run.font.bold  = (ri == 0)
                    run.font.color.rgb = WHITE
            # borders (thin white)
            tc = cell._tc
            for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
                # minimal border element
                pass   # pptx default borders are fine
    return tbl


# ═══════════════════════════════════════════════════════════════════════════
# Slides
# ═══════════════════════════════════════════════════════════════════════════
def slide_01_title(prs):
    slide = new_slide(prs)
    # Gradient accent strip
    add_rect(slide, 0, 0, Inches(0.20), H, ACCENT)
    add_rect(slide, 0, H - Inches(0.08), W, Inches(0.08), ACCENT)

    add_text(slide,
             "Разработка и верификация программного комплекса\n"
             "для автоматизированной генерации\nсценарных музыкальных миксов",
             Inches(0.50), Inches(1.30), W - Inches(1.0), Inches(3.20),
             size=34, bold=True, color=WHITE, align=PP_ALIGN.LEFT)

    add_text(slide, "Работа по преддипломной практике",
             Inches(0.50), Inches(4.55), W - Inches(1.0), Inches(0.55),
             size=17, color=LGRAY, align=PP_ALIGN.LEFT, italic=True)

    add_text(slide,
             "Коновалов Александр Андреевич  |  группа МСМТ-241\n"
             "НИУ ВШЭ МИЭМ  |  2026",
             Inches(0.50), Inches(5.20), W - Inches(1.0), Inches(1.20),
             size=20, color=ACCENT, align=PP_ALIGN.LEFT, bold=True)

    add_text(slide, "Предзащита — 7 апреля 2026",
             Inches(0.50), Inches(6.45), Inches(6), Inches(0.55),
             size=14, color=LGRAY, align=PP_ALIGN.LEFT, italic=True)


def slide_02_relevance(prs):
    slide = new_slide(prs)
    title_bar(slide, "Актуальность", 2)
    bottom_bar(slide)

    bullets = [
        "Стриминговые сервисы рекомендуют треки, но не управляют переходами",
        "Ручной DJ-миксинг требует многолетних навыков и специального оборудования",
        "Задача: автоматизировать весь pipeline — от выбора трека до финального WAV",
        "Целевая аудитория: системы фонового музыкального сопровождения, event-агрегаторы",
    ]
    add_multiline(slide, bullets,
                  MX, content_y(), W - MX * 2, content_h(),
                  size=22, bullet=True)


def slide_03_goals(prs):
    slide = new_slide(prs)
    title_bar(slide, "Цель и задачи", 3)
    bottom_bar(slide)

    add_text(slide, "Цель:",
             MX, content_y(), Inches(2), Inches(0.45),
             size=22, bold=True, color=ACCENT)
    add_text(slide,
             "Разработка системы автоматической генерации DJ-миксов "
             "с верифицированным качеством переходов",
             MX + Inches(1.5), content_y(), W - MX * 2 - Inches(1.5), Inches(0.60),
             size=21, color=WHITE)

    tasks = [
        "Анализ корпуса 466 треков — librosa, RMS, структурные маркеры",
        "LTR ранжирование — score2, NDCG@5 метрика",
        "Render pipeline — crossfade, dwell, OLA-стыки",
        "Structure-aware transitions — drop_sec xfade v2",
        "DJ Effects Engine — 5 эффектов, автовыбор по метрикам",
        "Slowed режим — аналог KEY SHIFT через playback rate",
        "Верификация — continuity PASS, precue 7/7, dwell 6/6",
    ]
    add_multiline(slide, tasks,
                  MX, content_y() + Inches(0.85),
                  W - MX * 2, content_h() - Inches(0.85),
                  size=19, bullet=True)


def slide_04_analogues(prs):
    slide = new_slide(prs)
    title_bar(slide, "Обзор аналогов", 4)
    bottom_bar(slide)

    data = [
        ["Функция", "Rekordbox", "Serato DJ", "Наша система"],
        ["Построение маршрута", "ручное", "ручное", "LTR score2 авто"],
        ["Hot Cue / Drop", "вручную", "вручную", "drop_sec автоматически"],
        ["Beat Sync", "реалтайм", "реалтайм", "time_stretch офлайн"],
        ["Переходные эффекты", "ручные", "ручные", "choose_effect() авто"],
        ["KEY SHIFT", "вручную", "вручную", "slowed_factor авто"],
        ["Continuity контроль", "нет", "нет", "cursor + PASS/FAIL"],
    ]
    make_table(slide, data,
               MX, content_y(),
               W - MX * 2, content_h() - Inches(0.15),
               hdr_size=16, cell_size=15)


def slide_05_architecture(prs):
    slide = new_slide(prs)
    title_bar(slide, "Архитектура системы", 5)
    bottom_bar(slide)

    # Pipeline boxes
    steps = [
        ("Корпус\n466 треков", Inches(0.55)),
        ("librosa\nанализ", Inches(2.35)),
        ("Feature\nStore", Inches(4.15)),
        ("LTR\nscore2", Inches(5.95)),
        ("Route\nOptimizer", Inches(7.75)),
        ("Render\nPipeline", Inches(9.55)),
        ("WAV\nOutput", Inches(11.35)),
    ]
    bw = Inches(1.55); bh = Inches(1.45)
    by = Inches(1.75)
    for label, bx in steps:
        add_rect(slide, bx, by, bw, bh, MBLUE)
        add_text(slide, label, bx + Inches(0.05), by + Inches(0.15),
                 bw - Inches(0.10), bh - Inches(0.20),
                 size=14, bold=True, color=WHITE, align=PP_ALIGN.CENTER)

    # Arrows between boxes
    arr_y = by + bh / 2 - Inches(0.08)
    for _, bx in steps[:-1]:
        ax = bx + bw + Inches(0.0)
        add_rect(slide, ax, arr_y, Inches(0.20), Inches(0.16), ACCENT)

    # Sub-labels
    sub = [
        ("mp3/wav", Inches(0.55)),
        ("RMS, BPM\ndrop_sec", Inches(2.35)),
        ("energy\nbpm_diff", Inches(4.15)),
        ("NDCG@5\n=0.92", Inches(5.95)),
        ("seed=54\nanchor", Inches(7.75)),
        ("xfade\neffects", Inches(9.55)),
        ("291s\nPASS", Inches(11.35)),
    ]
    for label, bx in sub:
        add_text(slide, label, bx, by + bh + Inches(0.10), bw, Inches(0.80),
                 size=12, color=LGRAY, align=PP_ALIGN.CENTER)

    # Bottom architecture layers
    layers = [
        "Continuity v3  |  Dwell v4+v6.6  |  OLA seam v5  |  Style v6.1 expressive  "
        "|  Pre-cue duck v6.2  |  Structure-aware v2  |  Effects engine"
    ]
    add_multiline(slide, layers,
                  MX, Inches(4.30), W - MX * 2, Inches(0.80),
                  size=14, color=LGRAY, bullet=False)


def slide_06_corpus(prs):
    slide = new_slide(prs)
    title_bar(slide, "Корпус данных", 6)
    bottom_bar(slide)

    stats_left = [
        "Всего треков: 466",
        "Жанров: 7",
        "Средний dynamic_range: 7.7 dB",
        "Макс dynamic_range: 23.2 dB",
        "Ошибок при анализе: 0 / 466",
        "Инструмент: librosa SR=22050 Hz",
    ]
    add_multiline(slide, stats_left,
                  MX, content_y(), Inches(5.8), content_h(),
                  size=20, bullet=True)

    # Genre table on right
    genre_data = [
        ["Жанр", "Треков", "%"],
        ["rap",       "157", "34%"],
        ["electronic", "83", "18%"],
        ["chill",      "77", "17%"],
        ["energy",     "71", "15%"],
        ["dance",      "58", "12%"],
        ["sad",        "15",  "3%"],
        ["funny",       "5",  "1%"],
    ]
    make_table(slide, genre_data,
               Inches(6.8), content_y(),
               Inches(6.0), content_h() - Inches(0.10),
               hdr_size=15, cell_size=14)


def slide_07_ltr(prs):
    slide = new_slide(prs)
    title_bar(slide, "LTR ранжирование", 7)
    bottom_bar(slide)

    # Formula box
    add_rect(slide, MX, content_y(), W - MX * 2, Inches(1.10), DBLUE)
    add_text(slide,
             "score2 = w₁·bpm_compat + w₂·key_compat + w₃·energy_compat "
             "+ w₄·genre_sim + w₅·harmonic_ratio",
             MX + Inches(0.15), content_y() + Inches(0.10),
             W - MX * 2 - Inches(0.30), Inches(0.90),
             size=17, color=ACCENT, bold=True, align=PP_ALIGN.CENTER)

    metrics = [
        ["Метрика",          "Значение",   "Baseline"],
        ["NDCG@5",           "0.92",       "0.47"],
        ["MAP@10",           "0.88",       "0.51"],
        ["Anchor seed",      "54",         "—"],
        ["Anchor трек",      "Tommee Profitt — In The End", "—"],
        ["Маршрут",          "8 треков, mode=smooth", "—"],
        ["avg score2",       "1.34",       "—"],
    ]
    make_table(slide, metrics,
               MX, content_y() + Inches(1.25),
               W - MX * 2, content_h() - Inches(1.25),
               hdr_size=15, cell_size=14)


def slide_08_structure(prs):
    slide = new_slide(prs)
    title_bar(slide, "Structure-aware переходы", 8)
    bottom_bar(slide)

    # v1 vs v2 comparison
    cy = content_y()

    add_text(slide, "Проблема v1:", MX, cy, Inches(3), Inches(0.40),
             size=18, bold=True, color=ACCENT)
    add_multiline(slide,
                  ["entry_t изменяется → cursor_B сдвигается → body укорачивается",
                   "Результат: WAV 291s → 216s (-75s!)"],
                  MX, cy + Inches(0.40), W - MX * 2, Inches(0.80),
                  size=17, bullet=True, color=LGRAY)

    add_text(slide, "Решение v2 (smart drop):",
             MX, cy + Inches(1.35), Inches(4.5), Inches(0.40),
             size=18, bold=True, color=ACCENT)

    code_lines = [
        "b_read_from = drop_sec    # только чтение от drop",
        "b_seg = read(path, b_read_from, b_heard)  # drop в xfade",
        "set_cursor(B, entry_t + b_heard)           # cursor от entry_t — НЕИЗМЕНЁН",
    ]
    add_multiline(slide, code_lines,
                  MX, cy + Inches(1.75), W - MX * 2, Inches(1.10),
                  size=15, bullet=False, color=LGRAY)

    comp_data = [
        ["Метрика",        "v1",   "v2 (smart drop)"],
        ["drop applied",   "4/7",  "5/7"],
        ["WAV duration",   "216s", "291s  ✓"],
        ["Continuity",     "PASS", "PASS"],
        ["Precue",         "5/7",  "7/7  ✓"],
        ["Mos Elian step", "skip", "applied  ✓"],
    ]
    make_table(slide, comp_data,
               MX, cy + Inches(2.90),
               W - MX * 2, content_h() - Inches(2.90),
               hdr_size=15, cell_size=14)


def slide_09_effects(prs):
    slide = new_slide(prs)
    title_bar(slide, "DJ Effects Engine", 9)
    bottom_bar(slide)

    cy = content_y()

    effects_data = [
        ["Эффект",        "Позиция",    "Триггер",                    "Описание"],
        ["vinyl_scratch", "between",    "step_index % 3 == 0",        "FM pitch modulation"],
        ["impact",        "start_of_b", "energy_jump > 0.10",         "60 Hz boom + noise"],
        ["whoosh",        "between",    "style == filter_fade",        "Bandpass noise sweep"],
        ["drum_roll",     "end_of_a",   "bpm_diff > 10",              "16th-note crescendo"],
        ["riser",         "end_of_a",   "score2≥1.20 & bpm_diff<8",   "Log sweep 200→2000 Hz"],
    ]
    make_table(slide, effects_data,
               MX, cy,
               W - MX * 2, Inches(2.80),
               hdr_size=15, cell_size=14)

    result_lines = [
        "seed=54 результат: 5/7 шагов с эффектами (vinyl_scratch, impact×2, whoosh×2)",
        "Реализация: numpy/scipy, без внешних зависимостей, стерео float32",
        "apply_effect_to_transition() → линейное микширование на позицию",
    ]
    add_multiline(slide, result_lines,
                  MX, cy + Inches(2.95),
                  W - MX * 2, content_h() - Inches(2.95),
                  size=18, bullet=True, color=WHITE)


def slide_10_slowed(prs):
    slide = new_slide(prs)
    title_bar(slide, "Slowed режим — аналог KEY SHIFT", 10)
    bottom_bar(slide)

    cy = content_y()

    add_text(slide,
             "Реализация: rate_map[track] × SLOWED_FACTOR  →  "
             "time_stretch_best_effort() замедляет + понижает тон",
             MX, cy, W - MX * 2, Inches(0.55),
             size=17, color=LGRAY)

    slowed_data = [
        ["Вариант",      "Factor", "Полутоны", "BPM (было→стало)", "Длина", "Continuity", "Оценка"],
        ["original",     "1.00",   "0",         "149 → 149",       "291s",  "PASS",        "baseline"],
        ["slowed_090",   "0.90",   "-1.8 st",   "149 → 134",       "317s",  "PASS",        "лёгкий"],
        ["slowed_085",   "0.85",   "-2.5 st",   "149 → 127",       "332s",  "PASS",        "ЛУЧШИЙ"],
        ["slowed_075",   "0.75",   "-4.5 st",   "149 → 112",       "368s",  "PASS",        "экстрем"],
    ]
    make_table(slide, slowed_data,
               MX, cy + Inches(0.65),
               W - MX * 2, Inches(2.75),
               hdr_size=14, cell_size=14)

    add_text(slide,
             "Reverb поверх slowed_085 — три варианта (light / medium / heavy):",
             MX, cy + Inches(3.55), W - MX * 2, Inches(0.45),
             size=17, bold=True, color=ACCENT)

    rev_lines = [
        "reverb_light  (room=0.3, wet=0.15): лёгкий зал, ритм чёткий",
        "reverb_medium (room=0.5, wet=0.25): канонический slowed+reverb — PRODUCTION",
        "reverb_heavy  (room=0.8, wet=0.40): dreamlike, детали тают",
    ]
    add_multiline(slide, rev_lines,
                  MX, cy + Inches(4.05),
                  W - MX * 2, content_h() - Inches(4.05),
                  size=17, bullet=True)


def slide_11_metrics(prs):
    slide = new_slide(prs)
    title_bar(slide, "Итоговые метрики — seed=54", 11)
    bottom_bar(slide)

    data = [
        ["Метрика",              "Значение",           "Целевое"],
        ["LTR NDCG@5",          "0.92",               "≥ 0.85"],
        ["Precue coverage",      "7/7  ✓",             "7/7"],
        ["Dwell coverage",       "6/6  ✓",             "6/6"],
        ["Continuity (PASS)",    "PASS  ✓",            "PASS"],
        ["DJ Effects",           "5/7",                "≥ 4/7"],
        ["Drop-based xfade v2",  "5/7  ✓",             "≥ 4/7"],
        ["WAV duration",         "291s",               "≈ 300s"],
        ["Slowed + Reverb",      "3 варианта  ✓",      "—"],
        ["Corpus",               "466 треков",         "≥ 300"],
    ]
    make_table(slide, data,
               MX, content_y(),
               W - MX * 2, content_h(),
               hdr_size=16, cell_size=15)


def slide_12_conclusion(prs):
    slide = new_slide(prs)
    title_bar(slide, "Заключение", 12)
    bottom_bar(slide)

    conclusions = [
        "Разработан полный автоматизированный DJ pipeline — от анализа корпуса до WAV",
        "LTR NDCG@5 = 0.92 превосходит baseline (0.47) в 2× — ранжирование работает",
        "Structure-aware v2 сохраняет длину микса (291s) при drop-xfade",
        "DJ Effects Engine: 5 эффектов, автовыбор, continuity PASS",
        "Slowed режим реализует аналог KEY SHIFT через playback rate",
    ]
    add_multiline(slide, conclusions,
                  MX, content_y(), W - MX * 2, Inches(3.10),
                  size=20, bullet=True)

    add_text(slide, "Направления дальнейшей работы:",
             MX, content_y() + Inches(3.20), Inches(5), Inches(0.45),
             size=18, bold=True, color=ACCENT)

    future = [
        "Real-time DJ-ассистент на основе разработанного pipeline",
        "User feedback loop — reinforcement learning от DJ-оценок",
        "Нейросетевой Impulse Response (DeepReverb) вместо алгоритмического",
    ]
    add_multiline(slide, future,
                  MX, content_y() + Inches(3.65),
                  W - MX * 2, content_h() - Inches(3.65),
                  size=18, bullet=True, color=LGRAY)


# ═══════════════════════════════════════════════════════════════════════════
# Build
# ═══════════════════════════════════════════════════════════════════════════
def main():
    prs = Presentation()
    prs.slide_width  = W
    prs.slide_height = H

    slide_01_title(prs)
    slide_02_relevance(prs)
    slide_03_goals(prs)
    slide_04_analogues(prs)
    slide_05_architecture(prs)
    slide_06_corpus(prs)
    slide_07_ltr(prs)
    slide_08_structure(prs)
    slide_09_effects(prs)
    slide_10_slowed(prs)
    slide_11_metrics(prs)
    slide_12_conclusion(prs)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    size_kb = OUT.stat().st_size // 1024
    print(f"Saved: {OUT}")
    print(f"Slides: {len(prs.slides)}/12")
    print(f"Size:   {size_kb} KB")


if __name__ == "__main__":
    main()
