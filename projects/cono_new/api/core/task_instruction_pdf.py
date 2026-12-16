"""生产任务单技术说明 PDF：填充附件生产任务单模板并保存到项目资料。"""
import logging
import math
import os
import shutil
import tempfile
from copy import copy
from dataclasses import dataclass

from django.utils import timezone
from django.utils.dateparse import parse_date
from openpyxl import load_workbook
from openpyxl.styles import Alignment

from api.core import models
from api.core.excel_pdf import convert_to_pdf as _convert_to_pdf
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

TEMPLATE_PATH = template_path('task', '附件生产任务单.xlsx')
FOLDER = '生产任务单技术说明'
DATA_START = 7
BASE_DATA_ROWS = 6
BASE_TOTAL_ROW = 13
CONFIG_ROW = 15
PARAM_ROW = 16
REMARK_ROW = 17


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


def _format_decimal(value):
    if value is None:
        return ''
    return ('{:f}'.format(value)).rstrip('0').rstrip('.')


def _plans_for(contract):
    return list(models.Plan.objects.filter(
        contract=contract, is_delete=False,
    ).select_related('product', 'productcategory').order_by('id'))


def _cable_rows(parameter):
    if parameter is None:
        return []
    set_count = parameter.cable_set_count or 1
    rows = []
    for cable in parameter.cables.filter(is_delete=False).order_by('id'):
        spec_parts = []
        if (cable.specification or '').strip():
            spec_parts.append(cable.specification.strip())
        length = _format_decimal(cable.length)
        if length:
            spec_parts.append(f'{length}米')
        remark_parts = []
        if (cable.remark or '').strip():
            remark_parts.append(cable.remark.strip())
        if set_count > 1:
            remark_parts.append(f'单套{cable.count}根×{set_count}套')
        rows.append({
            'name': cable.get_cable_type_display(),
            'specification': ' '.join(spec_parts),
            'quantity': (cable.count or 0) * set_count,
            'unit': '根',
            'remark': '；'.join(remark_parts),
        })
    return rows


def _config_text(plans):
    model_codes = []
    for plan in plans:
        model_code = plan.product.model if plan.product_id else ''
        if model_code and model_code not in model_codes:
            model_codes.append(model_code)
    if not model_codes:
        return '配置信息：无'

    lines = []
    for model_code in model_codes:
        info = power_model_info(model_code)
        parts = []
        for label, key in (
                ('额定功率', 'rated_power'),
                ('拓扑结构', 'topology'),
                ('控制方式', 'control_mode'),
                ('最高工作频率/最大电流', 'output_value'),
                ('调功方式', 'regulation_mode'),
                ('应用行业', 'industry')):
            value = (info.get(key) or '').strip()
            if value:
                parts.append(f'{label}：{value}')
        attachment = ' · '.join(part for part in (
            info.get('attachment_code') or '',
            info.get('attachment_name') or '',
        ) if part)
        if attachment:
            parts.append(f'附件编码：{attachment}')
        lines.append(f'{model_code}：' + ('；'.join(parts) if parts else '无配置信息'))
    return '配置信息：\n' + '\n'.join(lines)


def _parameter_text(parameter):
    if parameter is None:
        return '项目参数：未配置'
    air = parameter.get_air_condition_direction_display()
    water = parameter.get_water_port_direction_display()
    parts = [
        ('柜体颜色', parameter.get_cabinet_color_display() or '未配置'),
        ('空调安装方向', f'{air}（面向柜体）' if air else '未配置'),
        ('进出水口方向', f'{water}（面向柜体）' if water else '未配置'),
        ('显示方式', parameter.get_display_mode_display() or '未配置'),
        ('显示设备', parameter.get_display_device_display() or '未配置'),
        ('线缆配置总套数', f'{parameter.cable_set_count or 1}套'),
    ]
    return '项目参数：' + '；'.join(
        f'{label}：{value}' for label, value in parts)


def _remark_text(plans):
    remarks = []
    for plan in plans:
        text = (plan.configuration or '').strip()
        if text and text not in remarks:
            remarks.append(text)
    return '备注：' + ('\n'.join(remarks) if remarks else '无')


def _header_values(contract, task, plans):
    plan = task.contract if task is not None else (plans[0] if plans else None)
    date = getattr(task, 'date', None)
    if date is None and plan is not None:
        date = plan.effective_date
    if date is None:
        date = timezone.localdate()

    delivery = getattr(plan, 'delivery_date', None) if plan is not None else None
    if delivery is None:
        dates = [row.delivery_date for row in plans if row.delivery_date]
        delivery = min(dates) if dates else ''

    if isinstance(date, str):
        date = parse_date(date) or date
    if isinstance(delivery, str):
        delivery = parse_date(delivery) or delivery
    contract_number = contract.contract_number or (
        plan.plan_number if plan is not None else '')
    return date, delivery, contract_number


def _copy_cell_style(source, target):
    if source.has_style:
        target._style = copy(source._style)
    target.number_format = source.number_format
    target.font = copy(source.font)
    target.border = copy(source.border)
    target.fill = copy(source.fill)
    target.alignment = copy(source.alignment)
    target.protection = copy(source.protection)


def _copy_row_style(sheet, source_row, target_row):
    for column in range(1, 7):
        _copy_cell_style(
            sheet.cell(source_row, column),
            sheet.cell(target_row, column))
    source_height = sheet.row_dimensions[source_row].height
    sheet.row_dimensions[target_row].height = source_height or 20


def _prepare_rows(sheet, cable_count):
    # 模板把 F7:F12 合并成一个备注格；这里按行输出线缆备注，先拆开并复制边框。
    remark_range = f'F{DATA_START}:F{DATA_START + BASE_DATA_ROWS - 1}'
    if remark_range in {str(item) for item in sheet.merged_cells.ranges}:
        sheet.unmerge_cells(remark_range)
        for row in range(DATA_START + 1, DATA_START + BASE_DATA_ROWS):
            _copy_cell_style(
                sheet.cell(DATA_START, 6), sheet.cell(row, 6))

    extra = max(0, cable_count - BASE_DATA_ROWS)
    if extra:
        merges = [
            (item.min_col, item.min_row, item.max_col, item.max_row)
            for item in sheet.merged_cells.ranges
        ]
        for item in list(sheet.merged_cells.ranges):
            sheet.unmerge_cells(str(item))
        sheet.insert_rows(BASE_TOTAL_ROW, extra)
        for row in range(BASE_TOTAL_ROW, BASE_TOTAL_ROW + extra):
            _copy_row_style(sheet, BASE_TOTAL_ROW - 1, row)
        for min_col, min_row, max_col, max_row in merges:
            offset = extra if min_row >= BASE_TOTAL_ROW else 0
            sheet.merge_cells(
                start_row=min_row + offset, start_column=min_col,
                end_row=max_row + offset, end_column=max_col)

    total_row = BASE_TOTAL_ROW + extra
    last_data_row = DATA_START + max(BASE_DATA_ROWS, cable_count) - 1
    for row in range(DATA_START, last_data_row + 1):
        for column in range(1, 7):
            cell = sheet.cell(row=row, column=column)
            cell.value = None
            cell.alignment = Alignment(
                horizontal='center' if column in (1, 4, 5) else 'left',
                vertical='center', wrap_text=column in (3, 6))
        sheet.row_dimensions[row].height = 20
    return total_row


def _set_wrapped_height(sheet, row, text, width=70):
    lines = 0
    for line in str(text).splitlines() or ['']:
        lines += max(1, math.ceil(len(line) / width))
    sheet.row_dimensions[row].height = min(140, max(20, 15 * lines))


def _fill_workbook(contract, task, destination, plans=None, parameter=None):
    if not TEMPLATE_PATH.is_file():
        raise RuntimeError(f'生产任务单模板不存在：{TEMPLATE_PATH}')

    plans = plans if plans is not None else _plans_for(contract)
    parameter = parameter if parameter is not None else get_contract_parameter(contract)
    cables = _cable_rows(parameter)
    date, delivery, contract_number = _header_values(contract, task, plans)

    workbook = load_workbook(TEMPLATE_PATH)
    sheet = workbook.active
    total_row = _prepare_rows(sheet, len(cables))

    sheet['E4'] = date
    sheet['E4'].number_format = 'yyyy-mm-dd'
    sheet['B5'] = contract_number
    sheet['E5'] = delivery
    sheet['E5'].number_format = 'yyyy-mm-dd'

    for index, row in enumerate(cables):
        excel_row = DATA_START + index
        sheet.cell(excel_row, 1).value = index + 1
        sheet.cell(excel_row, 2).value = row['name']
        sheet.cell(excel_row, 3).value = row['specification']
        sheet.cell(excel_row, 4).value = row['quantity']
        sheet.cell(excel_row, 5).value = row['unit']
        sheet.cell(excel_row, 6).value = row['remark']
        if len(row['specification']) > 20 or len(row['remark']) > 20:
            _set_wrapped_height(
                sheet, excel_row,
                f"{row['specification']}\n{row['remark']}", width=18)

    sheet.cell(total_row, 1).value = '合计'
    sheet.cell(total_row, 4).value = f'=SUM(D{DATA_START}:D{total_row - 1})'
    sheet.cell(total_row, 5).value = '根'
    sheet.row_dimensions[total_row].height = 20

    extra = total_row - BASE_TOTAL_ROW
    config_row = CONFIG_ROW + extra
    param_row = PARAM_ROW + extra
    remark_row = REMARK_ROW + extra
    signature_row = 14 + extra

    sheet.merge_cells(
        start_row=config_row, start_column=1,
        end_row=config_row, end_column=6)
    config_text = _config_text(plans)
    parameter_text = _parameter_text(parameter)
    remark_text = _remark_text(plans)
    for row, text in (
            (config_row, config_text),
            (param_row, parameter_text),
            (remark_row, remark_text)):
        cell = sheet.cell(row, 1)
        cell.value = text
        cell.alignment = Alignment(
            horizontal='left', vertical='top', wrap_text=True)
        _set_wrapped_height(sheet, row, text)

    operator = ''
    if task is not None and task.production_man_id:
        operator = task.production_man.username
    sheet.cell(signature_row, 3).value = f'制单人：{operator}' if operator else '制单人：'
    sheet.row_dimensions[signature_row].height = 20

    sheet.print_area = f'A1:F{remark_row}'
    sheet.page_setup.orientation = 'portrait'
    sheet.page_setup.paperSize = 9
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    if sheet.sheet_properties.pageSetUpPr is not None:
        sheet.sheet_properties.pageSetUpPr.fitToPage = True

    workbook.save(destination)
    workbook.close()


def _target(contract):
    base = contract_base(contract)
    number = safe_component(contract.contract_number or f'合同{contract.id}')
    relative = f'{base}/{FOLDER}/生产任务单技术说明-{number}.pdf'
    return relative, safe_join(relative)


def generate_contract_task_instruction_pdf(contract, task=None, user=None):
    """生成合同级生产任务单技术说明；失败返回错误，不抛给接口。"""
    if contract is None:
        return PdfResult(error='项目未关联合同，未生成生产任务单技术说明')
    if not root():
        return PdfResult(error='未配置项目资料目录，未生成生产任务单技术说明')

    try:
        plans = _plans_for(contract)
        parameter = get_contract_parameter(contract)
        ensure_contract_folder(contract, user)
        relative_path, absolute_path = _target(contract)
        filename = os.path.basename(absolute_path)
        target_dir = os.path.dirname(absolute_path)
        os.makedirs(target_dir, exist_ok=True)
        apply_shared_permissions(target_dir, is_dir=True)

        with tempfile.TemporaryDirectory(prefix='cono-task-instruction-') as tmp:
            profile_dir = os.path.join(tmp, 'lo-profile')
            os.makedirs(profile_dir, exist_ok=True)
            xlsx_path = os.path.join(tmp, 'task-instruction.xlsx')
            _fill_workbook(
                contract, task, xlsx_path, plans=plans, parameter=parameter)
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
