from django.test import SimpleTestCase

from api.core.excel_safety import excel_safe_value, safe_excel_frame


class ExcelSafetyTests(SimpleTestCase):
    def test_formula_prefixes_are_escaped(self):
        for value in ('=1+1', '+1', '-1', '@SUM(A1)', '\t=1', '\r=1'):
            self.assertEqual(excel_safe_value(value), "'" + value)

    def test_normal_text_and_numbers_are_unchanged(self):
        self.assertEqual(excel_safe_value('正常文本'), '正常文本')
        self.assertEqual(excel_safe_value('CN2026WX001'), 'CN2026WX001')
        self.assertEqual(excel_safe_value(12.5), 12.5)
        self.assertIsNone(excel_safe_value(None))

    def test_frame_sanitizes_every_string_column(self):
        import pandas as pd

        frame = pd.DataFrame([
            {'name': '=cmd', 'amount': 12.5, 'note': None},
            {'name': '正常', 'amount': 3, 'note': '+1'},
        ])
        result = safe_excel_frame(frame)
        self.assertEqual(result['name'].tolist(), ["'=cmd", '正常'])
        self.assertEqual(result['amount'].tolist(), [12.5, 3])
        note = result['note'].tolist()
        # pandas 3 会把 None 规范成 NaN；两者导出到 Excel 都是空单元格。
        self.assertTrue(note[0] is None or pd.isna(note[0]))
        self.assertEqual(note[1], "'+1")
