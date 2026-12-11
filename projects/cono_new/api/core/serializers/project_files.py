from django.db.models import Q
from rest_framework import serializers

from api.core import models


class ProjectFolderSerializer(serializers.ModelSerializer):
    file_count = serializers.SerializerMethodField()
    leaf = serializers.SerializerMethodField()

    class Meta:
        model = models.ProjectFolder
        fields = [
            'id', 'contract', 'relative_path', 'name', 'parent_path',
            'is_system', 'file_count', 'leaf', 'create_time',
        ]

    def get_file_count(self, obj):
        return models.ProjectDocument.objects.filter(
            Q(folder__relative_path=obj.relative_path) |
            Q(folder__relative_path__startswith=obj.relative_path + '/'),
            is_delete=False, missing=False).count()

    def get_leaf(self, obj):
        return not models.ProjectFolder.objects.filter(
            parent_path=obj.relative_path, is_delete=False).exists()


class ProjectDocumentSerializer(serializers.ModelSerializer):
    contract_number = serializers.SerializerMethodField()
    customer_name = serializers.SerializerMethodField()
    folder_name = serializers.SerializerMethodField()
    folder_path = serializers.SerializerMethodField()
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = models.ProjectDocument
        fields = [
            'id', 'contract', 'contract_number', 'customer_name', 'folder',
            'folder_name', 'folder_path', 'relative_path', 'filename',
            'size', 'mtime', 'sha256', 'source', 'uploaded_by', 'missing',
            'create_time', 'download_url',
        ]

    def get_contract_number(self, obj):
        return obj.contract.contract_number if obj.contract else ''

    def get_customer_name(self, obj):
        if obj.contract and obj.contract.customer:
            return obj.contract.customer.company_name
        return ''

    def get_folder_name(self, obj):
        return obj.folder.name if obj.folder else ''

    def get_folder_path(self, obj):
        return obj.folder.relative_path if obj.folder else ''

    def get_download_url(self, obj):
        return '/api/project-document/{}/download/'.format(obj.id)
