import datetime
from io import BytesIO

import pandas as pd
from django.db import transaction
from django.http import HttpResponse
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from api.core.authentication import ApiKeyAuthentication, CoreUserJWTAuthentication
from api.core.excel_safety import safe_excel_frame
from api.core.http_utils import client_ip
from api.core.permissions import HasPermission
from api.core.serializers.power_model import (
    PowerTypeSerializer, PowerMultiRuleSerializer, PowerRatingSerializer,
    PowerTopologySerializer, PowerControlModeSerializer,
    PowerOutputParameterSerializer, PowerRegulationModeSerializer,
    PowerIndustrySerializer, PowerIndustryAttachmentSerializer,
    PowerModelRuleSerializer, PowerModelRuleVersionSerializer, PowerModelRuleVersionListSerializer,
    PowerModelRecordSerializer, PowerModelRecordListSerializer, PowerModelAuditLogSerializer,
)
from api.core.views.base import BaseModelViewSet
from cono import models
from cono.tools.power_model import (
    PowerModelDuplicateError, PowerModelValidationError,
    backfill_records_from_plans, bootstrap_data, create_record, create_version,
    instance_data, log_audit, preview_payload,
)


class PowerConfigMixin:
    """配置 CRUD 共用：删除即停用，保存后立即生成规则版本。"""
    permission_codes = 'power_config_view'
    action_permission_codes = {
        'list': 'power_config_view',
        'retrieve': 'power_config_view',
        'create': 'power_config_edit',
        'update': 'power_config_edit',
        'partial_update': 'power_config_edit',
        'destroy': 'power_config_edit',
    }
    audit_target_type = ''

    def _operator(self):
        user = getattr(self.request, 'user', None)
        return user if getattr(user, 'pk', None) else None

    def _ip(self):
        return client_ip(self.request)

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        return super().update(request, *args, **kwargs)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)

    def perform_create(self, serializer):
        instance = serializer.save()
        log_audit(
            self._operator(), 'create', self.audit_target_type, instance.pk,
            after=instance_data(instance), ip=self._ip())
        create_version(created_by=self._operator(), change_note='新增{}'.format(self.audit_target_type))

    def perform_update(self, serializer):
        before = instance_data(serializer.instance)
        instance = serializer.save()
        log_audit(
            self._operator(), 'update', self.audit_target_type, instance.pk,
            before=before, after=instance_data(instance), ip=self._ip())
        create_version(created_by=self._operator(), change_note='修改{}'.format(self.audit_target_type))

    def perform_destroy(self, instance):
        before = instance_data(instance)
        instance.is_active = False
        instance.save(update_fields=['is_active', 'update_time'])
        log_audit(
            self._operator(), 'disable', self.audit_target_type, instance.pk,
            before=before, after=instance_data(instance), ip=self._ip())
        create_version(created_by=self._operator(), change_note='停用{}'.format(self.audit_target_type))


class PowerTypeViewSet(PowerConfigMixin, BaseModelViewSet):
    queryset = models.PowerType.objects.all()
    serializer_class = PowerTypeSerializer
    audit_target_type = 'power_type'


class PowerMultiRuleViewSet(PowerConfigMixin, BaseModelViewSet):
    queryset = models.PowerMultiRule.objects.all()
    serializer_class = PowerMultiRuleSerializer
    audit_target_type = 'multi_rule'


class PowerRatingViewSet(PowerConfigMixin, BaseModelViewSet):
    queryset = models.PowerRating.objects.all()
    serializer_class = PowerRatingSerializer
    audit_target_type = 'rating'


class PowerTopologyViewSet(PowerConfigMixin, BaseModelViewSet):
    queryset = models.PowerTopology.objects.all()
    serializer_class = PowerTopologySerializer
    audit_target_type = 'topology'


class PowerControlModeViewSet(PowerConfigMixin, BaseModelViewSet):
    queryset = models.PowerControlMode.objects.all()
    serializer_class = PowerControlModeSerializer
    audit_target_type = 'control_mode'


class PowerOutputParameterViewSet(PowerConfigMixin, BaseModelViewSet):
    queryset = models.PowerOutputParameter.objects.all()
    serializer_class = PowerOutputParameterSerializer
    audit_target_type = 'output_parameter'


class PowerRegulationModeViewSet(PowerConfigMixin, BaseModelViewSet):
    queryset = models.PowerRegulationMode.objects.all()
    serializer_class = PowerRegulationModeSerializer
    audit_target_type = 'regulation_mode'


class PowerIndustryViewSet(PowerConfigMixin, BaseModelViewSet):
    queryset = models.PowerIndustry.objects.all()
    serializer_class = PowerIndustrySerializer
    audit_target_type = 'industry'


class PowerIndustryAttachmentViewSet(PowerConfigMixin, BaseModelViewSet):
    queryset = models.PowerIndustryAttachment.objects.select_related('industry').all()
    serializer_class = PowerIndustryAttachmentSerializer
    audit_target_type = 'attachment'
    action_permission_codes = {
        'list': ['power_model_generate', 'power_config_view'],
        'retrieve': ['power_model_generate', 'power_config_view'],
        'create': 'power_config_edit',
        'update': 'power_config_edit',
        'partial_update': 'power_config_edit',
        'destroy': 'power_config_edit',
    }

    def get_queryset(self):
        qs = super().get_queryset()
        industry = self.request.query_params.get('industry')
        if industry:
            qs = qs.filter(industry__code=industry)
        if self.request.query_params.get('active') == '1':
            qs = qs.filter(is_active=True)
        return qs


class PowerModelRuleViewSet(PowerConfigMixin, BaseModelViewSet):
    queryset = models.PowerModelRule.objects.all()
    serializer_class = PowerModelRuleSerializer
    audit_target_type = 'rule'


class PowerModelRuleVersionViewSet(BaseModelViewSet):
    queryset = models.PowerModelRuleVersion.objects.select_related('created_by').all()
    serializer_class = PowerModelRuleVersionSerializer
    permission_codes = 'power_config_view'
    http_method_names = ['get', 'head', 'options']

    def get_serializer_class(self):
        if self.action == 'list':
            return PowerModelRuleVersionListSerializer
        return PowerModelRuleVersionSerializer


class PowerModelAuditLogViewSet(BaseModelViewSet):
    queryset = models.PowerModelAuditLog.objects.select_related('operator').all()
    serializer_class = PowerModelAuditLogSerializer
    permission_codes = 'power_config_audit'
    http_method_names = ['get', 'head', 'options']


class PowerModelBootstrapView(APIView):
    authentication_classes = [CoreUserJWTAuthentication, ApiKeyAuthentication]
    permission_classes = [HasPermission]
    permission_codes = 'power_model_generate'

    def get(self, request):
        try:
            return Response(bootstrap_data())
        except PowerModelValidationError as exc:
            return Response({'detail': exc.detail, 'errors': exc.errors}, status=400)


class PowerModelPreviewView(APIView):
    authentication_classes = [CoreUserJWTAuthentication, ApiKeyAuthentication]
    permission_classes = [HasPermission]
    permission_codes = 'power_model_generate'

    def post(self, request):
        try:
            return Response(preview_payload(request.data))
        except PowerModelValidationError as exc:
            return Response({'detail': exc.detail, 'errors': exc.errors}, status=400)


class PowerModelRecordViewSet(BaseModelViewSet):
    queryset = models.PowerModelRecord.objects.select_related(
        'rule_version', 'created_by').all()
    serializer_class = PowerModelRecordSerializer
    permission_codes = 'power_model_list'
    action_permission_codes = {
        'create': 'power_model_save',
        'export': 'power_model_export',
        'backfill_plans': 'power_model_save',
    }
    http_method_names = ['get', 'post', 'head', 'options']

    def get_serializer_class(self):
        if self.action == 'list':
            return PowerModelRecordListSerializer
        return PowerModelRecordSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        keyword = (self.request.query_params.get('keyword') or '').strip()
        if keyword:
            qs = qs.filter(model_code__icontains=keyword)
        industry = self.request.query_params.get('industry')
        if industry:
            qs = qs.filter(industry_code=industry)
        created_by = self.request.query_params.get('created_by')
        if created_by:
            qs = qs.filter(created_by_id=created_by)
        date_from = self.request.query_params.get('date_from')
        date_to = self.request.query_params.get('date_to')
        if date_from:
            qs = qs.filter(created_at__date__gte=date_from)
        if date_to:
            qs = qs.filter(created_at__date__lte=date_to)
        version_no = self.request.query_params.get('version_no')
        if version_no:
            qs = qs.filter(rule_version__version_no=version_no)
        return qs

    def create(self, request, *args, **kwargs):
        try:
            record, result = create_record(
                request.data,
                user=getattr(request, 'user', None),
                remark=request.data.get('remark', ''),
            )
        except PowerModelValidationError as exc:
            return Response({'detail': exc.detail, 'errors': exc.errors}, status=400)
        except PowerModelDuplicateError as exc:
            return Response({
                'detail': '该型号已存在，不能重复保存',
                'record': PowerModelRecordSerializer(exc.record).data if exc.record else None,
            }, status=409)
        return Response(PowerModelRecordSerializer(record).data, status=201)

    @action(detail=False, methods=['post'], url_path='backfill-plans')
    def backfill_plans(self, request):
        try:
            result = backfill_records_from_plans(user=request.user)
        except PowerModelValidationError as exc:
            return Response({'detail': exc.detail, 'errors': exc.errors}, status=400)
        log_audit(
            request.user, 'import', 'power_model_record', '', after=result,
            remark='从生产计划匹配生成电源型号历史', ip=client_ip(request))
        return Response(result)

    @staticmethod
    def _excel_response(records):
        data = []
        for record in records:
            segments = (record.parameter_snapshot or {}).get('segments', [])
            values = {item.get('field_key'): item.get('code', '') for item in segments}
            data.append({
                '完整型号': record.model_code,
                '电源类型': values.get('power_type', ''),
                '一拖多数量': values.get('multi_count', ''),
                '额定功率': values.get('rating', ''),
                '拓扑结构': values.get('topology', ''),
                '控制方式': values.get('control_mode', ''),
                '最高工作频率/最大电流': values.get('output_value', ''),
                '调功方式': values.get('regulation_mode', ''),
                '应用行业': values.get('industry', ''),
                '附件编码': values.get('attachment', ''),
                '规则版本': record.rule_version.version_no if record.rule_version else '',
                '创建人': record.created_by.username if record.created_by else '',
                '创建时间': record.created_at.strftime('%Y-%m-%d %H:%M:%S') if record.created_at else '',
                '备注': record.remark or '',
            })
        df = pd.DataFrame(data)
        df = safe_excel_frame(df)
        output = BytesIO()
        df.to_excel(output, index=False, engine='openpyxl')
        output.seek(0)
        response = HttpResponse(
            output.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        filename = 'power_model_records_{}.xlsx'.format(
            datetime.datetime.now().strftime('%Y%m%d'))
        response['Content-Disposition'] = 'attachment; filename="{}"'.format(filename)
        return response

    @action(detail=False, methods=['get'], url_path='export')
    def export(self, request):
        return self._excel_response(self.filter_queryset(self.get_queryset()))
