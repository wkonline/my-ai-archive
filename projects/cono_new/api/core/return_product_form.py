"""售后维修返件单：按客户合并同型号返件，填充 Excel 模板并转成 PDF。"""
from __future__ import annotations

import datetime
import os
import tempfile
from copy import copy
from dataclasses import dataclass
from pathlib import Path

from django.utils import timezone
from openpyxl import load_workbook

from api.core.excel_pdf import convert_to_pdf as _convert_to_pdf
from api.core.pdf_fonts import apply_simsun_font
from api.core.project_files import safe_component
from api.core.template_files import template_path

TEMPLATE_PATH = template_path('service', '售后维修返件单.xlsx')
DATA_START_ROW = 6
TEMPLATE_DATA_ROWS = 5
TOTAL_ROW = 11
COLUMN_COUNT = 6


@dataclass
class RepairItem:
    name: str
    model: str
    quantity: int
    received_date: datetime.date | None = None
    remark: str = ''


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
    """把模板的 5 行示例数据调整到实际行数，返回合计行行号。"""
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
        start_row=total_row, start_column=1,
        end_row=total_row, end_column=3)
    worksheet.merge_cells(
        start_row=total_row, start_column=5,
        end_row=total_row, end_column=6)
    for offset in (1, 2, 3, 4):
        row = total_row + offset
        worksheet.merge_cells(
            start_row=row, start_column=1,
            end_row=row, end_column=COLUMN_COUNT)
    return total_row + 4


def _setup_page(worksheet, last_row):
    worksheet.print_area = f'A1:F{last_row}'
    worksheet.page_setup.orientation = 'portrait'
    worksheet.page_setup.paperSize = 9
    worksheet.page_setup.fitToWidth = 1
    worksheet.page_setup.fitToHeight = 1
    if worksheet.sheet_properties.pageSetUpPr is not None:
        worksheet.sheet_properties.pageSetUpPr.fitToPage = True


def _fill_workbook(worksheet, customer_name, items):
    if not items:
        raise ValueError('所选记录没有可生成的返件产品')

    total_row = _resize_data_rows(worksheet, len(items))
    worksheet['A4'] = f'客户名称：{customer_name}'

    for row in range(DATA_START_ROW, total_row):
        for column in range(1, COLUMN_COUNT + 1):
            worksheet.cell(row=row, column=column).value = None

    for index, item in enumerate(items, start=1):
        row = DATA_START_ROW + index - 1
        worksheet.cell(row=row, column=1).value = index
        worksheet.cell(row=row, column=2).value = item.name
        worksheet.cell(row=row, column=3).value = item.model
        worksheet.cell(row=row, column=4).value = item.quantity
        if item.received_date is not None:
            worksheet.cell(row=row, column=5).value = item.received_date
        worksheet.cell(row=row, column=6).value = item.remark

    for row in range(total_row, total_row + 5):
        for column in range(2, COLUMN_COUNT + 1):
            worksheet.cell(row=row, column=column).value = None

    worksheet.cell(row=total_row, column=1).value = '合计'
    worksheet.cell(row=total_row, column=4).value = (
        f'=SUM(D{DATA_START_ROW}:D{total_row - 1})')

    last_row = _merge_footer(worksheet, total_row)
    worksheet.cell(row=total_row + 1, column=1).value = '备注：'
    worksheet.cell(row=total_row + 3, column=1).value = '洛阳科诺工业设备有限公司'
    worksheet.cell(row=total_row + 4, column=1).value = timezone.localdate()
    worksheet.cell(row=total_row + 4, column=1).number_format = 'yyyy-mm-dd'
    _setup_page(worksheet, last_row)
    apply_simsun_font(worksheet)


def group_repair_items(rows):
    grouped = {}
    for row in rows:
        service = row.service
        if service is None or service.product_id is None:
            raise ValueError('返件记录缺少产品型号，无法生成返件单')
        name = service.productcategory.name if service.productcategory_id else ''
        model = service.product.model if service.product_id else ''
        key = (name, model)
        item = grouped.get(key)
        if item is None:
            item = RepairItem(name=name, model=model, quantity=0)
            grouped[key] = item
        item.quantity += 1
        # 返件单的「收件时间」取售后服务的接收日期，而不是返件登记的发货日期
        if service.date and (
                item.received_date is None or service.date > item.received_date):
            item.received_date = service.date
    if not grouped:
        raise ValueError('请选择返件记录')
    return sorted(grouped.values(), key=lambda item: (item.name, item.model))


def generate_return_product_form_pdf(rows):
    """返回 (pdf 文件名, pdf 字节)。调用方负责把字节写入下载响应。"""
    rows = list(rows)
    if not rows:
        raise ValueError('请选择返件记录')
    customer_ids = {row.service.customer_id for row in rows if row.service_id}
    if len(customer_ids) != 1:
        raise ValueError('请选择同一客户的返件记录')
    if not TEMPLATE_PATH.is_file():
        raise RuntimeError(f'售后维修返件单模板不存在：{TEMPLATE_PATH}')

    customer = rows[0].service.customer if rows[0].service else None
    customer_name = customer.company_name if customer else ''
    items = group_repair_items(rows)

    with tempfile.TemporaryDirectory(prefix='cono-return-product-') as tmp:
        profile_dir = os.path.join(tmp, 'lo-profile')
        os.makedirs(profile_dir, exist_ok=True)
        xlsx_path = os.path.join(tmp, 'return-product.xlsx')
        workbook = load_workbook(TEMPLATE_PATH)
        try:
            _fill_workbook(workbook.active, customer_name, items)
            workbook.save(xlsx_path)
        finally:
            workbook.close()
        pdf_path = _convert_to_pdf(xlsx_path, tmp, profile_dir)
        content = Path(pdf_path).read_bytes()

    stamp = timezone.localtime().strftime('%Y%m%d%H%M')
    filename = f'{stamp}{safe_component(customer_name or f"客户{customer.id}")}.pdf'
    return filename, content
