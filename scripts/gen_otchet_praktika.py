"""
Generate Otchet_Praktika_Konovalov_2026.docx
GOST / HSE formatting requirements.
"""

from docx import Document
from docx.shared import Pt, Cm, Mm, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.section import WD_ORIENT
from docx.oxml.ns import qn, nsdecls
from docx.oxml import parse_xml
import os

OUT = os.path.join(
    os.path.dirname(__file__), "..", "outputs",
    "Otchet_Praktika_Konovalov_2026_v15.docx",
)

doc = Document()

# ======================================================================
# PAGE SETUP — GOST margins
# ======================================================================
for section in doc.sections:
    section.top_margin = Mm(20)
    section.bottom_margin = Mm(20)
    section.left_margin = Mm(30)
    section.right_margin = Mm(15)

# ======================================================================
# STYLES — GOST / HSE
# ======================================================================
style_normal = doc.styles["Normal"]
style_normal.font.name = "Times New Roman"
style_normal.font.size = Pt(14)
style_normal.paragraph_format.line_spacing = 1.5
style_normal.paragraph_format.space_before = Pt(0)
style_normal.paragraph_format.space_after = Pt(0)
style_normal.paragraph_format.first_line_indent = Cm(1.25)
# east-asia font fallback
rPr = style_normal.element.get_or_add_rPr()
rFonts = rPr.find(qn("w:rFonts"))
if rFonts is None:
    rFonts = parse_xml(f'<w:rFonts {nsdecls("w")} w:eastAsia="Times New Roman"/>')
    rPr.append(rFonts)
else:
    rFonts.set(qn("w:eastAsia"), "Times New Roman")

# Heading 1 — chapter titles: bold, centered, no period, no indent
h1 = doc.styles["Heading 1"]
h1.font.name = "Times New Roman"
h1.font.size = Pt(14)
h1.font.bold = True
h1.font.color.rgb = RGBColor(0, 0, 0)
h1.font.italic = False
h1.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
h1.paragraph_format.space_before = Pt(0)
h1.paragraph_format.space_after = Pt(0)
h1.paragraph_format.first_line_indent = Cm(0)
h1.paragraph_format.line_spacing = 1.5
h1.paragraph_format.keep_with_next = True

# Heading 2 — section titles: bold, from indent, no period
h2 = doc.styles["Heading 2"]
h2.font.name = "Times New Roman"
h2.font.size = Pt(14)
h2.font.bold = True
h2.font.color.rgb = RGBColor(0, 0, 0)
h2.font.italic = False
h2.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
h2.paragraph_format.space_before = Pt(0)
h2.paragraph_format.space_after = Pt(0)
h2.paragraph_format.first_line_indent = Cm(1.25)
h2.paragraph_format.line_spacing = 1.5
h2.paragraph_format.keep_with_next = True

# Heading 3
h3 = doc.styles["Heading 3"]
h3.font.name = "Times New Roman"
h3.font.size = Pt(14)
h3.font.bold = True
h3.font.color.rgb = RGBColor(0, 0, 0)
h3.font.italic = False
h3.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
h3.paragraph_format.space_before = Pt(0)
h3.paragraph_format.space_after = Pt(0)
h3.paragraph_format.first_line_indent = Cm(1.25)
h3.paragraph_format.line_spacing = 1.5


# ======================================================================
# PAGE NUMBERING — bottom center, starting from page 3
# ======================================================================
def add_page_number_footer(section):
    """Add page number to footer, centered."""
    footer = section.footer
    footer.is_linked_to_previous = False
    par = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    par.paragraph_format.first_line_indent = Cm(0)

    # PAGE field
    run = par.add_run()
    fld_char_begin = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>')
    run._element.append(fld_char_begin)

    run2 = par.add_run()
    instr = parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> PAGE </w:instrText>')
    run2._element.append(instr)

    run3 = par.add_run()
    fld_char_end = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>')
    run3._element.append(fld_char_end)

    for r in [run, run2, run3]:
        r.font.name = "Times New Roman"
        r.font.size = Pt(12)


# Apply to first section — we'll handle "start from page 3" via
# separate sections for title page + TOC (no footer) vs body (footer).

# ======================================================================
# HELPERS
# ======================================================================
def blank():
    """Empty line."""
    par = doc.add_paragraph()
    par.paragraph_format.first_line_indent = Cm(0)
    return par


def p(text, bold=False, italic=False, align=None, indent=True, size=None):
    """Add body paragraph."""
    par = doc.add_paragraph()
    if not indent:
        par.paragraph_format.first_line_indent = Cm(0)
    run = par.add_run(text)
    run.bold = bold
    run.italic = italic
    run.font.name = "Times New Roman"
    run.font.size = Pt(size or 14)
    if align == "center":
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.first_line_indent = Cm(0)
    elif align == "right":
        par.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        par.paragraph_format.first_line_indent = Cm(0)
    return par


def p_multi(parts, align=None, indent=True):
    """Add paragraph with mixed bold/italic runs.
    parts: list of (text, bold, italic) tuples.
    """
    par = doc.add_paragraph()
    if not indent:
        par.paragraph_format.first_line_indent = Cm(0)
    if align == "center":
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.first_line_indent = Cm(0)
    for text, bold, italic in parts:
        run = par.add_run(text)
        run.bold = bold
        run.italic = italic
        run.font.name = "Times New Roman"
        run.font.size = Pt(14)
    return par


def numbered_item(num, text):
    """Numbered item with indent."""
    par = doc.add_paragraph()
    run = par.add_run(f"{num}. {text}")
    run.font.name = "Times New Roman"
    run.font.size = Pt(14)
    return par


def dash_item(text):
    """Dash list item."""
    par = doc.add_paragraph()
    run = par.add_run(f"\u2013 {text}")
    run.font.name = "Times New Roman"
    run.font.size = Pt(14)
    return par


def table_caption(text):
    """Table caption: 'Таблица N — ...' centered, no indent."""
    par = doc.add_paragraph()
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    par.paragraph_format.first_line_indent = Cm(0)
    par.paragraph_format.space_before = Pt(6)
    run = par.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(14)
    return par


table_counter = [0]


def add_table(caption, headers, rows):
    """Add captioned table."""
    table_counter[0] += 1
    n = table_counter[0]
    table_caption(f"Таблица {n} \u2014 {caption}")

    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER

    # borders
    tbl_xml = tbl._tbl
    tblPr = tbl_xml.tblPr if tbl_xml.tblPr is not None else parse_xml(
        f'<w:tblPr {nsdecls("w")}/>',
    )
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '  <w:top w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '  <w:left w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '  <w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '  <w:right w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '  <w:insideH w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '  <w:insideV w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
        '</w:tblBorders>'
    )
    tblPr.append(borders)

    def set_cell(cell, text, bold=False, align_c=False):
        cell.text = ""
        par = cell.paragraphs[0]
        par.paragraph_format.first_line_indent = Cm(0)
        par.paragraph_format.space_before = Pt(1)
        par.paragraph_format.space_after = Pt(1)
        par.paragraph_format.line_spacing = 1.0
        if align_c:
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = par.add_run(str(text))
        run.font.name = "Times New Roman"
        run.font.size = Pt(12)
        run.bold = bold

    # header row
    for i, h in enumerate(headers):
        set_cell(tbl.rows[0].cells[i], h, bold=True, align_c=True)

    # data rows
    for r, row_data in enumerate(rows):
        for c, val in enumerate(row_data):
            set_cell(tbl.rows[r + 1].cells[c], val, align_c=(c > 0))

    blank()
    return tbl


# ======================================================================
# TITLE PAGE (section 1 — no page numbers)
# ======================================================================

# Suppress footer on first section
first_section = doc.sections[0]
first_section.different_first_page_header_footer = False
footer1 = first_section.footer
footer1.is_linked_to_previous = False
# clear any default content
for par in footer1.paragraphs:
    par.text = ""

blank()
p("НАЦИОНАЛЬНЫЙ ИССЛЕДОВАТЕЛЬСКИЙ УНИВЕРСИТЕТ", bold=True, align="center", size=14)
p("«ВЫСШАЯ ШКОЛА ЭКОНОМИКИ»", bold=True, align="center", size=14)
blank()
p("Московский институт электроники и математики", align="center", size=14)
p("им. А.Н. Тихонова", align="center", size=14)
blank()
p("Департамент компьютерной инженерии", align="center", size=14)
blank()
blank()
blank()
p("ОТЧЁТ", bold=True, align="center", size=16)
p("по производственной практике", bold=True, align="center", size=14)
p("(научно-исследовательская работа)", bold=True, align="center", size=14)
blank()

p("Разработка и верификация программного комплекса", bold=True, align="center", size=14)
p("для автоматизированной генерации", bold=True, align="center", size=14)
p("сценарных музыкальных миксов", bold=True, align="center", size=14)

blank()
blank()
blank()

p("Выполнил: студент группы МСМТ-241", align="right", size=14)
p("Коновалов Александр Алексеевич", bold=True, align="right", size=14)
blank()
p("Научный руководитель:", align="right", size=14)
p("Грошев М.С.,", align="right", size=14)
p("стажёр-исследователь, НИУ ВШЭ МИЭМ", align="right", size=14)

blank()
blank()
blank()
blank()
blank()

p("Москва, 2026", align="center", size=14)

# --- New section for ЗАДАНИЕ (page 2, no page numbers) ---
doc.add_section()
sec_task = doc.sections[1]
sec_task.top_margin = Mm(20)
sec_task.bottom_margin = Mm(20)
sec_task.left_margin = Mm(30)
sec_task.right_margin = Mm(15)
sec_task.footer.is_linked_to_previous = False
for par in sec_task.footer.paragraphs:
    par.text = ""

# ======================================================================
# ЗАДАНИЕ НА ПРАКТИКУ
# ======================================================================
doc.add_heading("ЗАДАНИЕ НА ПРАКТИКУ", level=1)
blank()

p_multi([
    ("Тема: ", True, False),
    ("Разработка и верификация программного комплекса для автоматизированной "
     "генерации сценарных музыкальных миксов.", False, False),
])

p_multi([
    ("Вид практики: ", True, False),
    ("производственная практика (научно-исследовательская работа).", False, False),
])

p_multi([
    ("Срок прохождения: ", True, False),
    ("12.01.2026 \u2013 28.03.2026.", False, False),
])

p_multi([
    ("Место прохождения: ", True, False),
    ("НИУ ВШЭ, Московский институт электроники и математики "
     "им. А.Н. Тихонова, Департамент компьютерной инженерии.", False, False),
])

p_multi([
    ("Руководитель: ", True, False),
    ("Грошев М.С., стажёр-исследователь, НИУ ВШЭ МИЭМ.", False, False),
])

blank()
p("Цель практики:", bold=True)

p("Разработка и экспериментальное исследование методов ранжирования "
  "для автоматической генерации музыкальных миксов, адаптированных "
  "под заданный контекст использования.")

blank()
p("Задачи практики:", bold=True)

numbered_item(1,
    "Провести анализ предметной области автоматического диджеинга "
    "и существующих подходов к музыкальным рекомендациям. Выполнить "
    "сравнительный анализ с промышленным ПО (Pioneer rekordbox).")
numbered_item(2,
    "Сформировать авторский корпус музыкальных треков (466 файлов, "
    "7 жанров). Извлечь акустические признаки (BPM, energy, key, "
    "timbre_sim, chroma_sim) и структурные маркеры (drop_sec, "
    "outro_start_sec, energy_profile) с помощью библиотеки librosa.")
numbered_item(3,
    "Спроектировать и реализовать программный комплекс для "
    "рендеринга непрерывных аудиомиксов на основе итеративной "
    "методологии «пирамиды качества» (v1\u2013v6.15).")
numbered_item(4,
    "Разработать эвристические модели ранжирования: универсальную "
    "и сценарно-адаптивную для четырёх "
    "профилей (background, workout, club, focus).")
numbered_item(5,
    "Реализовать слой стилей переходов (плавный, выразительный, "
    "акцентированный), механизм предварительного приглушения, "
    "логику учёта вокала и структурно-осознанные переходы.")
numbered_item(6,
    "Разработать методологию ML-сравнения на основе метрики NDCG@5 "
    "и синтетической разметки релевантности. Обучить LTR-модель "
    "(RandomForest) и провести сравнительный эксперимент.")
numbered_item(7,
    "Подготовить отчётные материалы: отчёт по практике, "
    "презентацию к предзащите, демонстрационные аудио-артефакты.")

blank()
p("Ожидаемые результаты:", bold=True)

dash_item("Верифицированный программный прототип (36 скриптов, Python 3.8).")
dash_item("Финальный WAV-микс производственного качества "
          "(seed = 54, \u2248291 с, 49.0 МБ).")
dash_item("Экспериментальное подтверждение преимущества LTR-модели "
          "(средний NDCG@5 = 0.92, прирост от +59% до +150% "
          "в зависимости от сценария).")
dash_item("Отчёт по практике с таблицами и приложением.")

blank()
p("План-график выполнения работы:", bold=True)
blank()

# Plan-schedule table — full width, 22%|38%|30%|10%
plan_caption = doc.add_paragraph()
plan_caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
plan_caption.paragraph_format.first_line_indent = Cm(0)
plan_caption.paragraph_format.space_before = Pt(6)

plan_headers = ["Этап", "Содержание работы", "Результат", "Срок"]
plan_rows = [
    ["1. Анализ предметной области",
     "Обзор литературы по автоматическому диджеингу и рекомендательным системам. "
     "Сравнительный анализ с Pioneer rekordbox. Постановка задачи",
     "Обзор литературы (12 источников). "
     "Таблица сравнения с rekordbox. "
     "Цель и 5 задач исследования",
     "Янв."],
    ["2. Формирование корпуса данных",
     "Сбор авторского корпуса (466 треков, 7 жанров). "
     "Извлечение акустических признаков (BPM, energy, key, тембр) "
     "и структурных маркеров (drop, outro, energy profile) "
     "средствами librosa",
     "Корпус: 77 треков (верификация), "
     "258 треков (ML), 466 треков (структурный анализ). "
     "Жанровая таблица",
     "Янв."],
    ["3. Проектирование и реализация конвейера",
     "Итеративная разработка по методологии «пирамиды качества» "
     "(v1\u2013v6.15). Решение проблем непрерывности, "
     "времени звучания и артефактов стыков. "
     "Реализация модуля рендеринга (OLA, 44100 Гц стерео)",
     "Программный комплекс (36 скриптов). "
     "Проверки: непрерывность, время звучания 6/6, стыки",
     "Фев."],
    ["4. Разработка эвристических моделей",
     "Реализация базовой модели по формуле (1). "
     "Слой стилей переходов (3 варианта). "
     "Предварительное приглушение (\u22121.5 дБ / 0.5 с). "
     "Логика учёта вокала (HR > 0.85). "
     "Взвешенная модель с 4 сценарными профилями",
     "Базовая и взвешенная модели. "
     "Прирост NDCG@5 на +0.23 (взвешенная). "
     "3 рисунка, 4 сценарных профиля",
     "Фев.\u2013Мар."],
    ["5. Расширения системы",
     "Генератор DJ-эффектов (5 типов, NumPy/SciPy). "
     "Конвейер аудио-улучшений (LUFS, привязка к долям). "
     "Замедленный рендер с реверберацией (алгоритм Шрёдера). "
     "Структурно-осознанные переходы",
     "54 WAV-рендера. "
     "Замедленный рендер: 3 варианта. "
     "Реверберация: 3 интенсивности",
     "Мар."],
    ["6. ML-эксперимент",
     "Формирование синтетической разметки релевантности (шкала 0\u20133). "
     "Обучение LTR-модели (RandomForest). "
     "Сравнение 3 моделей по NDCG@5 на 4 сценариях",
     "LTR-модель: средний NDCG@5 = 0.92. "
     "Прирост от +59% до +150%. "
     "Сравнительная таблица",
     "Мар."],
    ["7. Оформление отчёта",
     "Подготовка отчёта по практике (ГОСТ). "
     "Генерация презентации к предзащите. "
     "Финальный WAV-микс производственного качества",
     "Отчёт (\u224824 стр., 7 таблиц, 3 рисунка, "
     "22 источника). Презентация (12 слайдов)",
     "Мар."],
]

# Create table with specific column widths
total_width = Cm(16.5)  # page width minus margins: 21cm - 3cm - 1.5cm
col_pcts = [0.22, 0.38, 0.30, 0.10]

plan_tbl = doc.add_table(rows=1 + len(plan_rows), cols=4)
plan_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER

# Set full-width and column widths
plan_tbl.autofit = False
for ci, pct in enumerate(col_pcts):
    w = int(total_width * pct)
    for row in plan_tbl.rows:
        row.cells[ci].width = w

# Borders
plan_tblPr = plan_tbl._tbl.tblPr if plan_tbl._tbl.tblPr is not None else parse_xml(
    f'<w:tblPr {nsdecls("w")}/>',
)
plan_borders = parse_xml(
    f'<w:tblBorders {nsdecls("w")}>'
    '  <w:top w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
    '  <w:left w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
    '  <w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
    '  <w:right w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
    '  <w:insideH w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
    '  <w:insideV w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
    '</w:tblBorders>'
)
plan_tblPr.append(plan_borders)

def _set_plan_cell(cell, text, bold=False):
    cell.text = ""
    par = cell.paragraphs[0]
    par.paragraph_format.first_line_indent = Cm(0)
    par.paragraph_format.space_before = Pt(1)
    par.paragraph_format.space_after = Pt(1)
    par.paragraph_format.line_spacing = 1.0
    run = par.add_run(str(text))
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)
    run.bold = bold

# Header
for ci, h in enumerate(plan_headers):
    _set_plan_cell(plan_tbl.rows[0].cells[ci], h, bold=True)
    plan_tbl.rows[0].cells[ci].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

# Data
for ri, row_data in enumerate(plan_rows):
    for ci, val in enumerate(row_data):
        _set_plan_cell(plan_tbl.rows[ri + 1].cells[ci], val)

blank()
blank()

p_multi([
    ("Руководитель практики: ", False, False),
    ("_______________ / Грошев М.С. /", False, False),
], indent=False)
blank()
p_multi([
    ("Студент: ", False, False),
    ("_______________ / Коновалов А.А. /", False, False),
], indent=False)
blank()
p("Дата выдачи задания: 12 января 2026 г.", indent=False)


# --- New section for TOC (page 3, still no page numbers) ---
doc.add_section()
sec2 = doc.sections[2]
sec2.top_margin = Mm(20)
sec2.bottom_margin = Mm(20)
sec2.left_margin = Mm(30)
sec2.right_margin = Mm(15)
sec2.footer.is_linked_to_previous = False
for par in sec2.footer.paragraphs:
    par.text = ""

# ======================================================================
# ОГЛАВЛЕНИЕ
# ======================================================================
doc.add_heading("ОГЛАВЛЕНИЕ", level=1)
blank()

toc_items = [
    ("Список сокращений и условных обозначений", "4"),
    ("Введение", "5"),
    ("1 Анализ предметной области и постановка задачи", "7"),
    ("  1.1 Обзор существующих подходов к автоматическому диджеингу", "7"),
    ("  1.2 Сравнительный анализ с существующими решениями", "8"),
    ("  1.3 Постановка задачи исследования", "9"),
    ("  Выводы по главе 1", "9"),
    ("2 Проектирование и реализация программного комплекса", "10"),
    ("  2.1 Архитектура системы и методология «пирамиды качества»", "10"),
    ("  2.2 Формирование корпуса данных и извлечение признаков", "11"),
    ("  2.3 Реализация конвейера рендеринга", "12"),
    ("  2.4 Обеспечение технического качества аудио", "13"),
    ("  2.5 Расширения системы", "14"),
    ("  Выводы по главе 2", "15"),
    ("3 Разработка и верификация эвристических моделей", "16"),
    ("  3.1 Реализация базовой модели ранжирования", "16"),
    ("  3.2 Разработка слоя стилей переходов", "18"),
    ("  3.3 Разработка концепции сценарных плейлистов", "19"),
    ("  3.4 Реализация взвешенной эвристической модели", "19"),
    ("  Выводы по главе 3", "20"),
    ("4 Экспериментальное исследование моделей ранжирования", "21"),
    ("  4.1 Методология ML-сравнения", "21"),
    ("  4.2 Проведение эксперимента", "22"),
    ("  4.3 Анализ результатов", "22"),
    ("  4.4 Обсуждение ограничений", "23"),
    ("  Выводы по главе 4", "23"),
    ("Заключение", "24"),
    ("Список использованных источников", "27"),
    ("Приложение А Сводная таблица экспериментов", "29"),
]

for item, pg in toc_items:
    par = doc.add_paragraph()
    par.paragraph_format.first_line_indent = Cm(0)
    par.paragraph_format.tab_stops.add_tab_stop(
        Cm(15.5), alignment=WD_ALIGN_PARAGRAPH.RIGHT, leader=1
    )
    run = par.add_run(f"{item}\t{pg}")
    run.font.name = "Times New Roman"
    run.font.size = Pt(14)

# --- New section for body (page 4+, with page numbers) ---
doc.add_section()
sec3 = doc.sections[3]
sec3.top_margin = Mm(20)
sec3.bottom_margin = Mm(20)
sec3.left_margin = Mm(30)
sec3.right_margin = Mm(15)
# Page numbering starts from 3
sec3.footer.is_linked_to_previous = False
add_page_number_footer(sec3)
# Set starting page number to 3
sectPr = sec3._sectPr
pgNumType = parse_xml(f'<w:pgNumType {nsdecls("w")} w:start="4"/>')
sectPr.append(pgNumType)

# ======================================================================
# СПИСОК СОКРАЩЕНИЙ И УСЛОВНЫХ ОБОЗНАЧЕНИЙ
# ======================================================================
doc.add_heading("СПИСОК СОКРАЩЕНИЙ И УСЛОВНЫХ ОБОЗНАЧЕНИЙ", level=1)
blank()

abbrevs = [
    ("BPM", "Beats Per Minute \u2014 единица измерения темпа музыкальной композиции"),
    ("DJ", "Disc Jockey \u2014 диджей"),
    ("DSP", "Digital Signal Processing \u2014 цифровая обработка сигналов"),
    ("EQ", "Equalizer \u2014 эквалайзер, инструмент частотной коррекции"),
    ("HR", "Harmonic Ratio \u2014 отношение гармонической составляющей сигнала к перкуссионной"),
    ("LTR", "Learning to Rank \u2014 обучение ранжированию"),
    ("LUFS", "Loudness Units Full Scale \u2014 единица измерения громкости"),
    ("ML", "Machine Learning \u2014 машинное обучение"),
    ("NDCG", "Normalized Discounted Cumulative Gain \u2014 нормализованный дисконтированный "
     "кумулятивный выигрыш, метрика качества ранжирования"),
    ("OLA", "Overlap-Add \u2014 метод наложения с суммированием для бесшовной склейки сегментов"),
    ("RMS", "Root Mean Square \u2014 среднеквадратичное значение амплитуды сигнала"),
    ("WAV", "Waveform Audio File Format \u2014 формат несжатого аудио"),
]
for abbr, desc in abbrevs:
    par = doc.add_paragraph()
    par.paragraph_format.first_line_indent = Cm(0)
    run_b = par.add_run(f"{abbr}")
    run_b.bold = True
    run_b.font.name = "Times New Roman"
    run_b.font.size = Pt(14)
    run_n = par.add_run(f" \u2014 {desc}")
    run_n.font.name = "Times New Roman"
    run_n.font.size = Pt(14)


# ======================================================================
# ВВЕДЕНИЕ
# ======================================================================
doc.add_heading("ВВЕДЕНИЕ", level=1)
blank()

p("Современные стриминговые сервисы предлагают пользователям широкий спектр "
  "инструментов для воспроизведения музыки, включая персонализированные "
  "рекомендации и автоматически формируемые плейлисты. Однако эти системы "
  "ориентированы на подбор отдельных треков, а не на создание целостного, "
  "непрерывного музыкального произведения. Между тем, в повседневной жизни "
  "пользователи всё чаще нуждаются в длительном, контекстно-релевантном "
  "музыкальном сопровождении \u2014 будь то интенсивная тренировка, фоновая "
  "музыка для работы или домашняя вечеринка.")

p("Профессиональный диджеинг остаётся искусством, требующим значительного "
  "опыта и навыков. Задача автоматизации этого процесса \u2014 создания "
  "программной системы, способной генерировать непрерывные музыкальные миксы "
  "с плавными переходами, адаптированные под конкретный контекст использования, "
  "\u2014 является актуальной научно-практической проблемой на стыке цифровой "
  "обработки сигналов, рекомендательных систем и машинного обучения.")

p("Актуальность работы обусловлена растущим спросом на интеллектуальные системы "
  "управления музыкальным контентом [1]. Существующие подходы к автоматическому "
  "диджеингу [2], как правило, ограничиваются простыми правилами (выравнивание "
  "темпа, базовый кроссфейд) и не учитывают контекст использования. Данная "
  "работа предлагает комплексный подход, объединяющий эвристические модели, "
  "конвейер рендеринга аудио и модели машинного обучения для генерации "
  "сценарно-адаптивных миксов.")

p_multi([
    ("Целью работы ", False, False),
    ("является разработка и экспериментальное исследование методов "
     "ранжирования и ML-сравнения для генерации контекстно-зависимых "
     "музыкальных миксов.", False, False),
])

p("Для достижения цели были поставлены следующие задачи:")

numbered_item(1,
    "Провести анализ предметной области автоматического диджеинга и "
    "существующих подходов к музыкальным рекомендациям, сформулировать "
    "постановку задачи.")
numbered_item(2,
    "Спроектировать и реализовать программный комплекс, включающий модули "
    "подготовки данных, построения маршрута и рендеринга аудио, на основе "
    "итеративной методологии «пирамиды качества».")
numbered_item(3,
    "Разработать и верифицировать эвристические модели ранжирования, "
    "включая универсальную и сценарно-адаптивную.")
numbered_item(4,
    "Разработать методологию и провести экспериментальное ML-сравнение "
    "моделей ранжирования для количественного подтверждения эффективности "
    "контекстно-зависимого подхода.")
numbered_item(5,
    "Проанализировать полученные результаты, сформулировать выводы, "
    "определить ограничения исследования и направления для дальнейшей работы.")

p("Объектом исследования является процесс автоматической генерации "
  "непрерывных музыкальных миксов. Предметом исследования \u2014 методы "
  "ранжирования треков в контексте сценарных плейлистов и их влияние "
  "на качество генерируемого микса.")

p("Научная новизна работы заключается в разработке и экспериментальной "
  "верификации методологии сравнения моделей ранжирования для задачи "
  "сценарного диджеинга, включающей формирование синтетической "
  "разметки релевантности и применение метрики NDCG@5.")

p("Практическая значимость определяется созданием верифицированного "
  "программного прототипа, способного генерировать контекстно-релевантные "
  "аудиомиксы, а также набора экспериментальных данных, подтверждающих "
  "преимущество ML-подхода (средний NDCG@5 = 0.92, прирост от +59% "
  "до +150% в зависимости от сценария).")

p("Работа состоит из введения, четырёх глав, заключения, списка "
  "использованных источников и приложения. В первой главе проведён анализ "
  "предметной области. Во второй главе описана архитектура и реализация "
  "программного комплекса. В третьей главе рассмотрены эвристические модели. "
  "В четвёртой главе представлены результаты экспериментального ML-сравнения.")


# ======================================================================
# ГЛАВА 1
# ======================================================================
doc.add_heading("1 Анализ предметной области и постановка задачи", level=1)
blank()

doc.add_heading("1.1 Обзор существующих подходов к автоматическому диджеингу", level=2)

p("Автоматический диджеинг является активно развивающейся областью на стыке "
  "музыкальных информационных технологий, цифровой обработки сигналов и "
  "систем искусственного интеллекта [1, 2]. Современные системы можно "
  "условно разделить на три категории.")

p_multi([
    ("Системы, основанные на правилах (rule-based), ", True, False),
    ("используют жёстко заданный набор инструкций для выбора и сводки "
     "треков. Например, «если темп треков отличается не более чем на 5%, "
     "а тональности гармонически совместимы, выполнить 8-секундный "
     "кроссфейд». Такие системы предсказуемы, но лишены гибкости.", False, False),
])

p_multi([
    ("Эвристические системы ", True, False),
    ("используют более сложные функции оценки для выбора "
     "следующего трека. Эти функции учитывают множество признаков (темп, "
     "энергия, жанр, тембр) с определёнными весами. Такой подход более "
     "гибок, но требует ручной настройки весов.", False, False),
])

p_multi([
    ("Системы на основе машинного обучения ", True, False),
    ("(Learning-to-Rank) [3, 4] являются наиболее современным направлением. "
     "Они обучаются на данных и способны улавливать нелинейные зависимости "
     "между признаками треков, что позволяет генерировать более качественные "
     "и релевантные последовательности.", False, False),
])


doc.add_heading("1.2 Сравнительный анализ с существующими решениями", level=2)

p("Для позиционирования разработанной системы был "
  "проведён сравнительный анализ с распространённым программным "
  "обеспечением для DJ-сведения \u2014 Pioneer rekordbox [5, 6]. "
  "Результаты сравнения представлены в таблице 1.")

# TABLE 1 — Comparison with rekordbox (5 rows)
add_table(
    "Сравнение разработанной системы с Pioneer rekordbox",
    ["Критерий", "Pioneer rekordbox", "Разработанная система"],
    [
        ["Метод выбора треков",
         "BPM-matching + тональность (Camelot Wheel)",
         "LTR-модель (RandomForest) + сценарные профили"],
        ["Адаптация под контекст",
         "Ограниченная; ручной выбор списка воспроизведения",
         "4 сценарных профиля (background, workout, club, focus)"],
        ["Качество переходов",
         "Кроссфейд (4\u201316 тактов), ручная настройка",
         "3 стиля переходов + предварительное приглушение + учёт вокала"],
        ["Программная верификация",
         "Не предусмотрена; субъективная оценка DJ",
         "Автоматические тесты: непрерывность, время звучания (6/6), стыки"],
        ["Метрика ранжирования",
         "Не предусмотрена; ручная сортировка библиотеки",
         "NDCG@5, средний 0.92 для LTR-модели"],
    ],
)

p("Как следует из таблицы 1, разработанная система и rekordbox решают "
  "разные задачи. Pioneer rekordbox является инструментом для "
  "профессионального DJ с ручным управлением, тогда как разработанная "
  "система ориентирована на полностью автоматическую генерацию "
  "сценарных миксов с программной верификацией качества "
  "и количественной метрикой ранжирования.")


doc.add_heading("1.3 Постановка задачи исследования", level=2)

p("Исходя из анализа предметной области, была сформулирована цель работы: "
  "разработка и экспериментальное исследование методов ранжирования "
  "и ML-сравнения для генерации контекстно-зависимых музыкальных миксов.")

p("В качестве ключевых сценариев были определены четыре профиля, "
  "покрывающие основные потребности пользователей:")

dash_item("background \u2014 спокойная, фоновая музыка для отдыха (80\u2013110 BPM);")
dash_item("workout \u2014 высокоэнергичная, ритмичная музыка для тренировок (120\u2013140+ BPM);")
dash_item("club \u2014 танцевальная музыка с акцентом на гармоническое сведение (125\u2013135 BPM);")
dash_item("focus \u2014 инструментальная, минималистичная музыка для работы (60\u2013100 BPM).")

p("Для оценки качества ранжирования в качестве основной метрики выбрана "
  "NDCG@5 (Normalized Discounted Cumulative Gain), учитывающая как порядок "
  "элементов в топ-5 рекомендованных треков, так и степень их "
  "релевантности по градуированной шкале от 0 до 3.")

p("Выводы по главе 1.", bold=True)

p("Проведён анализ трёх классов систем автоматического диджеинга: "
  "rule-based, эвристических и ML-based. Выявлены ключевые ограничения "
  "существующих решений, включая Pioneer rekordbox: отсутствие "
  "сценарной адаптации, фиксированные алгоритмы переходов, отсутствие "
  "количественных метрик качества ранжирования. Обосновано применение "
  "метрики NDCG@5 для оценки качества. Сформулированы цель и задачи "
  "исследования.")


# ======================================================================
# ГЛАВА 2
# ======================================================================
doc.add_heading("2 Проектирование и реализация программного комплекса", level=1)
blank()

doc.add_heading("2.1 Архитектура системы и методология «пирамиды качества»", level=2)

p("Разработка велась итерационно, в соответствии с методологией «пирамиды "
  "качества». Каждый новый слой качества строится на стабильном и "
  "верифицированном фундаменте предыдущего:")

dash_item("v1\u2013v2: выбор последовательности треков и межтрековые переходы;")
dash_item("v3: непрерывность воспроизведения \u2014 устранение разрывов и скачков "
          "внутри одного трека (монотонно растущие курсоры чтения);")
dash_item("v4: контроль времени звучания \u2014 обеспечение минимальной "
          "длительности каждого трека в миксе;")
dash_item("v5: устранение артефактов стыков методом OLA "
          "(10 мс, косинусное сглаживание);")
dash_item("v6.1\u2013v6.4: стили переходов и предварительное "
          "приглушение;")
dash_item("v6.9\u2013v6.13: учёт вокала и оптимизация маршрута "
          "(перебор начальных значений генератора);")
dash_item("v6.15: финальный вариант (начальное значение "
          "генератора seed = 54, покрытие предварительного "
          "приглушения 7/7).")

p("В ходе работы использовались три выборки корпуса: "
  "77 треков для верификационных экспериментов, "
  "258 треков для обучения ML-модели ранжирования "
  "и 466 треков для структурного анализа.")

p("Архитектурно система состоит из четырёх ключевых компонентов:")

numbered_item(1, "Модуль загрузки и подготовки данных \u2014 чтение "
              "корпуса треков, их признаков и формирование пула кандидатов.")
numbered_item(2, "Модуль построения маршрута \u2014 ядро системы, включающее "
              "модели ранжирования для выбора оптимальной последовательности.")
numbered_item(3, "Модуль рендеринга \u2014 генерация финального аудиофайла "
              "на основе маршрута, включая переходы и эффекты.")
numbered_item(4, "Слой управления стилями и сценариями \u2014 параметризация правил, "
              "соответствующих выбранному пользователем сценарию.")


doc.add_heading("2.2 Формирование корпуса данных и извлечение признаков", level=2)

p("Для проведения экспериментов был сформирован авторский музыкальный "
  "корпус. Основной верификационный корпус включает 77 треков различных "
  "жанров. Расширенный индекс для задач ML включает 258 треков. "
  "Для глубокого структурного анализа обработан полный корпус из 466 треков. "
  "Жанровый состав корпуса представлен в таблице 2.")

# TABLE 2 — Genre composition (7 rows)
add_table(
    "Жанровый состав музыкального корпуса",
    ["Жанр", "Количество треков", "Доля, %"],
    [
        ["rap", "157", "33.7"],
        ["electronic", "83", "17.8"],
        ["chill", "77", "16.5"],
        ["energy", "71", "15.2"],
        ["dance", "58", "12.5"],
        ["sad", "15", "3.2"],
        ["funny", "5", "1.1"],
    ],
)

p("Для каждого трека рассчитан набор признаков: BPM (темп), energy "
  "(интенсивность, 0.0\u20131.0), genre (жанровая метка), key (тональность), "
  "timbre_sim и chroma_sim (тембральная и гармоническая схожесть). "
  "Признаки извлечены с использованием библиотеки librosa [7].")

p("Для полного корпуса из 466 треков дополнительно вычислены структурные "
  "маркеры: intro_end_sec, drop_sec, outro_start_sec, peak_energy_sec, "
  "energy_profile (dynamic=230, stable=160, rising=57, falling=19), "
  "chorus_count, avg_rms, max_rms, dynamic_range_db (средний 7.7 dB). "
  "Анализ выполнен за 278 секунд с нулевым количеством ошибок.")


doc.add_heading("2.3 Реализация конвейера рендеринга", level=2)

p("Реализован модуль непрерывного рендеринга маршрута \u2014 "
  "программный компонент для создания финального аудиофайла "
  "на основе построенного маршрута. Конвейер рендеринга выполняет "
  "следующие операции:")

numbered_item(1, "Чтение описания маршрута из файла формата CSV.")
numbered_item(2, "Последовательная загрузка аудиофайлов.")
numbered_item(3, "Вырезка сегментов с точностью до семпла.")
numbered_item(4, "Применение эффектов, соответствующих стилю перехода.")
numbered_item(5, "Сшивка сегментов методом Overlap-Add.")
numbered_item(6, "Сохранение в формате WAV (44100 Hz, стерео).")

p("Финальный вариант микса (seed = 54, версия v6.15): "
  "длительность \u2248291 с, размер 49.0 МБ, 8 треков, "
  "7 переходов. Стартовая композиция: Tommee Profitt \u2014 "
  "In The End (Mellen Gi Remix-Slowed Down), 152.0 BPM.")


doc.add_heading("2.4 Обеспечение технического качества аудио", level=2)

p("В ходе итеративной разработки были последовательно решены три класса "
  "проблем, выявленных в ходе экспертного прослушивания.")

p_multi([
    ("Непрерывность (continuity). ", True, False),
    ("На ранних этапах наблюдались «перескоки» или повторы аудио "
     "внутри одного трека. Проблема устранена в версии v3: "
     "курсоры чтения для каждого файла монотонно возрастают, "
     "исключая перемотку аудио. Результат проверки \u2014 положительный.", False, False),
])

p_multi([
    ("Время звучания (dwell). ", True, False),
    ("Некоторые треки использовались слишком короткое время. "
     "В версии v4 внедрена логика контроля минимального времени "
     "звучания с оптимизацией длительности вступления и окончания "
     "для каждого перехода. "
     "В версии v6.6 добавлена защита от слишком коротких "
     "промежуточных треков. "
     "Результат: 6 из 6 промежуточных треков с основным сегментом "
     "\u2265 4.0 с.", False, False),
])

p_multi([
    ("Артефакты стыков (seam). ", True, False),
    ("На стыках сегментов были слышны «щелчки». В версии v5 "
     "внедрена техника OLA: 10 мс косинусно-сглаженный стык "
     "на границах основных сегментов. Для замедленных вариантов "
     "рендера длительность OLA увеличена до 200 мс. "
     "Результат проверки \u2014 положительный.", False, False),
])


doc.add_heading("2.5 Расширения системы", level=2)

p_multi([
    ("Генератор DJ-эффектов. ", True, False),
    ("Создан модуль, синтезирующий 5 типов эффектов (нарастание, "
     "удар, шум, барабанная дробь, виниловый скрэтч) математически "
     "средствами библиотек NumPy [8] и SciPy [9], "
     "без использования внешних аудиосэмплов. В тестовых прогонах "
     "3 из 7 переходов получают автоматическое звуковое "
     "оформление.", False, False),
])

p_multi([
    ("Конвейер аудио-улучшений. ", True, False),
    ("Сценарная частотная коррекция, расширение стереобазы, "
     "«теплота» звука. Встроенная компенсация громкости: "
     "отклонение RMS после коррекции \u2248 0.000. "
     "LUFS-нормализация (целевое значение \u221214.0 LUFS, "
     "применена к 8 из 8 треков), привязка точек выхода "
     "к долям такта (7 из 7 шагов), обнаружение вокальных "
     "пауз (6 из 7 шагов).", False, False),
])

p_multi([
    ("Замедленный рендер с реверберацией. ", True, False),
    ("Три варианта замедления (коэффициенты 0.90, 0.85, 0.75) и "
     "реверберация по алгоритму Шрёдера [10] "
     "(4 гребенчатых + 2 всепропускающих фильтра) в трёх "
     "вариантах интенсивности. Все варианты прошли проверку "
     "непрерывности. Рекомендуемый вариант: замедление 0.90 "
     "с реверберацией средней интенсивности "
     "(размер комнаты 0.7, уровень эффекта 0.3), "
     "длительность 197 с.", False, False),
])

p("Сравнение трёх вариантов замедления представлено на рисунке 1.")

FIGURES_DIR = os.path.join(os.path.dirname(__file__), "..", "outputs", "figures")
doc.add_picture(os.path.join(FIGURES_DIR, "slowed_comparison_seed54.png"),
                width=Inches(5.5))
last_par = doc.paragraphs[-1]
last_par.alignment = WD_ALIGN_PARAGRAPH.CENTER
fig3_caption = doc.add_paragraph()
fig3_caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
fig3_caption.paragraph_format.first_line_indent = Cm(0)
fig3_caption.paragraph_format.space_before = Pt(6)
fig3_run = fig3_caption.add_run("Рисунок 1 \u2014 Сравнение вариантов режима замедления")
fig3_run.font.size = Pt(12)
fig3_run.font.italic = True
fig3_run.font.name = "Times New Roman"

blank()

p_multi([
    ("Структурно-осознанные переходы. ", True, False),
    ("Система выполняет чтение аудио от точки основного вступления "
     "(drop) трека во время перехода, при этом "
     "курсор чтения остаётся неизменным. Создаётся эффект "
     "предварительного прослушивания основной части: слушатель "
     "слышит вступление в переходе, а затем основная часть "
     "повторяется в полном звучании трека. Результат: вступление "
     "применено в 5 из 7 переходов, предварительное приглушение "
     "7/7, время звучания 6/6, проверка непрерывности положительная, "
     "длительность 291 с.", False, False),
])

p("Выводы по главе 2.", bold=True)

p("Спроектирован и реализован программный комплекс, состоящий из четырёх "
  "архитектурных модулей. Итеративная методология «пирамиды качества» "
  "(v1\u2013v6.15) позволила последовательно решить три класса "
  "технических проблем: непрерывность (положительный результат), "
  "время звучания (6 из 6), артефакты стыков (положительный результат). "
  "Обработан корпус из 466 треков с извлечением акустических и "
  "структурных признаков (см. таблицу 2). Реализованы расширения: "
  "генератор DJ-эффектов (5 типов), конвейер аудио-улучшений "
  "(LUFS-нормализация, привязка к долям такта), замедленный рендер "
  "с реверберацией (алгоритм Шрёдера [10]) и структурно-осознанные "
  "переходы (см. рисунок 1).")


# ======================================================================
# ГЛАВА 3
# ======================================================================
doc.add_heading("3 Разработка и верификация эвристических моделей", level=1)
blank()

doc.add_heading("3.1 Реализация базовой модели ранжирования", level=2)

p("На первом этапе реализована базовая модель эвристического "
  "ранжирования. Для каждого трека-кандидата вычисляется оценка "
  "совместимости с текущей композицией по формуле (1):")

p("score_proxy = 1 / (1 + |bpm_diff| / 10 + |energy_diff|)          (1)",
  italic=True, align="center")

p("где bpm_diff \u2014 разница в темпе между текущей композицией "
  "и кандидатом, energy_diff \u2014 разница в уровне энергии. "
  "Коэффициент 10 при bpm_diff определён эмпирически для "
  "балансировки влияния признаков.")

p("Вычисление по формуле (1) отдаёт предпочтение трекам, наиболее "
  "близким к текущему по темпу и энергии. Однако, как показано "
  "в главе 4, при генерации микса, не соответствующего стилю "
  "стартового трека, качество ранжирования снижается до "
  "сравнительно невысоких значений \u2014 от 0.360 до 0.588 "
  "по метрике NDCG@5 \u2014 особенно в сценариях background "
  "и focus. Это свидетельствует об ограниченности универсального "
  "подхода для сценарных задач.")

p("На рисунке 2 представлена энергетическая дуга маршрута, "
  "построенного для начального значения генератора seed = 54. "
  "Визуализация демонстрирует динамику энергии в ходе микса "
  "и плавность переходов между треками.")

FIGURES_DIR = os.path.join(os.path.dirname(__file__), "..", "outputs", "figures")

doc.add_picture(os.path.join(FIGURES_DIR, "route_energy_arc_seed54.png"),
                width=Inches(5.5))
last_par = doc.paragraphs[-1]
last_par.alignment = WD_ALIGN_PARAGRAPH.CENTER
fig1_caption = doc.add_paragraph()
fig1_caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
fig1_caption.paragraph_format.first_line_indent = Cm(0)
fig1_caption.paragraph_format.space_before = Pt(6)
fig1_run = fig1_caption.add_run("Рисунок 2 \u2014 Энергетическая дуга маршрута (seed = 54)")
fig1_run.font.size = Pt(12)
fig1_run.font.italic = True
fig1_run.font.name = "Times New Roman"

blank()

p("На рисунке 3 представлена карта переходов маршрута, отображающая "
  "последовательность треков и параметры каждого перехода.")

doc.add_picture(os.path.join(FIGURES_DIR, "route_transition_map_seed54.png"),
                width=Inches(5.5))
last_par = doc.paragraphs[-1]
last_par.alignment = WD_ALIGN_PARAGRAPH.CENTER
fig2_caption = doc.add_paragraph()
fig2_caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
fig2_caption.paragraph_format.first_line_indent = Cm(0)
fig2_caption.paragraph_format.space_before = Pt(6)
fig2_run = fig2_caption.add_run("Рисунок 3 \u2014 Карта переходов маршрута (seed = 54)")
fig2_run.font.size = Pt(12)
fig2_run.font.italic = True
fig2_run.font.name = "Times New Roman"

blank()


doc.add_heading("3.2 Разработка слоя стилей переходов", level=2)

p("В версии v6.1 внедрён слой управления стилями переходов, "
  "параметризующий способ сведения треков. Реализованы три "
  "варианта:")

dash_item("плавный \u2014 стандартный кроссфейд, используемый по умолчанию;")
dash_item("выразительный \u2014 динамичный переход с асимметричными "
          "кривыми затухания и нарастания, логарифмическим "
          "частотным фильтром и приглушением басов;")
dash_item("акцентированный \u2014 резкий переход (мгновенная смена).")

p("В версиях v6.2\u2013v6.4 решена проблема предварительного "
  "приглушения \u2014 плавное снижение громкости уходящего трека "
  "перед моментом перехода. Финальные параметры: снижение "
  "на 1.5 дБ за 0.5 с, условие применения: эффективное "
  "время предварительного прослушивания \u2265 2.0 с.")

p("В версиях v6.9\u2013v6.11 добавлена логика учёта вокала: при "
  "значении коэффициента гармоничности HR > 0.85 применяются "
  "правила понижения стиля \u2014 замена агрессивных вариантов "
  "перехода на более мягкие для предотвращения наложения "
  "вокальных партий. Порог 0.85 определён экспериментально "
  "путём перебора значений 0.75, 0.80, 0.85 в версии v6.10.")


doc.add_heading("3.3 Разработка концепции сценарных плейлистов", level=2)

p("Ключевой идеей стала концепция сценарных плейлистов. "
  "Каждый профиль определяет жёсткие правила (фильтрация по BPM, "
  "energy, genre) и мягкие предпочтения (модификация функции оценки). "
  "Формализованы четыре профиля: background (80\u2013110 BPM, Low-Medium), "
  "workout (120\u2013140+ BPM, High), club (125\u2013135 BPM, Medium-High), "
  "focus (60\u2013100 BPM, Low).")


doc.add_heading("3.4 Реализация взвешенной эвристической модели", level=2)

p("Разработана взвешенная модель с функцией:")

p("score = w_bpm \u00b7 f(bpm_diff) + w_energy \u00b7 f(energy_diff) + w_genre \u00b7 f(genre_match)",
  italic=True, align="center")

p("где w_bpm, w_energy, w_genre \u2014 веса, специфичные для каждого "
  "сценария. Для workout максимален w_bpm, для background и focus "
  "максимален w_genre. Внедрение модели привело к среднему приросту "
  "NDCG@5 на +0.23, подтвердив гипотезу об адаптации под контекст.")

p("Выводы по главе 3.", bold=True)

p("Реализованы две эвристические модели ранжирования: универсальная "
  "по формуле (1) и взвешенная. Внедрён "
  "слой стилей переходов с тремя вариантами, механизм "
  "предварительного приглушения (\u22121.5 дБ / 0.5 с) и логика "
  "учёта вокала (порог HR = 0.85). Разработана концепция четырёх "
  "сценарных профилей (см. раздел 3.3). Взвешенная модель показала "
  "средний прирост NDCG@5 [11] на +0.23 относительно базовой, "
  "подтвердив необходимость адаптации под контекст.")


# ======================================================================
# ГЛАВА 4
# ======================================================================
doc.add_heading("4 Экспериментальное исследование моделей ранжирования", level=1)
blank()

doc.add_heading("4.1 Методология ML-сравнения", level=2)

p("Разработана строгая методология на основе подхода Learning-to-Rank (LTR):")

dash_item("задача формализована как LTR: «запрос» = (текущий трек, сценарий), "
          "«документы» = пул кандидатов;")
dash_item("сконструирована синтетическая разметка релевантности: оценка "
          "0\u20133 для каждого трека по каждому сценарию;")
dash_item("основная метрика: NDCG@5;")
dash_item("вектор признаков: bpm_diff, energy_diff, genre_match, bpm_in_range, "
          "energy_in_range.")

p("В эксперименте участвовали три модели:")

numbered_item(1, "Baseline (score_proxy) \u2014 универсальная эвристика.")
numbered_item(2, "взвешенная модель \u2014 сценарно-адаптивная эвристика.")
numbered_item(3, "LTR-модель (RandomForest [12, 13]), "
              "обученная на синтетических данных релевантности.")


doc.add_heading("4.2 Проведение эксперимента", level=2)

p("Эксперимент проведён на авторском корпусе из 258 треков. Выбрано "
  "10 репрезентативных якорей. Данные разделены 80/20 по якорям "
  "(разделение по группам), что исключает утечку данных. Для каждого из "
  "2 тестовых якорей и 4 сценариев (8 запросов) сгенерированы "
  "топ-5 списки от каждой модели.")


doc.add_heading("4.3 Анализ результатов", level=2)

p("Результаты эксперимента представлены в таблице 3.")

add_table(
    "Результаты сравнения моделей ранжирования по метрике NDCG@5",
    ["Сценарий", "Baseline", "Weighted", "LTR-модель"],
    [
        ["background", "0.381", "0.635 (+67%)", "0.895 (+135%)"],
        ["workout", "0.552", "0.781 (+41%)", "0.941 (+70%)"],
        ["club", "0.588", "0.799 (+36%)", "0.933 (+59%)"],
        ["focus", "0.360", "0.602 (+67%)", "0.902 (+150%)"],
    ],
)

p("Анализ результатов позволяет сделать следующие выводы.")

p_multi([
    ("Ограниченность базовой модели. ", True, False),
    ("Универсальная эвристика показывает невысокое качество, особенно "
     "в сценариях background (0.381) и focus (0.360), где важен не "
     "только темп, но и жанр.", False, False),
])

p_multi([
    ("Эффективность взвешенной эвристики. ", True, False),
    ("Введение сценарно-зависимых весов даёт средний прирост NDCG@5 "
     "в +0.23. Это доказывает важность адаптации под контекст.", False, False),
])

p_multi([
    ("Превосходство LTR-модели. ", True, False),
    ("Модель машинного обучения показала наилучший результат во всех "
     "сценариях с приростом от +59% до +150%. ML-модель способна улавливать "
     "нелинейные зависимости между признаками.", False, False),
])

p("Полученные результаты подтверждают основную гипотезу исследования "
  "(см. таблицу 3): ML-подход является наиболее эффективным "
  "для генерации сценарных плейлистов.")


doc.add_heading("4.4 Обсуждение ограничений", level=2)

p_multi([
    ("Малый размер корпуса. ", True, False),
    ("Эксперименты проведены на 258 треках. Для более робастной "
     "модели требуется значительно больший набор данных.", False, False),
])

p_multi([
    ("Синтетическая разметка релевантности. ", True, False),
    ("«Истинная релевантность» генерирована эвристическими правилами. "
     "Модель хорошо предсказывает правила, но не обязательно "
     "реальные пользовательские предпочтения.", False, False),
])

p("Следующим шагом является переход к сбору реальной разметки от "
  "слушателей через A/B тестирование и явные оценки.")

p("Выводы по главе 4.", bold=True)

p("Разработана и применена строгая методология ML-сравнения на основе "
  "LTR-подхода [3, 4] и метрики NDCG@5 [11]. Эксперимент на авторском "
  "корпусе из 258 треков с 10 стартовыми композициями и 4 сценариями "
  "количественно подтвердил преимущество LTR-модели (RandomForest [12]) "
  "над эвристическими подходами: средний NDCG@5 = 0.92, прирост "
  "от +59% до +150% в зависимости от сценария (см. таблицу 3). "
  "Выявлены ограничения: "
  "малый размер корпуса и синтетическая разметка релевантности. "
  "Определено направление дальнейшей работы \u2014 сбор реальной "
  "пользовательской разметки.")


# ======================================================================
# ЗАКЛЮЧЕНИЕ
# ======================================================================
doc.add_heading("ЗАКЛЮЧЕНИЕ", level=1)
blank()

p("В рамках данной работы был спроектирован, реализован и верифицирован "
  "программный комплекс для автоматизированной генерации сценарных "
  "музыкальных миксов. Решены все поставленные задачи:")

numbered_item(1,
    "Проведён анализ предметной области. Выделены три класса систем "
    "(на основе правил, эвристические, на основе ML). Проведено "
    "сравнение с Pioneer rekordbox [5, 6] (см. таблицу 1). "
    "Сформулирована постановка задачи.")
numbered_item(2,
    "Спроектирован и реализован программный комплекс на базе методологии "
    "«пирамиды качества» (v1\u2013v6.15). Обработан корпус из 466 треков "
    "с извлечением акустических и структурных признаков "
    "(см. таблицу 2).")
numbered_item(3,
    "Разработаны эвристические модели ранжирования: универсальная "
    "по формуле (1) и взвешенная. Внедрён "
    "слой стилей переходов, предварительное приглушение "
    "и логика учёта вокала.")
numbered_item(4,
    "Проведено ML-сравнение трёх моделей (см. таблицу 3). "
    "LTR-модель (RandomForest [12]) продемонстрировала средний "
    "NDCG@5 [11] = 0.92, прирост от +59% до +150% в зависимости "
    "от сценария (см. таблицу 3).")
numbered_item(5,
    "Определены ограничения (размер корпуса, синтетическая разметка "
    "релевантности) и направления дальнейшей работы (реальная "
    "пользовательская разметка).")

p("Техническая верификация финального варианта микса представлена "
  "в таблице 4.")

# TABLE 4 — Final metrics seed=54 (8 rows)
add_table(
    "Итоговые метрики финального варианта микса (seed = 54)",
    ["Метрика", "Значение", "Пояснение"],
    [
        ["Непрерывность", "Результат проверки \u2014 положительный", "Нет перемотки аудио; курсоры монотонно растут"],
        ["Время звучания", "6/6", "Все промежуточные треки \u2265 4.0 с"],
        ["Предварит. приглушение", "7/7", "Приглушение на всех 7 переходах"],
        ["Короткие треки", "0", "Нет аномалий времени звучания"],
        ["Средняя оценка совместимости", "1.0925", "Высокое музыкальное сопряжение"],
        ["Понижение стиля (вокал)", "4/7", "Защита от наложения вокальных партий"],
        ["Длительность микса", "\u2248291 с", "Полноценный DJ-сет из 8 треков"],
        ["Размер файла", "49.0 МБ", "44100 Гц, стерео, 16 бит"],
    ],
)

p("Дополнительно реализованы расширения: генератор DJ-эффектов (5 типов), "
  "конвейер аудио-улучшений с LUFS-нормализацией и привязкой "
  "к долям такта, замедленный рендер с реверберацией "
  "(алгоритм Шрёдера [10]) и структурно-осознанные переходы.")

p("Всего в ходе работы создано 36 скриптов, 54 WAV-рендера, "
  "57 отчётов, более 200 CSV-таблиц диагностики. Проект включает "
  "36 коммитов в системе контроля версий Git.")

p("Научная новизна работы.", bold=True)

p("Научная новизна заключается в следующем:")

numbered_item(1,
    "Предложена и экспериментально верифицирована методология "
    "количественного сравнения моделей ранжирования для задачи "
    "сценарного диджеинга, основанная на метрике NDCG@5 [11] и "
    "синтетической разметке релевантности с градуированной шкалой "
    "(0\u20133).")
numbered_item(2,
    "Предложена итеративная методология "
    "«пирамиды качества» для разработки систем автоматического "
    "диджеинга, обеспечивающая контролируемое наращивание "
    "функциональности с верификацией на каждом этапе.")
numbered_item(3,
    "Экспериментально показано превосходство LTR-модели [3, 4] "
    "(RandomForest [12]) над эвристическими подходами в задаче "
    "сценарного ранжирования треков (средний NDCG@5 = 0.92, "
    "прирост от +59% до +150% в зависимости от сценария).")

blank()
p("Ограничения исследования.", bold=True)

p("Необходимо отметить следующие ограничения, определяющие "
  "направления дальнейшей работы:")

numbered_item(1,
    "Малый размер корпуса (258 треков для ML-экспериментов). "
    "Для построения более робастной и обобщающей LTR-модели "
    "требуется значительно больший и более разнообразный набор "
    "данных, особенно для сценариев background и focus.")
numbered_item(2,
    "Синтетическая разметка релевантности. «Истинная релевантность» "
    "сгенерирована на основе эвристических правил. Обученная "
    "модель хорошо предсказывает правила, но не обязательно "
    "отражает реальные пользовательские предпочтения.")
numbered_item(3,
    "Отсутствие субъективной экспертной оценки качества "
    "аудиомиксов. Верификация проведена автоматическими тестами, "
    "но формальное слушательское тестирование (MOS, MUSHRA) "
    "не проводилось.")

blank()
p("Направления дальнейшей работы.", bold=True)

dash_item("Сбор реальной пользовательской разметки через A/B "
          "тестирование и явные оценки (like/dislike/skip).")
dash_item("Расширение музыкального корпуса до 1000+ треков "
          "с более равномерным жанровым покрытием.")
dash_item("Проведение формального слушательского тестирования "
          "для валидации автоматических метрик.")
dash_item("Интеграция нейросетевых моделей (трансформеры) "
          "для извлечения эмбеддингов треков.")

blank()
p("Цель работы достигнута: создан и экспериментально верифицирован "
  "программный комплекс, способный генерировать контекстно-релевантные "
  "музыкальные миксы. Экспериментальные данные подтверждают "
  "преимущество ML-подхода над эвристическими методами.")


# ======================================================================
# СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ
# ======================================================================
doc.add_heading("СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ", level=1)
blank()

references = [
    # 1 (was 12) — Music recommendation systems — first cited in intro
    "Schedl, M. Music Recommendation Systems: Techniques, Use Cases, and "
    "Challenges / M. Schedl [et al.] // Recommender Systems Handbook / "
    "ed. F. Ricci. \u2014 Springer, 2022. \u2014 P. 927\u2013971.",

    # 2 (was 10) — Auto DJ — cited in intro
    "Cliff, D. Hang the DJ: Automatic Sequencing and Seamless Mixing of "
    "Dance-Music Tracks / D. Cliff. \u2014 Technical Report, HP Labs, 2000. \u2014 22 p.",

    # 3 (was 1) — LTR overview — cited in 1.1
    "Burges, C.J.C. From RankNet to LambdaRank to LambdaMART: An Overview / "
    "C.J.C. Burges. \u2014 Microsoft Research Technical Report MSR-TR-2010-82. \u2014 "
    "2010. \u2014 11 p.",

    # 4 (was 3) — LTR: Learning to Rank for IR — cited in 1.1
    "Liu, T.-Y. Learning to Rank for Information Retrieval / T.-Y. Liu // "
    "Foundations and Trends in Information Retrieval. \u2014 2009. \u2014 "
    "Vol. 3, no. 3. \u2014 P. 225\u2013331.",

    # 5 (was 17) — Pioneer rekordbox — cited in 1.2
    "Pioneer DJ Corporation. rekordbox: DJ Software \u2014 Instruction Manual, "
    "version 6.x [\u042d\u043b\u0435\u043a\u0442\u0440\u043e\u043d\u043d\u044b\u0439 \u0440\u0435\u0441\u0443\u0440\u0441]. \u2014 AlphaTheta Corporation, 2024. \u2014 "
    "\u0420\u0435\u0436\u0438\u043c \u0434\u043e\u0441\u0442\u0443\u043f\u0430: https://rekordbox.com/en/support/. \u2014 (\u0434\u0430\u0442\u0430 \u043e\u0431\u0440\u0430\u0449\u0435\u043d\u0438\u044f: 28.03.2026).",

    # 6 (was 18) — Pioneer rekordbox CloudDirectPlay — cited in 1.2
    "Pioneer DJ Corporation. rekordbox CloudDirectPlay and Automated Transitions "
    "[\u042d\u043b\u0435\u043a\u0442\u0440\u043e\u043d\u043d\u044b\u0439 \u0440\u0435\u0441\u0443\u0440\u0441]. \u2014 AlphaTheta Corporation, 2024. \u2014 "
    "\u0420\u0435\u0436\u0438\u043c \u0434\u043e\u0441\u0442\u0443\u043f\u0430: https://rekordbox.com/en/feature/. \u2014 (\u0434\u0430\u0442\u0430 \u043e\u0431\u0440\u0430\u0449\u0435\u043d\u0438\u044f: 28.03.2026).",

    # 7 (was 7) — librosa — same number
    "McFee, B. librosa: Audio and Music Signal Analysis in Python / B. McFee "
    "[et al.] // Proceedings of the 14th Python in Science Conference. \u2014 "
    "2015. \u2014 P. 18\u201324.",

    # 8 (was 19) — numpy — cited in 2.5
    "Harris, C.R. Array Programming with NumPy / C.R. Harris [et al.] // "
    "Nature. \u2014 2020. \u2014 Vol. 585, no. 7825. \u2014 P. 357\u2013362.",

    # 9 (was 20) — scipy — cited in 2.5
    "Virtanen, P. SciPy 1.0: Fundamental Algorithms for Scientific Computing "
    "in Python / P. Virtanen [et al.] // Nature Methods. \u2014 2020. \u2014 "
    "Vol. 17, no. 3. \u2014 P. 261\u2013272.",

    # 10 (was 13) — Schroeder reverb — cited in 2.5
    "Schroeder, M.R. Natural Sounding Artificial Reverberation / M.R. Schroeder "
    "// Journal of the Audio Engineering Society. \u2014 1962. \u2014 Vol. 10, "
    "no. 3. \u2014 P. 219\u2013223.",

    # 11 (was 2) — NDCG — cited in 3.3
    "J\u00e4rvelin, K. Cumulated Gain-Based Evaluation of IR Techniques / "
    "K. J\u00e4rvelin, J. Kek\u00e4l\u00e4inen // ACM Transactions on Information "
    "Systems. \u2014 2002. \u2014 Vol. 20, no. 4. \u2014 P. 422\u2013446.",

    # 12 (was 5) — Random Forests — cited in ch4
    "Breiman, L. Random Forests / L. Breiman // Machine Learning. \u2014 "
    "2001. \u2014 Vol. 45, no. 1. \u2014 P. 5\u201332.",

    # 13 (was 6) — scikit-learn — cited in ch4
    "Pedregosa, F. Scikit-learn: Machine Learning in Python / F. Pedregosa "
    "[et al.] // Journal of Machine Learning Research. \u2014 2011. \u2014 "
    "Vol. 12. \u2014 P. 2825\u20132830.",

    # 14 (was 4) — LTR: pairwise approach
    "Cao, Z. Learning to Rank: From Pairwise Approach to Listwise Approach / "
    "Z. Cao [et al.] // Proceedings of the 24th International Conference on "
    "Machine Learning (ICML). \u2014 2007. \u2014 P. 129\u2013136.",

    # 15 (was 8) — librosa 0.10 release
    "McFee, B. librosa 0.10: Audio and Music Signal Analysis in Python, "
    "Release 0.10.0 [\u042d\u043b\u0435\u043a\u0442\u0440\u043e\u043d\u043d\u044b\u0439 \u0440\u0435\u0441\u0443\u0440\u0441] / B. McFee [et al.]. \u2014 2023. \u2014 "
    "\u0420\u0435\u0436\u0438\u043c \u0434\u043e\u0441\u0442\u0443\u043f\u0430: https://librosa.org/doc/latest/. \u2014 (\u0434\u0430\u0442\u0430 \u043e\u0431\u0440\u0430\u0449\u0435\u043d\u0438\u044f: 28.03.2026).",

    # 16 (was 9) — Song structure
    "McFee, B. Analyzing Song Structure with Spectral Clustering / B. McFee, "
    "D.P.W. Ellis // Proceedings of ISMIR. \u2014 2014. \u2014 P. 1\u20136.",

    # 17 (was 11) — Audio classification
    "Burred, J.J. Hierarchical Automatic Audio Signal Classification / "
    "J.J. Burred, A. Lerch // Journal of the Audio Engineering Society. \u2014 "
    "2004. \u2014 Vol. 52, no. 7/8. \u2014 P. 724\u2013739.",

    # 18 (was 14) — Physical audio
    "Smith, J.O. Physical Audio Signal Processing / J.O. Smith. \u2014 "
    "W3K Publishing, 2010. \u2014 814 p.",

    # 19 (was 15) — Audio fingerprinting
    "Sonnleitner, R. Robust Quad-Based Audio Fingerprinting / R. Sonnleitner, "
    "G. Widmer // IEEE/ACM Transactions on Audio, Speech, and Language "
    "Processing. \u2014 2016. \u2014 Vol. 24, no. 3. \u2014 P. 409\u2013421.",

    # 20 (was 16) — python-docx
    "Canny, S. python-docx: Create, read, and update Microsoft Word .docx files, "
    "version 1.1.2 [\u042d\u043b\u0435\u043a\u0442\u0440\u043e\u043d\u043d\u044b\u0439 \u0440\u0435\u0441\u0443\u0440\u0441] / S. Canny. \u2014 2024. \u2014 "
    "\u0420\u0435\u0436\u0438\u043c \u0434\u043e\u0441\u0442\u0443\u043f\u0430: https://python-docx.readthedocs.io/. \u2014 (\u0434\u0430\u0442\u0430 \u043e\u0431\u0440\u0430\u0449\u0435\u043d\u0438\u044f: 28.03.2026).",

    # 21 (was 21) — LTR: LambdaMART practical
    "Wu, Q. Adapting Boosting for Information Retrieval Measures / Q. Wu, "
    "C.J.C. Burges, K.M. Svore, J. Gao // Information Retrieval. \u2014 "
    "2010. \u2014 Vol. 13, no. 3. \u2014 P. 254\u2013270.",

    # 22 (was 22) — soundfile
    "Bastien Liutkus. SoundFile: An Audio Library Based on libsndfile, "
    "version 0.13 [\u042d\u043b\u0435\u043a\u0442\u0440\u043e\u043d\u043d\u044b\u0439 \u0440\u0435\u0441\u0443\u0440\u0441]. \u2014 2024. \u2014 "
    "\u0420\u0435\u0436\u0438\u043c \u0434\u043e\u0441\u0442\u0443\u043f\u0430: https://python-soundfile.readthedocs.io/. \u2014 (\u0434\u0430\u0442\u0430 \u043e\u0431\u0440\u0430\u0449\u0435\u043d\u0438\u044f: 28.03.2026).",
]

for i, ref in enumerate(references, 1):
    par = doc.add_paragraph()
    par.paragraph_format.first_line_indent = Cm(0)
    par.paragraph_format.left_indent = Cm(1.25)
    par.paragraph_format.first_line_indent = Cm(-1.25)
    run = par.add_run(f"{i}. {ref}")
    run.font.name = "Times New Roman"
    run.font.size = Pt(14)


# ======================================================================
# ПРИЛОЖЕНИЕ А
# ======================================================================
doc.add_heading("ПРИЛОЖЕНИЕ А", level=1)
p("Сводная таблица экспериментов и артефактов", bold=True, align="center")
blank()

add_table(
    "Эволюция версий системы (v6.0\u2013v6.15)",
    ["Версия", "Ключевое изменение", "Результат"],
    [
        ["v6.0", "Базовый конвейер (непрерывность + время звучания + OLA)", "положительный"],
        ["v6.1", "Слой стилей переходов (3 варианта)", "повышена выразительность"],
        ["v6.2", "Предварительное приглушение (\u22121.5 дБ / 0.5 с)", "приглушение 4/7"],
        ["v6.6", "Защита коротких промежуточных треков", "аномалий 0"],
        ["v6.7", "Оптимизация маршрута, seed 42\u219243", "время звучания 6/6"],
        ["v6.9", "Учёт вокала (HR > 0.60)", "вокальный риск 7/7"],
        ["v6.10", "Подбор порога HR (0.75 / 0.80 / 0.85)", "оптимум 0.85"],
        ["v6.11", "Порог вокала 0.60\u21920.85", "вокальный риск 5/7"],
        ["v6.13", "Перебор seed 43\u201360", "лучший seed = 54 (7/7)"],
        ["v6.15", "Полный тест seeds 43/45/49/54", "seed = 54, финальный"],
    ],
)

add_table(
    "Сравнительный тест финальных начальных значений генератора",
    ["Seed", "Стартовая композиция", "Темп", "Время зв.", "Пригл.", "Оценка совм.", "Длит."],
    [
        ["43", "McEvoy \u2014 Wicked Game", "112.3", "6/6", "5/7", "1.0906", "264 с"],
        ["45", "Aortaa \u2014 Sippin", "123.0", "6/6", "6/7", "1.1224", "200 с"],
        ["49", "Gruppa Skryptonite", "136.0", "5/6", "6/7", "1.0819", "255 с"],
        ["54", "Tommee Profitt \u2014 In The End", "152.0", "6/6", "7/7", "1.0925", "291 с"],
    ],
)

add_table(
    "Ключевые скрипты проекта",
    ["Скрипт", "Назначение"],
    [
        ["route_dj_core.py", "Ядро рендера (непрерывность, время звучания, OLA, стили)"],
        ["dj_continuous_route.py", "Построение непрерывного маршрута"],
        ["dj_effects_engine.py", "Генератор DJ-эффектов (5 типов)"],
        ["dj_metrics.py", "Расчёт метрик качества микса"],
        ["run_selfmade_transition_v6_15_full_benchmark.py", "Финальный сравнительный тест"],
        ["run_segment_structure_analysis.py", "Структурный анализ 466 треков"],
        ["run_enhanced_render.py", "Улучшенный рендер с LUFS-нормализацией"],
        ["run_slowed_reverb_render.py", "Замедленный рендер с реверберацией"],
        ["visualize_route.py", "Визуализация энергетической дуги"],
    ],
)


# ======================================================================
# SAVE
# ======================================================================
os.makedirs(os.path.dirname(OUT), exist_ok=True)
doc.save(OUT)

# ── Stats ─────────────────────────────────────────────────────────────
total_chars = sum(len(p.text) for p in doc.paragraphs)
for t in doc.tables:
    for row in t.rows:
        for cell in row.cells:
            total_chars += len(cell.text)
est_pages = total_chars / 1800  # TNR 14pt, 1.5 spacing
n_tables = len(doc.tables)
headings = [p for p in doc.paragraphs if p.style.name.startswith("Heading")]

print(f"Saved: {OUT}")
print(f"Characters: {total_chars}")
print(f"Estimated pages: {est_pages:.0f}")
print(f"Tables: {n_tables}")
print(f"Headings: {len(headings)}")
