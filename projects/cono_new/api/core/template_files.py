"""业务模板文件的统一入口。

模板统一放在 api/templates/ 下，按栏目建子目录，避免散落到各视图或 core 包内。
新增栏目时只需加目录，例如 api/templates/contract/xxx.xlsx，然后调用
template_path('contract', 'xxx.xlsx')。
"""
from pathlib import Path

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent / 'templates'


def template_path(*parts):
    return TEMPLATE_ROOT.joinpath(*parts)
