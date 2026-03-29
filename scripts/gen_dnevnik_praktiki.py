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
    ["12.01 \u2013 24.01",
     "Анализ предметной области и обзор литературы",
     "Изучены подходы к автоматическому диджеингу: системы на основе "
     "правил, эвристические, на основе ML [1, 2]. Проведён обзор метрик "
     "качества ранжирования (NDCG) [11]. Сформулированы цель и задачи "
     "исследования"],

    ["27.01 \u2013 07.02",
     "Формирование корпуса данных и извлечение признаков",
     "Сформирован авторский корпус (466 треков, 7 жанров). Извлечены "
     "акустические признаки (BPM, energy, key, тембр) средствами "
     "librosa [7]. Подготовлены три выборки: 77 (верификация), "
     "258 (ML), 466 (структурный анализ)"],

    ["10.02 \u2013 21.02",
     "Проектирование и реализация конвейера рендеринга",
     "Реализован модуль непрерывного рендеринга маршрута (v1\u2013v5). "
     "Решены проблемы непрерывности (v3), времени звучания (v4, 6/6), "
     "артефактов стыков (v5, OLA 10 мс). Формат: WAV, 44100 Гц, стерео"],

    ["24.02 \u2013 28.02",
     "Разработка базовой модели ранжирования и слоя стилей переходов",
     "Реализована базовая модель по формуле (1). Внедрён слой стилей "
     "переходов (v6.1): плавный, выразительный, акцентированный. "
     "Реализовано предварительное приглушение (v6.2\u2013v6.4, "
     "\u22121.5 дБ / 0.5 с)"],

    ["03.03 \u2013 05.03",
     "Логика учёта вокала и оптимизация маршрута",
     "Добавлена логика учёта вокала (v6.9\u2013v6.11): порог HR = 0.85. "
     "Выполнен перебор начальных значений генератора (v6.13, "
     "seeds 43\u201360). Финальный вариант: seed = 54, покрытие "
     "приглушения 7/7 (v6.15)"],

    ["06.03 \u2013 08.03",
     "Сравнительный анализ с rekordbox и структурный анализ треков",
     "Проведён сравнительный анализ с Pioneer rekordbox [5, 6]. "
     "Выполнен глубокий структурный анализ 466 треков: drop, outro, "
     "energy profile. Реализованы структурно-осознанные переходы"],

    ["09.03 \u2013 11.03",
     "Генератор DJ-эффектов и структурно-осознанные переходы",
     "Создан генератор DJ-эффектов (5 типов, NumPy [8] / SciPy [9]). "
     "Внедрены структурно-осознанные переходы (v2): чтение от точки "
     "drop, эффект предварительного прослушивания. Результат: "
     "5/7 переходов с drop"],

    ["12.03 \u2013 16.03",
     "Разработка взвешенной модели и сценарных профилей",
     "Разработана взвешенная модель с динамическими весами для "
     "4 сценариев (background, workout, club, focus). Средний "
     "прирост NDCG@5 на +0.23 относительно базовой модели"],

    ["17.03 \u2013 19.03",
     "Обучение LTR-модели и ML-эксперимент",
     "Сформирована синтетическая разметка релевантности (шкала 0\u20133). "
     "Обучена LTR-модель (RandomForest [12, 13]). Проведено сравнение "
     "3 моделей: средний NDCG@5 = 0.92, прирост от +59% до +150%"],

    ["20.03 \u2013 21.03",
     "Замедленный рендер с реверберацией",
     "Реализованы 3 варианта замедления (0.90, 0.85, 0.75) и "
     "реверберация по алгоритму Шрёдера [10] (3 интенсивности). "
     "Все варианты прошли проверку непрерывности"],

    ["24.03 \u2013 25.03",
     "Конвейер аудио-улучшений",
     "Реализован расширенный рендер: LUFS-нормализация (\u221214.0 LUFS, "
     "8/8 треков), привязка к долям такта (7/7), обнаружение вокальных "
     "пауз (6/7). Финальный WAV-микс: \u2248291 с, 49.0 МБ"],

    ["26.03 \u2013 27.03",
     "Оформление отчёта и подготовка к предзащите",
     "Подготовлен отчёт по практике (ГОСТ, \u224825 стр., 7 таблиц, "
     "3 рисунка, 22 источника). Сгенерирована презентация "
     "к предзащите (12 слайдов). Итого: 36 скриптов, 54 WAV-рендера"],
]

# Create table: full width, 3 columns
# Date(15%) | Task(30%) | Result(55%)
total_width = Cm(16.5)
col_pcts = [0.15, 0.30, 0.55]

tbl = doc.add_table(rows=1 + len(diary_entries), cols=3)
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
headers = ["Дата", "Содержание работы", "Результат"]
for ci, h in enumerate(headers):
    set_cell(tbl.rows[0].cells[ci], h, bold=True, center=True)

# Data
for ri, (date, task, result) in enumerate(diary_entries):
    set_cell(tbl.rows[ri + 1].cells[0], date, center=True)
    set_cell(tbl.rows[ri + 1].cells[1], task)
    set_cell(tbl.rows[ri + 1].cells[2], result)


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
