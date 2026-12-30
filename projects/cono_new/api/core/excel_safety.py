"""Excel 导出单元格安全处理。"""

FORMULA_PREFIXES = ('=', '+', '-', '@', '\t', '\r')


def excel_safe_value(value):
    """把会被 Excel 当作公式的文本转成普通文本。

    CSV/Excel 公式注入不依赖宏：单元格以 = + - @ 开头时，打开文件就会执行。
    前缀一个单引号即可让 Excel 按文本显示，单引号本身不会出现在单元格里。
    """
    if isinstance(value, str) and value.startswith(FORMULA_PREFIXES):
        return "'" + value
    return value


def safe_excel_frame(frame):
    """返回逐列清洗后的 DataFrame，数字和日期不受影响。"""
    for column in frame.columns:
        frame[column] = frame[column].map(excel_safe_value)
    return frame
