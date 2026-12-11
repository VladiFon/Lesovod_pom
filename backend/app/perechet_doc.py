# -*- coding: utf-8 -*-
"""Ведомость перечета деревьев, назначенных в рубку.

Два варианта:
  A) build_docx(...)  - DOCX-документ с полями как в бланке (редактируемый).
  B) build_pdf_overlay(...) - заполнение поверх скана бланка (PDF), 1:1 с формой.

Данные берутся из delyanka_item + mdo_raw_json (импорт МДО).
"""
from __future__ import annotations

import io
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_ALIGN_VERTICAL, WD_ROW_HEIGHT_RULE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt

BLANK_PDF_NAME = "perechetnaya_vedomost_blank.pdf"
TEMPLATE_DOCX_NAME = "perechetnaya_vedomost_template.docx"
PORODY = ["Сосна", "Ель", "Дуб", "Береза", "Осина", "Ольха", "Клен", "Прочие"]

def _set_font(run, size=9, bold=False, italic=False, underline=False):
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    run.underline = underline
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.get_or_add_rFonts()
    rFonts.set(qn("w:eastAsia"), "Times New Roman")


def _p(container, text="", size=9, bold=False, italic=False, align=None, space_before=0, space_after=0, keep_next=False):
    p = container.add_paragraph()
    if align is not None:
        p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    if keep_next:
        pf.keepWithNext = True
    run = p.add_run(text)
    _set_font(run, size=size, bold=bold, italic=italic)
    return p


def _add_run(p, text, size=9, bold=False, underline=False, italic=False):
    run = p.add_run(text)
    _set_font(run, size=size, bold=bold, underline=underline, italic=italic)
    return run


def _field(p, label, value="", size=9, after="", underline=True):
    if label:
        _add_run(p, label, size=size)
    val = _v(value)
    _add_run(p, " ")
    _add_run(p, val if val else (" " * 14), size=size, underline=underline)
    _add_run(p, " ")
    if after:
        _add_run(p, after, size=size)
    return p


def _set_cell_text(cell, text, size=6.5, bold=False, align=WD_ALIGN_PARAGRAPH.CENTER):
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.clear()
    run = p.add_run(str(text) if text is not None else "")
    _set_font(run, size=size, bold=bold)
    return p


def _set_borders(table, size=4):
    tbl = table._tbl
    tblPr = tbl.tblPr if tbl.tblPr is not None else tbl.add_tblPr()
    borders = OxmlElement('w:tblBorders')
    for name in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        b = OxmlElement(f'w:{name}')
        b.set(qn('w:val'), 'single')
        b.set(qn('w:sz'), str(size))
        b.set(qn('w:space'), '0')
        b.set(qn('w:color'), '000000')
        borders.append(b)
    tblPr.append(borders)


def _remove_table_borders(table):
    tbl = table._tbl
    tblPr = tbl.tblPr if tbl.tblPr is not None else tbl.add_tblPr()
    borders = OxmlElement('w:tblBorders')
    for name in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        b = OxmlElement(f'w:{name}')
        b.set(qn('w:val'), 'nil')
        borders.append(b)
    tblPr.append(borders)

ABBR = {
    "С": "Сосна", "Сос": "Сосна", "Е": "Ель", "Б": "Береза", "Д": "Дуб",
    "Ос": "Осина", "Ол": "Ольха", "Оль": "Ольха", "Олч": "Ольха чёрная",
    "Кл": "Клен", "Л": "Липа",
}


def _v(v: Any) -> str:
    if v is None:
        return ""
    s = str(v).strip()
    return "" if s.lower() in {"none", "null", "nan"} else s


def _load_mdo(item: Dict[str, Any]) -> Dict[str, Any]:
    raw = item.get("mdo_raw_json")
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    try:
        return json.loads(raw)
    except Exception:
        return {}


def collect_data(item: Dict[str, Any], delyanka: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Собирает плоский словарь полей для ведомости (приоритет: item -> mdo)."""
    mdo = _load_mdo(item)
    d = delyanka or {}

    def pick(*keys, default=""):
        for src in (item, mdo, d):
            for k in keys:
                val = src.get(k)
                if val not in (None, "", "None"):
                    return _v(val)
        return default

    lesxoz = pick("lesxoz")
    lesnichestvo = pick("lesnichestvo")
    kvartal = pick("kvartal")
    vydel = pick("vydel")
    lesoseka = pick("lesoseka_nomer", "lesoseka")
    god_rubki = pick("god_rubki", "god")
    pl_obsh = pick("ploshad_obshaya", "ploshad")
    pl_ekspl = pick("ploshad_ekspluatatsionnaya")
    kategoriya = pick("kategoriya_lesov")
    tip_lesa = pick("tip_lesa")
    poroda_preobl = pick("poroda_preobladayushchaya", "preobladayushchaya_poroda")
    polnota = pick("polnota")
    vozrast = pick("vozrast")
    sostav = pick("sostav")
    sostoyanie = pick("sostoyanie_nasazhdeniya")
    vid_rubki = pick("vid_rubki")
    sposob_rubki = pick("sposob_rubki")
    razryad = pick("razryad_taks")
    god_lesoustroystva = pick("god_lesoustroystva")
    data = pick("data", "data_sostavleniya")
    # производное: преобладающая порода из состава ("7С2Б1Е+Ос" -> Сосна)
    if not poroda_preobl and sostav:
        m = re.search(r"\d*([А-ЯA-ZЁ][а-яa-zё]*)", sostav)
        if m:
            poroda_preobl = ABBR.get(m.group(1), m.group(1))

    poroda_volumes = mdo.get("poroda_volumes") or {}
    poroda_order = mdo.get("poroda_order") or list(poroda_volumes.keys())

    # не эксплуатационная = общая - эксплуатационная (в МДО хранится эксплуатационная)
    pl_neekspl = pick("ploshad_neekspluatatsionnaya")
    if not pl_neekspl and pl_obsh and pl_ekspl:
        try:
            val = float(str(pl_obsh).replace(",", ".")) - float(str(pl_ekspl).replace(",", "."))
            pl_neekspl = str(int(val)) if abs(val - round(val)) < 1e-6 else f"{val:.2f}".rstrip("0").rstrip(".")
        except Exception:
            pl_neekspl = ""

    delyanka_nomer = pick("delyanka_nomer", "nomer_delyanki", "delyanka", default=vydel)

    return {
        "lesxoz": lesxoz,
        "lesnichestvo": lesnichestvo,
        "kvartal": kvartal,
        "vydel": vydel,
        "delyanka_nomer": delyanka_nomer,
        "lesoseka": lesoseka,
        "lesoseka_nomer": lesoseka,
        "god_rubki": god_rubki,
        "ploshad_obshaya": pl_obsh,
        "ploshad": pl_obsh,
        "ploshad_ekspluatatsionnaya": pl_ekspl,
        "ploshad_neekspl": pl_neekspl,
        "kategoriya_lesov": kategoriya,
        "tip_lesa": tip_lesa,
        "poroda_preobladayushchaya": poroda_preobl,
        "polnota": polnota,
        "vozrast": vozrast,
        "sostav": sostav,
        "sostoyanie_nasazhdeniya": sostoyanie,
        "sostoyanie": sostoyanie,
        "vid_rubki": vid_rubki,
        "sposob_rubki": sposob_rubki,
        "razryad_taks": razryad,
        "god_lesoustroystva": god_lesoustroystva,
        "data": data,
        "vyrubaemyy_zapas": pick("vyrubaemyy_zapas"),
        "vsego_zapas": pick("vsego_zapas"),
        "poroda_volumes": poroda_volumes,
        "poroda_order": poroda_order,
    }


def _replace_in_paragraph(paragraph, mapping: Dict[str, str]) -> None:
    """Заменяет {{ключ}} на значения. Работает по run'ам (сохраняет формат),
    а также умеет склеивать плейсхолдер, разорванный по run'ам."""
    if not paragraph.runs:
        return
    # простая замена внутри одного run
    for run in paragraph.runs:
        for k, v in mapping.items():
            ph = "{{" + k + "}}"
            if ph in run.text:
                run.text = run.text.replace(ph, v)
    # если плейсхолдер разорван по run'ам — склеиваем через общий текст
    full = "".join(r.text for r in paragraph.runs)
    if "{{" not in full:
        return
    replaced = full
    for k, v in mapping.items():
        replaced = replaced.replace("{{" + k + "}}", v)
    if replaced == full:
        return
    # записываем в первый run, остальные очищаем (сохраняем стиль первого)
    paragraph.runs[0].text = replaced
    for r in paragraph.runs[1:]:
        r.text = ""


def _fill_template_docx(template_path: str, mapping: Dict[str, str]) -> bytes:
    doc = Document(template_path)
    for p in doc.paragraphs:
        _replace_in_paragraph(p, mapping)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    _replace_in_paragraph(p, mapping)
    bio = io.BytesIO()
    doc.save(bio)
    return bio.getvalue()


def build_docx(item: Dict[str, Any], delyanka: Optional[Dict[str, Any]] = None, template_path: Optional[str] = None) -> bytes:
    """Вариант A: DOCX по точному шаблону (текстовые плейсхолдеры)."""
    data = collect_data(item, delyanka)
    mapping = {k: (_v(v) if not isinstance(v, (dict, list)) else "") for k, v in data.items()}

    if template_path is None:
        template_path = str(Path(__file__).resolve().parent / "shablony" / TEMPLATE_DOCX_NAME)
    if Path(template_path).exists():
        return _fill_template_docx(template_path, mapping)

    # fallback: прежняя генерация, если шаблон не найден
    doc = Document()

    section = doc.sections[0]
    section.orientation = WD_ORIENT.PORTRAIT
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.left_margin = Mm(15)
    section.right_margin = Mm(10)
    section.top_margin = Mm(10)
    section.bottom_margin = Mm(10)

    # Title
    t = _p(doc, "ВЕДОМОСТЬ  ПЕРЕЧЕТА  ДЕРЕВЬЕВ,  НАЗНАЧЕННЫХ  В  РУБКУ",
           size=11, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)

    # Header block (2-column feel via table without borders)
    ht = doc.add_table(rows=1, cols=2)
    _remove_table_borders(ht)
    left = ht.cell(0, 0)
    right = ht.cell(0, 1)
    # left column
    p = left.paragraphs[0]; p.paragraph_format.space_after = Pt(2)
    _field(p, "Лесхоз", data["lesxoz"], size=9)
    p = left.add_paragraph(); p.paragraph_format.space_after = Pt(2)
    _field(p, "Лесничество", data["lesnichestvo"], size=9)
    p = left.add_paragraph(); p.paragraph_format.space_after = Pt(2)
    _add_run(p, "Участковое лесничество ", size=9)
    _add_run(p, " " * 18, size=9, underline=True)
    p = left.add_paragraph(); p.paragraph_format.space_after = Pt(2)
    _field(p, "Урочище", "", size=9)
    p = left.add_paragraph(); p.paragraph_format.space_after = Pt(2)
    _field(p, "Лесосека №", data["lesoseka"], size=9)
    _add_run(p, f" {data['god_rubki']} " if data["god_rubki"] else " ____ ", size=9, underline=bool(data["god_rubki"]))
    _add_run(p, " года", size=9)
    p = left.add_paragraph(); p.paragraph_format.space_after = Pt(2)
    _field(p, "площадь", data["ploshad_obshaya"], size=9, after="га,")
    p = left.add_paragraph(); p.paragraph_format.space_after = Pt(2)
    _add_run(p, "в том числе не эксплуатационных площадей лесного фонда ", size=9)
    _add_run(p, f" {data['ploshad_ekspluatatsionnaya']} " if data["ploshad_ekspluatatsionnaya"] else " ______ ", size=9, underline=True)
    _add_run(p, " га.", size=9)

    # right column
    p = right.paragraphs[0]; p.paragraph_format.space_after = Pt(2); p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    _field(p, "Вид пользования", "", size=9)
    p = right.add_paragraph(); p.paragraph_format.space_after = Pt(2)
    _field(p, "вид рубки", data["vid_rubki"], size=9)
    p = right.add_paragraph(); p.paragraph_format.space_after = Pt(2)
    _field(p, "способ рубки", data["sposob_rubki"], size=9)
    p = right.add_paragraph(); p.paragraph_format.space_after = Pt(2)
    _field(p, "Лесной квартал №", data["kvartal"], size=9)
    p = right.add_paragraph(); p.paragraph_format.space_after = Pt(2)
    _field(p, "делянка №", data["vydel"], size=9)
    p = right.add_paragraph(); p.paragraph_format.space_after = Pt(2)
    _field(p, "таксационный выдел №", data["vydel"], size=9)
    p = right.add_paragraph(); p.paragraph_format.space_after = Pt(2)
    _field(p, "категория лесов", data["kategoriya_lesov"], size=9)
    p = right.add_paragraph(); p.paragraph_format.space_after = Pt(2)
    _field(p, "Разряд такс.", data["razryad_taks"], size=9)
    _field(p, "  Тип леса", data["tip_lesa"], size=9)

    # more header fields
    p = _p(doc, "", size=9, space_after=2)
    _field(p, "Преобладающая порода", data["poroda_preobladayushchaya"], size=9)
    _field(p, "   Полнота", data["polnota"], size=9)
    _field(p, "   возраст", data["vozrast"], size=9)

    p = _p(doc, "", size=9, space_after=2)
    _field(p, "Состав насаждения", data["sostav"], size=9)

    p = _p(doc, "", size=9, space_after=2)
    _field(p, "Состояние насаждения", data["sostoyanie_nasazhdeniya"], size=9)

    p = _p(doc, "", size=9, space_after=2)
    _add_run(p, "Наличие подростка, подлежащего сохранению, площадь ", size=9)
    _add_run(p, " ______ ", size=9, underline=True)
    _add_run(p, " га, состав ", size=9)
    _add_run(p, " ______ ", size=9, underline=True)
    _add_run(p, " среднее количество на 1 га ", size=9)
    _add_run(p, " ______ ", size=9, underline=True)
    _add_run(p, " штук.", size=9)

    p = _p(doc, "", size=9, space_after=2)
    _add_run(p, "Количество не подлежащих рубке деревьев ", size=9)
    _add_run(p, " " * 50, size=9, underline=True)

    p = _p(doc, "", size=9, space_after=2)
    _add_run(p, "Площадь не эксплуатационных участков лесного фонда с местами обитания видов, включенных в Красную книгу Республики Беларусь и переданных под охрану ", size=9)
    _add_run(p, " ______ ", size=9, underline=True)
    _add_run(p, " га.", size=9)

    p = _p(doc, "", size=9, space_after=2)
    _add_run(p, "Метод определения объема древесины на корню (нужное подчеркнуть): сплошной перечет, круговые площадки постоянного радиуса, круговые реласкопические площадки, по числу деревьев, назначаемых в рубку, радиус площадок ", size=9)
    _add_run(p, " ___ ", size=9, underline=True)
    _add_run(p, " м, число площадок ", size=9)
    _add_run(p, " ___ ", size=9, underline=True)
    _add_run(p, " площадь перечета ", size=9)
    _add_run(p, " ___ ", size=9, underline=True)
    _add_run(p, " га.", size=9)

    p = _p(doc, "", size=9, space_after=2)
    _field(p, "Дата", data["data"], size=9)

    p = _p(doc, "", size=9, space_after=2)
    _add_run(p, "Способ восстановления леса ", size=9)
    _add_run(p, " " * 50, size=9, underline=True)
    _add_run(p, " способ очистки лесосеки ", size=9)
    _add_run(p, " " * 20, size=9, underline=True)

    p = _p(doc, "", size=9, space_after=6)
    _add_run(p, "Количество семенных деревьев ", size=9)
    _add_run(p, " " * 50, size=9, underline=True)

    # ---- main table (simplified but matching columns) ----
    _p(doc, "Измерение моделей для определения разряда высот", size=8, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    _p(doc, "D - диаметр на высоте 1,3 м в см;  В - высота в м.", size=7, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)

    cols = ["№ п/п"] + [x for por in PORODY for x in (por, "")]
    # header rows: poroda names with D/V
    # Build table: header(2 rows) + 30 data rows + 2 total rows
    n_data = 28
    total_rows = 2 + n_data + 2
    ncols = 1 + len(PORODY) * 2
    table = doc.add_table(rows=total_rows, cols=ncols)
    _set_borders(table)

    # header row 0: merged poroda names
    hdr0 = table.rows[0].cells
    _set_cell_text(hdr0[0], "№\nп/п", size=6, bold=True)
    for i, por in enumerate(PORODY):
        c1 = 1 + i*2
        hdr0[c1].merge(hdr0[c1+1])
        _set_cell_text(hdr0[c1], por, size=6, bold=True)
    # header row 1: D / V
    hdr1 = table.rows[1].cells
    _set_cell_text(hdr1[0], "", size=6)
    hdr0[0].merge(hdr1[0])
    _set_cell_text(table.rows[0].cells[0], "№\nп/п", size=6, bold=True)
    for i in range(len(PORODY)):
        c1 = 1 + i*2
        _set_cell_text(hdr1[c1], "Д", size=6, bold=True)
        _set_cell_text(hdr1[c1+1], "В", size=6, bold=True)

    # data rows
    for r in range(n_data):
        row = table.rows[2 + r]
        _set_cell_text(row.cells[0], str(r+1), size=6)
        for c in range(1, ncols):
            _set_cell_text(row.cells[c], "", size=6)

    # totals
    r_itogo = table.rows[2 + n_data]
    _set_cell_text(r_itogo.cells[0], "Итого", size=6, bold=True)
    r_vsego = table.rows[2 + n_data + 1]
    _set_cell_text(r_vsego.cells[0], "Всего", size=6, bold=True)
    # fill totals from poroda_volumes if available
    pv = data.get("poroda_volumes") or {}
    for i, por in enumerate(PORODY):
        # try to match by name
        vals = pv.get(por) or pv.get(por.lower()) or {}
        # also try first word match
        if not vals:
            for k, v in pv.items():
                if por.lower() in k.lower():
                    vals = v; break
        if vals:
            c1 = 1 + i*2
            _set_cell_text(r_itogo.cells[c1], _v(vals.get("itogo_likvida") or vals.get("delovaya_itogo") or ""), size=6)
            _set_cell_text(r_itogo.cells[c1+1], _v(vals.get("vsego") or ""), size=6)

    # set narrow columns
    for row in table.rows:
        row.cells[0].width = Mm(10)
        for i in range(len(PORODY)):
            row.cells[1+i*2].width = Mm(10)
            row.cells[1+i*2+1].width = Mm(10)

    # footer note
    p = _p(doc, "", size=7, space_before=4)
    _add_run(p, "Таксатор ____________________    Таксатор ____________________", size=8)

    bio = io.BytesIO()
    doc.save(bio)
    return bio.getvalue()


def build_pdf_overlay(item: Dict[str, Any], delyanka: Optional[Dict[str, Any]] = None, blank_pdf_path: Optional[str] = None) -> bytes:
    """Вариант B: печать значений поверх скана бланка (PDF)."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas
    from pypdf import PdfReader, PdfWriter

    data = collect_data(item, delyanka)
    if blank_pdf_path is None:
        blank_pdf_path = str(Path(__file__).resolve().parent / "shablony" / BLANK_PDF_NAME)
    blank = PdfReader(blank_pdf_path)
    page = blank.pages[0]
    w = float(page.mediabox.width)
    h = float(page.mediabox.height)

    font_name = "Arial"
    try:
        pdfmetrics.getFont(font_name)
    except Exception:
        for name, fpath in [("Arial", r"C:\Windows\Fonts\arial.ttf"), ("DejaVu", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")]:
            if Path(fpath).exists():
                try:
                    pdfmetrics.registerFont(TTFont(name, fpath))
                    font_name = name
                    break
                except Exception:
                    pass
        else:
            font_name = "Helvetica"

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(w, h))

    def T(x_mm, y_mm_top, text, size=8):
        t = _v(text)
        if not t:
            return
        x = x_mm * 72 / 25.4
        y = h - (y_mm_top * 72 / 25.4)
        c.setFont(font_name, size)
        c.drawString(x, y, t)

    # Coordinates approximated to the form layout (A4 portrait), mm from top edge.
    # Header
    T(30, 24, data["lesxoz"], 8)
    T(150, 24, data["vid_rubki"], 8)
    T(150, 31, data["sposob_rubki"], 8)
    T(35, 38, data["lesnichestvo"], 9)
    T(150, 38, data["kvartal"], 9)
    T(150, 45, data["vydel"], 9)
    T(150, 52, data["vydel"], 9)
    T(28, 52, data["lesoseka"], 9)
    T(55, 52, data["god_rubki"], 9)
    T(30, 59, data["ploshad_obshaya"], 9)
    T(120, 59, data["ploshad_ekspluatatsionnaya"], 9)
    T(110, 66, data["kategoriya_lesov"], 8)
    T(35, 73, data["razryad_taks"], 8)
    T(110, 73, data["tip_lesa"], 8)
    T(55, 80, data["poroda_preobladayushchaya"], 8)
    T(120, 80, data["polnota"], 8)
    T(165, 80, data["vozrast"], 8)
    T(45, 87, data["sostav"], 9)
    T(45, 94, data["sostoyanie_nasazhdeniya"], 8)
    T(30, 142, data["data"], 9)

    # Best-effort totals
    T(155, 101, data.get("vyrubaemyy_zapas"), 8)
    T(175, 101, data.get("vsego_zapas"), 8)

    c.showPage()
    c.save()
    overlay = PdfReader(io.BytesIO(buf.getvalue()))

    writer = PdfWriter()
    base_page = blank.pages[0]
    base_page.merge_page(overlay.pages[0])
    writer.add_page(base_page)
    for i in range(1, len(blank.pages)):
        writer.add_page(blank.pages[i])

    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()
