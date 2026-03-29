"""Generate Dnevnik_Praktiki_Konovalov_2026.docx — practice diary."""

from docx import Document
from docx.shared import Pt, Cm, Mm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn, nsdecls
from docx.oxml import parse_xml
import os

OUT = os.path.join(
    os.path.dirname(__file__), "..", "outputs",
    "Dnevnik_Praktiki_Konovalov_2026.docx",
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
# STYLES
# ======================================================================
style_normal = doc.styles["Normal"]
style_normal.font.name = "Times New Roman"
style_normal.font.size = Pt(14)
style_normal.paragraph_format.line_spacing = 1.5
style_normal.paragraph_format.space_before = Pt(0)
style_normal.paragraph_format.space_after = Pt(0)
style_normal.paragraph_format.first_line_indent = Cm(1.25)
rPr = style_normal.element.get_or_add_rPr()
rFonts = rPr.find(qn("w:rFonts"))
if rFonts is None:
    rFonts = parse_xml(f'<w:rFonts {nsdecls("w")} w:eastAsia="Times New Roman"/>')
    rPr.append(rFonts)
else:
    rFonts.set(qn("w:eastAsia"), "Times New Roman")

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


def blank():
    par = doc.add_paragraph()
    par.paragraph_format.first_line_indent = Cm(0)
    return par


def p(text, bold=False, align=None, size=None, indent=True):
    par = doc.add_paragraph()
    if not indent:
        par.paragraph_format.first_line_indent = Cm(0)
    run = par.add_run(text)
    run.bold = bold
    run.font.name = "Times New Roman"
    run.font.size = Pt(size or 14)
    if align == "center":
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.first_line_indent = Cm(0)
    elif align == "right":
        par.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        par.paragraph_format.first_line_indent = Cm(0)
    return par


# ======================================================================
# TITLE PAGE
# ======================================================================
first_section = doc.sections[0]
first_section.footer.is_linked_to_previous = False
for par in first_section.footer.paragraphs:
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
p("ДНЕВНИК", bold=True, align="center", size=16)
p("производственной практики", bold=True, align="center", size=14)
p("(научно-исследовательская работа)", bold=True, align="center", size=14)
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


# ======================================================================
# PAGE 2 — DIARY TABLE
# ======================================================================
doc.add_section()
sec2 = doc.sections[1]
sec2.top_margin = Mm(20)
sec2.bottom_margin = Mm(20)
sec2.left_margin = Mm(30)
sec2.right_margin = Mm(15)
sec2.footer.is_linked_to_previous = False
# Page number
footer = sec2.footer
par_f = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
par_f.alignment = WD_ALIGN_PARAGRAPH.CENTER
par_f.paragraph_format.first_line_indent = Cm(0)
run_f = par_f.add_run()
run_f._element.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>'))
run_f2 = par_f.add_run()
run_f2._element.append(parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> PAGE </w:instrText>'))
run_f3 = par_f.add_run()
run_f3._element.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>'))
for r in [run_f, run_f2, run_f3]:
    r.font.name = "Times New Roman"
    r.font.size = Pt(12)
sectPr = sec2._sectPr
sectPr.append(parse_xml(f'<w:pgNumType {nsdecls("w")} w:start="2"/>'))


doc.add_heading("ДНЕВНИК ПРОХОЖДЕНИЯ ПРАКТИКИ", level=1)
blank()

p("Студент: Коновалов Александр Алексеевич, группа МСМТ-241", indent=False)
p("Место прохождения: НИУ ВШЭ МИЭМ, Департамент компьютерной инженерии",
  indent=False)
p("Руководитель: Грошев М.С., стажёр-исследователь", indent=False)
p("Срок прохождения: 12.01.2026 \u2013 28.03.2026", indent=False)
blank()

# ── DIARY TABLE ───────────────────────────────────────────────────────
diary_entries = [
    ["12.01\u201323.01.2026",
     "Изучение научной литературы по автоматическому "
     "диджеингу и рекомендательным системам. Анализ "
     "существующих программных решений для автоматизации "
     "DJ-сведения, в том числе Pioneer rekordbox.",
     "Составлена сравнительная таблица по функциональным "
     "критериям. Обоснована постановка задачи.",
     "\u2014"],

    ["26.01\u201330.01.2026",
     "Формирование авторского корпуса музыкальных "
     "треков. Определение структуры хранения данных "
     "и правил ведения реестра.",
     "Корпус из 466 треков по 7 жанрам. "
     "Реестр метаданных сформирован.",
     "\u2014"],

    ["02.02\u201313.02.2026",
     "Реализация модуля извлечения акустических и "
     "структурных признаков аудиозаписей.",
     "Для каждого трека извлечено 28 признаков: "
     "темп, тональность, энергия, тембр, "
     "структурные маркеры (drop, outro, "
     "энергетический профиль).",
     "\u2014"],

    ["16.02\u201320.02.2026",
     "Проектирование архитектуры программного "
     "комплекса. Реализация модуля построения "
     "маршрута и базового конвейера рендеринга.",
     "Программный комплекс из 4 модулей. "
     "Рендер WAV (44100 Гц, стерео). "
     "Решены проблемы непрерывности и стыков (OLA).",
     "\u2014"],

    ["24.02\u201307.03.2026",
     "Разработка базовой модели ранжирования. "
     "Реализация слоя стилей переходов "
     "(плавный, выразительный, акцентированный). "
     "Предварительное приглушение и учёт вокала.",
     "Базовая модель по формуле (1). "
     "Три стиля переходов. "
     "Приглушение \u22121.5 дБ / 0.5 с. "
     "Учёт вокала: порог HR = 0.85.",
     "\u2014"],

    ["06.03\u201308.03.2026",
     "Сравнительный анализ с Pioneer rekordbox. "
     "Глубокий структурный анализ 466 треков: "
     "определение точек вступления, "
     "завершения и энергетического профиля.",
     "Таблица сравнения по 5 критериям. "
     "Структурные маркеры для всех 466 треков. "
     "Реализованы структурно-осознанные переходы.",
     "\u2014"],

    ["09.03\u201311.03.2026",
     "Реализация генератора DJ-эффектов "
     "(5 типов) средствами NumPy и SciPy. "
     "Интеграция структурно-осознанных переходов "
     "в конвейер рендеринга.",
     "Генератор без внешних сэмплов. "
     "Эффекты применены к 3 из 7 переходов. "
     "Переходы от точки drop: 5 из 7.",
     "\u2014"],

    ["12.03\u201316.03.2026",
     "Разработка взвешенной модели с "
     "динамическими весами для четырёх "
     "сценарных профилей: background, workout, "
     "club, focus.",
     "Взвешенная модель реализована. "
     "Прирост NDCG@5 на +0.23 "
     "относительно базовой модели.",
     "\u2014"],

    ["17.03\u201319.03.2026",
     "Формирование синтетической разметки "
     "релевантности (шкала 0\u20133). "
     "Обучение LTR-модели (RandomForest). "
     "Проведение сравнительного ML-эксперимента.",
     "LTR-модель: средний NDCG@5 = 0.92. "
     "Прирост от +59% до +150% "
     "в зависимости от сценария.",
     "\u2014"],

    ["20.03\u201321.03.2026",
     "Реализация замедленного рендера "
     "(3 варианта: 0.90, 0.85, 0.75) "
     "и реверберации по алгоритму Шрёдера "
     "(3 уровня интенсивности).",
     "9 вариантов замедленного рендера. "
     "Все прошли проверку непрерывности.",
     "\u2014"],

    ["24.03\u201325.03.2026",
     "Реализация конвейера аудио-улучшений: "
     "LUFS-нормализация, привязка точек выхода "
     "к долям такта, обнаружение вокальных пауз.",
     "LUFS: 8/8 треков. "
     "Привязка к долям: 7/7. "
     "Финальный WAV-микс: \u2248291 с, 49.0 МБ.",
     "\u2014"],

    ["26.03\u201327.03.2026",
     "Оформление отчёта по практике в "
     "соответствии с ГОСТ. Генерация "
     "презентации к предзащите.",
     "Отчёт: \u224825 стр., 8 таблиц, "
     "3 рисунка, 22 источника. "
     "Презентация: 12 слайдов. "
     "Итого: 36 скриптов, 54 WAV-рендера.",
     "\u2014"],
]

# Create table: full width, 4 columns
# Date(15%) | Task(30%) | Result(42%) | Mark(13%)
total_width = Cm(16.5)
col_pcts = [0.15, 0.30, 0.42, 0.13]

tbl = doc.add_table(rows=1 + len(diary_entries), cols=4)
tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
tbl.autofit = False

for ci, pct in enumerate(col_pcts):
    w = int(total_width * pct)
    for row in tbl.rows:
        row.cells[ci].width = w

# Borders
tblPr = tbl._tbl.tblPr if tbl._tbl.tblPr is not None else parse_xml(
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


def set_cell(cell, text, bold=False, center=False):
    cell.text = ""
    par = cell.paragraphs[0]
    par.paragraph_format.first_line_indent = Cm(0)
    par.paragraph_format.space_before = Pt(2)
    par.paragraph_format.space_after = Pt(2)
    par.paragraph_format.line_spacing = 1.0
    if center:
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = par.add_run(str(text))
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)
    run.bold = bold


# Header
headers = ["Дата", "Содержание работы", "Результат", "Отметка\nруковод."]
for ci, h in enumerate(headers):
    set_cell(tbl.rows[0].cells[ci], h, bold=True, center=True)

# Data
for ri, (date, task, result, mark) in enumerate(diary_entries):
    set_cell(tbl.rows[ri + 1].cells[0], date, center=True)
    set_cell(tbl.rows[ri + 1].cells[1], task)
    set_cell(tbl.rows[ri + 1].cells[2], result)
    set_cell(tbl.rows[ri + 1].cells[3], mark, center=True)


# ── SIGNATURES ────────────────────────────────────────────────────────
blank()
blank()

par_s1 = doc.add_paragraph()
par_s1.paragraph_format.first_line_indent = Cm(0)
run_s1 = par_s1.add_run("Руководитель практики: _______________ / Грошев М.С. /")
run_s1.font.name = "Times New Roman"
run_s1.font.size = Pt(14)

blank()

par_s2 = doc.add_paragraph()
par_s2.paragraph_format.first_line_indent = Cm(0)
run_s2 = par_s2.add_run("Студент: _______________ / Коновалов А.А. /")
run_s2.font.name = "Times New Roman"
run_s2.font.size = Pt(14)


# ======================================================================
# SAVE
# ======================================================================
os.makedirs(os.path.dirname(OUT), exist_ok=True)
doc.save(OUT)

print(f"Saved: {OUT}")
print(f"Diary entries: {len(diary_entries)}")
total_chars = sum(len(p.text) for p in doc.paragraphs)
for t in doc.tables:
    for row in t.rows:
        for cell in row.cells:
            total_chars += len(cell.text)
print(f"Estimated pages: {1 + (total_chars - 300) / 1800:.0f}")
