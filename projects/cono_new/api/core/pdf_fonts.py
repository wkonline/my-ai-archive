"""生成 PDF 前统一 Excel 字体，避免模板残留西文字体。"""
from copy import copy

from openpyxl.cell.cell import MergedCell


def apply_simsun_font(worksheet):
    for row in worksheet.iter_rows():
        for cell in row:
            if isinstance(cell, MergedCell):
                continue
            font = copy(cell.font)
            if font.name != '宋体' or font.scheme:
                font.name = '宋体'
                # 主题字体（scheme=minor/major）会覆盖显式字体名，
                # 必须清掉，否则中文会回退到黑体。
                font.scheme = None
                cell.font = font


def apply_simsun_font_to_workbook(workbook):
    for worksheet in workbook.worksheets:
        apply_simsun_font(worksheet)
