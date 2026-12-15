"""项目铭牌 PDF：填充 Excel 模板、转 PDF，并按合同合并多产品页。"""
import logging
import math
import os
import shutil
import subprocess
import tempfile
from copy import copy
from dataclasses import dataclass
from pathlib import Path

from openpyxl import load_workbook

from api.core import models
from api.core.project_files import (
    PACKING_FOLDER,
    apply_shared_permissions,
    contract_base,
    ensure_contract_folder,
    index_generated_file,
    root,
    safe_component,
    safe_join,
)
from api.core.template_files import template_path

logger = logging.getLogger(__name__)

TEMPLATE_PATH = template_path('nameplate', 'nameplate_template.xlsx')
LABEL_FIELDS = (
    ('power', 'D11'),
    ('frequency', 'D12'),
    ('sup_capacity', 'D13'),
    ('sup_voltage', 'D14'),
    ('sup_frequency', 'D15'),
    ('sup_current', 'D16'),
    ('max_in_temp', 'D17'),
    ('max_pressure', 'D18'),
    ('min_flow', 'D19'),
    ('min_pressure', 'D20'),
)
CONTENT_CELL = 'H8'


@dataclass
class PdfResult:
    generated: bool = False
    filename: str = ''
    relative_path: str = ''
    pages: int = 0
    error: str = ''
    removed: bool = False

    def as_dict(self):
        return {
            'generated': self.generated,
            'filename': self.filename,
            'relative_path': self.relative_path,
            'pages': self.pages,
            'error': self.error,
            'removed': self.removed,
        }


def _label_for(plan):
    if not plan or not plan.product_id:
        return None
    return models.ProductLabel.objects.filter(
        product_id=plan.product_id, is_delete=False).order_by('-id').first()


def _customer_name(nameplate):
    contract = nameplate.plan.contract if nameplate.plan_id else None
    if contract and contract.customer_id:
        return contract.customer.company_name or ''
    return ''


def _fill_workbook(nameplate, label, destination):
    if not TEMPLATE_PATH.is_file():
        raise RuntimeError(f'铭牌模板不存在：{TEMPLATE_PATH}')
    workbook = load_workbook(TEMPLATE_PATH)
    sheet = workbook.active
    plan = nameplate.plan
    customer_name = _customer_name(nameplate)

    sheet['A6'] = f'客户名称：{customer_name}' if customer_name else '客户名称：'
    sheet['E6'] = f'编号：{plan.plan_number or ""}'
    sheet['D8'] = nameplate.order_number or ''
    sheet['D8'].number_format = '@'
    sheet['D9'] = plan.product.model if plan.product_id else ''
    sheet['D10'] = (
        nameplate.factory_date.strftime('%Y.%m')
        if nameplate.factory_date else '')
    sheet['D10'].number_format = '@'

    for field_name, cell in LABEL_FIELDS:
        value = getattr(label, field_name, '') if label else ''
        sheet[cell] = '' if value is None else str(value)

    content = (nameplate.content or '').strip()
    sheet[CONTENT_CELL] = content
    if content:
        alignment = copy(sheet[CONTENT_CELL].alignment)
        alignment.wrap_text = True
        alignment.vertical = 'center'
        alignment.horizontal = 'left'
        sheet[CONTENT_CELL].alignment = alignment
        lines = sum(
            max(1, math.ceil(len(line) / 14))
            for line in content.splitlines() or [''])
        sheet.row_dimensions[8].height = max(20, min(90, 15 * lines))

    sheet.print_area = 'A1:I20'
    sheet.page_setup.orientation = 'portrait'
    sheet.page_setup.paperSize = 9
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 1
    if sheet.sheet_properties.pageSetUpPr is not None:
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
    workbook.save(destination)
    workbook.close()


def _soffice_binary():
    configured = os.environ.get('LIBREOFFICE_BIN')
    if configured:
        return configured
    for name in ('soffice', 'libreoffice'):
        path = shutil.which(name)
        if path:
            return path
    raise RuntimeError(
        '未安装 LibreOffice（soffice），无法把铭牌 Excel 转成 PDF')


def _convert_to_pdf(xlsx_path, output_dir, profile_dir):
    binary = _soffice_binary()
    command = [
        binary,
        '--headless',
        '--norestore',
        '--invisible',
        '--nodefault',
        '--nolockcheck',
        f'-env:UserInstallation=file://{profile_dir}',
        '--convert-to', 'pdf',
        '--outdir', output_dir,
        str(xlsx_path),
    ]
    env = os.environ.copy()
    env.setdefault('HOME', profile_dir)
    program_dir = os.path.dirname(os.path.realpath(binary))
    if program_dir:
        existing = env.get('LD_LIBRARY_PATH', '')
        env['LD_LIBRARY_PATH'] = (
            f'{program_dir}:{existing}' if existing else program_dir)
    try:
        completed = subprocess.run(
            command, check=True, capture_output=True, text=True,
            timeout=120, env=env)
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or '').strip()
        raise RuntimeError(f'LibreOffice 转换失败：{detail or exc}') from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError('LibreOffice 转换超时') from exc

    output = Path(output_dir) / f'{Path(xlsx_path).stem}.pdf'
    if not output.is_file() or output.stat().st_size == 0:
        detail = (completed.stderr or completed.stdout or '').strip()
        raise RuntimeError(f'LibreOffice 未生成 PDF：{detail}')
    return output


def _merge_pdfs(pdf_paths, destination):
    try:
        from pypdf import PdfReader, PdfWriter
    except ImportError as exc:
        raise RuntimeError('未安装 pypdf，无法合并多产品铭牌 PDF') from exc
    writer = PdfWriter()
    for path in pdf_paths:
        reader = PdfReader(str(path))
        for page in reader.pages:
            writer.add_page(page)
    with open(destination, 'wb') as handle:
        writer.write(handle)


def _target(contract):
    base = contract_base(contract)
    number = safe_component(contract.contract_number or f'合同{contract.id}')
    relative = f'{base}/{PACKING_FOLDER}/铭牌-{number}.pdf'
    return relative, safe_join(relative)


def _remove_target(relative_path, absolute_path):
    if os.path.isfile(absolute_path):
        os.remove(absolute_path)
    models.ProjectDocument.objects.filter(
        relative_path=relative_path).update(is_delete=True, missing=True)


def generate_contract_nameplate_pdf(contract, user=None):
    """生成某合同下所有项目铭牌的多页 PDF；失败返回错误，不抛给接口。"""
    if contract is None:
        return PdfResult(error='项目未关联合同，未生成 PDF')
    if not root():
        return PdfResult(error='未配置项目资料目录，未生成 PDF')

    try:
        nameplates = list(
            models.ProjectNameplate.objects.filter(
                plan__contract=contract, plan__is_delete=False, is_delete=False,
            ).select_related(
                'plan', 'plan__product', 'plan__productcategory',
                'plan__contract', 'plan__contract__customer',
            ).order_by('plan_id', 'id'))

        ensure_contract_folder(contract, user)
        relative_path, absolute_path = _target(contract)
        filename = os.path.basename(absolute_path)
        if not nameplates:
            _remove_target(relative_path, absolute_path)
            return PdfResult(filename=filename, relative_path=relative_path,
                             removed=True)

        target_dir = os.path.dirname(absolute_path)
        os.makedirs(target_dir, exist_ok=True)
        apply_shared_permissions(target_dir, is_dir=True)
        with tempfile.TemporaryDirectory(prefix='cono-nameplate-') as tmp:
            profile_dir = os.path.join(tmp, 'lo-profile')
            os.makedirs(profile_dir, exist_ok=True)
            pdf_pages = []
            for index, nameplate in enumerate(nameplates, start=1):
                stem = f'nameplate-{index}'
                xlsx_path = os.path.join(tmp, f'{stem}.xlsx')
                _fill_workbook(nameplate, _label_for(nameplate.plan), xlsx_path)
                pdf_pages.append(
                    _convert_to_pdf(xlsx_path, tmp, profile_dir))

            combined = os.path.join(tmp, 'combined.pdf')
            if len(pdf_pages) == 1:
                shutil.copyfile(pdf_pages[0], combined)
            else:
                _merge_pdfs(pdf_pages, combined)

            handle, temporary_target = tempfile.mkstemp(
                prefix='.nameplate-', suffix='.pdf', dir=target_dir)
            os.close(handle)
            try:
                shutil.copyfile(combined, temporary_target)
                apply_shared_permissions(temporary_target)
                os.replace(temporary_target, absolute_path)
            finally:
                if os.path.exists(temporary_target):
                    os.remove(temporary_target)

        index_generated_file(contract, relative_path, user)
        return PdfResult(
            generated=True, filename=filename, relative_path=relative_path,
            pages=len(pdf_pages))
    except Exception as exc:
        logger.exception('生成项目铭牌 PDF 失败：contract=%s', contract.id)
        return PdfResult(error=str(exc)[:500])
