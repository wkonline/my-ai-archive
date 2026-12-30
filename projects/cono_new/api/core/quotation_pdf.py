"""产品报价单 PDF：填充报价单模板并转成可下载文件。"""
import os
import tempfile
from copy import copy
from pathlib import Path

from django.utils import timezone
from openpyxl import load_workbook

from api.core.excel_pdf import convert_to_pdf as _convert_to_pdf
from api.core.pdf_fonts import apply_simsun_font
from api.core.project_files import safe_component
from api.core.template_files import template_path

TEMPLATE_PATH = template_path('quotation', '产品报价单.xlsx')
SHEET_NAME = '报价单'
DATA_START_ROW = 8
TEMPLATE_DATA_ROWS = 4
TOTAL_ROW = 12
COLUMN_COUNT = 7


def _unmerge_from(worksheet, start_row):
    for cell_range in list(worksheet.merged_cells.ranges):
        if cell_range.min_row >= start_row:
            worksheet.unmerge_cells(str(cell_range))


def _copy_row_style(worksheet, source_row, target_row):
    for column in range(1, COLUMN_COUNT + 1):
        source = worksheet.cell(row=source_row, column=column)
        target = worksheet.cell(row=target_row, column=column)
        if source.has_style:
            target._style = copy(source._style)
    height = worksheet.row_dimensions[source_row].height
    if height:
        worksheet.row_dimensions[target_row].height = height


def _resize_data_rows(worksheet, count):
    """把模板的 4 行明细容量调整到实际条数，返回合计行行号。"""
    _unmerge_from(worksheet, DATA_START_ROW)
    if count > TEMPLATE_DATA_ROWS:
        extra = count - TEMPLATE_DATA_ROWS
        worksheet.insert_rows(TOTAL_ROW, extra)
        for row in range(TOTAL_ROW, TOTAL_ROW + extra):
            _copy_row_style(worksheet, TOTAL_ROW - 1, row)
        return TOTAL_ROW + extra
    if count < TEMPLATE_DATA_ROWS:
        removed = TEMPLATE_DATA_ROWS - count
        worksheet.delete_rows(DATA_START_ROW + count, removed)
        return TOTAL_ROW - removed
    return TOTAL_ROW


def _merge_footer(worksheet, total_row):
    worksheet.merge_cells(
        start_row=total_row + 1, start_column=1,
        end_row=total_row + 1, end_column=2)
    worksheet.merge_cells(
        start_row=total_row + 1, start_column=3,
        end_row=total_row + 1, end_column=COLUMN_COUNT)
    for offset in (2, 3, 4, 5):
        row = total_row + offset
        worksheet.merge_cells(
            start_row=row, start_column=1,
            end_row=row, end_column=COLUMN_COUNT)
    return total_row + 5


def _setup_page(worksheet, last_row):
    worksheet.print_area = f'A1:G{last_row}'
    worksheet.page_setup.orientation = 'portrait'
    worksheet.page_setup.paperSize = 9
    worksheet.page_setup.fitToWidth = 1
    worksheet.page_setup.fitToHeight = 1
    if worksheet.sheet_properties.pageSetUpPr is not None:
        worksheet.sheet_properties.pageSetUpPr.fitToPage = True


def _service_remark(item):
    service_type = item.get_service_type_display()
    remark = (item.remark or '').strip()
    return f'{service_type}；{remark}' if remark else service_type


def _fill_workbook(worksheet, quotation, items):
    if not items:
        raise ValueError('报价单没有产品明细')

    total_row = _resize_data_rows(worksheet, len(items))
    customer_name = quotation.customer.company_name if quotation.customer else ''
    worksheet['A4'] = customer_name
    worksheet['C7'] = '型号及规格（单位）'
    worksheet['D7'] = '数量'

    for row in range(DATA_START_ROW, total_row):
        for column in range(1, COLUMN_COUNT + 1):
            worksheet.cell(row=row, column=column).value = None

    for index, item in enumerate(items, start=1):
        row = DATA_START_ROW + index - 1
        worksheet.cell(row=row, column=1).value = index
        worksheet.cell(row=row, column=2).value = (
            item.productcategory.name if item.productcategory_id else '')
        model = item.product.model if item.product_id else ''
        unit = item.product.unit if item.product_id else ''
        worksheet.cell(row=row, column=3).value = (
            f'{model}（{unit}）' if model and unit else model)
        worksheet.cell(row=row, column=4).value = item.quantity
        worksheet.cell(row=row, column=5).value = item.unit_price
        worksheet.cell(row=row, column=6).value = item.amount
        worksheet.cell(row=row, column=7).value = _service_remark(item)
        for column in range(1, COLUMN_COUNT + 1):
            cell = worksheet.cell(row=row, column=column)
            font = copy(cell.font)
            font.bold = False
            cell.font = font

    for row in range(total_row, total_row + 6):
        for column in range(2, COLUMN_COUNT + 1):
            worksheet.cell(row=row, column=column).value = None

    worksheet.cell(row=total_row, column=1).value = None
    worksheet.cell(row=total_row, column=6).value = (
        f'=SUM(F{DATA_START_ROW}:F{total_row - 1})')
    worksheet.cell(row=total_row + 1, column=1).value = '合计大写金额'
    worksheet.cell(row=total_row + 1, column=3).value = f'=F{total_row}'
    worksheet.cell(row=total_row + 5, column=1).value = (
        quotation.date or timezone.localdate())

    last_row = _merge_footer(worksheet, total_row)
    _setup_page(worksheet, last_row)
    apply_simsun_font(worksheet)


def generate_quotation_pdf(quotation):
    """返回 (pdf 文件名, pdf 字节)。调用方负责把字节写入下载响应。"""
    items = [item for item in quotation.items.all() if not item.is_delete]
    if not items:
        raise ValueError('报价单没有产品明细')
    if not TEMPLATE_PATH.is_file():
        raise RuntimeError(f'产品报价单模板不存在：{TEMPLATE_PATH}')

    with tempfile.TemporaryDirectory(prefix='cono-quotation-') as tmp:
        profile_dir = os.path.join(tmp, 'lo-profile')
        os.makedirs(profile_dir, exist_ok=True)
        xlsx_path = os.path.join(tmp, 'quotation.xlsx')
        workbook = load_workbook(TEMPLATE_PATH)
        try:
            if SHEET_NAME not in workbook.sheetnames:
                raise RuntimeError(f'产品报价单模板缺少工作表：{SHEET_NAME}')
            worksheet = workbook[SHEET_NAME]
            for sheet_name in list(workbook.sheetnames):
                if sheet_name != SHEET_NAME:
                    workbook.remove(workbook[sheet_name])
            workbook.active = 0
            _fill_workbook(worksheet, quotation, items)
            workbook.calculation.fullCalcOnLoad = True
            workbook.calculation.forceFullCalc = True
            workbook.save(xlsx_path)
        finally:
            workbook.close()
        pdf_path = _convert_to_pdf(xlsx_path, tmp, profile_dir)
        content = Path(pdf_path).read_bytes()

    customer_name = quotation.customer.company_name if quotation.customer else ''
    stamp = timezone.localtime().strftime('%Y%m%d%H%M')
    filename = f'{stamp}{safe_component(customer_name or f"客户{quotation.customer_id}")}.pdf'
    return filename, content
