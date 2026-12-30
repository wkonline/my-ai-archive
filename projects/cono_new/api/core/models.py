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
    """项目跟踪表目录索引：共享目录仍是唯一事实来源，删除为物理删除。"""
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
    """项目跟踪表文件索引；删除为物理删除，外部文件消失用 missing=True 标记。"""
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


class ProjectWorkflow(ModelBase):
    """项目级生产交付工作流。

    一个合同或备用编号一条。项目进度以本表为根，阶段明细见 ProjectStage。
    产品级节点通过 ProjectStage.plan 关联到具体生产计划。
    """
    contract = models.ForeignKey(
        Contract, null=True, blank=True, on_delete=models.CASCADE,
        related_name='project_workflows', verbose_name='合同')
    reserve_batch = models.ForeignKey(
        ReserveBatch, null=True, blank=True, on_delete=models.CASCADE,
        related_name='project_workflows', verbose_name='备用编号')
    project_number = models.CharField(
        max_length=32, blank=True, default='', verbose_name='项目编号')
    current_phase = models.CharField(
        max_length=16, blank=True, default='plan', verbose_name='当前阶段')
    status = models.CharField(
        max_length=16, blank=True, default='active', verbose_name='项目状态')
    owner = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='+', verbose_name='项目负责人')
    planned_delivery = models.DateField(
        null=True, blank=True, verbose_name='计划交期')
    actual_delivery = models.DateField(
        null=True, blank=True, verbose_name='实际发货日期')
    remark = models.TextField(blank=True, default='', verbose_name='备注')

    class Meta:
        db_table = 'project_workflow'
        ordering = ['-id']
        verbose_name = '项目工作流'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.project_number or str(self.pk)


class ProjectStage(ModelBase):
    """项目进度阶段。

    scope_key 为 project 时是项目共享节点（图纸、BOM、采购等）；
    为 plan:<id> 时是产品级节点（主任务、铭牌、发货等）。
    """
    PHASE_CHOICES = (
        ('plan', '生产计划'),
        ('preparation', '项目筹备'),
        ('purchase', '采购'),
        ('production', '生产中'),
        ('packaging', '包装入库'),
        ('shipping', '客户发货'),
    )
    STATUS_CHOICES = (
        ('pending', '待处理'),
        ('in_progress', '进行中'),
        ('done', '已完成'),
        ('blocked', '阻塞'),
        ('skipped', '不适用'),
    )
    SOURCE_CHOICES = (
        ('auto', '自动'),
        ('manual', '人工'),
        ('backfill', '历史回填'),
    )

    workflow = models.ForeignKey(
        ProjectWorkflow, on_delete=models.CASCADE,
        related_name='stages', verbose_name='项目工作流')
    plan = models.ForeignKey(
        Plan, null=True, blank=True, on_delete=models.CASCADE,
        related_name='project_stages', verbose_name='生产计划')
    scope_key = models.CharField(
        max_length=64, default='project', verbose_name='作用域')
    phase = models.CharField(
        max_length=16, choices=PHASE_CHOICES, verbose_name='阶段')
    code = models.CharField(max_length=32, verbose_name='节点编码')
    label = models.CharField(max_length=32, verbose_name='节点名称')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='pending',
        verbose_name='状态')
    planned_date = models.DateField(
        null=True, blank=True, verbose_name='计划日期')
    actual_date = models.DateField(
        null=True, blank=True, verbose_name='实际日期')
    owner = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='+', verbose_name='责任人')
    confirmed_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='+', verbose_name='确认人')
    confirmed_at = models.DateTimeField(
        null=True, blank=True, verbose_name='确认时间')
    source = models.CharField(
        max_length=16, choices=SOURCE_CHOICES, default='auto',
        verbose_name='来源')
    block_reason = models.CharField(
        max_length=200, blank=True, default='', verbose_name='阻塞原因')
    remark = models.TextField(blank=True, default='', verbose_name='备注')
    sort = models.IntegerField(default=0, verbose_name='排序')

    class Meta:
        db_table = 'project_stage'
        ordering = ['sort', 'id']
        unique_together = (('workflow', 'scope_key', 'code'),)
        verbose_name = '项目阶段'
        verbose_name_plural = verbose_name

    def __str__(self):
        return '{} / {}'.format(self.workflow_id, self.code)


class ProjectStageLog(ModelBase):
    """项目阶段状态变更日志。"""
    workflow = models.ForeignKey(
        ProjectWorkflow, on_delete=models.CASCADE,
        related_name='stage_logs', verbose_name='项目工作流')
    stage = models.ForeignKey(
        ProjectStage, null=True, blank=True, on_delete=models.CASCADE,
        related_name='logs', verbose_name='项目阶段')
    from_status = models.CharField(
        max_length=16, blank=True, default='', verbose_name='原状态')
    to_status = models.CharField(
        max_length=16, blank=True, default='', verbose_name='新状态')
    operator = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='+', verbose_name='操作人')
    note = models.TextField(blank=True, default='', verbose_name='说明')

    class Meta:
        db_table = 'project_stage_log'
        ordering = ['-id']
        verbose_name = '项目阶段日志'
        verbose_name_plural = verbose_name

    def __str__(self):
        return '{} {} -> {}'.format(self.workflow_id, self.from_status, self.to_status)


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


class ApiCredential(ModelBase):
    """API 凭证：供外部系统调用接口时使用。

    Secret 只用于凭证管理，不在列表中返回；需要查看时走单独的 secret 动作。
    """
    name = models.CharField(max_length=100, verbose_name='名称')
    app_key = models.CharField(
        max_length=64, unique=True, verbose_name='API Key')
    # 兼容历史明文：新数据写入后立即清空，只保留哈希和脱敏提示。
    app_secret = models.CharField(
        max_length=128, blank=True, default='', verbose_name='API Secret')
    app_secret_hash = models.CharField(
        max_length=128, blank=True, default='', verbose_name='API Secret 哈希')
    app_secret_hint = models.CharField(
        max_length=16, blank=True, default='', verbose_name='API Secret 脱敏提示')
    role = models.CharField(
        max_length=32, default='upkeeper', verbose_name='权限角色',
        help_text='调用时按该角色的权限校验，不继承创建人权限')
    rate_limit_per_minute = models.PositiveIntegerField(
        default=120, verbose_name='每分钟限流',
        help_text='0 表示不限制；按单个凭证计数')
    allowed_ips = models.TextField(
        blank=True, default='', verbose_name='IP 白名单',
        help_text='留空不限制；支持每行或逗号分隔的 IP/CIDR')
    remark = models.TextField(blank=True, default='', verbose_name='备注')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    expires_at = models.DateTimeField(
        null=True, blank=True, verbose_name='过期时间')
    last_used_at = models.DateTimeField(
        null=True, blank=True, verbose_name='最后使用时间')
    created_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL,
        related_name='+', verbose_name='创建人')

    class Meta:
        db_table = 'api_credential'
        ordering = ['-id']
        verbose_name = 'API 凭证'
        verbose_name_plural = verbose_name

    def save(self, *args, **kwargs):
        from django.contrib.auth.hashers import make_password
        if self.app_secret and not self.app_secret_hash:
            self.app_secret_hash = make_password(self.app_secret)
            self.app_secret_hint = '{}****{}'.format(
                self.app_secret[:4], self.app_secret[-4:])
            self.app_secret = ''
            update_fields = kwargs.get('update_fields')
            if update_fields is not None:
                kwargs['update_fields'] = set(update_fields) | {
                    'app_secret', 'app_secret_hash', 'app_secret_hint'}
        return super().save(*args, **kwargs)

    def __str__(self):
        return '{} ({})'.format(self.name, self.app_key)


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
