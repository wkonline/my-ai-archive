from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import render, redirect

from cono import models
from cono.tools.form import CustomerModelForm
from cono.tools.pagination import Pagination


def _contact_rows(customer=None):
    """给老版客户表单准备联系人行；旧数据没有子表记录时用客户表字段兜底。"""
    if customer is not None:
        contacts = list(customer.contacts.all())
        if contacts:
            return [
                {
                    'id': contact.pk,
                    'name': contact.name,
                    'phone': contact.phone or '',
                    'title': contact.title or '',
                    'remark': contact.remark or '',
                    'is_primary': contact.is_primary,
                }
                for contact in contacts
            ]
        legacy_name = (customer.contact_person or '').strip()
        if legacy_name:
            return [{
                'id': '',
                'name': legacy_name,
                'phone': customer.phone or '',
                'title': '',
                'remark': '',
                'is_primary': True,
            }]
    return [{
        'id': '', 'name': '', 'phone': '', 'title': '', 'remark': '',
        'is_primary': True,
    }]


def _contact_rows_from_post(request):
    names = request.POST.getlist('contact_name')
    phones = request.POST.getlist('contact_phone')
    titles = request.POST.getlist('contact_title')
    remarks = request.POST.getlist('contact_remark')
    ids = request.POST.getlist('contact_id')
    primary = request.POST.get('contact_primary')
    try:
        primary_index = int(primary) if primary not in (None, '') else -1
    except (TypeError, ValueError):
        primary_index = -1

    rows = []
    count = max(len(names), len(phones), len(titles), len(remarks), len(ids))
    for index in range(count):
        rows.append({
            'id': ids[index].strip() if index < len(ids) else '',
            'name': (names[index] if index < len(names) else '').strip(),
            'phone': (phones[index] if index < len(phones) else '').strip(),
            'title': (titles[index] if index < len(titles) else '').strip(),
            'remark': (remarks[index] if index < len(remarks) else '').strip(),
            'is_primary': index == primary_index,
        })
    if rows and not any(row['is_primary'] for row in rows):
        rows[0]['is_primary'] = True
    return rows or _contact_rows()


def _contact_rows_error(rows):
    for row in rows:
        if not row['name'] and (row['phone'] or row['title'] or row['remark']):
            return '联系人姓名不能为空'
    return None


def _save_contacts(customer, rows):
    existing = {contact.pk: contact for contact in customer.contacts.all()}
    kept_ids = []
    primary = None

    for row in rows:
        if not row['name']:
            continue
        try:
            contact_id = int(row['id']) if row['id'] else None
        except (TypeError, ValueError):
            contact_id = None
        contact = existing.get(contact_id) if contact_id else None
        if contact is None:
            contact = models.CustomerContact(customer=customer)
        contact.name = row['name']
        contact.phone = row['phone']
        contact.title = row['title']
        contact.remark = row['remark']
        contact.is_primary = row['is_primary']
        contact.is_delete = False
        contact.save()
        kept_ids.append(contact.pk)
        if contact.is_primary and primary is None:
            primary = contact
        elif contact.is_primary:
            contact.is_primary = False
            contact.save(update_fields=['is_primary'])

    for pk, contact in existing.items():
        if pk not in kept_ids:
            contact.is_delete = True
            contact.is_primary = False
            contact.save(update_fields=['is_delete', 'is_primary'])

    if primary is None and kept_ids:
        primary = models.CustomerContact.objects.get(pk=kept_ids[0])
        primary.is_primary = True
        primary.save(update_fields=['is_primary', 'update_time'])


def customer_list(request):
    """ 客户列表 """
    search_data = (request.GET.get('q') or '').strip()
    q_objects = Q()
    if search_data:
        q_objects |= Q(company_name__icontains=search_data)
        q_objects |= Q(contacts__name__icontains=search_data)
        q_objects |= Q(contacts__phone__icontains=search_data)

    queryset = models.Customer.objects.filter(q_objects, is_delete=False).select_related(
        'saler').distinct().order_by("-id")

    page_object = Pagination(request, queryset)
    context = {
        "title": "客户列表",
        "search_data": search_data,
        "queryset": page_object.page_queryset,
        "page_string": page_object.html(),
    }
    return render(request, 'customer/customer_list.html', context)


def customer_add(request):
    """ 客户添加 """
    title = "新增客户"
    if request.method == "GET":
        form = CustomerModelForm()
        return render(request, 'customer/customer_edit.html', {
            'form': form,
            'contact_rows': _contact_rows(),
            'title': title,
        })

    form = CustomerModelForm(data=request.POST)
    contact_rows = _contact_rows_from_post(request)
    contact_error = _contact_rows_error(contact_rows)
    if contact_error:
        form.add_error(None, contact_error)
    if form.is_valid():
        with transaction.atomic():
            customer = form.save()
            _save_contacts(customer, contact_rows)
        return redirect('/customer/list/')
    return render(request, 'customer/customer_edit.html', {
        'form': form,
        'contact_rows': contact_rows,
        'title': title,
    })


def customer_edit(request, nid):
    title = "编辑客户"
    row_object = models.Customer.objects.filter(
        id=nid, is_delete=False).prefetch_related('contacts').first()
    if row_object is None:
        return redirect('/customer/list/')

    if request.method == "GET":
        form = CustomerModelForm(instance=row_object)
        return render(request, 'customer/customer_edit.html', {
            'form': form,
            'contact_rows': _contact_rows(row_object),
            'title': title,
        })

    form = CustomerModelForm(data=request.POST, instance=row_object)
    contact_rows = _contact_rows_from_post(request)
    contact_error = _contact_rows_error(contact_rows)
    if contact_error:
        form.add_error(None, contact_error)
    if form.is_valid():
        with transaction.atomic():
            customer = form.save()
            _save_contacts(customer, contact_rows)
        return redirect('/customer/list/')
    return render(request, 'customer/customer_edit.html', {
        'form': form,
        'contact_rows': contact_rows,
        'title': title,
    })


def customer_delete(request):
    nid = request.GET.get('nid')
    row_object = models.Customer.objects.get(id=nid)
    row_object.is_delete = True
    row_object.save()
    return JsonResponse({'status': True})
