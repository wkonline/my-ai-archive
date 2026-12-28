import json
import os
import re
import secrets

from django.http import JsonResponse
from django.db.models import F, Q
from django.views.decorators.csrf import csrf_exempt
from cono import models


def _search_token():
    """每次请求读取环境变量，便于部署时更换而不必重启，也方便测试覆盖。

    未配置时返回空串，_authorized 一律拒绝：这个接口不需要登录态就能查
    合同、回款、发票，留一个默认口令等于把业务数据公开。
    """
    return os.environ.get('DIFY_SEARCH_TOKEN', '').strip()


def _authorized(request):
    token = _search_token()
    if not token:
        return False
    header = request.headers.get('Authorization', '')
    supplied = request.headers.get('X-Dify-Token', '')
    candidates = (supplied, header[len('Bearer '):] if header.startswith('Bearer ') else '')
    # 常量时间比较，避免按字符逐位试探出令牌
    return any(secrets.compare_digest(c, token) for c in candidates if c)


def _clean_row(row):
    result = {}
    for key, value in row.items():
        if hasattr(value, 'strftime'):
            result[key] = value.strftime('%Y-%m-%d')
        elif hasattr(value, 'isoformat'):
            result[key] = value.isoformat()
        else:
            result[key] = value
    return result


def _search_terms(query):
    """从自然语言问题中提取可用于数据库模糊检索的关键词。"""
    terms = []
    seen = set()

    def add(term):
        term = str(term or '').strip()
        if term and term not in seen:
            seen.add(term)
            terms.append(term)

    # 客户名称、产品名称尽量整段命中，避免整句自然语言无法匹配
    for name in models.Customer.objects.filter(is_delete=False).values_list('company_name', flat=True).distinct():
        if name and name in query:
            add(name)
    for name in models.ProductCategory.objects.values_list('name', flat=True).distinct():
        if name and name in query:
            add(name)

    # 合同号、产品型号、发票号通常由字母数字组成，可单独切出来检索
    for token in re.findall(r'[A-Za-z0-9][A-Za-z0-9._/-]{2,}', query):
        add(token)

    if not terms:
        add(query)
    return terms[:8]


def _match_terms(fields, terms):
    q = Q()
    for term in terms:
        for field in fields:
            q |= Q(**{f'{field}__icontains': term})
    return q


@csrf_exempt
def search(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'method not allowed'}, status=405)
    if not _search_token():
        return JsonResponse({'error': 'dify search disabled: DIFY_SEARCH_TOKEN not configured'}, status=503)
    if not _authorized(request):
        return JsonResponse({'error': 'unauthorized'}, status=403)
    try:
        data = json.loads(request.body or '{}')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'invalid json'}, status=400)

    query = str(data.get('query', '')).strip()
    modules = data.get('modules') or ['contracts', 'contract_products', 'collections', 'invoices']
    if not query:
        return JsonResponse({'error': 'query is required'}, status=400)

    response = {'query': query}
    terms = _search_terms(query)
    if 'contracts' in modules:
        contracts = models.Contract.objects.filter(
            _match_terms(['contract_number', 'customer__company_name'], terms),
            is_delete=False,
        ).order_by('-date')[:8]
        response['contracts'] = [_clean_row(row) for row in contracts.values(
            'id', 'contract_number', 'customer__company_name', 'date', 'quantity',
            'total_price', 'payment_completed', 'invoice_completed'
        )]
    if 'contract_products' in modules:
        contract_products = models.Contract_Product.objects.filter(
            _match_terms(
                [
                    'contract__contract_number',
                    'contract__customer__company_name',
                    'category__name',
                    'product__model',
                ],
                terms,
            )
        ).order_by('-id')[:8]
        response['contract_products'] = [_clean_row(row) for row in contract_products.values(
            'id', 'contract__contract_number', 'contract_type',
            'quantity', 'price', 'total_price',
            customer__company_name=F('contract__customer__company_name'),
            category__name=F('category__name'),
            product__model=F('product__model'),
        )]
    if 'customers' in modules:
        customers = models.Customer.objects.filter(
            _match_terms(['company_name', 'contacts__name', 'contacts__phone'], terms),
            is_delete=False,
        ).prefetch_related('contacts').distinct().order_by('company_name')[:8]
        response['customers'] = [_clean_row({
            'id': customer.id,
            'company_name': customer.company_name,
            'contact_person': customer.primary_contact_name,
            'phone': customer.primary_contact_phone,
            'address': customer.address,
            'saler__username': customer.saler.username if customer.saler else '',
        }) for customer in customers]
    if 'collections' in modules:
        collections = models.Collection.objects.filter(
            _match_terms(
                ['contract__customer__company_name', 'contract__contract_number'],
                terms,
            ),
            is_delete=False,
        ).order_by('-date')[:8]
        response['collections'] = [_clean_row(row) for row in collections.values(
            'id', 'contract__contract_number', 'date', 'amount',
            'collection_method',
            customer__company_name=F('contract__customer__company_name'),
        )]
    if 'invoices' in modules:
        invoices = models.Invoice.objects.filter(
            _match_terms(
                ['contract__customer__company_name',
                 'contract__contract_number', 'invoice_number'],
                terms,
            ),
            is_delete=False,
        ).order_by('-date')[:8]
        response['invoices'] = [_clean_row(row) for row in invoices.values(
            'id', 'contract__contract_number', 'date',
            'invoice_number', 'amount', 'invoice_man__username',
            customer__company_name=F('contract__customer__company_name'),
        )]
    return JsonResponse(response, safe=False)
