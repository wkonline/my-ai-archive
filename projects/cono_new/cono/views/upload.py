"""旧版 Excel 导入入口已废弃，统一回到首页。"""
from django.shortcuts import redirect


def upload_excel(request):
    return redirect('/')
