import os

from django.db.models import Q
from django.http import FileResponse
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response

from api.core import models
from api.core import project_files
from api.core.serializers.project_files import (
    ProjectDocumentSerializer, ProjectFolderSerializer)
from api.core.views.base import BaseModelViewSet
from cono.tools.plan_categories import production_plan_category_q


def _has_power_plan(contract):
    return models.Plan.objects.filter(
        contract=contract, is_delete=False,
    ).filter(
        production_plan_category_q('productcategory'),
    ).exists()


class ProjectFolderViewSet(BaseModelViewSet):
    queryset = models.ProjectFolder.objects.all()
    serializer_class = ProjectFolderSerializer
    permission_codes = 'project_file_list'
    action_permission_codes = {
        'create': ['project_file_upload'],
        'update': ['project_file_edit'],
        'partial_update': ['project_file_edit'],
        'destroy': ['project_file_delete'],
        'tree': ['project_file_list'],
        'root': ['project_file_list'],
        'children': ['project_file_list'],
        'contracts': ['project_file_list'],
    }

    def get_queryset(self):
        qs = super().get_queryset().filter(
            Q(contract__plans__is_delete=False),
            production_plan_category_q('contract__plans__productcategory'),
        ).distinct()
        contract = self.request.query_params.get('contract')
        if contract:
            qs = qs.filter(contract_id=contract)
        return qs.order_by('relative_path')

    @action(detail=False, methods=['get'])
    def tree(self, request):
        contract_id = request.query_params.get('contract')
        if not contract_id:
            return Response({'detail': '请选择合同'}, status=400)
        contract = models.Contract.objects.filter(
            pk=contract_id, is_delete=False).first()
        if contract is None:
            return Response({'detail': '合同不存在'}, status=404)
        if not _has_power_plan(contract):
            return Response({'detail': '该项目没有电源产品'}, status=404)
        return Response(project_files.folder_tree(contract))

    @action(detail=False, methods=['get'])
    def root(self, request):
        contract = self._contract_or_error(request.query_params.get('contract'))
        if isinstance(contract, Response):
            return contract
        relative = project_files.contract_folder(contract)
        folder = models.ProjectFolder.objects.filter(
            contract=contract, relative_path=relative, is_delete=False).first()
        if folder is None:
            # 目录被外部改过名时，用“合同 + 年度”兜底找主目录
            folder = models.ProjectFolder.objects.filter(
                contract=contract, parent_path=os.path.dirname(relative),
                is_delete=False).first()
        if folder is None:
            return Response(None)
        return Response(self.get_serializer(folder).data)

    @action(detail=False, methods=['get'])
    def children(self, request):
        contract = self._contract_or_error(request.query_params.get('contract'))
        if isinstance(contract, Response):
            return contract
        parent = request.query_params.get('folder') or ''
        qs = models.ProjectFolder.objects.filter(
            contract=contract, parent_path=parent, is_delete=False,
        ).order_by('-is_system', 'relative_path')
        return Response(self.get_serializer(qs, many=True).data)

    def _contract_or_error(self, contract_id):
        if not contract_id:
            return Response({'detail': '请选择合同'}, status=400)
        contract = models.Contract.objects.filter(
            pk=contract_id, is_delete=False).first()
        if contract is None:
            return Response({'detail': '合同不存在'}, status=404)
        if not _has_power_plan(contract):
            return Response({'detail': '该项目没有电源产品'}, status=404)
        return contract

    @action(detail=False, methods=['get'])
    def contracts(self, request):
        """合同下拉：只返回含电源产品生产计划的合同，用 project_file_list 权限。"""
        qs = models.Contract.objects.filter(
            Q(is_delete=False, plans__is_delete=False),
            production_plan_category_q('plans__productcategory'),
        ).distinct().select_related('customer').order_by('-order_number')
        keyword = (request.query_params.get('keyword') or '').strip()
        if keyword:
            qs = qs.filter(contract_number__icontains=keyword) | qs.filter(
                customer__company_name__icontains=keyword)
        return Response([
            {
                'id': c.id,
                'contract_number': c.contract_number,
                'customer_name': c.customer.company_name if c.customer else '',
                'order_number': c.order_number,
                'date': c.date,
            }
            for c in qs[:500]
        ])

    def create(self, request, *args, **kwargs):
        contract_id = request.data.get('contract')
        parent = request.data.get('parent') or ''
        name = request.data.get('name') or ''
        if not contract_id or not name:
            return Response({'detail': '请选择合同并填写文件夹名称'}, status=400)
        contract = models.Contract.objects.filter(
            pk=contract_id, is_delete=False).first()
        if contract is None:
            return Response({'detail': '合同不存在'}, status=404)
        if not _has_power_plan(contract):
            return Response({'detail': '该项目没有电源产品'}, status=404)
        try:
            folder = project_files.create_folder(
                contract, parent, name, request.user)
        except ValueError as e:
            return Response({'detail': str(e)}, status=400)
        return Response(self.get_serializer(folder).data, status=201)

    def partial_update(self, request, *args, **kwargs):
        folder = self.get_object()
        name = request.data.get('name')
        if not name:
            return Response({'detail': '请填写新的文件夹名称'}, status=400)
        try:
            project_files.rename_path(folder, name, request.user)
        except ValueError as e:
            return Response({'detail': str(e)}, status=400)
        return Response(self.get_serializer(folder).data)

    def destroy(self, request, *args, **kwargs):
        folder = self.get_object()
        try:
            project_files.delete_path(folder)
        except ValueError as e:
            return Response({'detail': str(e)}, status=400)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProjectDocumentViewSet(BaseModelViewSet):
    queryset = models.ProjectDocument.objects.all()
    serializer_class = ProjectDocumentSerializer
    permission_codes = 'project_file_list'
    action_permission_codes = {
        'upload': ['project_file_upload'],
        'update': ['project_file_edit'],
        'partial_update': ['project_file_edit'],
        'destroy': ['project_file_delete'],
        'scan': ['project_file_list'],
        'download': ['project_file_download'],
    }

    def get_queryset(self):
        qs = project_files.document_queryset(
            contract=self.request.query_params.get('contract'),
            folder=self.request.query_params.get('folder'),
            keyword=self.request.query_params.get('keyword'),
        )
        return qs.filter(
            Q(contract__plans__is_delete=False),
            production_plan_category_q('contract__plans__productcategory'),
        ).distinct()

    @action(detail=False, methods=['post'])
    def upload(self, request):
        contract_id = request.data.get('contract')
        folder = request.data.get('folder') or ''
        upload = request.FILES.get('file')
        overwrite = str(request.data.get('overwrite', '')).lower() in (
            '1', 'true', 'yes', 'on')
        if not contract_id or not upload:
            return Response({'detail': '请选择合同和文件'}, status=400)
        contract = models.Contract.objects.filter(
            pk=contract_id, is_delete=False).first()
        if contract is None:
            return Response({'detail': '合同不存在'}, status=404)
        if not _has_power_plan(contract):
            return Response({'detail': '该项目没有电源产品'}, status=404)
        try:
            doc = project_files.upload_file(
                contract, folder, upload, overwrite=overwrite,
                user=request.user)
        except ValueError as e:
            return Response({'detail': str(e)}, status=400)
        return Response(self.get_serializer(doc).data,
                        status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['post'])
    def scan(self, request):
        contract_id = request.data.get('contract') or request.query_params.get('contract')
        contract = None
        if contract_id:
            contract = models.Contract.objects.filter(
                pk=contract_id, is_delete=False).first()
            if contract is None:
                return Response({'detail': '合同不存在'}, status=404)
            if not _has_power_plan(contract):
                return Response({'detail': '该项目没有电源产品'}, status=404)
            # 合同目录/固定子目录缺失时补建，保证树里始终能看到二级目录
            project_files.ensure_contract_folder(contract, request.user)
        stats, unmatched = project_files.scan_project_files(contract=contract)
        return Response({'stats': stats, 'unmatched': unmatched})

    def partial_update(self, request, *args, **kwargs):
        doc = self.get_object()
        name = request.data.get('name')
        if not name:
            return Response({'detail': '请填写新的文件名'}, status=400)
        try:
            project_files.rename_path(doc, name, request.user)
        except ValueError as e:
            return Response({'detail': str(e)}, status=400)
        return Response(self.get_serializer(doc).data)

    def destroy(self, request, *args, **kwargs):
        doc = self.get_object()
        try:
            project_files.delete_path(doc)
        except ValueError as e:
            return Response({'detail': str(e)}, status=400)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['get'])
    def download(self, request, pk=None):
        doc = self.get_object()
        if doc.missing:
            return Response({'detail': '文件不存在'}, status=404)
        try:
            path = project_files.safe_join(doc.relative_path)
        except ValueError:
            return Response({'detail': '非法路径'}, status=400)
        if not os.path.isfile(path):
            return Response({'detail': '文件不存在'}, status=404)
        return FileResponse(
            open(path, 'rb'), as_attachment=True, filename=doc.filename)
