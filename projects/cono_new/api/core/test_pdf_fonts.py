from django.test import SimpleTestCase
from openpyxl import load_workbook

from api.core.pdf_fonts import SIMSUN_FONT_NAME, apply_simsun_font_to_workbook
from api.core.template_files import template_path

TEMPLATES = (
    template_path('service', '售后维修返件单.xlsx'),
    template_path('quotation', '产品报价单.xlsx'),
    template_path('packing', '附件装箱清单.xlsx'),
    template_path('packing', '电源装箱清单.xlsx'),
    template_path('task', '附件生产任务单.xlsx'),
    template_path('task', '生产任务单技术说明.xlsx'),
    template_path('nameplate', 'nameplate_template.xlsx'),
)


class PdfFontTests(SimpleTestCase):
    def test_all_template_cells_are_set_to_simsun(self):
        for template in TEMPLATES:
            self.assertTrue(template.is_file(), template)
            workbook = load_workbook(template)
            try:
                apply_simsun_font_to_workbook(workbook)
                for worksheet in workbook.worksheets:
                    cells = [
                        cell
                        for row in worksheet.iter_rows()
                        for cell in row
                        if cell.__class__.__name__ != 'MergedCell'
                    ]
                    self.assertEqual(
                        {cell.font.name for cell in cells}, {SIMSUN_FONT_NAME}, template)
                    self.assertEqual(
                        {cell.font.scheme for cell in cells}, {None}, template)
            finally:
                workbook.close()
