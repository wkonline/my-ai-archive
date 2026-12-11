"""
API 后端模型层：直接复用 cono.models（与老版系统共享同一份数据库表）。
"""
from cono.models import *  # noqa: F401,F403
from cono.models import (
    ModelBase, Department, User, Customer, CustomerContact, Warehouse,
    ProductCategory, Product, ProductImage, Contract, Contract_Product,
    Collection, Invoice, Service, ServiceDetail, ReturnProduct,
    Plan, ReserveBatch, PlanQuantityLog, ProductionTask, ContractFile,
    ProductLabel, ProductDelivery,
    MyCompany, UserLog, AuthRole, AuthUserProfile, TEMP_CONTRACT_NUMBER,
    ProductArchive, FlowOut, FlowReturn, SerialTransition, FlowStatusLog,
    SystemSetting,
)


class ProjectFolder(ModelBase):
    """项目跟踪表目录索引：共享目录仍是唯一事实来源，这里只做查询/展示。"""
    contract = models.ForeignKey(
        Contract, null=True, blank=True, on_delete=models.CASCADE,
        related_name='project_folders', verbose_name='合同')
    relative_path = models.CharField(
        max_length=500, unique=True, verbose_name='相对路径')
    name = models.CharField(max_length=200, verbose_name='名称')
    parent_path = models.CharField(
        max_length=500, blank=True, default='', verbose_name='父路径')
    is_system = models.BooleanField(default=False, verbose_name='系统目录')
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='+', verbose_name='创建人')

    class Meta:
        db_table = 'project_folder'
        ordering = ['relative_path']

    def __str__(self):
        return self.relative_path


class ProjectDocument(ModelBase):
    """项目跟踪表文件索引。"""
    SOURCE_CHOICES = (
        ('web', '网站上传'),
        ('scan', '扫描发现'),
    )
    contract = models.ForeignKey(
        Contract, null=True, blank=True, on_delete=models.CASCADE,
        related_name='project_documents', verbose_name='合同')
    folder = models.ForeignKey(
        ProjectFolder, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='documents', verbose_name='所在目录')
    relative_path = models.CharField(
        max_length=500, unique=True, verbose_name='相对路径')
    filename = models.CharField(max_length=255, verbose_name='文件名')
    size = models.BigIntegerField(default=0, verbose_name='大小')
    mtime = models.DateTimeField(null=True, blank=True, verbose_name='文件修改时间')
    sha256 = models.CharField(
        max_length=64, blank=True, default='', verbose_name='SHA256')
    source = models.CharField(
        max_length=16, default='scan', choices=SOURCE_CHOICES, verbose_name='来源')
    uploaded_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='+', verbose_name='上传人')
    missing = models.BooleanField(default=False, verbose_name='文件缺失')

    class Meta:
        db_table = 'project_document'
        ordering = ['-mtime', 'filename']

    def __str__(self):
        return self.relative_path
