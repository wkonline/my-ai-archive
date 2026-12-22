"""生产任务单技术说明 PDF：填充模板并保存到项目资料。"""
import logging
import math
import os
import shutil
import tempfile
from copy import copy
from dataclasses import dataclass

from openpyxl import load_workbook

from api.core import models
from api.core.excel_pdf import convert_to_pdf as _convert_to_pdf
from api.core.pdf_fonts import apply_simsun_font_to_workbook
from api.core.plan_parameters import get_contract_parameter
from api.core.project_files import (
    apply_shared_permissions,
    contract_base,
    ensure_contract_folder,
    index_generated_file,
    root,
    safe_component,
    safe_join,
)
from api.core.template_files import template_path
from cono.tools.power_model import power_model_info

logger = logging.getLogger(__name__)

TEMPLATE_PATH = template_path('task', '生产任务单技术说明.xlsx')
FOLDER = '生产任务单技术说明'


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


def _plans_for(contract):
    return list(models.Plan.objects.filter(
        contract=contract, is_delete=False,
    ).select_related('product', 'productcategory').order_by('id'))


def _plan_for(contract, task, plans):
    if task is not None and task.contract_id:
        return task.contract
    return plans[0] if plans else None


def _display(parameter, field):
    if parameter is None:
        return '未配置'
    getter = getattr(parameter, f'get_{field}_display', None)
    return (getter() if getter else '') or '未配置'


def _industry_text(info):
    industry = (info.get('industry') or '').strip()
    code = (info.get('industry_code') or '').strip()
    if industry and code and code not in industry:
        return f'{industry}（{code}）'
    return industry


def _attachment_text(info):
    return (
        info.get('attachment_name') or info.get('attachment_code') or ''
    ).strip()


def _wrap_cell(cell):
    alignment = copy(cell.alignment)
    alignment.wrap_text = True
    alignment.vertical = 'center'
    cell.alignment = alignment


def _fit_row_height(
        sheet, row, text, width_chars, min_height=20, max_height=120):
    lines = 0
    for line in str(text or '').splitlines() or ['']:
        lines += max(1, math.ceil(len(line) / width_chars))
    sheet.row_dimensions[row].height = min(
        max_height, max(min_height, 15 * lines))


def _fill_workbook(contract, task, destination, plan=None, parameter=None):
    if not TEMPLATE_PATH.is_file():
        raise RuntimeError(f'生产任务单技术说明模板不存在：{TEMPLATE_PATH}')

    plans = _plans_for(contract)
    plan = plan or _plan_for(contract, task, plans)
    if plan is None:
        raise RuntimeError('合同下没有生产计划，无法生成生产任务单技术说明')
    parameter = (
        parameter if parameter is not None
        else get_contract_parameter(contract))
    info = power_model_info(plan.product.model if plan.product_id else '')

    quantity = (
        task.quantity if task is not None and task.quantity is not None
        else plan.quantity)
    contract_number = contract.contract_number or plan.plan_number
    customer_code = f'#{contract.customer_id}' if contract.customer_id else ''
    product_model = plan.product.model if plan.product_id else ''
    remark = (plan.configuration or '').strip()

    workbook = load_workbook(TEMPLATE_PATH)
    sheet = workbook.active
    sheet['B5'] = contract_number
    sheet['E5'] = customer_code
    sheet['G5'] = plan.effective_date
    sheet['G5'].number_format = 'yyyy-mm-dd'
    sheet['B6'] = product_model
    sheet['E6'] = quantity
    sheet['G6'] = plan.delivery_date
    sheet['G6'].number_format = 'yyyy-mm-dd'
    sheet['B7'] = info.get('rated_power') or ''
    sheet['D7'] = info.get('topology') or ''
    sheet['F7'] = info.get('control_mode') or ''
    sheet['H7'] = info.get('output_value') or ''
    sheet['B8'] = info.get('regulation_mode') or ''
    sheet['D8'] = _industry_text(info)
    sheet['B9'] = _attachment_text(info)
    sheet['B10'] = _display(parameter, 'cabinet_color')
    sheet['E10'] = _display(parameter, 'air_condition_direction')
    sheet['H10'] = _display(parameter, 'water_port_direction')
    sheet['B11'] = _display(parameter, 'display_mode')
    sheet['D11'] = _display(parameter, 'display_device')
    sheet['B12'] = remark
    sheet['A15'].number_format = 'yyyy-mm-dd'

    for cell in (sheet['D8'], sheet['B9'], sheet['B12']):
        _wrap_cell(cell)
    _fit_row_height(sheet, 8, sheet['D8'].value, 40, 20, 60)
    _fit_row_height(sheet, 9, sheet['B9'].value, 55, 20, 80)
    _fit_row_height(sheet, 12, sheet['B12'].value, 55, 58, 160)

    sheet.print_area = 'A1:H15'
    sheet.page_setup.orientation = 'portrait'
    sheet.page_setup.paperSize = 9
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 1
    if sheet.sheet_properties.pageSetUpPr is not None:
        sheet.sheet_properties.pageSetUpPr.fitToPage = True

    apply_simsun_font_to_workbook(workbook)
    workbook.save(destination)
    workbook.close()


def _target(contract, plan, plans):
    base = contract_base(contract)
    number = safe_component(contract.contract_number or f'合同{contract.id}')
    suffix = ''
    if len(plans) > 1 and plan is not None and plan.product_id:
        suffix = f'-{safe_component(plan.product.model)}'
    relative = f'{base}/{FOLDER}/生产任务单技术说明-{number}{suffix}.pdf'
    return relative, safe_join(relative)


def _target_paths(contract, plan):
    """返回该计划可能生成过的 PDF 路径（含多产品后缀变化）。"""
    base = contract_base(contract)
    number = safe_component(contract.contract_number or f'合同{contract.id}')
    suffixes = ['']
    if plan is not None and plan.product_id:
        suffixes.append(f'-{safe_component(plan.product.model)}')
    return [
        f'{base}/{FOLDER}/生产任务单技术说明-{number}{suffix}.pdf'
        for suffix in dict.fromkeys(suffixes)
    ]


def delete_contract_task_instruction_pdf(contract, task=None):
    """删除任务单对应的技术说明 PDF，并同步项目资料索引。"""
    if contract is None or not root():
        return False
    try:
        plans = _plans_for(contract)
        plan = _plan_for(contract, task, plans)
        if plan is None:
            return False
        for relative_path in _target_paths(contract, plan):
            absolute_path = safe_join(relative_path)
            if os.path.isfile(absolute_path):
                os.remove(absolute_path)
            models.ProjectDocument.objects.filter(
                relative_path=relative_path, is_delete=False,
            ).update(is_delete=True)
        return True
    except Exception:
        logger.exception(
            '删除生产任务单技术说明失败：contract=%s task=%s',
            contract.id, getattr(task, 'id', None))
        return False


def generate_contract_task_instruction_pdf(contract, task=None, user=None):
    """生成生产任务单技术说明；失败返回错误，不抛给接口。"""
    if contract is None:
        return PdfResult(error='项目未关联合同，未生成生产任务单技术说明')
    if not root():
        return PdfResult(error='未配置项目资料目录，未生成生产任务单技术说明')

    try:
        plans = _plans_for(contract)
        plan = _plan_for(contract, task, plans)
        if plan is None:
            return PdfResult(error='合同下没有生产计划，未生成生产任务单技术说明')
        parameter = get_contract_parameter(contract)
        ensure_contract_folder(contract, user)
        relative_path, absolute_path = _target(contract, plan, plans)
        filename = os.path.basename(absolute_path)
        target_dir = os.path.dirname(absolute_path)
        os.makedirs(target_dir, exist_ok=True)
        apply_shared_permissions(target_dir, is_dir=True)

        with tempfile.TemporaryDirectory(prefix='cono-task-instruction-') as tmp:
            profile_dir = os.path.join(tmp, 'lo-profile')
            os.makedirs(profile_dir, exist_ok=True)
            xlsx_path = os.path.join(tmp, 'task-instruction.xlsx')
            _fill_workbook(
                contract, task, xlsx_path, plan=plan, parameter=parameter)
            pdf_path = _convert_to_pdf(xlsx_path, tmp, profile_dir)

            handle, temporary_target = tempfile.mkstemp(
                prefix='.task-instruction-', suffix='.pdf', dir=target_dir)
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
            generated=True, filename=filename, relative_path=relative_path)
    except Exception as exc:
        logger.exception(
            '生成生产任务单技术说明失败：contract=%s task=%s',
            contract.id, getattr(task, 'id', None))
        return PdfResult(error=str(exc)[:500])
