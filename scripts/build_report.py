# ruff: noqa: E501
"""Build the editable Word experiment report for RoadPulse.

Run with a Python environment that has python-docx (the DSH bundled runtime was used).
The PDF is produced separately from the DOCX via LibreOffice (document_convert).
"""

from __future__ import annotations

import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
IMAGES = ROOT / "docs" / "images"
REPORT_DIR = ROOT / "report"
REPORT_DIR.mkdir(exist_ok=True)
OUT = REPORT_DIR / "RoadPulse_实验报告.docx"
REPORT = json.loads((ROOT / "demo" / "demo_run" / "summary.json").read_text(encoding="utf-8"))

# Verified against the rendered PDF; page numbers refer to the printed footer numbers.
TOC_PAGES: dict[str, str] = {
    "摘　要": "2",
    "1": "4",
    "2": "6",
    "3": "9",
    "4": "13",
    "5": "17",
    "6": "24",
    "参考文献": "25",
    "附录 A": "26",
    "附录 B": "27",
}

FONT_BODY = "Microsoft YaHei"
FONT_HEAD = "Microsoft YaHei"
FONT_BRAND = "Segoe UI"
FONT_CODE = "Consolas"
INK = "173B3A"
TEAL = "0F766E"
TEAL_DARK = "0B4F4A"
TEAL_LIGHT = "E6F4F0"
AMBER_DARK = "925B09"
GRAY = "52666A"
LIGHT_GRAY = "EDF3F1"
BORDER = "B9D2CB"


def rgb(hex_color: str) -> RGBColor:
    return RGBColor.from_string(hex_color)


def set_rfonts(rpr, ascii_font: str, east_asia: str | None = None) -> None:
    rfonts = rpr.rFonts
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), ascii_font)
    rfonts.set(qn("w:hAnsi"), ascii_font)
    rfonts.set(qn("w:eastAsia"), east_asia or ascii_font)


def style_font(style, ascii_font: str, east_asia: str, size: float, bold: bool | None = None, color: str | None = None) -> None:
    style.font.name = ascii_font
    style.font.size = Pt(size)
    if bold is not None:
        style.font.bold = bold
    if color is not None:
        style.font.color.rgb = rgb(color)
    rpr = style.element.get_or_add_rPr()
    set_rfonts(rpr, ascii_font, east_asia)


def shade(element, fill: str) -> None:
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    element.append(shd)


def shade_cell(cell, fill: str) -> None:
    tcpr = cell._tc.get_or_add_tcPr()
    for old in tcpr.findall(qn("w:shd")):
        tcpr.remove(old)
    shade(tcpr, fill)


def set_cell_margins(cell, top=85, bottom=85, left=110, right=110) -> None:
    tcpr = cell._tc.get_or_add_tcPr()
    tcm = tcpr.first_child_found_in("w:tcMar")
    if tcm is None:
        tcm = OxmlElement("w:tcMar")
        tcpr.append(tcm)
    for side, value in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        el = tcm.find(qn(f"w:{side}"))
        if el is None:
            el = OxmlElement(f"w:{side}")
            tcm.append(el)
        el.set(qn("w:w"), str(value))
        el.set(qn("w:type"), "dxa")


def set_table_borders(table, color=BORDER, size="6") -> None:
    tblpr = table._tbl.tblPr
    for old in tblpr.findall(qn("w:tblBorders")):
        tblpr.remove(old)
    borders = OxmlElement("w:tblBorders")
    for name in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{name}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), size)
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
        borders.append(el)
    tblpr.append(borders)


def remove_table_borders(table) -> None:
    tblpr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for name in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{name}")
        el.set(qn("w:val"), "nil")
        borders.append(el)
    tblpr.append(borders)


def keep_row_together(row) -> None:
    trpr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:cantSplit")
    trpr.append(el)


def repeat_header(row) -> None:
    trpr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    trpr.append(el)


def para_border_bottom(p, color=TEAL, size=8, space=4) -> None:
    ppr = p._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), str(space))
    bottom.set(qn("w:color"), color)
    pbdr.append(bottom)
    ppr.append(pbdr)


doc = Document()
section = doc.sections[0]
section.page_width = Cm(21.0)
section.page_height = Cm(29.7)
section.top_margin = Cm(2.25)
section.bottom_margin = Cm(2.05)
section.left_margin = Cm(2.35)
section.right_margin = Cm(2.25)
section.header_distance = Cm(1.0)
section.footer_distance = Cm(0.9)
section.different_first_page_header_footer = True

styles = doc.styles
normal = styles["Normal"]
style_font(normal, FONT_BODY, FONT_BODY, 10.5, color=INK)
normal.paragraph_format.line_spacing = 1.38
normal.paragraph_format.space_after = Pt(4)
normal.paragraph_format.space_before = Pt(0)

h1_style = styles["Heading 1"]
style_font(h1_style, FONT_HEAD, FONT_HEAD, 18, bold=True, color=TEAL_DARK)
h1_style.paragraph_format.space_before = Pt(4)
h1_style.paragraph_format.space_after = Pt(10)
h1_style.paragraph_format.keep_with_next = True
h1_style.paragraph_format.line_spacing = 1.15
h2_style = styles["Heading 2"]
style_font(h2_style, FONT_HEAD, FONT_HEAD, 13.2, bold=True, color=TEAL)
h2_style.paragraph_format.space_before = Pt(10)
h2_style.paragraph_format.space_after = Pt(4)
h2_style.paragraph_format.keep_with_next = True
h2_style.paragraph_format.line_spacing = 1.12
h3_style = styles["Heading 3"]
style_font(h3_style, FONT_HEAD, FONT_HEAD, 11.2, bold=True, color=INK)
h3_style.paragraph_format.space_before = Pt(7)
h3_style.paragraph_format.space_after = Pt(2)
h3_style.paragraph_format.keep_with_next = True

for style_name in ("List Bullet", "List Number"):
    st = styles[style_name]
    style_font(st, FONT_BODY, FONT_BODY, 10.5, color=INK)
    st.paragraph_format.line_spacing = 1.32
    st.paragraph_format.space_after = Pt(2)

props = doc.core_properties
props.title = "RoadPulse：基于 Ultralytics YOLO 的视频车辆分向计数与流量统计系统 —— 实验报告"
props.subject = "计算机视觉课程实践"
props.author = "RoadPulse Course Project"
props.keywords = "Ultralytics, YOLO, ByteTrack, 车辆计数, 计算机视觉, Streamlit"


def add_run(p, text, *, size=10.5, bold=False, color=None, font=FONT_BODY, east=FONT_BODY, italic=False):
    run = p.add_run(text)
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    if color:
        run.font.color.rgb = rgb(color)
    rpr = run._element.get_or_add_rPr()
    set_rfonts(rpr, font, east)
    return run


def h1(text: str, new_page: bool = True) -> None:
    p = doc.add_heading(text, level=1)
    if new_page:
        p.paragraph_format.page_break_before = True
    para_border_bottom(p, TEAL, 10, 5)


def h2(text: str) -> None:
    doc.add_heading(text, level=2)


def h3(text: str) -> None:
    doc.add_heading(text, level=3)


def body(text: str, indent: bool = True, space_after: float | None = None):
    p = doc.add_paragraph()
    if indent:
        p.paragraph_format.first_line_indent = Cm(0.74)
    if space_after is not None:
        p.paragraph_format.space_after = Pt(space_after)
    add_run(p, text)
    return p


def lead_body(lead: str, text: str, indent: bool = False):
    p = doc.add_paragraph()
    if indent:
        p.paragraph_format.first_line_indent = Cm(0.74)
    add_run(p, lead, bold=True, color=TEAL_DARK)
    add_run(p, text)
    return p


def bullets(items: list[str]) -> None:
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.left_indent = Cm(0.72)
        p.paragraph_format.first_line_indent = Cm(-0.3)
        # A short bold lead before a full-width colon is rendered bold.
        if "：" in item and item.index("：") <= 18:
            lead, rest = item.split("：", 1)
            add_run(p, lead + "：", bold=True, color=TEAL_DARK)
            add_run(p, rest)
        else:
            add_run(p, item)


def caption(text: str, before: bool = False):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3 if before else 2)
    p.paragraph_format.space_after = Pt(3 if before else 7)
    if before:
        p.paragraph_format.keep_with_next = True
    add_run(p, text, size=9, bold=before, color=GRAY)
    return p


def figure(filename: str, width_cm: float, cap: str) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(1)
    p.add_run().add_picture(str(IMAGES / filename), width=Cm(width_cm))
    caption(cap)


def add_table(headers, rows, widths, font_size=9.0, first_col_bold=False, align_center=True, caption_text=None, source=None):
    if caption_text:
        caption(caption_text, before=True)
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.style = "Table Grid"
    set_table_borders(table)
    tblpr = table._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblpr.append(layout)
    for i, w in enumerate(widths):
        table.columns[i].width = Cm(w)
    header_row = table.rows[0]
    repeat_header(header_row)
    keep_row_together(header_row)
    for i, head in enumerate(headers):
        cell = header_row.cells[i]
        cell.width = Cm(widths[i])
        shade_cell(cell, TEAL)
        set_cell_margins(cell)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.05
        add_run(p, str(head), size=font_size, bold=True, color="FFFFFF")
    for r_index, row in enumerate(rows):
        cells = table.add_row().cells
        keep_row_together(table.rows[-1])
        for i, value in enumerate(row):
            cell = cells[i]
            cell.width = Cm(widths[i])
            shade_cell(cell, "F4F9F7" if r_index % 2 == 0 else "FFFFFF")
            set_cell_margins(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.08
            if align_center:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_run(p, str(value), size=font_size, bold=(first_col_bold and i == 0), color=INK)
    # Keep small/medium tables on one page with their caption and repeated header intact.
    for r_index, row in enumerate(table.rows):
        keep_with_next = r_index < len(table.rows) - 1 or source is not None
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.keep_with_next = keep_with_next
    if source:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(7)
        add_run(p, source, size=8.2, color=GRAY, italic=True)
    else:
        doc.add_paragraph().paragraph_format.space_after = Pt(3)
    return table


def code_block(lines: list[str], size=8.6):
    p = doc.add_paragraph()
    p.paragraph_format.keep_together = True
    p.paragraph_format.left_indent = Cm(0.35)
    p.paragraph_format.right_indent = Cm(0.2)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.08
    ppr = p._p.get_or_add_pPr()
    shade(ppr, "F0F6F4")
    pbdr = OxmlElement("w:pBdr")
    left = OxmlElement("w:left")
    left.set(qn("w:val"), "single")
    left.set(qn("w:sz"), "18")
    left.set(qn("w:space"), "6")
    left.set(qn("w:color"), "2DA99A")
    pbdr.append(left)
    ppr.append(pbdr)
    for i, line in enumerate(lines):
        if i:
            p.add_run().add_break()
        add_run(p, line, size=size, font=FONT_CODE, east=FONT_BODY, color="173D3A")
    return p


def add_page_field(paragraph):
    add_run(paragraph, "第 ", size=8.5, color=GRAY)
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    txt = OxmlElement("w:t")
    txt.text = "1"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    run._r.append(txt)
    run._r.append(fld_end)
    run.font.size = Pt(8.5)
    run.font.color.rgb = rgb(GRAY)
    add_run(paragraph, " 页", size=8.5, color=GRAY)


# ---------------------------------------------------------------------------
# Cover
# ---------------------------------------------------------------------------
spacer = doc.add_paragraph()
spacer.paragraph_format.space_after = Pt(10)

cover = doc.add_table(rows=1, cols=1)
cover.alignment = WD_TABLE_ALIGNMENT.CENTER
cover.autofit = False
remove_table_borders(cover)
cell = cover.cell(0, 0)
cell.width = Cm(16.3)
shade_cell(cell, "0B2B30")
set_cell_margins(cell, top=470, bottom=500, left=430, right=400)
p = cell.paragraphs[0]
p.paragraph_format.space_after = Pt(18)
add_run(p, "COMPUTER VISION  ·  COURSE PROJECT", size=10, bold=True, color="5EEAD4", font=FONT_BRAND, east=FONT_BODY)
p = cell.add_paragraph()
p.paragraph_format.space_after = Pt(8)
add_run(p, "Road", size=44, bold=True, color="FFFFFF", font=FONT_BRAND, east=FONT_BODY)
add_run(p, "Pulse", size=44, bold=True, color="2DD4BF", font=FONT_BRAND, east=FONT_BODY)
p = cell.add_paragraph()
p.paragraph_format.space_after = Pt(12)
p.paragraph_format.line_spacing = 1.18
add_run(p, "基于 Ultralytics YOLO 的", size=19, bold=True, color="FFFFFF")
p = cell.add_paragraph()
p.paragraph_format.space_after = Pt(24)
p.paragraph_format.line_spacing = 1.18
add_run(p, "视频车辆分向计数与流量统计系统", size=19, bold=True, color="FFFFFF")
p = cell.add_paragraph()
p.paragraph_format.space_after = Pt(2)
add_run(p, "从一段道路视频，到可解释、可追溯的计数报表。", size=11.5, color="BFE7E1")

p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(26)
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(16)
add_run(p, "计 算 机 视 觉 课 程 实 践", size=15, bold=True, color=TEAL)
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(20)
add_run(p, "实 验 报 告", size=28, bold=True, color=TEAL_DARK)

info = doc.add_table(rows=4, cols=2)
info.alignment = WD_TABLE_ALIGNMENT.CENTER
info.autofit = False
remove_table_borders(info)
info_rows = [
    ("项目名称", "RoadPulse（Ultralytics YOLO 二次开发）"),
    ("学生姓名", "________________"),
    ("学　　号", "________________"),
    ("班级 / 指导教师", "________________ / ________________"),
]
for i, (label, value) in enumerate(info_rows):
    c0, c1 = info.rows[i].cells
    c0.width = Cm(4.0)
    c1.width = Cm(10.4)
    c0.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
    c1.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
    for c in (c0, c1):
        set_cell_margins(c, top=65, bottom=65, left=80, right=80)
    add_run(c0.paragraphs[0], label + "：", size=10.8, color=GRAY)
    add_run(c1.paragraphs[0], value, size=10.8, color=INK)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(14)
p.paragraph_format.space_after = Pt(4)
add_run(p, "GitHub   ", size=9.5, bold=True, color=TEAL)
add_run(p, "https://github.com/changchujun/RoadPulse-Ultralytics-YOLO-", size=9.2, font=FONT_CODE, color=TEAL)
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_run(p, "2026 年 12 月", size=11, color=GRAY)

# Header and footer for all pages after the cover.
header_p = section.header.paragraphs[0]
header_p.alignment = WD_ALIGN_PARAGRAPH.LEFT
add_run(header_p, "RoadPulse  ·  计算机视觉课程实践报告", size=8.5, color=GRAY)
para_border_bottom(header_p, "B9D2CB", 4, 4)
footer_p = section.footer.paragraphs[0]
footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
add_page_field(footer_p)

# ---------------------------------------------------------------------------
# Abstract and contents
# ---------------------------------------------------------------------------
p = doc.add_heading("摘　要", level=1)
p.paragraph_format.page_break_before = True
para_border_bottom(p, TEAL, 10, 5)
body(
    "针对计算机视觉课程“选择开源项目并完成具体功能扩展”的任务，本文以 Ultralytics YOLO 8.4.250 的完整源码为基线，"
    "设计并实现了车辆分向计数与流量统计系统 RoadPulse。系统不修改上游检测模型，而是复用 YOLO26s 与 ByteTrack 得到车辆框和轨迹 ID，"
    "在自研应用层中完成归一化场景配置、多边形 ROI 过滤、有向计数线越线判定、按“计数线—轨迹—方向”去重、分车型统计、"
    "5 秒时间分桶，以及带独立实时统计侧栏的 H.264 标注视频、逐事件 CSV、汇总 CSV 与可追溯 JSON 报告的一键导出。"
    "应用提供中文 Streamlit 界面与命令行两种入口，场景 JSON 可在界面中编辑并预览。"
)
body(
    "在 CC BY 4.0 许可的 Intel 俯拍道路样例（768×432、12.5 FPS、377 帧、30.16 秒）上，最终配置在 RTX 4060 Laptop GPU 上"
    "端到端处理 12.00 秒（31.42 FPS），检测到 4 条车辆轨迹并确认 4 次过线事件：向下 2 次、向上 2 次，与逐帧人工核对一致。"
    "模型对照表明更大的 YOLO26s 比 YOLO26n 在该俯拍镜头上具有显著更高的检测覆盖；置信度 0.10–0.65 的七档扫描保持相同事件集合；"
    "缩小 ROI 后计数由 4 降为 2，双断面配置在两条线各计 4 次而轨迹仍为 4，验证了区域过滤与多线独立计数。"
    "26 个自动化测试全部通过，CPU 与 GPU 结果一致，后者端到端约快 2.7 倍。"
)
body(
    "本文同时如实讨论了单一样例、人工核对、COCO 预训练类别、跟踪 ID 切换及无交通专用训练等有效性威胁。"
    "全部代码、真实运行产物、标注视频、中文界面截图、配音演示与复现步骤均随项目仓库交付。"
)
p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(5)
add_run(p, "关键词：", bold=True, color=TEAL_DARK)
add_run(p, "计算机视觉；Ultralytics YOLO；ByteTrack；越线计数；区域过滤；可复现报表；Streamlit")

p = doc.add_heading("目　录", level=1)
p.paragraph_format.page_break_before = True
para_border_bottom(p, TEAL, 8, 4)
toc = [
    ("摘　要", "摘要"),
    ("1", "任务理解与目标"),
    ("2", "上游项目分析、环境配置与基线验证"),
    ("3", "需求分析、系统设计与核心算法"),
    ("4", "系统实现、界面与自动化测试"),
    ("5", "实验设计、结果与讨论"),
    ("6", "总结与展望"),
    ("", "参考文献"),
    ("附录 A", "复现命令、产物清单与演示说明"),
    ("附录 B", "默认场景配置"),
]
toc_table = doc.add_table(rows=0, cols=3)
toc_table.alignment = WD_TABLE_ALIGNMENT.CENTER
toc_table.autofit = False
remove_table_borders(toc_table)
for number, title in toc:
    cells = toc_table.add_row().cells
    for i, w in enumerate((2.0, 11.7, 2.2)):
        cells[i].width = Cm(w)
        set_cell_margins(cells[i], top=35, bottom=35, left=50, right=50)
    add_run(cells[0].paragraphs[0], number, size=10, bold=True, color=TEAL)
    add_run(cells[1].paragraphs[0], title, size=10, color=INK)
    cells[2].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
    add_run(cells[2].paragraphs[0], TOC_PAGES.get(number or title, ""), size=9.5, color=GRAY, font=FONT_CODE)
for i, w in enumerate((1.5, 12.1, 2.2)):
    toc_table.columns[i].width = Cm(w)

p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(12)
add_run(p, "说明：", size=8.5, bold=True, color=GRAY)
add_run(
    p,
    "本报告中的“自研应用层”特指本项目新增的 roadpulse 代码；YOLO 模型结构、COCO 预训练权重、Ultralytics 训练/推理框架与 ByteTrack 跟踪算法均属于上游或其引用工作，不作为本项目自研成果。",
    size=8.5,
    color=GRAY,
)

# ---------------------------------------------------------------------------
# 1 Task
# ---------------------------------------------------------------------------
h1("1　任务理解与目标")
h2("1.1　题目要求拆解")
body(
    "题目要求：在 GitHub 上选择一个计算机视觉方向的开源项目，阅读项目文档，完成环境配置并成功运行；在此基础上自主设计并实现一个有实际功能的小型应用，"
    "在原有项目基础上完成具体功能扩展，而非仅运行原始示例；最终提交 GitHub 项目地址、代码、运行演示及实验报告。"
    "因此，本项目把“可验收的完整课程作品”拆成四个互相印证的层次，而不是把跑通一条官方示例命令当作完成。"
)
bullets(
    [
        "开源基线与环境：选定 Ultralytics YOLO，完成独立环境安装、GPU 识别、权重加载与官方命令运行，保留版本、提交与许可信息。",
        "具体功能扩展：独立设计一个可操作、可重复运行的应用，使新增能力有明确的输入、处理、输出和可验证行为。",
        "真实演示与证据：演示必须来自真实视频的推理结果和真实界面运行，不用伪造截图或仅有静态效果图。",
        "可复现与可追溯：提交代码、依赖、配置、自动化测试、实验参数、运行输出、报告和演示；实验结论应与限制同时说明。",
    ]
)
h2("1.2　选题与项目定位")
body(
    "本项目名为 RoadPulse，定位为“基于 Ultralytics YOLO 的视频车辆分向计数与流量统计系统”。上游框架本身已提供检测、验证、训练、导出、"
    "多目标跟踪与若干解决方案示例；本项目没有重复造检测模型，也没有声称修改了 YOLO 网络，而是把上游输出作为感知事实，"
    "在其上构造一个面向课程任务、可交付的交通计数应用层。就工程边界而言，上游负责“看见车辆并跟踪它”，RoadPulse 负责"
    "“把车辆轨迹变成有方向、有区域约束、可核对、可导出的计数事件与报表”。"
)
lead_body(
    "“自研”的范围：",
    "本报告将本项目新写的 roadpulse 包、Streamlit 界面、配置与报表逻辑称为自研应用层；YOLO26s 架构、预训练权重、Ultralytics 框架、"
    "ByteTrack 算法以及 CC BY 4.0 样例视频均明确归属上游或原权利方。贡献边界见表 1-1。",
    indent=False,
)
add_table(
    ["交付项", "本项目的落实方式"],
    [
        ("GitHub 项目地址", "公开仓库 RoadPulse-Ultralytics-YOLO-；本地保留上游 8.4.250 源码与 Git 历史，新增代码以独立提交发布。"),
        ("可运行代码", "自研 roadpulse 包、app.py、配置 JSON、测试与依赖说明；命令行和 Streamlit 界面均可复现实验。"),
        ("运行演示", "真实浏览器操作截图 + RoadPulse 真实输出的完整标注视频，合成为带普通话合成旁白和烧录字幕的 1920×1080 演示视频。"),
        ("实验报告", "本 Word 报告及对应 PDF，含任务定位、算法设计、实现、实验、限制与复现步骤。"),
    ],
    [3.1, 12.9],
    font_size=9.1,
    caption_text="表 1-1　任务交付项与落实方式",
    first_col_bold=True,
)
h2("1.3　完成情况概览")
body(
    "最终主样例配置（YOLO26s、ByteTrack、conf=0.25、IoU=0.45、imgsz=640、agnostic NMS、底部中心锚点）处理完整 377 帧，"
    "输出 4 个事件、4 条轨迹 ID：正向“向下”2 次、负向“向上”2 次，均为汽车。环境基线、自研核心、图形界面、命令行、"
    "26 个测试、模型诊断、阈值扫描、ROI 与多线对照、CPU/GPU 性能以及演示视频均已完成并在最终代码上复验。"
    "提交的 demo/demo_run 目录保存了本次规范运行的标注视频、事件明细、汇总表与 JSON 报告。"
)

# ---------------------------------------------------------------------------
# 2 Upstream and baseline
# ---------------------------------------------------------------------------
h1("2　上游项目分析、环境配置与基线验证")
h2("2.1　上游项目概况")
body(
    "上游为 Ultralytics 的开源仓库 ultralytics/ultralytics [1]。它是围绕 YOLO 系列模型构建的统一框架，覆盖目标检测、实例分割、"
    "姿态估计、分类、旋转框检测等任务，并提供训练、验证、预测、跟踪、导出等模式。其 README 给出 pip 安装、CLI 与 Python 两种调用方式；"
    "YOLO 类同时提供 predict 与 track 接口，track 可将检测结果送入跟踪器并返回每个框的轨迹 ID。上游的部署文档与示例还展示了"
    "Web 界面、统计分析与解决方案等扩展方式，说明在此之上做应用开发是与其设计一致的。"
)
body(
    "本项目固定使用发布标签 v8.4.250，本地基线提交为 fb789f2e537f592f3b768619e4a21cb1aebdffbf。仓库根目录保留了上游 LICENSE（AGPL-3.0）、"
    "源代码、文档、示例和测试；原始 README 另存为 UPSTREAM_README.md。为构建自己的课程仓库，移除了上游 .github 自动化工作流，"
    "以免在新仓库误触发发布或维护任务，并添加了 RoadPulse 的 README、应用、测试、报告与素材。源项目并非本项目官方合作或认可的作品。"
)
h2("2.2　隔离环境与依赖配置")
body(
    "实验机同时存在系统 Python 3.13 与可由 uv 管理的 Python 3.12。本机全局 Python 3.13 的 PyTorch 为 CPU 版本，为充分利用硬件加速，"
    "本项目在仓库旁创建独立 .venv（Python 3.12.15），安装 CUDA 13.0 版 PyTorch 与 torchvision，再以可编辑模式安装当前上游检出，"
    "安装应用与测试依赖。这样既不修改系统全局包，也保证源码修改立即被导入。依赖配置与实际验证结果见表 2-1。"
)
add_table(
    ["类别", "实际配置", "验证"],
    [
        ("硬件平台", "Intel Core i7-14650HX（16 核 24 线程）；约 16 GB 内存；NVIDIA GeForce RTX 4060 Laptop GPU，8188 MiB 显存，驱动 621.01", "系统只读探测；torch.cuda 可见"),
        ("操作系统", "Windows 11（平台标识 Windows-11-10.0.26200-SP0）", "运行与报告环境一致"),
        ("Python / 深度学习", "CPython 3.12.15；torch 2.14.1+cu130；torchvision 0.29.1+cu130；CUDA runtime 13.0", "torch.cuda.is_available() = True；设备能力 (8, 9)"),
        ("上游项目", "ultralytics 8.4.250，v8.4.250（fb789f2e…），editable 安装", "yolo CLI 与 YOLO 类均成功加载模型"),
        ("应用与跟踪依赖", "streamlit 1.68.0；lap 0.5.14；opencv-python 5.1.0.95；Pillow 13.0.0；NumPy 2.5.5；pandas 3.1.2；FFmpeg 9.1", "CLI、Streamlit Agent API、实际 Edge 浏览器均跑通"),
        ("测试与静态检查", "pytest 9.0.2；ruff 0.15.6", "26 个测试全部通过；选定规则检查通过"),
    ],
    [2.5, 9.7, 3.8],
    font_size=8.3,
    first_col_bold=True,
    caption_text="表 2-1　实测软硬件环境",
)
body(
    "依赖获取中遇到的两项环境问题也已被显式处理：其一，uv 默认源下载较大轮子较慢，改用可达镜像完成安装；其二，"
    "Ultralytics 内置 requests 下载器在本机触发证书链校验错误，因此从官方 Ultralytics Hugging Face 仓库获取 yolo26s.pt，"
    "并用 SHA-256 核对完整性。跟踪所需的 lap 由上游在首次运行时自动安装，本项目已将 lap==0.5.14 固定写入 requirements-app.txt，"
    "并在流水线中把 YOLO_CONFIG_DIR 指向被 Git 忽略的 runs/ultralytics_config，避免生成文件污染源码树。"
)
h2("2.3　上游官方命令基线验证")
body(
    "在完成安装后，首先不经过任何自研计数代码，直接运行上游官方 CLI 的预测模式，确认基线环境、CUDA、权重与视频解码均正常："
)
code_block(
    [
        "$env:YOLO_CONFIG_DIR = \"$PWD\\runs\\ultralytics_config\"",
        ".\\.venv\\Scripts\\yolo.exe predict model=models\\yolo26s.pt `",
        "    source=sample_data\\car-detection.mp4 conf=0.25 save=True `",
        "    project=runs\\upstream_baseline name=official_predict exist_ok=True",
    ]
)
body(
    "日志首行报告 “Ultralytics 8.4.250  Python-3.12.15 torch-2.14.1+cu130 CUDA:0 (NVIDIA GeForce RTX 4060 Laptop GPU, 8188MiB)”；"
    "377 帧全部预测完成，逐帧平均推断约 12.6 ms，并保存了官方样式的标注视频。图 2-1 为从该官方输出抽取的第 198 帧，"
    "可见上游基线对同一帧中的两辆车分别给出 car 0.90 与 car 0.84 的检测结果。这完成了题目“配置环境并成功运行原有项目”的要求，"
    "也为后续扩展提供了可靠的起点。"
)
figure("upstream_baseline.png", 12.8, "图 2-1　上游官方 yolo predict 在样例第 198 帧的真实输出（基线运行验证）")
h2("2.4　上游能力边界与二次开发必要性")
body(
    "阅读源码发现，上游 ultralytics/solutions/object_counter.py 中的 ObjectCounter 已能对单一多边形或线性区域统计进入/离开（IN/OUT），"
    "并提供按类别的字典 [5]。它是很好的教学起点，但其数据结构和职责面向通用示例：一次主要跟踪一组区域，counted_ids 以轨迹去重而不区分多条计数线，"
    "结果停留在内存的 SolutionResults 与屏幕绘制；没有为本任务所需的多线独立标签、ROI 与计数线解耦、固定格式事件日志、版本化报告、JSON 场景预览与端到端界面提供打包。"
    "如果只调用它显示几行 IN/OUT 文本，难以满足“具有实际功能的小型应用”和“具体功能扩展”的验收要求。"
)
add_table(
    ["能力维度", "上游通用基线", "RoadPulse 的新增或重设计"],
    [
        ("感知", "YOLO 检测模型；track 接口接入 ByteTrack", "直接复用 YOLO26s 与 ByteTrack，不修改上游核心，不声称为自研"),
        ("计数抽象", "ObjectCounter 面向一组区域/一条线；counted_ids 全局按轨迹去重", "场景可含多条独立有向线；去重键为 (line_id, track_id, direction)，允许同轨反向返回单独成事件"),
        ("区域语义", "区域本身是 IN/OUT 的计数域", "监测 ROI 与有向 tripwire 解耦；只检查越线交点是否在关联的任一多边形 ROI 内"),
        ("工程输出", "绘制到图像并返回内存对象", "H.264 标注视频（含独立统计侧栏）、events.csv、summary.csv、含版本/参数/校验和的 summary.json"),
        ("交互与验证", "通用示例、CLI 或高层接口", "自研中文 Streamlit 界面、场景预览、事件表格、交互图表、下载；26 个针对新增逻辑的自动化测试"),
    ],
    [2.2, 5.6, 8.1],
    font_size=8.5,
    first_col_bold=True,
    caption_text="表 2-2　上游通用基线与 RoadPulse 应用层的职责对比",
)

# ---------------------------------------------------------------------------
# 3 Design
# ---------------------------------------------------------------------------
h1("3　需求分析、系统设计与核心算法")
figure("architecture.png", 16.2, "图 3-1　RoadPulse 系统架构（灰色为上游能力，青色为本项目新增应用层，黄色为输出）")
h2("3.1　功能与非功能需求")
body(
    "需求来自课程验收与真实演示场景：使用者应能选择一段道路视频，给出与镜头匹配的监测区域和计数线，启动分析并得到可解释的输出。"
    "据此确定功能需求如下。"
)
bullets(
    [
        "场景可配置：支持多个归一化多边形 ROI、至少一条有向计数线、自定义正反方向标签、可配置车辆类别与锚点方式，并进行结构与几何合法性检查。",
        "方向计数：对每个跟踪目标在相邻观测之间的运动判断是否穿过有限有向线段，能区分正向与反向，并在同一方向去重。",
        "区域过滤：只有越线交点位于线所关联的任一 ROI 内才计入；未关联 ROI 的线全画面有效。",
        "多线统计：每条线独立产生事件和分车型计数；时间分桶覆盖事件；明确区分“过线事件总数”和“轨迹 ID 数”。",
        "可追溯输出：每次规范运行给出标注 MP4、事件 CSV、汇总 CSV、JSON 报告，报告记录输入、模型权重哈希、参数、版本与实测吞吐。",
        "可用界面与命令行：界面可预览几何、编辑 JSON、调节常用参数、显示进度与结果；CLI 可在无图形界面下复现。",
    ]
)
body(
    "非功能需求包括：离线本地推理；错误信息可操作；对普通 768×432 视频在消费级 GPU 上明显快于实时（>12.5 FPS）；"
    "在多帧缺测、轨迹抖动、车辆压线等边界情况下有确定行为；依赖版本、样例来源与上游许可透明；结果不能被表述为未经核验的“真值”。"
)
h2("3.2　总体架构")
body(
    "系统采用“输入—上游感知—自研应用层—输出”的分层结构，如图 3-1。上游 Ultralytics 负责单帧检测和跨帧跟踪；自研层只消费检测框、"
    "类别、置信度、轨迹 ID 和几何配置，不反向修改模型。该边界的直接好处是：计数逻辑可以用纯 Python 单元测试验证，模型可独立替换，"
    "同时仍以原始视频为证据生成可复核的标注与报表。"
)
h2("3.3　核心数据模型")
body(
    "场景与分析结果均以强类型 dataclass 表示，配置来自 JSON 后立即校验并转为不可变的 tuple，避免运行中意外修改。"
    "核心对象及职责见表 3-1。"
)
add_table(
    ["对象 / 模块", "主要字段或函数", "职责"],
    [
        ("Zone", "id、name、points（3 个及以上归一化顶点）", "监测多边形；校验非空、坐标有限且在 [0,1]、面积大于 0"),
        ("CountingLine", "id、name、start、end、positive_label、negative_label、zone_ids", "有向有限计数线及两个方向的显示标签；校验端点不重合、ROI 引用存在"),
        ("AnalysisConfig", "zones、lines、count_classes、anchor、schema_version", "完整场景配置；校验唯一 ID、合法类别、锚点类型并支持往返 JSON"),
        ("TrackObservation", "track_id、class_name、anchor=(x,y)", "某帧中一条轨迹的归一化锚点，由检测框按配置提取"),
        ("CrossingEvent", "frame_index、timestamp_s、track_id、class_name、line_id、direction、direction_label、zone_ids", "一次经确认且去重后的越线事件；字段可直接写入事件日志"),
        ("TrafficCounter", "update()、events、seen_track_ids", "维护每条轨迹的上一锚点与已计数键，执行 ROI/越线/方向/去重逻辑"),
        ("OverlayRenderer", "render(…, dashboard=True)", "叠加 ROI、有向线、箭头、检测框、轨迹 ID、锚点与独立统计侧栏"),
        ("analyze_video()", "source、config、output_dir、model_path、confidence 等", "编排整个视频处理流程并导出四类产物"),
    ],
    [3.25, 4.65, 8.1],
    font_size=8.4,
    first_col_bold=True,
    caption_text="表 3-1　主要数据结构与职责",
)
h2("3.4　场景配置与坐标系")
body(
    "场景使用相对原始画面宽高的归一化坐标 (x,y)∈[0,1]×[0,1]，同一份配置不依赖视频像素分辨率。zones 的每个 points 列表定义一个简单多边形，"
    "lines 的 start/end 定义线段。zone_ids 为空表示不过滤，否则先按这些 ID 找到 ROI，再检查越线交点是否在至少一个多边形内部（包含边界）。"
    "count_classes 是需要统计的类别名，本项目依据加载模型的 names 反查 COCO 类别 ID，而不是把类别下标硬编码在算法中。anchor 可取 "
    "bottom_center（默认，底边中点）或 center。配置示例与完整字段见附录 B 和仓库 roadpulse/configs/car_detection_demo.json。"
)
body(
    "本样例在画面四周保留 2% 边距定义全幅 ROI “road_all”，并在 y=0.5、x 从 0.06 到 0.94 设置一条从左指向右的水平线 L1。"
    "由于图像坐标 y 轴向下，水平左→右直线的正侧在其下方，因此 positive_label 设为“向下”，negative_label 设为“向上”。"
    "在界面预览和最终标注视频中，黄色单向箭头均指向正向。"
)
h2("3.5　几何与计数算法")
h3("3.5.1　有向直线的符号侧")
body(
    "设计数线起点 A=(Ax,Ay)，终点 B=(Bx,By)，轨迹锚点 P=(Px,Py)。定义 P 相对有向线 A→B 的符号侧为"
)
eq = doc.add_paragraph()
eq.alignment = WD_ALIGN_PARAGRAPH.CENTER
eq.paragraph_format.space_before = Pt(1)
eq.paragraph_format.space_after = Pt(3)
add_run(eq, "s(P) = (Bx − Ax)·(Py − Ay) − (By − Ay)·(Px − Ax)", size=11, font="Cambria Math", east=FONT_BODY, color=TEAL_DARK)
add_run(eq, "　　(3-1)", size=9.5, color=GRAY)
body(
    "该值等于带符号的叉积，符号在坐标整体缩放或平移时保持不变。对水平左→右的线，dx>0、dy=0，于是 s(P)=dx·(Py−Ay)，"
    "锚点在直线下方时为正；与式 (3-1) 对应的正侧法向量为 (−dy, dx)，这正是图中箭头的指向。使用归一化坐标可直接计算，无需额外像素换算。"
)
h3("3.5.2　有限线段越线与交点")
body(
    "只查看单帧是否位于线的一侧不足以构成“越线事件”，必须比较同一轨迹的连续观测。设上一观测为 P_prev，本帧为 P_cur，运动向量 R=P_cur−P_prev，"
    "线向量 S=B−A。当两侧符号发生变化（含恰落在线上或从线上离开的零值情形）且运动不共线时，联立 P_prev+tR=A+uS 得到"
)
eq = doc.add_paragraph()
eq.alignment = WD_ALIGN_PARAGRAPH.CENTER
eq.paragraph_format.space_before = Pt(1)
eq.paragraph_format.space_after = Pt(3)
add_run(eq, "t = ((A − P_prev) × S) / (R × S)，　u = ((A − P_prev) × R) / (R × S)", size=11, font="Cambria Math", east=FONT_BODY, color=TEAL_DARK)
add_run(eq, "　　(3-2)", size=9.5, color=GRAY)
body(
    "仅当 t、u∈[0,1]（实现中带 1e−9 浮点容差）时，运动线段才与有限计数线相交；u 的限制使从线延长线外穿过的车不被计入。"
    "交点 I=P_prev+tR 归一化后作为 ROI 判定点。方向由符号侧变化方向确定：由负到正（或从零到正）记 positive，由正到负（或从零到负）记 negative。"
    "若目标沿计数线共线移动或始终在同一侧，则不产生事件。"
)
h3("3.5.3　ROI 点在多边形内判断")
body(
    "若线绑定了 ROI，则对交点 I 与该线关联的每个多边形进行判断，任意一个包含 I 即通过。实现采用奇偶规则的水平射线法："
    "对多边形的每一条边，若其两端点相对 I.y 位于扫描线两侧，则计算边与水平射线的交点横坐标，统计 I.x 右侧的交点数，奇数表示在内部。"
    "对于凸/凹多边形该规则均适用；另以点到线段距离和投影范围先判断 I 是否落在边上或顶点上，边界点按“在内”处理。"
)
h3("3.5.4　去重、方向返回与缺测保护")
body(
    "计数器为每个 track_id 保存最近一次归一化锚点及帧号。通过全部几何条件的候选事件以二元组 (line_id, track_id, direction) 为键存入集合，"
    "因此同一轨迹在同一线同一方向只确认一次；目标在事件附近抖动不会被重复计数。若同一轨迹先向下穿过再向上返回，则 (L1,id,positive) 与 (L1,id,negative) "
    "是两个不同方向的合法事件；若它再次向下，则不再重复计 positive。不同计数线拥有不同 line_id，同一辆车经过两条线会在两条线上分别计数，"
    "这符合“断面流量”的定义，但意味着 total_events 是所有线事件之和，不能直接解读为去重车辆数；界面专门同时显示 tracked_objects（出现过的轨迹 ID 数）并提示区别。"
)
body(
    "为防目标短暂漏检后把相距很远的两点错误连成一条越线，若同一轨迹两次被观测的帧差超过 max_gap_frames（默认 3），则不以旧点判定，"
    "直接以当前锚点重置历史；下一帧起才恢复正常检测。该保护以少量近线漏检为代价降低远景跳跃、遮挡后重连的虚假计数风险。"
)
h3("3.5.5　统计与时间分桶")
body(
    "事件确认后，按线、方向、车型构造计数；对每条配置线输出正反方向总数、分车型计数（包含零计数的类别）与合计。"
    "时间序列以 bucket_seconds=5 秒为宽度，将事件按 floor(timestamp/bucket) 落入等宽桶，每桶同时记录正向、反向与合计；"
    "由 30.16 秒末尾非完整区间造成的空尾桶被裁剪，但若末尾部分桶确实含事件则保留。JSON 报告还将配置、参数、输入视频 SHA-256、权重 SHA-256 与运行环境一并固化。"
)

# ---------------------------------------------------------------------------
# 4 Implementation
# ---------------------------------------------------------------------------
h1("4　系统实现、界面与自动化测试")
h2("4.1　代码结构")
body(
    "应用代码集中在新增的 roadpulse 包与 app.py，与上游源码区分，便于审查和测试。主要文件见表 4-1；上游目录（ultralytics、docs、examples、tests、"
    "pyproject.toml 等）保留作为基线。"
)
add_table(
    ["文件", "行数/规模（约）", "实现要点"],
    [
        ("roadpulse/config.py", "250 行", "不可变 dataclass；from_dict/to_dict；坐标范围、重复 ID、ROI 引用、零面积、端点、类别与锚点校验"),
        ("roadpulse/geometry.py", "100 行", "signed_side、point_in_polygon（边界容差）、segment_line_crossing（方向、参数、交点）"),
        ("roadpulse/counter.py", "130 行", "观测/事件数据结构、TrafficCounter 状态机、ROI 过滤、去重与缺测重置"),
        ("roadpulse/reporting.py", "160 行", "汇总计数、时间桶、UTF-8 BOM CSV、JSON 写盘"),
        ("roadpulse/drawing.py", "约 350 行", "Pillow+OpenCV 帧渲染；ROI、有向线、箭头、检测标注；HUD 独立侧栏与动态进度"),
        ("roadpulse/pipeline.py", "约 400 行", "YOLO.track 推理、FFmpeg 管道编码、哈希/环境采集、四类产物编排与清理"),
        ("roadpulse/cli.py", "约 100 行", "argparse 子命令 analyze，中文摘要输出与清晰错误退出"),
        ("app.py", "约 550 行", "Streamlit 页面、会话状态、上传/配置预览、进度回调、指标/交互图表/事件表/下载"),
        ("tests/test_*.py", "26 个测试", "几何、计数、配置、汇总与导出的自动化验证"),
    ],
    [3.9, 1.95, 10.15],
    font_size=8.2,
    first_col_bold=False,
    caption_text="表 4-1　RoadPulse 自研模块及职责",
)
h2("4.2　视频处理流水线")
body(
    "analyze_video 是命令行与界面共享的唯一处理入口。它先校验阈值与配置、创建输出目录，延迟导入 torch/ultralytics 并按用户请求选择 auto/cpu/cuda；"
    "auto 在 CUDA 可用时解析为 cuda:0。随后从模型的 names 解析配置类别到类别 ID，只把这些 ID 传给 model.track，减少无关类别计算及误报。"
    "核心调度可概括为以下伪代码。"
)
code_block(
    [
        "capture ← OpenCV open(source);  fps ← metadata;  counter ← TrafficCounter(config)",
        "model ← YOLO(model_path);  counts ← zeros(lines × directions)",
        "for frame_index = 0, 1, 2, … while frame readable:",
        "    results ← model.track(frame, persist=True, classes=vehicle_ids, conf, iou,",
        "                          imgsz, tracker='bytetrack.yaml', agnostic_nms=True)",
        "    observations ← extract bottom-centre/bbox-centre anchors, class, track_id",
        "    for event in counter.update(frame_index, frame_index/fps, observations):",
        "        counts[(event.line_id, event.direction)] += 1",
        "    annotated ← renderer.render(frame, observations, counts, dashboard=True)",
        "    ffmpeg.stdin.write(annotated)          # H.264, yuv420p, faststart",
        "write events.csv; summary.csv; summary.json with hashes/versions/runtime",
    ],
    size=8.2,
)
body(
    "推理使用 agnostic_nms=True（默认开启）进行跨类别非极大值抑制，避免同一辆车因车型分类抖动同时保留不同类别框而可能产生重复轨迹；"
    "结果中的 boxes.id、xyxy、cls、conf 经 detach().cpu().numpy() 提取。底部中心锚点为 ((x1+x2)/2, y2)/宽高。 "
    "标注渲染先用 Pillow 将几何与检测叠加到原画面，再在右侧拼接独立深色统计侧栏；768×432 样例对应输出 1032×432（侧栏宽 264 px），"
    "文字和侧栏不遮挡车辆。渲染后的 BGR 帧通过无名管道写入 FFmpeg libx264（preset medium、CRF 21、yuv420p、+faststart），"
    "由异步进程编码，遇到编码错误会中止并带出 FFmpeg 错误摘要。输出 CSV 采用 utf-8-sig 以兼容 Excel 中文；JSON 使用 ensure_ascii=False 保留可读中文。"
)
h2("4.3　Streamlit 界面与交互设计")
body(
    "app.py 使用 Streamlit 1.68.0，界面与图表遵循本地安装版本自带的开发规范，外观仅通过 .streamlit/config.toml 配置暖白背景、深青主色与原生控件，"
    "未注入私有 CSS 或使用第三方组件。页面采用宽屏布局，锁定浅色主题，初始展开侧栏便于首次使用者看到关键参数；侧栏可折叠为全宽结果视图。"
)
bullets(
    [
        "输入与设置：侧栏可在“内置样例/上传视频”间切换，提供检测置信度滑块，高级参数含 NMS IoU、推理尺寸与 ByteTrack/BoT-SORT 选择；上传文件的原始字节以 SHA-256 前缀落盘至本地临时目录，不发送到云端。",
        "场景配置与预览：可编辑 JSON 文本框，实时校验并以 config_from_json 报出具体 JSON 行列或字段错误；“恢复样例配置”可逆。首页或上传首帧用同一 OverlayRenderer 绘制 ROI 与有向线预览。",
        "运行反馈：只有显式点击“开始分析”才执行推理；进度通过 pipeline 的 progress 回调更新，状态块依次显示加载、已处理帧数、汇总导出、完成。异常被本地日志记录并在页面给出中文错误。",
        "结果与可访问性：st.metric 以真实数字展示事件总数/两方向事件/轨迹数；st.video 显示带 alt 的 H.264 结果；2 个 ECharts 柱状图（车型×方向、每 5 秒堆叠）分别带描述趋势的 alt；事件用可排序 dataframe 并带 alt；所有媒体、图表、表格均有可访问名称，错误用页面级 st.error。",
        "导出与证据：页面提供标注视频、事件 CSV、汇总 CSV、JSON 四个下载按钮；可从 JSON 读取运行参数与环境。最近一次结果路径保存在 session_state，普通交互重跑不会自动重复推理，除非再次点击分析。",
    ]
)
figure("app_home.png", 8.0, "图 4-1　真实浏览器中的 RoadPulse 首页：左侧设置，右侧为样例预览与三层能力说明")
figure("app_running.png", 15.3, "图 4-2　真实浏览器点击“开始分析”后的处理进度（截图时已处理 61 帧）")
body(
    "图 4-1、图 4-2 均来自真实 Microsoft Edge（InPrivate 窗口）访问本机 Streamlit 服务的窗口截图，而非手绘界面稿。截图中的日期、浏览器边框等已裁去，仅保留应用内容。"
    "浏览器缩放为适应 1080p 画面的展示比例，不影响实际响应式布局。应用在常见桌面宽度下自动重排卡片；用户在侧栏展开时可分析，完成后折叠侧栏查看全宽结果。"
)
h2("4.4　自动化测试与静态检查")
body(
    "测试针对新写核心而非上游功能。几何与计数部分不依赖模型或 GPU，全部使用确定性坐标断言；配置与导出部分使用 tmp_path 临时文件。"
    "使用上游 pytest 配置时其 conftest 会导入 Ultralytics 做种子初始化，因此测试命令显式指定临时目录并设置 YOLO_CONFIG_DIR，避免在源码树产生未跟踪文件。"
)
add_table(
    ["测试文件", "数量", "覆盖的风险点", "结果"],
    [
        ("tests/test_geometry.py", "10", "符号侧方向；矩形内/边界/外；凹多边形；正反方向及零值越线；有限线端点外拒绝；平行/共线不计数；对角线端点", "全部通过"),
        ("tests/test_counter.py", "6", "同向只计一次；回穿产生反向；抖动不重复；多轨迹/多类别独立；ROI 交点过滤；线端点过滤；缺帧重置；多线各自计数", "全部通过"),
        ("tests/test_config_reporting.py", "10", "配置往返与 BOM；非法坐标/引用/重复/零面积/端点重合/空类别/空标签共 7 组；JSON 语法位置；汇总零填充、非空尾桶保留与 CSV 行", "全部通过"),
        ("合计", "26", "pytest 9.0.2：26 passed；ruff 0.15.6 对自研源码的 E/F/I/W 规则检查通过", "通过"),
    ],
    [4.0, 1.1, 8.6, 2.1],
    font_size=8.3,
    caption_text="表 4-2　自动化测试覆盖与结果",
)
body(
    "例如 test_counts_once_per_direction_and_supports_return_crossing 模拟轨迹 7 由 y=0.3→0.6（正穿）、继续到 0.7、回撤到 0.55/0.65 仍保持正侧，"
    "再回撤到 0.4（反穿）、最后到 0.6（再次正穿）。断言恰好产生正向与负向各一事件，第三次正穿被去重；这验证了状态机而不是仅测一个独立几何函数。"
    "真实视频上还通过 Streamlit Agent API 读取到 status=ready、6 个 metric 值与两个图表的数据行，并在真实浏览器完成点击、进度、总览、图表、事件明细及下载按钮可见的检查。"
)

# ---------------------------------------------------------------------------
# 5 Experiments
# ---------------------------------------------------------------------------
h1("5　实验设计、结果与讨论")
h2("5.1　实验目标、数据与评价口径")
body(
    "实验围绕四个问题展开：（1）上游环境能否真实运行并产出检测？（2）选定的初始模型是否适合该俯拍镜头，还是需要按证据替换？"
    "（3）自研规则在真实视频上的事件是否与可见车辆一致，对阈值是否稳健？（4）正确性、性能与边界条件是否有可重复证据？"
    "必须强调，本实验没有带逐帧真值标注的测试集，主样例的“正确性”采用对完整原始视频和标注视频逐帧人工观察得到的 4 次过线作参照，"
    "这是小型课程演示的合理性检查，不等价于交通监测系统的大规模精度评测。"
)
body(
    "主素材 car-detection.mp4 来自 Intel IoT DevKit sample-videos 的固定提交 5797889，许可 CC BY 4.0，仓库随附许可全文与来源记录。"
    "其原始 SHA-256 为 d31e0ebf…4cca34；另有 person-bicycle-car-detection.mp4 作为混合交通素材随附，但未用于主结果。"
    "该视频 768×432、12.5 FPS、377 帧、30.16 秒，为固定俯拍路面，车辆在四个不同时刻独立经过画面，无遮挡标牌、天气剧烈变化或黑暗场景。"
)
h2("5.2　模型选择诊断：从 YOLO26n 到 YOLO26s")
body(
    "最初按上游 README 默认尝试更小的 yolo26n.pt（置信度 0.25、imgsz 640、ByteTrack）运行完整流水线。调试输出仅有稀疏检测，"
    "最终只得到 1 个越线事件且将一辆车误判为 bus，远少于肉眼可见的 4 次；这说明“官方小模型能跑示例”不等于“能在此俯拍镜头上完成任务”。"
    "为定位是推理设置还是模型能力，保持相同输入、类别过滤、后处理与逐帧遍历方式，将候选权重临时降低到 conf=0.01 做单遍 YOLO 预测，"
    "再在相同阈值上统计“至少有一个目标类检测框的帧数”。该覆盖度不是 mAP，也不是与真值的召回率，但能直接反映检测在时间上的连续程度。"
    "结果见表 5-1。"
)
add_table(
    ["权重", "文件大小 / MB", "有检测框帧数（阈值 0.05）", "阈值 0.25", "阈值 0.50", "备注"],
    [
        ("yolo26n.pt", "5.54", "58 / 377", "33 / 377", "20 / 377", "完整流水线初测仅 1 次错误方向/类别事件"),
        ("yolo11n.pt", "5.61", "35 / 377", "19 / 377", "5 / 377", "同条件诊断，更稀疏"),
        ("yolo11s.pt", "19.31", "42 / 377", "27 / 377", "15 / 377", "增大参数未改善该镜头覆盖"),
        ("yolo26s.pt（采用）", "20.42", "130 / 377", "125 / 377", "104 / 377", "四段车辆出现区间几乎连续检出，完整流水线 4 次事件全对"),
    ],
    [3.3, 2.0, 3.1, 2.0, 2.0, 3.6],
    font_size=8.4,
    first_col_bold=True,
    caption_text="表 5-1　四个候选检测模型的单帧诊断覆盖（377 帧中至少检出一个车辆的帧数）",
    source="说明：候选权重均来自 Ultralytics 官方 GitHub Release/Hugging Face；诊断脚本只用于选型，不计入 RoadPulse 运行依赖。",
)
body(
    "YOLO26s 在阈值 0.25 时覆盖 125 帧，是 YOLO26n（33 帧）的 3.8 倍，且主要检测块集中在约 4.9–8.4 s、14.6–18.9 s、25.3–27.7 s，"
    "与肉眼看到车辆在画面内的区间吻合。最终将默认权重切换为 yolo26s.pt（SHA-256 646f8bc3…384a1b），完整流水线结果随即由 1 次提升到 4 次，"
    "且全部车型为 car。该实验说明模型选择应依据数据与镜头，而非仅按参数量或上游默认；同时必须承认它仅为一个样例上的诊断，不能外推为 YOLO26s 普遍优于其他模型。"
)
h2("5.3　主实验：真实样例的端到端计数")
body(
    "规范运行使用提交的 CLI 命令、默认配置与 YOLO26s；输出保存在 demo/demo_run 并纳入报告数据。"
    "表 5-2 列出 events.csv 的全部 4 行；加粗之外无任何手工修改。"
)
add_table(
    ["事件", "时间 / s", "帧", "轨迹 ID", "车型", "计数线", "方向", "人工核对"],
    [
        ("1", "7.040", "88", "4", "car", "L1 中心断面", "向上（负向）", "第一辆白车由下向上穿过 y=0.5"),
        ("2", "15.840", "198", "6", "car", "L1 中心断面", "向下（正向）", "左侧银色车由上向下"),
        ("3", "17.680", "221", "10", "car", "L1 中心断面", "向上（负向）", "右侧红色车由下向上"),
        ("4", "26.160", "327", "16", "car", "L1 中心断面", "向下（正向）", "最后一辆白车由上向下"),
    ],
    [1.0, 1.55, 0.9, 1.25, 1.15, 2.2, 2.45, 4.5],
    font_size=8.1,
    caption_text="表 5-2　主实验确认的越线事件（来自真实运行的 events.csv）",
)
body(
    "汇总结果为总事件 4、轨迹 ID 4；L1 的 positive（向下）2 次、negative（向上）2 次，两方向的 car 各 2，truck、bus、motorcycle 均为 0。"
    "时间分桶（5 秒）依次为 [0–5s:0，5–10s:1，10–15s:0，15–20s:2，20–25s:0，25–30s:1]，与四辆车的穿越时刻一致。"
    "端到端处理 12.00 秒、31.42 FPS；RTX 4060 Laptop 设备为 cuda:0，模型权重哈希与预期一致。"
)
fig5 = doc.add_table(rows=1, cols=2)
fig5.alignment = WD_TABLE_ALIGNMENT.CENTER
fig5.autofit = False
remove_table_borders(fig5)
for idx, (name, cap) in enumerate(
    [
        ("annotated_16s.png", "（a）15.84 s：轨迹 #6 向下越线，银色车底边锚点穿过线；红车 #10 在其下方接近"),
        ("annotated_26s.png", "（b）26.16 s：轨迹 #16 向下越线，侧栏实时值到达向下 2、向上 2、总事件 4"),
    ]
):
    c = fig5.cell(0, idx)
    c.width = Cm(8.1)
    set_cell_margins(c, top=30, bottom=20, left=20, right=20)
    p = c.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(IMAGES / name), width=Cm(7.9))
    cp = c.add_paragraph()
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_run(cp, cap, size=8.2, color=GRAY)
caption("图 5-1　RoadPulse 真实标注输出帧：左侧保持原始画面不被文字遮挡，右侧独立面板实时更新分向计数")
body(
    "人工核对的方法是：在原始视频上逐秒查看、围绕每次车辆接近/穿越/离开放大检查帧序列，确认四辆车的运动方向与穿过中心线的位置；"
    "再用标注视频核对轨迹 ID 与锚点。第一条白车在画面内从下向上完整通过，左侧银色车进入后向下通过，右侧红色车从下向上通过，"
    "最后一辆白车向下通过，故真值参照为 4 次。系统输出的 4 个事件、方向与轨迹一一对应，未出现同轨重复或漏计（在该片段与设置下）。"
)
h2("5.4　置信度阈值稳健性")
body(
    "固定其他参数，对主配置以置信度 0.10、0.15、0.20、0.25、0.35、0.50、0.65、0.80 各完成一次完整流水线运行，结果见表 5-3。"
)
add_table(
    ["置信度", "总事件", "向下", "向上", "轨迹 ID", "事件帧序列", "处理秒", "吞吐 FPS"],
    [
        ("0.10", "4", "2", "2", "4", "88/198/221/327", "12.14", "31.04"),
        ("0.15", "4", "2", "2", "4", "88/198/221/327", "11.09", "33.99"),
        ("0.20", "4", "2", "2", "4", "88/198/221/327", "10.59", "35.61"),
        ("0.25（默认）", "4", "2", "2", "4", "88/198/221/327", "10.61", "35.53"),
        ("0.35", "4", "2", "2", "4", "88/198/221/327", "10.84", "34.80"),
        ("0.50", "4", "2", "2", "4", "88/198/221/327", "10.58", "35.63"),
        ("0.65", "4", "2", "2", "4", "88/198/221/327", "10.50", "35.90"),
        ("0.80", "3", "1", "2", "3", "88/198/220", "10.38", "36.31"),
    ],
    [2.0, 1.35, 1.15, 1.15, 1.45, 5.1, 1.75, 1.85],
    font_size=8.5,
    caption_text="表 5-3　置信度扫描：0.10–0.65 的结果集合稳定，0.80 漏计最后一辆车",
    source="说明：该扫描在 GPU 上进行，默认项与规范运行的耗时略有波动；事件帧序列来自各次运行的真实 events.csv。",
)
body(
    "0.10 至 0.65 的七档全部得到相同的 4 个事件、相同方向分解与完全相同的帧序号（88、198、221、327），说明默认 0.25 位于稳定平台中部，"
    "不存在只在某个阈值才偶然正确的脆弱性。提高到 0.80 时只产生 3 个事件、3 条轨迹，漏掉最后一辆白车；车在进入与退出画面时框被裁切或尺寸变化，"
    "过高阈值会降低连续检测与跟踪维持。该结果支持默认 0.25，也提醒不能把“越低越好”作为普遍结论：本片段在低阈值未出现额外误报，但其他视频中的暗色/小目标可能引入噪声。"
)
h2("5.5　ROI 过滤与多线计数的功能对照")
body(
    "为验证新增逻辑而非只验证默认路径，保持检测、跟踪与阈值不变，仅改变场景定义，结果见表 5-4。"
)
add_table(
    ["配置", "事件明细", "事件总数", "轨迹 ID", "验证结论"],
    [
        ("主配置：全幅 ROI + L1(y=0.5)", "向下 2 / 向上 2", "4", "4", "默认端到端结果"),
        ("ROI 收缩为右侧区域 x≥0.35", "向上 2（仅轨迹 #4、#10）", "2", "4", "左侧两辆车的越线交点不在 ROI，被过滤；tracked_objects 仍统计全部出现过的轨迹"),
        ("双断面 L1(y=0.35) + L2(y=0.65)，全幅 ROI", "L1：2 下 / 2 上；L2：2 下 / 2 上", "8（两条线各 4）", "4", "四条轨迹各自在两条线各计数一次；total_events 不是唯一车辆数"),
    ],
    [4.3, 4.5, 2.0, 1.4, 3.8],
    font_size=8.3,
    first_col_bold=True,
    caption_text="表 5-4　ROI 过滤与双计数线配置的真实运行对照",
)
body(
    "右侧 ROI 对照保留轨迹 #4、#10 的两次向上事件，过滤掉在左侧的轨迹 #6、#16 的两次向下事件；这与两辆银色/白色下行车在画面左半部的观察一致。"
    "tracked_objects 仍为 4，因为该指标是跟踪器在视频中出现过的轨迹 ID 数，不受 ROI 计数范围缩小影响，界面措辞与解释也作了区分。"
    "双断面配置则给出 8 个事件、4 条轨迹，每条线均独立得到方向平衡的 4 次；它验证多线不互相覆盖，也验证我们关于“总事件不是唯一车辆数”的设计声明。"
)
h2("5.6　性能：GPU 与 CPU 对照")
body(
    "以完全相同的配置和 377 帧输入，分别指定 device=auto（解析为 cuda:0）与 device=cpu 运行完整流水线。处理耗时含逐帧检测跟踪、计数、"
    "标注渲染、FFmpeg 编码及汇总，不含首次模型加载；模型加载、首次 CUDA 预热等会受环境缓存影响，故不纳入该吞吐。结果见表 5-5。"
)
add_table(
    ["设备", "处理秒", "端到端 FPS", "总事件", "向下 / 向上", "轨迹 ID", "结论"],
    [
        ("NVIDIA RTX 4060 Laptop（cuda:0）", "12.00", "31.42", "4", "2 / 2", "4", "约为输入帧率 2.5 倍，可流式处理"),
        ("Intel i7-14650HX（cpu）", "32.17", "11.72", "4", "2 / 2", "4", "接近实时，GPU 约快 2.7 倍，结果一致"),
    ],
    [4.25, 1.45, 1.9, 1.35, 2.15, 1.4, 3.5],
    font_size=8.4,
    first_col_bold=False,
    caption_text="表 5-5　端到端性能对照（GPU 规范运行与 CPU 独立运行）",
    source="说明：阈值扫描中 GPU 吞吐为 31.0–36.3 FPS，随系统负载波动；CPU 路径仍完全可用，不依赖 GPU。",
)
body(
    "GPU 与 CPU 两种设备的事件日志与汇总完全一致，说明核心几何与计数逻辑是设备无关的。需要谨慎的是，端到端速度包含 Python 渲染与编码，"
    "并不等于 YOLO 原始推断速度；上游官方预测日志的 12.6 ms/帧只是单次 predict 的推理阶段，不含跟踪、PIL 标注、侧栏绘制与视频编码，两者不可直接比较。"
)
h2("5.7　真实应用运行与演示核验")
body(
    "除 CLI 外，在独立环境中启动 Streamlit（--server.enableAgentApi=true，仅本机回环地址）后，先通过 Agent API 创建真实会话："
    "作用域 status=ready，无异常元素；触发 run_analysis 后返回 ready，页面显示 6 个 metric，事件总数 4、向下事件 2、向上事件 2、"
    "轨迹 ID 4，两个 ECharts 的真实 dataset 行与 events/summary 一致，耗时约 16 秒（含冷启动、模型载入与 UI 往返）。"
    "再用 Microsoft Edge InPrivate 窗口打开应用，实际点击“开始分析”，看到运行中 61 帧的进度提示，完成后切换到事件明细并查看四条记录。"
    "浏览器截图中的一次独立运行显示 12.07 秒、31.2 FPS，与规范 CLI 的 12.00 秒、31.42 FPS 有正常波动，但计数相同。"
)
figure("app_results.png", 15.7, "图 5-2　真实浏览器分析完成后的全宽结果总览（独立运行，指标与规范结果一致）")
image_row = doc.add_table(rows=1, cols=2)
image_row.alignment = WD_TABLE_ALIGNMENT.CENTER
image_row.autofit = False
remove_table_borders(image_row)
for idx, (name, cap) in enumerate(
    [
        ("app_charts.png", "（a）车型×方向柱状图与每 5 秒堆叠时间分布（ECharts）"),
        ("app_events.png", "（b）事件明细视图，可按表头排序；四条记录与 events.csv 一致"),
    ]
):
    c = image_row.cell(0, idx)
    c.width = Cm(8.05)
    set_cell_margins(c, top=30, bottom=20, left=15, right=15)
    p = c.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(IMAGES / name), width=Cm(7.85))
    cp = c.add_paragraph()
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_run(cp, cap, size=8.1, color=GRAY)
caption("图 5-3　真实浏览器结果图表与事件明细")
body(
    "运行演示文件为 1920×1080、25 fps、H.264/AAC，时长 119.59 秒。为避免把静态说明伪装成连续录屏，报告明确说明其制作方式："
    "片头、浏览器真实截图、完整真实标注视频与工程架构图被编排成讲解短片；旁白为 Windows 本地中文语音合成（Microsoft Huihui），不是真人录音；"
    "标注视频段占 30.16 秒并按正常速度播放，配有时间戳、轨迹 ID、越线方向与计数变化的烧录字幕，不改变车辆或计数数据；"
    "另提供旁白 SRT 与字幕稿供无障碍阅读。真实连续的应用交互体验可打开本地 Streamlit 页面重现。"
)
h2("5.8　有效性威胁与局限")
bullets(
    [
        "外部效度有限：主结果来自一段固定俯拍、光照稳定、车辆稀疏且车型单一的短视频；不能据此保证复杂城市路口、夜间、雨雾、拥堵、低分辨率或车载运动镜头上的精度与召回。",
        "参照标签有限：4 次事件是与原始视频和标注帧比对的结果，不是独立标注员盲评；没有计算标准 mAP、MOTA 或置信区间。检测覆盖表只是选型诊断，不是真值召回率。",
        "模型与类别：yolo26s.pt 是 COCO 80 类通用预训练权重，不含交通摄像头域适应；小模型初测曾把车误判为 bus，虽然最终运行全为 car，但车型计数在别的视角可能因分类混淆而不稳。",
        "跟踪依赖：算法只按轨迹 ID 去重；严重遮挡、出画再入或外观相似可能造成 ID 切换与重复/漏计。ROI 过滤通过交点生效，若车辆压线停留或在 ROI 边界抖动，计数取决于锚点采样与阈值。",
        "代理指标：底部中心锚点在俯拍时随车头/车尾朝向改变而移动，单一水平线无法表达速度、车距、排队长度或出入口转向；时间分桶仅聚合事件，不是预测模型。",
        "工程范围：未训练或微调模型、未做加速导出与多路流并发、未实现用户认证/数据库/长期在线监控；Streamlit 适合演示与离线小批量，生产部署需考虑资源隔离、可靠性、隐私合规与监控。",
    ]
)
h2("5.9　实验小结")
body(
    "综合以上实验，上游基线可真实运行；模型诊断支持选择 YOLO26s；最终计数、方向与逐事件轨迹在真实视频上与人工观察一致；"
    "置信度平台、ROI 对照、双断面计数、CPU/GPU 复验与 26 个自动化测试从不同侧面交叉支持了系统的功能正确性与可复现性。"
)
body(
    "但这些结论应严格限定在所用镜头、配置与权重上。单段样例上的稳定并不能替代大规模带真值评测，也不能保证遮挡、夜间、拥挤和其他视角；"
    "因此本项目定位为可复核的课程应用与工程验证，而不是已满足生产交通监测精度要求的成品。"
)

# ---------------------------------------------------------------------------
# 6 Conclusion
# ---------------------------------------------------------------------------
h1("6　总结与展望")
body(
    "本项目完成了一个从开源基线到可运行小型应用的闭环。上游 Ultralytics YOLO 8.4.250 提供了成熟的检测/跟踪能力，官方命令在本机 GPU 上验证成功；"
    "在此基础上，RoadPulse 独立实现了配置校验、ROI 与有向线几何、方向感知去重状态机、实时侧栏标注视频、CSV/JSON 报表、CLI 与中文 Streamlit 界面，"
    "并用 26 个自动化测试、模型诊断、阈值稳健性、ROI/多线对照、CPU/GPU 性能和真实浏览器运行证据完成了验证。"
    "在 30.16 秒样例上，系统得到向下 2、向上 2 共 4 次事件与 4 条轨迹，和可见交通一致，展示了从原始像素到可追溯报表的完整价值。"
)
body(
    "更重要的是，实验过程本身说明了几项工程原则：不把上游默认小模型当作结果保证，而用诊断证据选择适合镜头的权重；把新增逻辑设计为可独立测试的纯几何/状态机；"
    "将视频、逐事件日志和元数据同时交付，让任何计数都可回溯到帧、轨迹和线；在报告中同时给出正确性边界与失效场景，而不是只展示最漂亮的截图。"
)
body(
    "后续工作可在四个方向展开：第一，使用带方向与轨迹标注的交通数据微调检测/车型分类，并引入标注真值集做 mAP、HOTA、计数 MAE 等量化评价；"
    "第二，结合 Re-ID 特征与轨迹修补降低 ID 切换重复，加入速度标定、多区域拥堵密度与车辆排队估计；第三，将推理、渲染与编码进一步流水线化，"
    "探索 ONNX/TensorRT 与边缘设备部署、多路流与告警；第四，完善生产所需的权限、审计、隐私脱敏、模型版本管理和可观测性。"
    "课程作业范围内，RoadPulse 已形成代码、数据、演示、报告互相支持且可复现的完整交付。"
)

# ---------------------------------------------------------------------------
# References
# ---------------------------------------------------------------------------
h1("参考文献")
refs = [
    "[1] Ultralytics. Ultralytics YOLO: v8.4.250 [CP/OL]. GitHub, 2026. https://github.com/ultralytics/ultralytics（提交 fb789f2e537f592f3b768619e4a21cb1aebdffbf，访问日期 2026-12-20）.",
    "[2] Ultralytics. Ultralytics Documentation [EB/OL]. https://docs.ultralytics.com/（访问日期 2026-12-20）.",
    "[3] Zhang Y, Sun P, Jiang Y, et al. ByteTrack: Multi-Object Tracking by Associating Every Detection Box[C]//Proceedings of the European Conference on Computer Vision (ECCV). 2022. arXiv:2110.06864.",
    "[4] Lin T Y, Maire M, Belongie S, et al. Microsoft COCO: Common Objects in Context[C]//Proceedings of the European Conference on Computer Vision (ECCV). 2014: 740–755. arXiv:1405.0312.",
    "[5] Ultralytics. ObjectCounter source code, ultralytics/solutions/object_counter.py (v8.4.250) [CP/OL]. https://github.com/ultralytics/ultralytics/blob/v8.4.250/ultralytics/solutions/object_counter.py.",
    "[6] Streamlit. Streamlit Documentation [EB/OL]. https://docs.streamlit.io/（本项目使用 1.68.0）.",
    "[7] Intel IoT DevKit. sample-videos: car-detection.mp4, person-bicycle-car-detection.mp4 [DS/OL]. GitHub, commit 57978890822836f2b4743852f04f62fc511757e4, CC BY 4.0. https://github.com/intel-iot-devkit/sample-videos.",
    "[8] Creative Commons. Attribution 4.0 International (CC BY 4.0) [EB/OL]. https://creativecommons.org/licenses/by/4.0/.",
    "[9] FFmpeg. FFmpeg Documentation [EB/OL]. https://ffmpeg.org/documentation.html（本项目使用 9.1，libx264 编码）.",
]
for ref in refs:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.65)
    p.paragraph_format.first_line_indent = Cm(-0.65)
    p.paragraph_format.space_after = Pt(4)
    add_run(p, ref, size=9.5)

# ---------------------------------------------------------------------------
# Appendix A
# ---------------------------------------------------------------------------
h1("附录 A　复现命令、产物清单与演示说明")
h2("A.1　最小复现步骤（Windows PowerShell，仓库根目录）")
code_block(
    [
        "py -3.12 -m venv .venv",
        ".\\.venv\\Scripts\\python.exe -m pip install -U pip",
        "# NVIDIA GPU 可按官方索引安装 cu130 版 torch/torchvision；CPU 可跳过此步按平台安装",
        ".\\.venv\\Scripts\\python.exe -m pip install torch==2.14.1+cu130 torchvision==0.29.1+cu130 --index-url https://download.pytorch.org/whl/cu130",
        ".\\.venv\\Scripts\\python.exe -m pip install -e .",
        ".\\.venv\\Scripts\\python.exe -m pip install -r requirements-app.txt",
        "# 若 models\\yolo26s.pt 不存在，先下载并核对 SHA-256（见 models/README.md）",
        ".\\.venv\\Scripts\\python.exe -m roadpulse analyze --source sample_data\\car-detection.mp4 `",
        "    --config roadpulse\\configs\\car_detection_demo.json --model models\\yolo26s.pt --output runs\\demo",
        ".\\.venv\\Scripts\\python.exe -m streamlit run app.py",
    ],
    size=7.7,
)
h2("A.2　测试与复验命令")
code_block(
    [
        "$env:YOLO_CONFIG_DIR = \"$PWD\\runs\\ultralytics_config\"",
        ".\\.venv\\Scripts\\python.exe -m pip install -r requirements-dev.txt",
        ".\\.venv\\Scripts\\python.exe -m pytest -q tests/test_geometry.py tests/test_counter.py `",
        "    tests/test_config_reporting.py --basetemp runs\\pytest_tmp",
        ".\\.venv\\Scripts\\ruff.exe check app.py roadpulse tests/test_geometry.py `",
        "    tests/test_counter.py tests/test_config_reporting.py --select E,F,I,W",
    ],
    size=7.7,
)
h2("A.3　提交产物索引")
add_table(
    ["路径", "说明"],
    [
        ("demo/demo_run/annotated.mp4", "规范运行的真实标注输出：1032×432、377 帧、H.264/yuv420p、30.16 s、1,544,708 字节"),
        ("demo/demo_run/events.csv / summary.csv / summary.json", "真实事件日志、长表汇总、可复现运行报告（用于自校验：权重与视频 SHA-256 等）"),
        ("demo/RoadPulse_运行演示.mp4", "1920×1080、119.59 秒、H.264/AAC 的配音讲解短片；含真实运行截图和完整标注视频段"),
        ("demo/RoadPulse_运行演示_旁白.srt、字幕与旁白稿.md", "可访问的字幕侧文件与完整台词/画面字幕原稿"),
        ("report/RoadPulse_实验报告.docx / .pdf", "本报告的可编辑版与版式交换版"),
        ("docs/images/*.png", "图 2-1、图 3-1、图 4-1/4-2、图 5-1 至 5-3 所用原始高清图"),
        ("roadpulse/、app.py、tests/、scripts/", "自研程序、界面、测试与架构图生成脚本；上游基线在 ultralytics/ 等目录"),
    ],
    [6.5, 9.5],
    font_size=7.9,
    caption_text="表 A-1　主要提交文件索引（路径相对仓库根目录）",
)
h2("A.4　许可和可复现性说明")
body(
    "代码按 AGPL-3.0 分发（根目录 LICENSE、THIRD_PARTY_NOTICES.md）；样例及标注派生画面按 CC BY 4.0 署名 Intel IoT DevKit "
    "Sample Videos（sample_data/PROVENANCE.md）。实测权重、依赖、参数与吞吐记录于 summary.json；不同软硬件可能带来环境细节与版式差异。"
)

# ---------------------------------------------------------------------------
# Appendix B
# ---------------------------------------------------------------------------
h1("附录 B　默认场景配置")
body("以下为 roadpulse/configs/car_detection_demo.json 的完整内容，所有坐标归一化到 [0,1]。")
config_dict = json.loads((ROOT / "roadpulse" / "configs" / "car_detection_demo.json").read_text(encoding="utf-8"))
zone = config_dict["zones"][0]
line = config_dict["lines"][0]
point_text = ", ".join(f"[{p[0]}, {p[1]}]" for p in zone["points"])
compact_config = [
    "{",
    f'  "schema_version": {config_dict["schema_version"]},',
    f'  "name": {json.dumps(config_dict["name"], ensure_ascii=False)},',
    f'  "description": {json.dumps(config_dict["description"], ensure_ascii=False)},',
    f'  "anchor": {json.dumps(config_dict["anchor"])},',
    f'  "count_classes": {json.dumps(config_dict["count_classes"])},',
    '  "zones": [',
    "    {",
    f'      "id": {json.dumps(zone["id"])},',
    f'      "name": {json.dumps(zone["name"], ensure_ascii=False)},',
    f'      "points": [{point_text}]',
    "    }",
    "  ],",
    '  "lines": [',
    "    {",
    f'      "id": {json.dumps(line["id"])},',
    f'      "name": {json.dumps(line["name"], ensure_ascii=False)},',
    f'      "start": {json.dumps(line["start"])},',
    f'      "end": {json.dumps(line["end"])},',
    f'      "positive_label": {json.dumps(line["positive_label"], ensure_ascii=False)},',
    f'      "negative_label": {json.dumps(line["negative_label"], ensure_ascii=False)},',
    f'      "zone_ids": {json.dumps(line["zone_ids"])}',
    "    }",
    "  ]",
    "}",
]
# Sanity check that the displayed compact JSON is still exactly the shipped scene.
assert json.loads("\n".join(compact_config)) == config_dict
code_block(compact_config, size=8.5)
body(
    "字段补充：schema_version 固定为 1；anchor=bottom_center 表示锚点取检测框底边中点；count_classes 必须能在权重 names 中找到；"
    "lines[].zone_ids 为空列表时全画面有效，如示例中关联 road_all。修改配置后可在应用首页预览并用 --config 指向新的 JSON。"
)

doc.save(OUT)
print("Saved", OUT)
print("paragraphs", len(doc.paragraphs), "tables", len(doc.tables))
