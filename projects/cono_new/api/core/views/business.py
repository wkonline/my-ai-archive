"""核心业务模块：合同/产品报价单/回款/发票"""
import datetime
import json
import logging
import os
from decimal import Decimal, InvalidOperation
from urllib.parse import quote
from django.conf import settings
from django.db import transaction
from django.db.models import Q, Sum, Max, Count, OuterRef, Subquery, Value, F
from django.db.models import DateField, DecimalField
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.utils.dateparse import parse_date
from rest_framework import filters
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework import status
from api.core import models
from api.core.excel_safety import safe_excel_frame
from api.core.chart_utils import monthly_sums
from api.core.quotation_pdf import generate_quotation_pdf
from api.core.sales_contract_pdf import (
    build_contract_number, generate_sales_contract_pdf,
)
from api.core.serializers.common import (
    ContractSerializer, ContractProductSerializer,
    CollectionSerializer, InvoiceSerializer, QuotationSerializer,
)

from api.core.views.base import BaseModelViewSet, DROPDOWN_SEARCH_LIMIT

logger = logging.getLogger(__name__)


def _monthly_totals(queryset, amount_field, year):
    """按月份汇总金额，返回 1-12 月的 float 列表。"""
    return [
        float(total or 0)
        for total in monthly_sums(queryset, 'date', amount_field, year)
    ]


def _collection_ratio(obj):
    total = obj.contract.total_price or 0
    collected = getattr(obj, 'contract_collected_total', None)
    if collected is None:
        collected = obj.contract.total_collection()
    return float(collected or 0) / float(total) * 100 if total else 0


class ContractViewSet(BaseModelViewSet):
    queryset = models.Contract.objects.select_related('customer', 'customer__saler').all()
    serializer_class = ContractSerializer
    permission_codes = 'contract_list'
    action_permission_codes = {
        'create': ['contract_add', 'contract_create'],
        'update': ['contract_edit'],
        'partial_update': ['contract_edit'],
        'destroy': ['contract_delete'],
        'next_number': ['contract_add', 'contract_create', 'contract_edit'],
        'check_number': ['contract_list'],
        'upload': ['contract_add', 'contract_edit'],
        'export': ['contract_download_excel'],
        'stats': ['contract_list'],
        'ar': ['contract_list'],
        'charts': ['contract_list'],
    }
    filter_backends = [filters.SearchFilter]
    search_fields = ['contract_number', 'customer__company_name']

    def get_queryset(self):
        qs = super().get_queryset()
        status_filter = self.request.query_params.get('status')
        if (getattr(self, 'action', None) in ('list', 'retrieve', 'export')
                or status_filter in ('invoiced_debt', 'uninvoiced')):
            money = DecimalField(max_digits=12, decimal_places=2)
            collected = models.Collection.objects.filter(
                contract=OuterRef('pk'), is_delete=False,
            ).values('contract').annotate(total=Sum('amount')).values('total')
            invoiced = models.Invoice.objects.filter(
                contract=OuterRef('pk'), is_delete=False,
            ).values('contract').annotate(total=Sum('amount')).values('total')
            qs = qs.annotate(
                collected_total=Coalesce(
                    Subquery(collected, output_field=money),
                    Value(Decimal('0'), output_field=money),
                    output_field=money),
                invoiced_total=Coalesce(
                    Subquery(invoiced, output_field=money),
                    Value(Decimal('0'), output_field=money),
                    output_field=money),
            ).prefetch_related(
                'contract_product_set__category',
                'contract_product_set__product')
        customer = self.request.query_params.get('customer')
        if customer:
            qs = qs.filter(customer_id=customer)
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        if start_date and end_date:
            qs = qs.filter(date__range=(start_date, end_date))
        keyword = self.request.query_params.get('keyword')
        if keyword:
            qs = qs.filter(
                Q(contract_number__icontains=keyword) |
                Q(customer__company_name__icontains=keyword))
        # 状态筛选：已开票欠款 / 未开票合同
        if status_filter == 'invoiced_debt':
            # 已开票（开票金额>0）但款未付清（回款金额<合同金额）
            qs = qs.filter(
                invoiced_total__gt=0, collected_total__lt=F('total_price'))
        elif status_filter == 'uninvoiced':
            # 未开票且未付清：开票金额为0且回款金额<合同金额
            qs = qs.filter(
                invoiced_total=0, collected_total__lt=F('total_price'))
        return qs.order_by('-order_number', '-id')

    @action(detail=False, methods=['get'], url_path='export')
    def export(self, request):
        """合同列表数据导出 Excel，筛选条件与列表一致。

        列顺序对齐前端表格，金额类字段取模型方法（已排除软删除的
        回款/发票），保证导出与界面显示一致。
        """
        import pandas as pd
        from io import BytesIO
        from django.http import HttpResponse
        qs = self.get_queryset()
        qs = self.filter_queryset(qs)
        order_by = request.query_params.get('order_by')
        # 只接受列表页可排序的字段，避免非法字段让 order_by 抛 500
        allowed_sort = {'date', '-date', 'id', '-id'}
        if order_by in allowed_sort:
            qs = qs.order_by(order_by)
        data = []
        for c in qs:
            total_price = c.total_price or 0
            collected = getattr(c, 'collected_total', None)
            if collected is None:
                collected = c.total_collection()
            invoiced = getattr(c, 'invoiced_total', None)
            if invoiced is None:
                invoiced = c.total_invoice()
            data.append({
                '序号': c.order_number,
                '客户名称': c.customer.company_name if c.customer else '',
                '合同日期': c.date,
                '合同编号': c.contract_number,
                '合同金额': total_price,
                '回款金额': collected,
                '开票金额': invoiced,
                '回款比例': '{:.2f}%'.format(collected / total_price * 100 if total_price else 0),
                '开票比例': '{:.2f}%'.format(invoiced / total_price * 100 if total_price else 0),
                '尾款': total_price - collected,
                '业务经理': (c.customer.saler.username if c.customer and c.customer.saler else ''),
            })
        columns = ['序号', '客户名称', '合同日期', '合同编号', '合同金额', '回款金额',
                   '开票金额', '回款比例', '开票比例', '尾款', '业务经理']
        # 无数据时 pandas 推断不出列名，显式给 columns 才能导出只有表头的表
        df = pd.DataFrame(data, columns=columns)
        df = safe_excel_frame(df)
        output = BytesIO()
        df.to_excel(output, index=False, engine='openpyxl')
        output.seek(0)
        response = HttpResponse(
            output.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        filename = "contract_data_{}.xlsx".format(datetime.datetime.now().strftime("%Y%m%d%H%M"))
        response['Content-Disposition'] = 'attachment; filename="{}"'.format(filename)
        return response

    @action(detail=False, methods=['get'])
    def stats(self, request):
        data = self.get_queryset().aggregate(
            count=Count('id'),
            total_amount=Sum('total_price'),
            pending_count=Count('id', filter=Q(payment_completed=False)),
            done_count=Count('id', filter=Q(payment_completed=True)),
        )
        return Response({
            'count': data['count'],
            'total_amount': data['total_amount'] or 0,
            'pending_count': data['pending_count'],
            'done_count': data['done_count'],
        })

    @action(detail=False, methods=['get'], url_path='ar')
    def ar(self, request):
        """应收应付：开票未付款 / 未开票未付款合同（参考老程序 chart_list，改用 Subquery 避免笛卡尔积）"""
        money = DecimalField(max_digits=10, decimal_places=2)
        inv_sub = models.Invoice.objects.filter(contract=OuterRef('pk'), is_delete=False).values('contract').annotate(
            total=Sum('amount')).values('total')
        col_sub = models.Collection.objects.filter(contract=OuterRef('pk'), is_delete=False).values('contract').annotate(
            total=Sum('amount')).values('total')
        last_inv_sub = models.Invoice.objects.filter(
            contract=OuterRef('pk'), is_delete=False,
        ).order_by('-date').values('date')[:1]
        base = (
            models.Contract.objects.filter(is_delete=False)
            .select_related('customer', 'customer__saler')
            .annotate(
                invoiced_amount=Coalesce(Subquery(inv_sub, output_field=money), Value(Decimal('0'), output_field=money), output_field=money),
                collected_amount=Coalesce(Subquery(col_sub, output_field=money), Value(Decimal('0'), output_field=money), output_field=money),
                last_invoice_date=Subquery(last_inv_sub, output_field=DateField()),
            )
        )
        customer_name = (request.query_params.get('customer_name') or '').strip()
        if customer_name:
            base = base.filter(customer__company_name__icontains=customer_name)
        salesperson = (request.query_params.get('salesperson') or '').strip()
        if salesperson:
            try:
                sid = int(salesperson)
            except (TypeError, ValueError):
                sid = 0
            if sid:
                base = base.filter(customer__saler_id=sid)

        invoiced_unpaid = base.filter(
            invoiced_amount__gt=0,
            collected_amount__lt=F('total_price'),
        ).order_by('-date', '-order_number')
        uninvoiced_unpaid = base.filter(
            invoiced_amount=0,
            collected_amount__lt=F('total_price'),
        ).order_by('-date', '-order_number')

        def _rows(qs):
            out = []
            for c in qs:
                inv_date = c.last_invoice_date
                total = float(c.total_price or 0)
                inv_amt = float(c.invoiced_amount or 0)
                col_amt = float(c.collected_amount or 0)
                out.append({
                    'id': c.id,
                    'contract_number': c.contract_number,
                    'date': c.date.strftime('%Y-%m-%d') if c.date else '',
                    'customer_name': c.customer.company_name,
                    'saler_name': c.customer.saler.username if c.customer.saler_id else '',
                    'total_price': total,
                    'invoiced_amount': inv_amt,
                    'collected_amount': col_amt,
                    'outstanding_balance': total - col_amt,
                    'last_invoice_date': inv_date.strftime('%Y-%m-%d') if inv_date else '',
                    'invoice_ratio': round(inv_amt / total * 100, 2) if total else 0,
                    'collection_ratio': round(col_amt / total * 100, 2) if total else 0,
                })
            return out

        invoiced_rows = _rows(invoiced_unpaid)
        uninvoiced_rows = _rows(uninvoiced_unpaid)

        salespeople = list(
            models.User.objects.filter(
                id__in=models.Customer.objects.filter(is_delete=False).values_list('saler_id', flat=True).distinct()
            ).order_by('username').values('id', 'username')
        )

        return Response({
            'invoiced_unpaid': invoiced_rows,
            'uninvoiced_unpaid': uninvoiced_rows,
            'invoiced_unpaid_count': len(invoiced_rows),
            'uninvoiced_unpaid_count': len(uninvoiced_rows),
            'total_invoiced_outstanding': round(sum(r['outstanding_balance'] for r in invoiced_rows), 2),
            'total_uninvoiced_outstanding': round(sum(r['outstanding_balance'] for r in uninvoiced_rows), 2),
            'salespeople': salespeople,
            'selected_salesperson': salesperson,
            'selected_customer_name': customer_name,
        })

    @action(detail=False, methods=['get'], url_path='charts')
    def charts(self, request):
        """本年度分月合同业绩、合同额前五、业务员销售业绩占比（与原版一致）"""
        today = datetime.date.today()
        year_start = datetime.date(today.year, 1, 1)
        next_year_start = datetime.date(today.year + 1, 1, 1)

        monthly_amounts = _monthly_totals(
            models.Contract.objects.filter(is_delete=False), 'total_price', today.year)
        monthly = [
            {'month': '{}月'.format(month_num), 'amount': amount}
            for month_num, amount in enumerate(monthly_amounts, start=1)
        ]

        top_customers = models.Contract.objects.filter(
            is_delete=False,
            date__gte=year_start,
            date__lt=next_year_start,
        ).values('customer__company_name').annotate(
            total=Sum('total_price')
        ).order_by('-total')[:5]
        top_customers_data = [
            {'name': item['customer__company_name'], 'value': float(item['total'] or 0)}
            for item in top_customers
        ]

        salesman_sales = models.Contract.objects.filter(
            is_delete=False,
            date__gte=year_start,
            date__lt=next_year_start,
        ).values('customer__saler__username').annotate(
            total=Sum('total_price')
        ).order_by('-total')
        salesman_data = [
            {'name': item['customer__saler__username'] or '未分配', 'value': float(item['total'] or 0)}
            for item in salesman_sales
        ]

        return Response({
            'year': today.year,
            'monthly': monthly,
            'top_customers': top_customers_data,
            'salesman': salesman_data,
        })

    @action(detail=False, methods=['get'], url_path='next-number')
    def next_number(self, request):
        """按客户业务员和合同日期生成合同编号。"""
        customer = models.Customer.objects.select_related('saler').filter(
            pk=request.query_params.get('customer'), is_delete=False).first()
        if customer is None:
            return Response({'detail': '请先选择客户'}, status=status.HTTP_400_BAD_REQUEST)
        contract_date = parse_date(request.query_params.get('date') or '')
        try:
            number = build_contract_number(
                customer, contract_date or datetime.date.today())
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'contract_number': number})

    @action(detail=False, methods=['get'], url_path='check-number')
    def check_number(self, request):
        """实时检查合同编号是否重复（与原版 check_contract_number 一致）"""
        contract_number = request.query_params.get('contract_number', '').strip()
        exclude_id = request.query_params.get('exclude_id')
        if not contract_number:
            return Response({'exists': False, 'message': ''})
        # 不排除 is_delete：contract_number 在库里是 unique，软删除的合同仍占号，
        # 排除会让前端以为可用，保存时才撞 UNIQUE 冲突。
        qs = models.Contract.objects.filter(contract_number=contract_number)
        if exclude_id:
            qs = qs.exclude(id=exclude_id)
        if qs.exists():
            return Response({'exists': True, 'message': '合同编号已存在，请更换后重试。'})
        return Response({'exists': False, 'message': '合同编号可用。'})


    @action(detail=False, methods=['post'], url_path='upload')
    def upload(self, request):
        """合同附件上传（与原版一致：保存到 media/contract/<年份>/）

        这里只能按原文件名先落盘：新增合同时序号还没分配，无法生成
        正式文件名。保存合同时由 _rename_attachment 改成
        <序号>-<合同号>-<客户名称>.<扩展名>。
        """
        from django.core.files.storage import default_storage
        f = request.FILES.get('file')
        if not f:
            return Response({'detail': '请选择文件'}, status=status.HTTP_400_BAD_REQUEST)
        year = datetime.date.today().year
        folder = os.path.join(settings.MEDIA_ROOT, 'contract', str(year))
        os.makedirs(folder, exist_ok=True)
        filename = f.name
        # 防止路径穿越
        filename = os.path.basename(filename)
        path = os.path.join('contract', str(year), filename)
        saved = default_storage.save(path, f)
        return Response({'attachment': saved, 'name': f.name})

    @staticmethod
    def _parse_date(value, default):
        """把请求里的日期字符串转成 date。

        FileField 的 upload_to 会读 instance.date.year，字符串会在 save()
        时直接抛 AttributeError，所以必须在建对象前转换。
        """
        if isinstance(value, datetime.date):
            return value
        if value:
            try:
                return datetime.datetime.strptime(str(value)[:10], '%Y-%m-%d').date()
            except ValueError:
                pass
        return default

    @staticmethod
    def _rename_attachment(contract):
        """把附件改成 <序号>-<合同号>-<客户名称>.<扩展名>。

        走上传接口的附件是按原文件名存的，只有序号确定后才能定名，
        所以放在保存之后执行。重名时追加序号，避免覆盖已有附件。
        """
        if not contract.attachment:
            return
        storage = contract.attachment.storage
        current = contract.attachment.name
        # 文件不在磁盘上（老数据换了存储、或已被手工移走）时不能改名，
        # 否则数据库指向一个不存在的路径，下载直接 404。
        if not storage.exists(current):
            return
        ext = os.path.splitext(current)[1]
        target = models.contract_attachment_path(contract, 'f' + ext)
        if target == current:
            return
        base, suffix = os.path.splitext(target)
        index = 1
        while storage.exists(target):
            target = '{}_{}{}'.format(base, index, suffix)
            index += 1
        with storage.open(current, 'rb') as src:
            saved = storage.save(target, src)
        storage.delete(current)
        contract.attachment.name = saved

    def _collect_product_rows(self, products, customer):
        """校验并整理产品明细，返回 (rows, quantity, total_price)。

        数量必须 >=1、单价必须 >=0：老版模型 quantity 带 MinValueValidator(1)，
        这里绕过 ModelForm 直接建对象，必须自己校验，否则能存出 0/负数金额的合同。
        """
        if isinstance(products, str):
            # multipart 表单把 products 传成了 JSON 字符串，解析后再校验。
            try:
                products = json.loads(products)
            except ValueError:
                raise ValueError('产品明细格式错误')
        if not isinstance(products, list):
            raise ValueError('产品明细格式错误')
        valid_products = [p for p in products if p.get('category') and p.get('product')]
        if not valid_products:
            raise ValueError('请至少添加一条有效的产品明细')

        rows = []
        quantity = 0
        total_price = Decimal('0.00')
        for p in valid_products:
            try:
                qty = int(p.get('quantity') or 0)
            except (TypeError, ValueError):
                raise ValueError('产品数量必须是整数')
            if qty < 1:
                raise ValueError('产品数量必须大于 0')
            try:
                price = Decimal(str(p.get('price') or 0))
            except (InvalidOperation, TypeError, ValueError):
                raise ValueError('产品单价格式不正确')
            if price < 0:
                raise ValueError('产品单价不能为负数')
            amount = (Decimal(qty) * price).quantize(Decimal('0.01'))
            rows.append({
                'category_id': int(p['category']),
                'product_id': int(p['product']),
                'contract_type': p.get('contract_type', 'sale'),
                'quantity': qty,
                'price': price,
                'total_price': amount,
                'description': p.get('description') or '',
            })
            quantity += qty
            total_price += amount
        if total_price <= 0:
            raise ValueError('合同金额不能为 0，请填写产品单价')
        return rows, quantity, total_price

    def create(self, request, *args, **kwargs):
        """新增合同：支持基础信息 + 产品明细，事务保存，自动计算数量/金额（与原版一致）"""
        data = request.data
        customer_id = data.get('customer')
        customer = models.Customer.objects.filter(id=customer_id).first() if customer_id else None
        if not customer:
            return Response({'detail': '请先选择客户名称'}, status=status.HTTP_400_BAD_REQUEST)

        contract_number = (data.get('contract_number') or '').strip()
        if not contract_number:
            return Response({'detail': '请输入合同编号'}, status=status.HTTP_400_BAD_REQUEST)
        if models.Contract.objects.filter(contract_number=contract_number).exists():
            return Response({'detail': '合同编号已存在，请更换后重试。'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            rows, quantity, total_price = self._collect_product_rows(
                data.get('products') or [], customer)
        except ValueError as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                order_number = (models.Contract.objects.aggregate(
                    last_number=Max('order_number'))['last_number'] or 0) + 1
                attach_file = request.FILES.get('attachment')
                attach_path = data.get('attachment') or ''
                contract = models.Contract(
                    order_number=order_number,
                    date=self._parse_date(data.get('date'), datetime.date.today()),
                    customer=customer,
                    contract_number=contract_number,
                    remark=data.get('remark') or '',
                )
                if attach_file:
                    contract.attachment = attach_file
                elif attach_path:
                    contract.attachment = attach_path

                contract.quantity = quantity
                contract.total_price = total_price
                contract.save()

                if attach_path and not attach_file:
                    self._rename_attachment(contract)
                    contract.save(update_fields=['attachment'])

                for row in rows:
                    models.Contract_Product(contract=contract, **row).save()

            serializer = self.get_serializer(contract)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        except Exception as e:
            return Response({'detail': f'保存失败：{e}'}, status=status.HTTP_400_BAD_REQUEST)

    def update(self, request, *args, **kwargs):
        """编辑合同：支持基础信息 + 产品明细整体替换"""
        instance = self.get_object()
        data = request.data
        customer_id = data.get('customer')
        customer = models.Customer.objects.filter(id=customer_id).first() if customer_id else instance.customer
        if not customer:
            return Response({'detail': '请先选择客户名称'}, status=status.HTTP_400_BAD_REQUEST)

        contract_number = (data.get('contract_number') or '').strip()
        if not contract_number:
            return Response({'detail': '请输入合同编号'}, status=status.HTTP_400_BAD_REQUEST)
        if models.Contract.objects.filter(
                contract_number=contract_number).exclude(id=instance.id).exists():
            return Response({'detail': '合同编号已存在，请更换后重试。'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            rows, quantity, total_price = self._collect_product_rows(
                data.get('products') or [], customer)
        except ValueError as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

        # 合同金额不能降到已回款/已开票金额之下，否则未收金额变负数、
        # 百分比超过 100%，报表和对账都会错乱。
        paid = models.Collection.objects.filter(
            contract=instance, is_delete=False).aggregate(
            total=Sum('amount'))['total'] or 0
        if total_price < paid:
            return Response(
                {'detail': '合同金额不能低于已回款金额（已回款 %.2f 元）' % paid},
                status=status.HTTP_400_BAD_REQUEST)
        invoiced = models.Invoice.objects.filter(
            contract=instance, is_delete=False).aggregate(
            total=Sum('amount'))['total'] or 0
        if total_price < invoiced:
            return Response(
                {'detail': '合同金额不能低于已开票金额（已开票 %.2f 元）' % invoiced},
                status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                instance.date = self._parse_date(data.get('date'), instance.date)
                instance.customer = customer
                instance.contract_number = contract_number
                instance.remark = data.get('remark') or ''
                attach_file = request.FILES.get('attachment')
                if attach_file:
                    instance.attachment = attach_file
                else:
                    instance.attachment = data.get('attachment') or ''
                instance.quantity = quantity
                instance.total_price = total_price
                instance.save()

                if not attach_file and instance.attachment:
                    self._rename_attachment(instance)
                    instance.save(update_fields=['attachment'])

                # 删除旧产品，重建
                models.Contract_Product.objects.filter(contract=instance).delete()
                for row in rows:
                    models.Contract_Product(contract=instance, **row).save()

                # 合同金额变化后，回款/开票完结状态必须重算，否则 1000 改成 5000
                # 仍会显示"已付清"，应收报表也随之错误。
                instance.update_payment_completed_status()
                instance.update_invoice_completed_status()

            serializer = self.get_serializer(instance)
            return Response(serializer.data)
        except Exception as e:
            return Response({'detail': f'保存失败：{e}'}, status=status.HTTP_400_BAD_REQUEST)


class ContractProductViewSet(BaseModelViewSet):
    queryset = models.Contract_Product.objects.select_related(
        'contract', 'contract__customer', 'category', 'product').all()
    serializer_class = ContractProductSerializer
    permission_codes = 'contract_product'
    # 合同详情/编辑页要显示产品明细；能看合同的人一定看得到明细（老版也是这样，
    # 明细随合同表单一起返回，不单独鉴权）。仅放开读取，导入/导出仍需 contract_product。
    action_permission_codes = {
        'list': ['contract_product', 'contract_list'],
        'retrieve': ['contract_product', 'contract_list'],
        'create': ['contract_product_multi'],
        'update': ['contract_product_multi'],
        'partial_update': ['contract_product_multi'],
        'destroy': ['contract_product_multi'],
        'export': ['contract_product_download_excel'],
        'template': ['contract_product'],
        'import_excel': ['contract_product_multi'],
    }
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['contract', 'category', 'product']

    def filter_queryset(self, queryset):
        qs = super().filter_queryset(queryset)
        customer_id = self.request.query_params.get('customer')
        if customer_id:
            qs = qs.filter(contract__customer_id=customer_id)
        return qs

    def get_queryset(self):
        qs = super().get_queryset()
        # 排除所属合同已软删除的产品明细（合同产品表本身无 is_delete 字段）
        qs = qs.filter(contract__is_delete=False)
        keyword = self.request.query_params.get('keyword')
        if keyword:
            kw = keyword.strip()
            qs = qs.filter(
                Q(contract__customer__company_name__icontains=kw) |
                Q(contract__contract_number__icontains=kw) |
                Q(category__name__icontains=kw) |
                Q(product__model__icontains=kw)
            )
        return qs.order_by('-contract__order_number', 'id')

    @action(detail=False, methods=['get'], url_path='export')
    def export(self, request):
        """合同产品数据导出 Excel，列与「合同产品展示」列表一致。"""
        import pandas as pd
        from io import BytesIO
        from django.http import HttpResponse
        qs = self.get_queryset()
        qs = self.filter_queryset(qs)
        data = []
        for cp in qs:
            contract = cp.contract
            data.append({
                '合同序号': contract.order_number,
                '客户名称': contract.customer.company_name if contract.customer else '',
                '产品名称': cp.category.name if cp.category else '',
                '产品型号': cp.product.model if cp.product else '',
                '服务类型': cp.get_contract_type_display(),
                '数量': cp.quantity,
                '单位': cp.product.unit if cp.product else '',
                '单价': cp.price,
                '金额': cp.total_price,
                '合同日期': contract.date,
                '合同号': contract.contract_number,
                '备注': cp.description or '',
            })
        columns = ['合同序号', '客户名称', '产品名称', '产品型号', '服务类型',
                   '数量', '单位', '单价', '金额', '合同日期', '合同号', '备注']
        # 无数据时 pandas 推断不出列名，显式给 columns 才能导出只有表头的表
        df = pd.DataFrame(data, columns=columns)
        df = safe_excel_frame(df)
        output = BytesIO()
        df.to_excel(output, index=False, engine='openpyxl')
        output.seek(0)
        response = HttpResponse(
            output.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        filename = "contract_product_data_{}.xlsx".format(datetime.datetime.now().strftime("%Y%m%d%H%M"))
        response['Content-Disposition'] = 'attachment; filename="{}"'.format(filename)
        return response

    @action(detail=False, methods=['get'], url_path='template')
    def template(self, request):
        """下载批量导入模板（从老版 media 目录读取）"""
        from django.http import FileResponse
        import pathlib
        root_media = pathlib.Path(__file__).resolve().parent.parent.parent.parent / 'media'
        template_path = root_media / 'uploadtemplates' / 'contract_product_list.xlsx'
        if not template_path.exists():
            return Response({'detail': '模板文件不存在'}, status=status.HTTP_404_NOT_FOUND)
        response = FileResponse(
            open(template_path, 'rb'),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = 'attachment; filename="contract_product_list.xlsx"'
        return response

    @action(detail=False, methods=['post'], url_path='import')
    def import_excel(self, request):
        """合同产品批量导入 Excel（与原版 contract_product_multi 一致）"""
        import pandas as pd
        f = request.FILES.get('file')
        if not f:
            return Response({'detail': '请选择文件'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            df = pd.read_excel(f)
        except Exception as e:
            return Response({'detail': '文件解析失败：{}'.format(e)}, status=status.HTTP_400_BAD_REQUEST)
        company_dict = {s.company_name: s for s in models.Customer.objects.all()}
        contract_dict = {s.contract_number: s for s in models.Contract.objects.all()}
        productcategory_dict = {s.name: s for s in models.ProductCategory.objects.all()}
        product_dict = {s.model: s for s in models.Product.objects.all()}
        success = 0
        errors = []
        contract_ids = set()
        try:
            with transaction.atomic():
                for index, row in df.iterrows():
                    try:
                        customer_name = str(row.get('购货单位') or '').strip()
                        contract_number = str(row.get('合同编号') or '').strip()
                        category_name = str(row.get('产品名称') or '').strip()
                        product_model = str(row.get('规格型号') or '').strip()
                        if not (customer_name and contract_number and category_name and product_model):
                            errors.append('第{}行：购货单位/合同编号/产品名称/规格型号不能为空'.format(index + 2))
                            continue
                        customer = company_dict.get(customer_name)
                        contract = contract_dict.get(contract_number)
                        category = productcategory_dict.get(category_name)
                        product = product_dict.get(product_model)
                        if not customer or not contract or not category or not product:
                            errors.append('第{}行：客户/合同/产品/型号未找到'.format(index + 2))
                            continue
                        if customer.id != contract.customer_id:
                            errors.append('第{}行：购货单位与合同客户不一致'.format(index + 2))
                            continue
                        try:
                            qty = int(row.get('数量') or 0)
                        except (TypeError, ValueError):
                            qty = 0
                        try:
                            price = Decimal(str(row.get('单价') or 0))
                        except (InvalidOperation, TypeError, ValueError):
                            price = Decimal('0.00')
                        try:
                            amount = Decimal(str(row.get('金额') or 0))
                        except (InvalidOperation, TypeError, ValueError):
                            amount = Decimal('0.00')
                        cp = models.Contract_Product(
                            contract=contract,
                            category=category,
                            product=product,
                            contract_type='sale',
                            quantity=qty,
                            price=price,
                            total_price=amount,
                            description='',
                        )
                        # 单行保存点：某一行写库失败只回滚该行，不弄脏外层事务
                        with transaction.atomic():
                            cp.save()
                        contract_ids.add(contract.id)
                        success += 1
                    except Exception as e:
                        errors.append('第{}行：{}'.format(index + 2, e))
                for contract in models.Contract.objects.filter(id__in=contract_ids):
                    contract.refresh_totals()
        except Exception as e:
            return Response({'detail': '导入失败：{}'.format(e)}, status=status.HTTP_400_BAD_REQUEST)
        message = '成功导入 {} 条'.format(success)
        if errors:
            message += '，{} 条失败（{}）'.format(len(errors), '；'.join(errors[:5]))
        return Response({'detail': message, 'success': success, 'errors': errors})


class QuotationViewSet(BaseModelViewSet):
    queryset = models.Quotation.objects.select_related('customer').prefetch_related(
        'items__productcategory', 'items__product').all()
    serializer_class = QuotationSerializer
    permission_codes = 'quotation_list'
    action_permission_codes = {
        'create': ['quotation_add'],
        'update': ['quotation_edit'],
        'partial_update': ['quotation_edit'],
        'destroy': ['quotation_delete'],
        'pdf': ['quotation_list'],
        'sales_contract': ['quotation_list'],
    }
    filter_backends = [filters.SearchFilter]
    search_fields = ['customer__company_name']

    def get_queryset(self):
        qs = super().get_queryset()
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        if start_date and end_date:
            qs = qs.filter(date__range=(start_date, end_date))
        customer_name = self.request.query_params.get('customer_name')
        if customer_name:
            qs = qs.filter(customer__company_name__icontains=customer_name.strip())
        return qs.order_by('-date', '-id')

    def _parse_date(self, value, default):
        parsed = parse_date(str(value)) if value else None
        return parsed or default

    def _collect_item_rows(self, items):
        if isinstance(items, str):
            try:
                items = json.loads(items)
            except ValueError:
                raise ValueError('产品明细格式错误')
        if not isinstance(items, list):
            raise ValueError('产品明细格式错误')

        rows = []
        total_amount = Decimal('0.00')
        for item in items:
            category_id = item.get('productcategory') or item.get('category')
            product_id = item.get('product')
            if not category_id or not product_id:
                continue
            try:
                quantity = int(item.get('quantity') or 0)
            except (TypeError, ValueError):
                raise ValueError('产品数量必须是整数')
            if quantity < 1:
                raise ValueError('产品数量必须大于 0')
            try:
                unit_price = Decimal(str(
                    item.get('unit_price', item.get('price')) or 0))
            except (InvalidOperation, TypeError, ValueError):
                raise ValueError('产品单价格式不正确')
            if unit_price < 0:
                raise ValueError('产品单价不能为负数')
            service_type = item.get('service_type') or 'sale'
            if service_type not in ('sale', 'repair'):
                raise ValueError('服务类型不正确')
            amount = (Decimal(quantity) * unit_price).quantize(Decimal('0.01'))
            rows.append({
                'productcategory_id': int(category_id),
                'product_id': int(product_id),
                'service_type': service_type,
                'quantity': quantity,
                'unit_price': unit_price,
                'amount': amount,
                'remark': (item.get('remark') or '').strip(),
            })
            total_amount += amount

        if not rows:
            raise ValueError('请至少添加一条有效的产品明细')
        if total_amount <= 0:
            raise ValueError('报价金额不能为 0，请填写产品单价')
        return rows, total_amount

    def create(self, request, *args, **kwargs):
        data = request.data
        customer = models.Customer.objects.filter(
            pk=data.get('customer'), is_delete=False).first()
        if not customer:
            return Response({'detail': '请先选择客户名称'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            rows, total_amount = self._collect_item_rows(data.get('items') or [])
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                quotation = models.Quotation.objects.create(
                    date=self._parse_date(data.get('date'), datetime.date.today()),
                    customer=customer,
                    total_amount=total_amount,
                )
                for row in rows:
                    models.QuotationItem.objects.create(
                        quotation=quotation, **row)
            return Response(
                self.get_serializer(quotation).data,
                status=status.HTTP_201_CREATED)
        except Exception as exc:
            return Response(
                {'detail': f'保存失败：{exc}'},
                status=status.HTTP_400_BAD_REQUEST)

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        data = request.data
        customer_id = data.get('customer') or instance.customer_id
        customer = models.Customer.objects.filter(
            pk=customer_id, is_delete=False).first()
        if not customer:
            return Response({'detail': '请先选择客户名称'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            rows, total_amount = self._collect_item_rows(data.get('items') or [])
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                instance.date = self._parse_date(data.get('date'), instance.date)
                instance.customer = customer
                instance.total_amount = total_amount
                instance.save()
                models.QuotationItem.objects.filter(quotation=instance).delete()
                for row in rows:
                    models.QuotationItem.objects.create(
                        quotation=instance, **row)
            instance = self.get_queryset().get(pk=instance.pk)
            return Response(self.get_serializer(instance).data)
        except Exception as exc:
            return Response(
                {'detail': f'保存失败：{exc}'},
                status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['get'], url_path='sales-contract')
    def sales_contract(self, request, pk=None):
        quotation = self.get_object()
        try:
            filename, content = generate_sales_contract_pdf(quotation)
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as exc:
            logger.exception('生成销售合同失败：quotation=%s', quotation.id)
            return Response(
                {'detail': f'生成销售合同失败：{exc}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        response = HttpResponse(content, content_type='application/pdf')
        response['Content-Disposition'] = (
            "attachment; filename*=UTF-8''{}".format(quote(filename)))
        return response

    @action(detail=True, methods=['get'], url_path='pdf')
    def pdf(self, request, pk=None):
        quotation = self.get_object()
        try:
            filename, content = generate_quotation_pdf(quotation)
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as exc:
            logger.exception('生成产品报价单失败：quotation=%s', quotation.id)
            return Response(
                {'detail': f'生成报价单失败：{exc}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        response = HttpResponse(content, content_type='application/pdf')
        response['Content-Disposition'] = (
            "attachment; filename*=UTF-8''{}".format(quote(filename)))
        return response


class CollectionViewSet(BaseModelViewSet):
    queryset = models.Collection.objects.select_related(
        'contract', 'contract__customer', 'contract__customer__saler').all()
    serializer_class = CollectionSerializer
    permission_codes = 'collection_list'
    action_permission_codes = {
        'export': ['collection_download_excel'],
        'stats': ['collection_list'],
        'contracts': ['collection_list'],
        'customers': ['collection_list'],
    }
    filter_backends = [filters.SearchFilter]
    search_fields = ['contract__contract_number', 'contract__customer__company_name']

    def get_queryset(self):
        qs = super().get_queryset()
        date_from = self.request.query_params.get('date_from')
        date_to = self.request.query_params.get('date_to')
        if date_from and date_to:
            qs = qs.filter(date__range=[date_from, date_to])
        elif date_from:
            qs = qs.filter(date__gte=date_from)
        elif date_to:
            qs = qs.filter(date__lte=date_to)
        keyword = self.request.query_params.get('keyword')
        if keyword:
            kw = keyword.strip()
            qs = qs.filter(
                Q(contract__customer__company_name__icontains=kw) |
                Q(contract__contract_number__icontains=kw))
        contract_id = self.request.query_params.get('contract')
        if contract_id:
            qs = qs.filter(contract_id=contract_id)

        money = DecimalField(max_digits=12, decimal_places=2)
        collected_sum = models.Collection.objects.filter(
            contract=OuterRef('contract_id'), is_delete=False,
        ).values('contract').annotate(total=Sum('amount')).values('total')
        qs = qs.annotate(
            contract_collected_total=Coalesce(
                Subquery(collected_sum, output_field=money),
                Value(Decimal('0'), output_field=money),
                output_field=money,
            ),
        )
        return qs.order_by('-date')

    @action(detail=False, methods=['get'])
    def stats(self, request):
        """统计：总金额/条目数/本月回款趋势/本季度业务员占比（与原版一致）"""
        import datetime
        qs = self.get_queryset()
        total = qs.aggregate(total=Sum('amount'))['total'] or 0
        count = qs.count()

        today = datetime.date.today()
        months = ['{}月'.format(month) for month in range(1, 13)]
        amounts = _monthly_totals(
            models.Collection.objects.filter(is_delete=False), 'amount', today.year)

        quarter_month = ((today.month - 1) // 3) * 3 + 1
        quarter_start = datetime.date(today.year, quarter_month, 1)
        quarter_end = (datetime.date(today.year + 1, 1, 1) if quarter_month == 10
                       else datetime.date(today.year, quarter_month + 3, 1))
        quarter_collections = models.Collection.objects.filter(
            is_delete=False,
            date__gte=quarter_start,
            date__lt=quarter_end,
        )
        salesman_sales = quarter_collections.values(
            'contract__customer__saler__username').annotate(
            total=Sum('amount')).order_by('-total')
        salesman = [
            {'name': item['contract__customer__saler__username'] or '未分配',
             'value': float(item['total'] or 0)}
            for item in salesman_sales
        ]

        quarter_total = quarter_collections.aggregate(
            total=Sum('amount'))['total'] or 0
        quarter_count = quarter_collections.count()
        method_rows = {
            item['collection_method']: item
            for item in quarter_collections.values('collection_method').annotate(
                total=Sum('amount'), count=Count('id'))
        }
        quarter_methods = [
            {
                'method': code,
                'name': name,
                'amount': float(method_rows.get(code, {}).get('total') or 0),
                'count': int(method_rows.get(code, {}).get('count') or 0),
            }
            for code, name in (
                (1, '电汇'), (2, '银承'), (4, '万纳信'), (5, '迪链'))
        ]

        return Response({
            'total_amount': float(total),
            'count': count,
            'monthly': months,
            'monthly_amounts': amounts,
            'quarter_salesman': salesman,
            'quarter_total_amount': float(quarter_total),
            'quarter_count': quarter_count,
            'quarter_methods': quarter_methods,
        })

    @action(detail=False, methods=['get'], url_path='contracts')
    def contracts(self, request):
        """获取指定客户的欠款合同（与原版 get_collection_contracts 一致）"""
        from django.db.models import OuterRef, Subquery, Case, When, F, DecimalField
        from decimal import Decimal
        customer_id = request.query_params.get('customer_id')
        if not customer_id:
            return Response([])
        paid_sub = models.Collection.objects.filter(
            contract=OuterRef('pk'), is_delete=False
        ).values('contract').annotate(total=Sum('amount')).values('total')[:1]
        contracts = models.Contract.objects.filter(
            customer_id=customer_id, is_delete=False,
        ).annotate(
            total_paid=Subquery(paid_sub),
            balance=Case(
                When(total_paid__isnull=True, then=F('total_price')),
                default=F('total_price') - F('total_paid'),
                output_field=DecimalField(),
            ),
        ).filter(balance__gt=0).values('id', 'contract_number', 'balance')
        return Response(list(contracts))

    @action(detail=False, methods=['get'], url_path='customers')
    def customers(self, request):
        """获取有欠款的客户列表（与原版 get_collection_customers 一致）"""
        from django.db.models import OuterRef, Subquery, Case, When, F, DecimalField
        query = request.query_params.get('q', '').strip()
        paid_sub = models.Collection.objects.filter(
            contract=OuterRef('pk'), is_delete=False
        ).values('contract').annotate(total=Sum('amount')).values('total')[:1]
        contracts = models.Contract.objects.filter(is_delete=False).annotate(
            total_paid=Subquery(paid_sub),
            balance=Case(
                When(total_paid__isnull=True, then=F('total_price')),
                default=F('total_price') - F('total_paid'),
                output_field=DecimalField(),
            ),
        ).filter(balance__gt=0)
        if query:
            contracts = contracts.filter(customer__company_name__icontains=query)
        result = list(contracts.values('customer_id', 'customer__company_name').distinct()[:DROPDOWN_SEARCH_LIMIT])
        return Response([
            {'id': r['customer_id'], 'company_name': r['customer__company_name']}
            for r in result
        ])

    @action(detail=False, methods=['get'], url_path='export')
    def export(self, request):
        """回款数据导出 Excel（与原版 collection_download_excel 一致）"""
        import pandas as pd
        from io import BytesIO
        from django.http import HttpResponse
        qs = self.get_queryset()
        qs = self.filter_queryset(qs)
        data = [{
            '回款日期': c.date,
            '客户名称': c.contract.customer.company_name,
            '合同号码': c.contract.contract_number,
            '合同金额': c.contract.total_price,
            '回款金额': c.amount,
            '回款方式': c.get_collection_method_display(),
            '回款比例': '{:.2f}%'.format(_collection_ratio(c)),
            '业务经理': (c.contract.customer.saler.username
                         if c.contract.customer.saler_id else ''),
        } for c in qs]
        df = pd.DataFrame(data)
        df = safe_excel_frame(df)
        output = BytesIO()
        df.to_excel(output, index=False, engine='openpyxl')
        output.seek(0)
        response = HttpResponse(
            output.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        filename = 'collection_data_{}.xlsx'.format(datetime.datetime.now().strftime('%Y%m%d'))
        response['Content-Disposition'] = 'attachment; filename="{}"'.format(filename)
        return response


class InvoiceViewSet(BaseModelViewSet):
    queryset = models.Invoice.objects.select_related(
        'contract', 'contract__customer', 'invoice_man').all()
    serializer_class = InvoiceSerializer
    permission_codes = 'invoice_list'
    action_permission_codes = {
        'export': ['invoice_download_excel'],
        'stats': ['invoice_list'],
        'contracts': ['invoice_list'],
        'customers': ['invoice_list'],
        'preview_excel': ['invoice_add', 'invoice_multi'],
        'import_excel': ['invoice_add', 'invoice_multi'],
    }
    filter_backends = [filters.SearchFilter]
    search_fields = ['invoice_number', 'contract__contract_number',
                     'contract__customer__company_name']

    def get_queryset(self):
        qs = super().get_queryset()
        date_from = self.request.query_params.get('date_from')
        date_to = self.request.query_params.get('date_to')
        if date_from and date_to:
            qs = qs.filter(date__range=[date_from, date_to])
        elif date_from:
            qs = qs.filter(date__gte=date_from)
        elif date_to:
            qs = qs.filter(date__lte=date_to)
        keyword = self.request.query_params.get('keyword')
        if keyword:
            kw = keyword.strip()
            qs = qs.filter(
                Q(contract__customer__company_name__icontains=kw) |
                Q(contract__contract_number__icontains=kw) |
                Q(invoice_number__icontains=kw))
        contract_id = self.request.query_params.get('contract')
        if contract_id:
            qs = qs.filter(contract_id=contract_id)

        money = DecimalField(max_digits=12, decimal_places=2)
        invoiced_sum = models.Invoice.objects.filter(
            contract=OuterRef('contract_id'), is_delete=False,
        ).values('contract').annotate(total=Sum('amount')).values('total')
        collected_sum = models.Collection.objects.filter(
            contract=OuterRef('contract_id'), is_delete=False,
        ).values('contract').annotate(total=Sum('amount')).values('total')
        qs = qs.annotate(
            contract_invoiced_total=Coalesce(
                Subquery(invoiced_sum, output_field=money),
                Value(Decimal('0'), output_field=money),
                output_field=money,
            ),
            contract_collected_total=Coalesce(
                Subquery(collected_sum, output_field=money),
                Value(Decimal('0'), output_field=money),
                output_field=money,
            ),
        )
        return qs.order_by('-date')

    @action(detail=False, methods=['get'])
    def export(self, request):
        """按列表筛选条件导出发票 Excel。"""
        import pandas as pd
        from io import BytesIO

        qs = self.filter_queryset(self.get_queryset())
        data = []
        for index, invoice in enumerate(qs, start=1):
            contract = invoice.contract
            invoiced = getattr(invoice, 'contract_invoiced_total', None)
            if invoiced is None:
                invoiced = contract.total_invoice()
            remaining = max((contract.total_price or 0) - (invoiced or 0), 0)
            data.append({
                '序号': index,
                '客户名称': contract.customer.company_name if contract.customer else '',
                '合同号码': contract.contract_number,
                '开票金额': float(invoice.amount or 0),
                '剩余未开发票': float(remaining),
                '开票日期': invoice.date,
                '发票号': invoice.invoice_number,
                '开票人': invoice.invoice_man.username if invoice.invoice_man else '',
            })
        columns = ['序号', '客户名称', '合同号码', '开票金额',
                   '剩余未开发票', '开票日期', '发票号', '开票人']
        df = pd.DataFrame(data, columns=columns)
        df = safe_excel_frame(df)
        output = BytesIO()
        df.to_excel(output, index=False, engine='openpyxl')
        output.seek(0)
        response = HttpResponse(
            output.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        filename = 'invoice_data_{}.xlsx'.format(
            datetime.date.today().strftime('%Y%m%d'))
        response['Content-Disposition'] = 'attachment; filename="{}"'.format(filename)
        return response

    @action(detail=False, methods=['get'])
    def stats(self, request):
        """统计：本年度每月开票额/年度前五/本月前五占比（与原版一致）"""
        import datetime
        qs = self.get_queryset()
        total = qs.aggregate(total=Sum('amount'))['total'] or 0
        count = qs.count()

        today = datetime.date.today()
        year_start = datetime.date(today.year, 1, 1)
        next_year_start = datetime.date(today.year + 1, 1, 1)
        month_start = datetime.date(today.year, today.month, 1)
        next_month_start = (datetime.date(today.year + 1, 1, 1)
                            if today.month == 12
                            else datetime.date(today.year, today.month + 1, 1))

        months = ['{}月'.format(month) for month in range(1, 13)]
        amounts = _monthly_totals(
            models.Invoice.objects.filter(is_delete=False), 'amount', today.year)

        top_customers = models.Invoice.objects.filter(
            is_delete=False, date__gte=year_start, date__lt=next_year_start,
        ).values('contract__customer__company_name').annotate(
            total=Sum('amount')).order_by('-total')[:5]
        top_customers_data = [
            {'name': item['contract__customer__company_name'],
             'value': float(item['total'] or 0)}
            for item in top_customers
        ]

        month_customers = models.Invoice.objects.filter(
            is_delete=False, date__gte=month_start, date__lt=next_month_start,
        ).values('contract__customer__company_name').annotate(
            total=Sum('amount')).order_by('-total')[:5]
        month_customers_data = [
            {'name': item['contract__customer__company_name'],
             'value': float(item['total'] or 0)}
            for item in month_customers
        ]

        return Response({
            'total_amount': float(total),
            'count': count,
            'monthly': months,
            'monthly_amounts': amounts,
            'year_top_customers': top_customers_data,
            'month_top_customers': month_customers_data,
        })

    def _pending_invoice_contracts(self):
        """有可开票余额的合同。

        不直接依赖 contract.invoice_completed：该标记是缓存值，历史数据或
        删除发票后可能没及时回写，会导致下拉框漏掉仍可开票的合同。
        """
        money = DecimalField(max_digits=12, decimal_places=2)
        inv_sum = models.Invoice.objects.filter(
            contract=OuterRef('pk'), is_delete=False,
        ).values('contract').annotate(total=Sum('amount')).values('total')
        return models.Contract.objects.filter(is_delete=False).annotate(
            invoiced_amount=Coalesce(
                Subquery(inv_sum, output_field=money),
                Value(Decimal('0'), output_field=money),
                output_field=money,
            ),
        ).filter(invoiced_amount__lt=F('total_price'))

    @action(detail=False, methods=['get'], url_path='contracts')
    def contracts(self, request):
        """获取指定客户所有仍有开票余额的合同，并返回余额和附件。"""
        customer_id = request.query_params.get('customer_id')
        if not customer_id:
            return Response([])
        contracts = self._pending_invoice_contracts().filter(
            customer_id=customer_id,
        ).order_by('-order_number', '-id')
        return Response([
            {
                'id': c.id,
                'contract_number': c.contract_number,
                'total_price': float(c.total_price or 0),
                'invoiced_amount': float(c.invoiced_amount or 0),
                'invoice_balance': float((c.total_price or 0) - (c.invoiced_amount or 0)),
                'attachment': c.attachment.name if c.attachment else '',
            }
            for c in contracts
        ])

    @action(detail=False, methods=['get'], url_path='customers')
    def customers(self, request):
        """获取有可开票余额的客户列表。"""
        query = request.query_params.get('q', '').strip()
        customers = models.Customer.objects.filter(
            id__in=self._pending_invoice_contracts().values('customer_id'),
        )
        if query:
            customers = customers.filter(company_name__icontains=query)
        customers = customers.order_by('company_name')[:DROPDOWN_SEARCH_LIMIT]
        return Response([
            {'id': c.id, 'company_name': c.company_name} for c in customers
        ])



    def _parse_invoice_records(self, frame):
        """解析发票 Excel，返回 (records, error)。

        支持两种格式：
        1. 金蝶销售发票序时簿：多行结构，一张发票多行产品明细，
           日期/发票号码/购货单位/订单单号只写在首行，需向下填充；
           开票金额取「价税合计」，同一订单单号下多行价税合计合并求和。
        2. 简单模板：每行一条记录，金额取「开票金额」或「金额」。
        """
        import pandas as pd

        def clean(value):
            if value is None:
                return ''
            try:
                if pd.isna(value):
                    return ''
            except (TypeError, ValueError):
                pass
            text = str(value).strip()
            return '' if text.lower() in ('nan', 'nat', 'none') else text

        kingdee_amount_column = '价税合计'
        if kingdee_amount_column in frame.columns and '产品名称' in frame.columns:
            # 金蝶销售发票序时簿
            work = frame.copy()
            work['_row_no'] = work.index + 2
            mask = work['产品名称'].notna()
            if '审核标志' in work.columns:
                mask &= ~work['审核标志'].astype(str).str.contains('合计', na=False)
            work = work[mask].copy()
            if work.empty:
                return None, '未在文件中找到发票数据'
            key_columns = ['日期', '发票号码', '购货单位', '订单单号']
            work[key_columns] = work[key_columns].ffill()
            records = []
            for order_number, group in work.groupby('订单单号', sort=False):
                row_no = int(group['_row_no'].iloc[0])
                number = clean(group['发票号码'].iloc[0])
                numbers = {clean(v) for v in group['发票号码']}
                numbers.discard('')
                record = {
                    'row_no': row_no,
                    'invoice_number': number,
                    'contract_number': clean(order_number),
                    'customer_name': clean(group['购货单位'].iloc[0]),
                    'date': group['日期'].iloc[0],
                    'amount': group[kingdee_amount_column].sum(),
                    'errors': [],
                }
                if len(numbers) > 1:
                    record['errors'].append(
                        '订单单号 {} 对应多个发票号码'.format(clean(order_number)))
                records.append(record)
            return records, None
        elif '开票金额' in frame.columns or '金额' in frame.columns:
            # 简单模板
            records = []
            for index, row in frame.iterrows():
                records.append({
                    'row_no': int(index) + 2,
                    'invoice_number': clean(row.get('发票号码') or row.get('发票号')),
                    'contract_number': clean(row.get('订单单号')),
                    'customer_name': clean(row.get('购货单位')),
                    'date': row.get('日期') or row.get('开票日期'),
                    'amount': row.get('开票金额') or row.get('金额') or 0,
                    'errors': [],
                })
            return records, None
        return None, '文件格式不正确，缺少发票号码、购货单位、订单单号、金额等列'

    @action(detail=False, methods=['post'], url_path='preview')
    def preview_excel(self, request):
        """发票批量导入预览：上传前数据校验"""
        import pandas as pd
        f = request.FILES.get('file')
        if not f:
            return Response({'detail': '请选择文件'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            frame = pd.read_excel(f, sheet_name=0)
        except Exception as e:
            return Response({'detail': '文件解析失败：{}'.format(e)}, status=status.HTTP_400_BAD_REQUEST)

        records, error = self._parse_invoice_records(frame)
        if error:
            return Response({'detail': error}, status=status.HTTP_400_BAD_REQUEST)

        contract_dict = {s.contract_number: s for s in models.Contract.objects.all()}
        customer_dict = {s.company_name.strip(): s for s in models.Customer.objects.all()}
        existing_invoice_numbers = set(models.Invoice.objects.values_list('invoice_number', flat=True))

        rows = []
        seen_invoice_numbers = set()
        for record in records:
            row_no = record['row_no']
            number = record['invoice_number']
            errors = list(record['errors'])

            if not number:
                errors.append('发票号码为空')
            elif number in existing_invoice_numbers:
                errors.append('发票号码已存在')
            elif number in seen_invoice_numbers:
                errors.append('发票号码重复')
            else:
                seen_invoice_numbers.add(number)

            contract_number = record['contract_number']
            contract = contract_dict.get(contract_number) if contract_number else None
            if not contract_number:
                errors.append('订单单号为空')
            elif contract is None:
                errors.append('合同不存在：{}'.format(contract_number))

            customer_name = record['customer_name']
            customer = customer_dict.get(customer_name) if customer_name else None
            if not customer_name:
                errors.append('购货单位为空')
            elif customer is None:
                errors.append('客户不存在：{}'.format(customer_name))
            elif contract is not None and contract.customer_id != customer.id:
                errors.append('购货单位与订单单号对应的客户不一致')

            amount = record['amount']
            try:
                amount_val = float(amount) if amount else 0
                if amount_val <= 0:
                    errors.append('金额必须大于0')
            except (ValueError, TypeError):
                errors.append('金额格式错误')
                amount_val = 0

            parsed_date = None
            date = record['date']
            if not date or (isinstance(date, float) and pd.isna(date)):
                errors.append('日期为空')
            else:
                try:
                    if hasattr(date, 'to_pydatetime'):
                        parsed_date = date.to_pydatetime().date()
                    elif isinstance(date, datetime.datetime):
                        parsed_date = date.date()
                    elif isinstance(date, datetime.date):
                        parsed_date = date
                    elif isinstance(date, str):
                        parsed_date = datetime.datetime.strptime(date.strip(), '%Y-%m-%d').date()
                except Exception:
                    errors.append('日期格式错误')

            rows.append({
                'row_no': row_no,
                'contract_number': contract_number,
                'invoice_number': number,
                'amount': round(amount_val, 2),
                'date': str(parsed_date) if parsed_date else '',
                'customer_name': customer_name,
                'errors': errors,
            })

        has_error = any(r['errors'] for r in rows)
        return Response({
            'rows': rows,
            'has_error': has_error,
            'total': len(rows),
        })

    @action(detail=False, methods=['post'], url_path='import')
    def import_excel(self, request):
        """发票批量导入 Excel（支持金蝶销售发票序时簿导出文件）"""
        import pandas as pd
        f = request.FILES.get('file')
        if not f:
            return Response({'detail': '请选择文件'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            frame = pd.read_excel(f, sheet_name=0)
        except Exception as e:
            return Response({'detail': '文件解析失败：{}'.format(e)}, status=status.HTTP_400_BAD_REQUEST)

        records, error = self._parse_invoice_records(frame)
        if error:
            return Response({'detail': error}, status=status.HTTP_400_BAD_REQUEST)

        row_nos = request.data.get('row_nos')
        if row_nos:
            try:
                if isinstance(row_nos, str):
                    row_nos = json.loads(row_nos)
                allowed_row_nos = {int(value) for value in row_nos}
            except (TypeError, ValueError, json.JSONDecodeError):
                return Response(
                    {'detail': '导入行号格式不正确'},
                    status=status.HTTP_400_BAD_REQUEST)
            records = [
                record for record in records
                if record['row_no'] in allowed_row_nos]
            if not records:
                return Response(
                    {'detail': '没有选择可导入的数据'},
                    status=status.HTTP_400_BAD_REQUEST)

        contract_dict = {s.contract_number: s for s in models.Contract.objects.all()}
        customer_dict = {s.company_name.strip(): s for s in models.Customer.objects.all()}
        existing_invoice_numbers = set(models.Invoice.objects.values_list('invoice_number', flat=True))

        success = 0
        errors = []
        seen_invoice_numbers = set()
        try:
            with transaction.atomic():
                for record in records:
                    row_no = record['row_no']
                    number = record['invoice_number']
                    try:
                        if not number:
                            errors.append('第{}行：发票号码为空'.format(row_no))
                            continue
                        if number in existing_invoice_numbers:
                            errors.append('第{}行：发票号码 {} 已存在'.format(row_no, number))
                            continue
                        if number in seen_invoice_numbers:
                            errors.append('第{}行：发票号码 {} 重复'.format(row_no, number))
                            continue

                        contract_number = record['contract_number']
                        contract = contract_dict.get(contract_number) if contract_number else None
                        if not contract_number:
                            errors.append('第{}行：订单单号为空'.format(row_no))
                            continue
                        if contract is None:
                            errors.append('第{}行：合同 {} 未找到'.format(row_no, contract_number))
                            continue

                        customer_name = record['customer_name']
                        customer = customer_dict.get(customer_name) if customer_name else None
                        if not customer_name:
                            errors.append('第{}行：购货单位为空'.format(row_no))
                            continue
                        if customer is None:
                            errors.append('第{}行：客户 {} 未找到'.format(row_no, customer_name))
                            continue
                        if contract.customer_id != customer.id:
                            errors.append('第{}行：购货单位与订单单号对应的客户不一致'.format(row_no))
                            continue

                        date = record['date']
                        if not date or (isinstance(date, float) and pd.isna(date)):
                            errors.append('第{}行：开票日期为空'.format(row_no))
                            continue
                        if hasattr(date, 'to_pydatetime'):
                            date = date.to_pydatetime().date()
                        elif isinstance(date, datetime.datetime):
                            date = date.date()
                        elif isinstance(date, datetime.date):
                            pass
                        elif isinstance(date, str):
                            date = datetime.datetime.strptime(date.strip(), '%Y-%m-%d').date()

                        try:
                            amount_val = Decimal(str(record['amount'])).quantize(
                                Decimal('0.01'))
                        except (InvalidOperation, ValueError, TypeError):
                            errors.append('第{}行：金额格式错误'.format(row_no))
                            continue

                        inv = models.Invoice(
                            date=date,
                            contract=contract,
                            invoice_number=number,
                            amount=amount_val,
                            invoice_man=request.user,
                        )
                        # 单行保存点：某一行写库失败只回滚该行，不弄脏外层事务
                        with transaction.atomic():
                            inv.save()
                        seen_invoice_numbers.add(number)
                        success += 1
                    except Exception as e:
                        errors.append('第{}行：{}'.format(row_no, e))
        except Exception as e:
            return Response({'detail': '导入失败：{}'.format(e)}, status=status.HTTP_400_BAD_REQUEST)

        message = '成功导入 {} 条'.format(success)
        if errors:
            message += '，{} 条失败（{}）'.format(len(errors), '；'.join(errors[:5]))
        return Response({'detail': message, 'success': success, 'errors': errors})

    def create(self, request, *args, **kwargs):
        """新增发票：自动带出客户、开票人"""
        data = request.data
        contract_id = data.get('contract')
        contract = models.Contract.objects.filter(id=contract_id).first() if contract_id else None
        if not contract:
            return Response({'detail': '请选择合同编号'}, status=status.HTTP_400_BAD_REQUEST)
        invoice_number = (data.get('invoice_number') or '').strip()
        if not invoice_number:
            return Response({'detail': '请输入发票号码'}, status=status.HTTP_400_BAD_REQUEST)
        if not data.get('date'):
            return Response({'detail': '请选择开票日期'}, status=status.HTTP_400_BAD_REQUEST)

        # 走 serializer 才能复用金额校验（>0 且不超过合同总额），不能直接 instance.save()
        payload = dict(data)
        payload['invoice_man'] = request.user.pk
        serializer = self.get_serializer(data=payload)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)
