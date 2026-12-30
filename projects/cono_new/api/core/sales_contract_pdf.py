"""产品报价转销售合同：填充 Word 售后合同模板并转成 PDF。"""
import os
import tempfile
from copy import deepcopy
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.utils import timezone
from docx import Document

from api.core.excel_pdf import convert_to_pdf as _convert_to_pdf
from api.core.pdf_fonts import apply_simsun_font_to_document
from api.core.project_files import safe_component
from api.core.template_files import template_path

TEMPLATE_PATH = template_path('contract', '售后合同.docx')

MANAGER_CODES = {
    '王传智': 'W',
    '郑朋辉': 'Z',
    '董晓波': 'B',
}

CHINESE_DIGITS = '零壹贰叁肆伍陆柒捌玖'
SMALL_UNITS = ('', '拾', '佰', '仟')
BIG_UNITS = ('', '万', '亿', '万亿')


def sales_manager_code(customer):
    name = (getattr(getattr(customer, 'saler', None), 'username', '') or '').strip()
    code = MANAGER_CODES.get(name)
    if code:
        return code
    for manager, manager_code in MANAGER_CODES.items():
        if manager in name:
            return manager_code
    raise ValueError(
        '客户业务员不是王传智、郑朋辉或董晓波，无法生成合同编号')


def build_contract_number(customer, now=None):
    now = now or timezone.localtime()
    return 'CN{}{}{}'.format(
        now.strftime('%Y'), sales_manager_code(customer), now.strftime('%m%d'))


def _section_to_chinese(value):
    text = ''
    zero = False
    for position in range(3, -1, -1):
        digit = (value // (10 ** position)) % 10
        if digit:
            if zero and text:
                text += '零'
            text += CHINESE_DIGITS[digit] + SMALL_UNITS[position]
            zero = False
        elif text:
            zero = True
    return text


def amount_to_chinese_upper(value):
    try:
        amount = Decimal(str(value or 0)).quantize(Decimal('0.01'))
    except (InvalidOperation, TypeError, ValueError):
        amount = Decimal('0.00')
    if amount < 0:
        raise ValueError('合同金额不能为负数')
    integer = int(amount)
    fraction = int((amount - integer) * 100)
    if integer == 0:
        integer_text = '零'
    else:
        groups = []
        number = integer
        while number:
            groups.append(number % 10000)
            number //= 10000
        parts = []
        for index in range(len(groups) - 1, -1, -1):
            group = groups[index]
            if group == 0:
                continue
            group_text = _section_to_chinese(group)
            if parts and group < 1000:
                parts.append('零')
            parts.append(group_text + BIG_UNITS[index])
        integer_text = ''.join(parts)
    if fraction == 0:
        return integer_text + '元整'
    jiao, fen = divmod(fraction, 10)
    text = integer_text + '元'
    if jiao:
        text += CHINESE_DIGITS[jiao] + '角'
    elif fen:
        text += '零'
    if fen:
        text += CHINESE_DIGITS[fen] + '分'
    return text


def _set_text(paragraph, text):
    if paragraph.runs:
        paragraph.runs[0].text = text
        for run in paragraph.runs[1:]:
            run.text = ''
    else:
        paragraph.add_run(text)


def _set_cell_text(cell, text):
    paragraph = cell.paragraphs[0]
    _set_text(paragraph, text)
    for extra in cell.paragraphs[1:]:
        _set_text(extra, '')


def _resize_table(table, count):
    data_start = 1
    existing = len(table.rows) - 2
    if count > existing:
        source = table.rows[data_start]._tr
        for _ in range(count - existing):
            table.rows[-1]._tr.addprevious(deepcopy(source))
    elif count < existing:
        for _ in range(existing - count):
            row = table.rows[data_start]._tr
            row.getparent().remove(row)


def _money(value):
    return '{:.2f}'.format(Decimal(str(value or 0)))


def _item_remark(item):
    service = item.get_service_type_display()
    remark = (item.remark or '').strip()
    if item.service_type == 'repair':
        return '{}；{}'.format(service, remark) if remark else service
    return remark


def _item_unit(item):
    return item.product.unit if item.product_id else ''


def _fill_items(table, items):
    _resize_table(table, len(items))
    total = Decimal('0.00')
    for index, item in enumerate(items, start=1):
        row = table.rows[index]
        _set_cell_text(row.cells[0], str(index))
        _set_cell_text(
            row.cells[1], item.productcategory.name if item.productcategory_id else '')
        _set_cell_text(row.cells[2], item.product.model if item.product_id else '')
        _set_cell_text(row.cells[3], _item_unit(item))
        _set_cell_text(row.cells[4], str(item.quantity))
        _set_cell_text(row.cells[5], _money(item.unit_price))
        _set_cell_text(row.cells[6], _money(item.amount))
        _set_cell_text(row.cells[7], _item_remark(item))
        total += item.amount or Decimal('0.00')

    total_row = table.rows[len(items) + 1]
    _set_cell_text(
        total_row.cells[0], '计人民币金额(大写)' + amount_to_chinese_upper(total))
    _set_cell_text(total_row.cells[6], ' ￥:' + _money(total))
    # 合计行右侧可能是合并单元格，python-docx 会暴露同一个底层单元格。
    _set_cell_text(total_row.cells[7], ' ￥:' + _money(total))
    return total


def _fill_customer_table(table, customer):
    cell = table.rows[0].cells[1]
    contact_name = customer.primary_contact_name or ''
    contact_phone = customer.primary_contact_phone or customer.phone or ''
    values = [
        '需      方',
        '单位名称（章）：' + (customer.company_name or ''),
        '地址：' + (customer.address or ''),
        '法定代表人：',
        '委托代理人：' + contact_name,
        '电话：' + contact_phone,
        '开户银行：' + (customer.bank_name or ''),
        '帐号：' + (customer.bank_account or ''),
        '税号：' + (customer.tax_number or ''),
        '邮政编码：',
    ]
    for index, value in enumerate(values):
        if index < len(cell.paragraphs):
            _set_text(cell.paragraphs[index], value)


def _remove_blank_body_paragraphs(document):
    paragraphs = document.paragraphs
    for index in range(len(paragraphs) - 2, 0, -1):
        paragraph = paragraphs[index]
        if paragraph.text.strip():
            continue
        if paragraphs[index - 1].text.strip() and paragraphs[index + 1].text.strip():
            paragraph._element.getparent().remove(paragraph._element)


def _fill_document(document, quotation, items, now):
    customer = quotation.customer
    customer_name = customer.company_name or ''
    contract_number = build_contract_number(customer, now)
    sign_date = '{} 年{:02d}月{:02d}日'.format(
        now.year, now.month, now.day)

    _set_text(
        document.paragraphs[1],
        '供方：洛阳科诺工业设备有限公司                                          合同编号：' +
        contract_number)
    _set_text(document.paragraphs[2], '需方：{}'.format(customer_name))
    _set_text(
        document.paragraphs[4],
        '一．服务名称型号单位数量及金额                                     签定时间：{}'.format(
            sign_date))
    _fill_items(document.tables[0], items)
    _fill_customer_table(document.tables[1], customer)
    _remove_blank_body_paragraphs(document)
    return contract_number


def generate_sales_contract_pdf(quotation, now=None):
    """返回 (pdf 文件名, pdf 字节)；模板或 LibreOffice 缺失时抛 RuntimeError。"""
    items = [
        item for item in quotation.items.select_related(
            'productcategory', 'product').all()
        if not item.is_delete
    ]
    if not items:
        raise ValueError('报价单没有产品明细')
    if not TEMPLATE_PATH.is_file():
        raise RuntimeError('销售合同模板不存在：{}'.format(TEMPLATE_PATH))

    now = now or timezone.localtime()
    with tempfile.TemporaryDirectory(prefix='cono-sales-contract-') as tmp:
        profile_dir = os.path.join(tmp, 'lo-profile')
        os.makedirs(profile_dir, exist_ok=True)
        docx_path = os.path.join(tmp, 'sales-contract.docx')
        document = Document(TEMPLATE_PATH)
        _fill_document(document, quotation, items, now)
        apply_simsun_font_to_document(document)
        document.save(docx_path)
        pdf_path = _convert_to_pdf(docx_path, tmp, profile_dir)
        content = Path(pdf_path).read_bytes()

    customer_name = quotation.customer.company_name if quotation.customer else ''
    filename = '{}{}.pdf'.format(
        now.strftime('%Y%m%d%H%M'),
        safe_component(customer_name or '客户{}'.format(quotation.customer_id)))
    return filename, content
