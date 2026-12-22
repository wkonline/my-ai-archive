"""装箱清单 PDF；附件生产任务单由派任务单触发。"""
import datetime
import logging
import os
import shutil
import tempfile
from copy import copy
from dataclasses import dataclass

from openpyxl import load_workbook
from openpyxl.cell.cell import MergedCell

from api.core import models
from api.core.excel_pdf import convert_to_pdf as _convert_to_pdf
from api.core.pdf_fonts import apply_simsun_font_to_workbook
from api.core.plan_parameters import get_contract_parameter
from api.core.project_files import (
    PACKING_FOLDER,
    apply_shared_permissions,
    contract_base,
    ensure_contract_folder,
    index_generated_file,
    project_order_number,
    root,
    safe_component,
    safe_join,
)
from api.core.template_files import template_path

logger = logging.getLogger(__name__)

ACCESSORY_TEMPLATE = template_path('packing', '附件装箱清单.xlsx')
POWER_TEMPLATE = template_path('packing', '电源装箱清单.xlsx')
ACCESSORY_TASK_TEMPLATE = template_path('task', '附件生产任务单.xlsx')
TASK_FOLDER = '生产任务单技术说明'

DATA_START_ROW = 7
TEMPLATE_DATA_ROWS = 6
TOTAL_ROW = 13


@dataclass
class PdfResult:
    generated: bool = False
    filename: str = ''
    relative_path: str = ''
    error: str = ''

    def as_dict(self):
        return {
            'generated': self.generated,
            'filename': self.filename,
            'relative_path': self.relative_path,
            'error': self.error,
        }


def _cables(contract):
    parameter = get_contract_parameter(contract)
    if parameter is None:
        return []
    return list(parameter.cables.filter(is_delete=False).order_by('id'))


def _number(contract, plan=None):
    value = contract.contract_number or (
        plan.plan_number if plan is not None else '')
    return safe_component(value or f'合同{contract.id}')


def _copy_row_style(worksheet, source_row, target_row):
    for column in range(1, 7):
        source = worksheet.cell(row=source_row, column=column)
        target = worksheet.cell(row=target_row, column=column)
        if source.has_style:
            target._style = copy(source._style)
    height = worksheet.row_dimensions[source_row].height
    if height:
        worksheet.row_dimensions[target_row].height = height


def _unmerge_from(worksheet, start_row):
    for cell_range in list(worksheet.merged_cells.ranges):
        if cell_range.min_row >= start_row:
            worksheet.unmerge_cells(str(cell_range))


def _merge_footer(worksheet, total_row):
    signature_row = total_row + 1
    footer_row = total_row + 3
    date_row = total_row + 4
    worksheet.merge_cells(
        start_row=total_row, start_column=1, end_row=total_row, end_column=3)
    worksheet.merge_cells(
        start_row=signature_row, start_column=1,
        end_row=signature_row, end_column=2)
    worksheet.merge_cells(
        start_row=signature_row, start_column=5,
        end_row=signature_row, end_column=6)
    worksheet.merge_cells(
        start_row=footer_row, start_column=1,
        end_row=footer_row, end_column=6)
    worksheet.merge_cells(
        start_row=date_row, start_column=1,
        end_row=date_row, end_column=6)
    return signature_row, date_row


def _setup_page(worksheet, last_row):
    worksheet.print_area = f'A1:F{last_row}'
    worksheet.page_setup.orientation = 'portrait'
    worksheet.page_setup.paperSize = 9
    worksheet.page_setup.fitToWidth = 1
    worksheet.page_setup.fitToHeight = 1
    if worksheet.sheet_properties.pageSetUpPr is not None:
        worksheet.sheet_properties.pageSetUpPr.fitToPage = True


def _fill_cable_table(worksheet, contract, plan, cables, user, task=False):
    worksheet['D6'] = '数量'
    worksheet['E6'] = '单位'
    worksheet['B5'] = contract.contract_number or (
        plan.plan_number if plan is not None else '')
    today = datetime.date.today()
    if task:
        worksheet['E4'] = '日期：'
        worksheet['F4'] = today
        worksheet['F4'].number_format = 'yyyy-mm-dd'
        worksheet['E5'] = '交期：'
        worksheet['F5'] = today + datetime.timedelta(days=2)
        worksheet['F5'].number_format = 'yyyy-mm-dd'
    else:
        if worksheet['E4'].value and '日期' in str(worksheet['E4'].value):
            worksheet['E4'] = None
        worksheet['F4'] = None
        worksheet['E5'] = '日期：'
        worksheet['F5'] = today
        worksheet['F5'].number_format = 'yyyy-mm-dd'

    _unmerge_from(worksheet, DATA_START_ROW)
    extra_rows = max(0, len(cables) - TEMPLATE_DATA_ROWS)
    if extra_rows:
        worksheet.insert_rows(TOTAL_ROW, extra_rows)
        for row in range(TOTAL_ROW, TOTAL_ROW + extra_rows):
            _copy_row_style(worksheet, TOTAL_ROW - 1, row)
    total_row = TOTAL_ROW + extra_rows

    for row in range(DATA_START_ROW, total_row):
        for column in range(1, 7):
            worksheet.cell(row=row, column=column).value = None
    for index, cable in enumerate(cables, start=1):
        row = DATA_START_ROW + index - 1
        specification = (cable.specification or '').strip()
        if cable.length:
            length_text = f'{float(cable.length):g}米'
            specification = (
                f'{specification}（{length_text}）'
                if specification else f'（{length_text}）')
        worksheet.cell(row=row, column=1).value = index
        worksheet.cell(row=row, column=2).value = cable.get_cable_type_display()
        worksheet.cell(row=row, column=3).value = specification
        worksheet.cell(row=row, column=4).value = cable.count
        worksheet.cell(row=row, column=5).value = '根'
        worksheet.cell(row=row, column=6).value = (cable.remark or '').strip()

    # 模板把 F7:F11 合并了，拆开后其余单元格没有边框。
    remark_border = worksheet.cell(
        row=DATA_START_ROW, column=6).border
    for row in range(
            DATA_START_ROW + 1,
            min(total_row, DATA_START_ROW + TEMPLATE_DATA_ROWS)):
        worksheet.cell(row=row, column=6).border = copy(remark_border)

    worksheet.cell(row=total_row, column=1).value = '合计'
    worksheet.cell(row=total_row, column=4).value = (
        f'=SUM(D{DATA_START_ROW}:D{total_row - 1})')
    for column in (2, 3, 5, 6):
        worksheet.cell(row=total_row, column=column).value = None

    signature_row, last_row = _merge_footer(worksheet, total_row)
    if task:
        department = (
            user.department.title if user is not None and user.department_id
            else '')
        worksheet.cell(row=signature_row, column=1).value = (
            f'部门：{department}' if department else '部门：')
        worksheet.cell(row=signature_row, column=3).value = (
            f'制单人：{user.username}' if user is not None else '制单人：')
        worksheet.cell(row=signature_row, column=5).value = '生产部：王国栋'
    else:
        worksheet.cell(row=signature_row, column=1).value = (
            f'制单：{user.username}' if user is not None else '制单：')
        worksheet.cell(row=signature_row, column=3).value = '检验：'
        worksheet.cell(row=signature_row, column=5).value = '仓库：'
    _setup_page(worksheet, last_row)


def _fill_power_sheet(worksheet, contract, plans, order_number=None):
    company_row = 20
    for row in range(14, worksheet.max_row + 1):
        value = worksheet.cell(row=row, column=1).value
        if isinstance(value, str) and value.strip() and all(
                worksheet.cell(row=row, column=column).value is None
                for column in range(2, 7)):
            company_row = row
            break
    company_name = (
        worksheet.cell(row=company_row, column=1).value
        or '洛阳科诺工业设备有限公司')
    worksheet['B5'] = contract.contract_number
    worksheet['F5'] = order_number or project_order_number(contract)
    worksheet['F5'].number_format = '@'

    documents = (
        (8, '电源电气原理图', 1, '套', '纸质'),
        (9, '电源用户手册', 1, '套', '纸质'),
        (10, '电源出厂合格证', 1, '页', '纸质'),
    )
    for row, name, quantity, unit, remark in documents:
        worksheet.cell(row=row, column=1).value = row - 7
        worksheet.cell(row=row, column=2).value = name
        worksheet.cell(row=row, column=4).value = quantity
        worksheet.cell(row=row, column=5).value = unit
        worksheet.cell(row=row, column=6).value = remark

    _unmerge_from(worksheet, 14)
    capacity = company_row - 14
    extra_rows = max(0, len(plans) - capacity)
    if extra_rows:
        worksheet.insert_rows(company_row, extra_rows)
        for row in range(company_row, company_row + extra_rows):
            _copy_row_style(worksheet, company_row - 1, row)
    company_row += extra_rows
    date_row = company_row + 1

    for row in range(14, company_row):
        for column in range(1, 7):
            cell = worksheet.cell(row=row, column=column)
            if not isinstance(cell, MergedCell):
                cell.value = None
            source = worksheet.cell(row=14, column=column)
            cell.border = copy(source.border)
    for index, plan in enumerate(plans, start=1):
        row = 13 + index
        worksheet.cell(row=row, column=1).value = index
        worksheet.cell(row=row, column=2).value = '感应加热电源'
        worksheet.cell(row=row, column=3).value = (
            plan.product.model if plan.product_id else '')
        worksheet.cell(row=row, column=4).value = plan.quantity
        worksheet.cell(row=row, column=5).value = plan.get_unit_display()

    worksheet.merge_cells(
        start_row=company_row, start_column=1,
        end_row=company_row, end_column=6)
    worksheet.merge_cells(
        start_row=date_row, start_column=1,
        end_row=date_row, end_column=6)
    worksheet.cell(row=company_row, column=1).value = company_name
    worksheet.cell(row=date_row, column=1).value = datetime.date.today()
    worksheet.cell(row=date_row, column=1).number_format = 'yyyy-mm-dd'
    _setup_page(worksheet, date_row)


def _write_pdf(contract, template, relative_path, fill, user):
    if not template.is_file():
        return PdfResult(error=f'模板不存在：{template}')
    if not root():
        return PdfResult(error='未配置项目资料目录，未生成 PDF')
    try:
        ensure_contract_folder(contract, user)
        absolute_path = safe_join(relative_path)
        target_dir = os.path.dirname(absolute_path)
        os.makedirs(target_dir, exist_ok=True)
        apply_shared_permissions(target_dir, is_dir=True)

        with tempfile.TemporaryDirectory(prefix='cono-packing-') as tmp:
            profile_dir = os.path.join(tmp, 'lo-profile')
            os.makedirs(profile_dir, exist_ok=True)
            xlsx_path = os.path.join(tmp, 'packing.xlsx')
            workbook = load_workbook(template)
            fill(workbook.active)
            apply_simsun_font_to_workbook(workbook)
            workbook.save(xlsx_path)
            workbook.close()
            pdf_path = _convert_to_pdf(xlsx_path, tmp, profile_dir)

            handle, temporary_target = tempfile.mkstemp(
                prefix='.packing-', suffix='.pdf', dir=target_dir)
            os.close(handle)
            try:
                shutil.copyfile(pdf_path, temporary_target)
                apply_shared_permissions(temporary_target)
                os.replace(temporary_target, absolute_path)
            finally:
                if os.path.exists(temporary_target):
                    os.remove(temporary_target)

        index_generated_file(contract, relative_path, user)
        return PdfResult(
            generated=True,
            filename=os.path.basename(absolute_path),
            relative_path=relative_path)
    except Exception as exc:
        logger.exception('生成装箱清单 PDF 失败：contract=%s', contract.id)
        return PdfResult(error=str(exc)[:500])


def _accessory_cables(contract):
    if contract is None:
        return None, '项目未关联合同'
    if not root():
        return None, '未配置项目资料目录'
    cables = _cables(contract)
    if not cables:
        return None, '请补充附件信息后再重试'
    return cables, ''


def generate_accessory_packing_pdf(contract, plan=None, user=None):
    """生成附件装箱清单。"""
    cables, error = _accessory_cables(contract)
    if error:
        return PdfResult(error=error)
    number = _number(contract, plan)
    return _write_pdf(
        contract, ACCESSORY_TEMPLATE,
        f'{contract_base(contract)}/{PACKING_FOLDER}/'
        f'附件装箱清单-{number}.pdf',
        lambda sheet: _fill_cable_table(
            sheet, contract, plan, cables, user, task=False),
        user)


def generate_accessory_task_pdf(contract, plan=None, user=None):
    """生成附件生产任务单。"""
    cables, error = _accessory_cables(contract)
    if error:
        return PdfResult(error=error)
    number = _number(contract, plan)
    return _write_pdf(
        contract, ACCESSORY_TASK_TEMPLATE,
        f'{contract_base(contract)}/{TASK_FOLDER}/'
        f'附件生产任务单-{number}.pdf',
        lambda sheet: _fill_cable_table(
            sheet, contract, plan, cables, user, task=True),
        user)


def generate_power_packing_pdf(
        contract, plan=None, user=None, order_number=None):
    """生成合同下所有产品的电源装箱清单。"""
    if contract is None:
        return PdfResult(error='项目未关联合同，未生成电源装箱清单')
    if not root():
        return PdfResult(error='未配置项目资料目录，未生成电源装箱清单')

    plans = list(models.Plan.objects.filter(
        contract=contract, is_delete=False,
    ).select_related('product').order_by('id'))
    if not plans:
        return PdfResult(error='合同下没有生产计划，未生成电源装箱清单')

    number = _number(contract, plan)
    relative_path = (
        f'{contract_base(contract)}/{PACKING_FOLDER}/'
        f'电源装箱清单-{number}.pdf')
    return _write_pdf(
        contract, POWER_TEMPLATE, relative_path,
        lambda sheet: _fill_power_sheet(
            sheet, contract, plans, order_number), user)
