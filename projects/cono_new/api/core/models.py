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


class MenuColumn(ModelBase):
    """网站栏目配置：只覆盖显示名称、同级排序和可见性，路径与权限保持稳定。"""
    path = models.CharField(
        max_length=100, unique=True, verbose_name='栏目路径')
    parent_path = models.CharField(
        max_length=100, blank=True, default='', verbose_name='父栏目路径')
    title = models.CharField(max_length=50, verbose_name='栏目名称')
    sort = models.IntegerField(default=0, verbose_name='排序')
    is_visible = models.BooleanField(default=True, verbose_name='是否显示')

    class Meta:
        db_table = 'menu_column'
        ordering = ['sort', 'id']
        verbose_name = '网站栏目'
        verbose_name_plural = verbose_name

    def __str__(self):
        return '{} ({})'.format(self.title, self.path)


class ProjectNameplate(ModelBase):
    """项目铭牌：记录某个项目产品的铭牌内容。

    电源功率和电源频率允许按项目覆盖，保存在本表；其余参数仍实时从
    ProductLabel 读取，不复制到本表。
    """
    plan = models.ForeignKey(
        Plan, on_delete=models.PROTECT, related_name='project_nameplates',
        verbose_name='项目产品')
    content = models.TextField(blank=True, default='', verbose_name='铭牌内容')
    order_number = models.CharField(
        max_length=50, blank=True, default='', verbose_name='订单号')
    power = models.CharField(
        max_length=20, blank=True, default='', verbose_name='电源功率(kW)')
    frequency = models.CharField(
        max_length=20, blank=True, default='', verbose_name='电源频率(kHz)')
    factory_date = models.DateField(
        null=True, blank=True, verbose_name='出厂日期')

    class Meta:
        db_table = 'project_nameplate'
        ordering = ['-id']
        verbose_name = '项目铭牌'
        verbose_name_plural = verbose_name

    def __str__(self):
        return '{} / {}'.format(
            self.plan.plan_number if self.plan_id else '',
            self.plan.product.model if self.plan_id and self.plan.product_id else '')
