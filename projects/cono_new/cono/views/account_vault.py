from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import render, redirect
from cono import models
from cono.tools.auth_profile import get_session_permissions
from cono.tools.form import AccountVaultModelForm
from cono.tools.pagination import Pagination

PASSWORD_PERMISSION = 'account_vault_password'


def _can_view_password(request):
    permissions = get_session_permissions(request.info_dict_role, request.info_dict_useid)
    return PASSWORD_PERMISSION in permissions


def account_vault_list(request):
    title = "账号密码"
    keyword = (request.GET.get('keyword') or '').strip()
    queryset = models.AccountVault.objects.filter(is_delete=False)
    if keyword:
        queryset = queryset.filter(
            Q(name__icontains=keyword) |
            Q(url__icontains=keyword) |
            Q(account__icontains=keyword) |
            Q(category__icontains=keyword) |
            Q(remark__icontains=keyword)
        )
    queryset = queryset.order_by('-id')
    page_object = Pagination(request, queryset)
    context = {
        "queryset": page_object.page_queryset,
        "page_string": page_object.html(),
        "title": title,
        "keyword": keyword,
        "total_count": queryset.count(),
        "can_view_password": _can_view_password(request),
    }
    return render(request, 'account_vault/account_vault_list.html', context)


def account_vault_add(request):
    title = "新增平台账号"
    if request.method == "GET":
        form = AccountVaultModelForm()
        return render(request, 'account_vault/account_vault_form.html',
                      {"form": form, "title": title})
    form = AccountVaultModelForm(data=request.POST)
    if form.is_valid():
        form.save()
        return redirect('/account_vault/list/')
    return render(request, 'account_vault/account_vault_form.html',
                  {"form": form, "title": title})


def account_vault_edit(request, nid):
    title = "编辑平台账号"
    row_object = models.AccountVault.objects.filter(id=nid, is_delete=False).first()
    if row_object is None:
        return redirect('/account_vault/list/')

    if request.method == "GET":
        form = AccountVaultModelForm(instance=row_object)
        return render(request, 'account_vault/account_vault_form.html',
                      {"form": form, "title": title})

    form = AccountVaultModelForm(data=request.POST, instance=row_object)
    if form.is_valid():
        form.save()
        return redirect('/account_vault/list/')
    return render(request, 'account_vault/account_vault_form.html',
                  {"form": form, "title": title})


def account_vault_delete(request):
    nid = request.GET.get('nid')
    models.AccountVault.objects.filter(id=nid).update(is_delete=True)
    return JsonResponse({'status': True})


def account_vault_password(request, nid):
    """按需返回密码明文，便于页面上查看或复制。"""
    from cono.tools.secret_box import decrypt_secret
    row_object = models.AccountVault.objects.filter(id=nid, is_delete=False).first()
    if row_object is None:
        return JsonResponse({'status': False, 'error': '记录不存在'})
    return JsonResponse({
        'status': True,
        'password': decrypt_secret(row_object.password) or '',
    })
