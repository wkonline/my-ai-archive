"""生成 PDF 前统一模板字体为上传的宋体（SIMSUN.TTC）。"""
from copy import copy

from docx.oxml.ns import qn
from openpyxl.cell.cell import MergedCell

SIMSUN_FONT_NAME = 'SimSun'


def apply_simsun_font(worksheet):
    for row in worksheet.iter_rows():
        for cell in row:
            if isinstance(cell, MergedCell):
                continue
            font = copy(cell.font)
            if font.name != SIMSUN_FONT_NAME or font.scheme:
                font.name = SIMSUN_FONT_NAME
                # 主题字体（scheme=minor/major）会覆盖显式字体名，
                # 必须清掉，否则中文会回退到黑体。
                font.scheme = None
                cell.font = font


def apply_simsun_font_to_workbook(workbook):
    for worksheet in workbook.worksheets:
        apply_simsun_font(worksheet)


def _apply_run_font(run):
    run.font.name = SIMSUN_FONT_NAME
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.rFonts
    if rfonts is None:
        from docx.oxml import OxmlElement
        rfonts = OxmlElement('w:rFonts')
        rpr.append(rfonts)
    for attr in ('w:ascii', 'w:hAnsi', 'w:eastAsia', 'w:cs'):
        rfonts.set(qn(attr), SIMSUN_FONT_NAME)


def _apply_paragraph_fonts(paragraph):
    for run in paragraph.runs:
        _apply_run_font(run)


def _apply_table_fonts(table):
    for row in table.rows:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                _apply_paragraph_fonts(paragraph)
            for nested in cell.tables:
                _apply_table_fonts(nested)


def apply_simsun_font_to_document(document):
    """把 Word 模板中的正文、表格、页眉页脚字体统一为宋体。"""
    for paragraph in document.paragraphs:
        _apply_paragraph_fonts(paragraph)
    for table in document.tables:
        _apply_table_fonts(table)
    for section in document.sections:
        for container in (section.header, section.footer):
            for paragraph in container.paragraphs:
                _apply_paragraph_fonts(paragraph)
            for table in container.tables:
                _apply_table_fonts(table)
