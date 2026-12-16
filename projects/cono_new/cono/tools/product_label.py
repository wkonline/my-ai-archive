"""产品铭牌参数辅助：从型号代码识别输出频率。"""
import re

# 型号中的 PD20 / SD20 / MD20 段表示 20kHz，PD50 表示 50kHz，PD10 表示 10kHz。
MODEL_FREQUENCY_RE = re.compile(r'(?:PD|SD|MD)(\d{2})')


def frequency_from_model_code(model_code):
    """返回型号代码中表示输出频率的两位数字；识别不到时返回空字符串。"""
    match = MODEL_FREQUENCY_RE.search(str(model_code or ''))
    if match is None:
        return ''
    return str(int(match.group(1)))


def sync_product_label_frequencies(label_model):
    """按产品型号修正铭牌库的电源频率，返回更新条数。"""
    updated = 0
    for label in label_model.objects.select_related('product').all():
        model_code = (
            getattr(label.product, 'model', '') if label.product_id else '')
        frequency = frequency_from_model_code(model_code)
        if frequency and label.frequency != frequency:
            label.frequency = frequency
            label.save(update_fields=['frequency'])
            updated += 1
    return updated
