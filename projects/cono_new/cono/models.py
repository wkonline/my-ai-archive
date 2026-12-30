from django.core.validators import MinValueValidator
from django.db import models
import datetime
import os
import re
import uuid
from decimal import Decimal

# 无合同临时计划使用的备用合同编号
TEMP_CONTRACT_NUMBER = 'No_Order_Stocking'

# 售后返件待返件列表只处理 2025 年起的维修单，更早的未返件历史数据不再打扰日常操作
RETURN_PRODUCT_START_DATE = datetime.date(2025, 1, 1)


# 抽象模型基类
class ModelBase(models.Model):
    """
    抽象模型基类
    """
    #创建时间
    create_time = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    #更新时间
    update_time = models.DateTimeField(auto_now=True, verbose_name="更新时间")
    #是否删除
    is_delete = models.BooleanField(verbose_name="是否删除", default=False)

    class Meta:
        # 抽象模型
        abstract = True

    # def delete(self, using=None, keep_parents=False):
    #     """
    #     重写delete方法来实现虚拟删除
    #     """
    #     self.is_deleted = True
    #     self.save()
    #
    # def restore(self):
    #     """
    #     恢复被虚拟删除的记录
    #     """
    #     self.is_deleted = False
    #     self.save()

#部门表
class Department(models.Model):
    """ 部门表 """
    # 部门名称，假设每个部门名称都是唯一的
    title = models.CharField(verbose_name="部门", max_length=16, unique=True, db_index=True)
    # 部门描述，可以为空
    description = models.CharField(verbose_name="部门描述", max_length=128, blank=True, null=True)

    class Meta:
        # 定义数据库表名为'department'
        db_table = 'department'
        # 设置默认排序字段为标题
        ordering = ['title']
    def __str__(self):
        return self.title

#员工表
class User(models.Model):
    """ 员工表 """
    # 角色：实际可选值以 auth_role 表为准，这里只保留内置角色的中文名做兜底显示。
    # 不再使用 choices 限制，否则自定义角色无法保存（DRF/表单会按固定选项校验）。
    ROLE_CHOICES = (
        ('admin', "管理员"),
        ('saler', "业务员"),
        ('servicer', "客户经理"),
        ('upkeeper', "售后服务"),
        ('finance', "财务经理"),
    )
    role = models.CharField(verbose_name="角色", max_length=32, default="upkeeper")
    # 员工姓名
    username = models.CharField(verbose_name="用户名",max_length=16)
    # 员工登录密码
    password = models.CharField(verbose_name="密码",max_length=128)
    # 性别
    GENDER_CHOICES = (
        (1, "男"),
        (2, "女"),
    )
    gender = models.IntegerField(verbose_name="性别", choices=GENDER_CHOICES,default=1)
    # 身份证号，假设为18位,唯一性
    id_number = models.CharField(verbose_name="身份证号",max_length=18, unique=True)
    # 手机
    phone = models.CharField(verbose_name="手机",max_length=11)
    # 地址
    address = models.CharField(verbose_name= "地址",max_length=128)
    # 关联到Department模型
    department = models.ForeignKey(to=Department,verbose_name="部门", on_delete=models.PROTECT)
    # 入职时间
    create_date = models.DateField(verbose_name="入职时间")
    # 头像：系统头像 /avatars/xxx.svg，或上传头像 /media/avatars/xxx.png
    avatar = models.CharField(verbose_name="头像", max_length=255, blank=True, null=True)

    class Meta:
        # 定义数据库表名为'user'
        db_table = 'user'
        indexes = [
            models.Index(fields=['username'], name='user_username_idx'),
        ]
    @property
    def is_authenticated(self):
        return True

    @property
    def is_anonymous(self):
        return False

    @property
    def role_display(self):
        """角色中文名：优先用 auth_role 表里配置的名称，兼容自定义角色。"""
        from cono.tools.auth_profile import role_display_name
        return role_display_name(self.role)

    def __str__(self):
        # 返回员工姓名
        return self.username

#客户表
class Customer(ModelBase):
    """ 客户表 """
    # 客户名称
    company_name = models.CharField(verbose_name="客户名称", max_length=64)
    # 联系人
    contact_person = models.CharField(verbose_name="联系人", max_length=16,blank=True, null=True)
    # 手机
    phone = models.CharField(verbose_name="电话", max_length=20,blank=True, null=True)
    # 地址
    address = models.CharField(verbose_name="地址", max_length=128,blank=True, null=True)
    # 业务员
    saler = models.ForeignKey(verbose_name="业务员", to="User", default=1, on_delete=models.PROTECT)
    # 开票资料：税号、账号、开户行、开户行号
    tax_number = models.CharField(verbose_name="税号", max_length=32, blank=True, null=True)
    bank_account = models.CharField(verbose_name="账号", max_length=64, blank=True, null=True)
    bank_name = models.CharField(verbose_name="开户行", max_length=64, blank=True, null=True)
    bank_code = models.CharField(verbose_name="开户行号", max_length=32, blank=True, null=True)

    class Meta:
        # 定义数据库表名为'customer'
        db_table = 'customer'
    def __str__(self):
        # 返回客户名称
        return self.company_name

    @property
    def primary_contact(self):
        # contacts 默认按 -is_primary, id 排序，有预取时直接走缓存
        return self.contacts.first()

    @property
    def primary_contact_name(self):
        contact = self.primary_contact
        if contact:
            return contact.name or ''
        return self.contact_person or ''

    @property
    def primary_contact_phone(self):
        contact = self.primary_contact
        if contact:
            return contact.phone or ''
        return self.phone or ''

#客户联系人
class CustomerContactManager(models.Manager):
    """默认过滤掉软删除的联系人，调用方无需关心 is_delete。"""

    def get_queryset(self):
        return super().get_queryset().filter(is_delete=False)


class CustomerContact(ModelBase):
    """ 客户联系人（一个客户可以有 0 到多个） """
    # 所属客户
    customer = models.ForeignKey(verbose_name="客户", to="Customer", on_delete=models.CASCADE,
                                 related_name="contacts")
    # 联系人姓名
    name = models.CharField(verbose_name="联系人", max_length=32)
    # 电话，允许存座机加分机等多个号码
    phone = models.CharField(verbose_name="电话", max_length=32, blank=True, null=True)
    # 职务，如采购、技术、财务
    title = models.CharField(verbose_name="职务", max_length=32, blank=True, null=True)
    # 主联系人：同一客户只应有一个，由接口层维护
    is_primary = models.BooleanField(verbose_name="主联系人", default=False)
    # 备注
    remark = models.CharField(verbose_name="备注", max_length=128, blank=True, null=True)

    objects = CustomerContactManager()
    all_objects = models.Manager()

    class Meta:
        db_table = 'customer_contact'
        ordering = ['-is_primary', 'id']

    def __str__(self):
        return '{} ({})'.format(self.name, self.phone or '')

#仓库
class Warehouse(models.Model):
    """ 仓库 """
    # 仓库名称
    name = models.CharField(max_length=32, verbose_name="仓库名称")
    # 仓库地址
    address = models.CharField(max_length=128,verbose_name="仓库地址")

    class Meta:
        # 定义数据库表名为'warehouse'
        db_table = 'warehouse'

    def __str__(self):
        return self.name

#产品名称
class ProductCategory(models.Model):
    """ 产品名称 """
    # 产品名称
    name = models.CharField(verbose_name='产品名称',max_length=32)
    # 产品描述
    description = models.CharField(verbose_name='产品描述',max_length=64,blank=True, null=True)

    class Meta:
        # 定义数据库表名为'productcategory'
        db_table = 'productcategory'
    def __str__(self):
        # 返回产品名称
        return self.name

#产品型号
class Product(models.Model):
    """ 产品型号 """
    POWER_CATEGORY_UNITS = {
        '感应加热电源': '台',
        '感应斩波电源': '台',
    }
    DEFAULT_UNIT = 'Pic'

    # 产品名称
    productcategory = models.ForeignKey(verbose_name="产品名称", to="ProductCategory", on_delete=models.PROTECT)
    # 产品型号
    model = models.CharField(verbose_name='产品型号', max_length=32, unique=True)
    # 所属仓库
    warehouse = models.ForeignKey(verbose_name="属于的仓库", to="Warehouse", on_delete=models.PROTECT)
    #详细信息
    description = models.CharField(verbose_name='产品描述', max_length=128, blank=True, null=True)
    # 单位：电源类默认台，其他产品默认 Pic；留空时由 save() 按分类补齐
    unit = models.CharField(verbose_name='单位', max_length=16, blank=True, default='')

    class Meta:
        # 定义数据库表名为'product'
        db_table = 'product'

    def save(self, *args, **kwargs):
        if not self.unit:
            category_name = self.productcategory.name if self.productcategory_id else ''
            self.unit = self.POWER_CATEGORY_UNITS.get(category_name, self.DEFAULT_UNIT)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.model

# 产品图片上传路径：media/product_images/<产品ID>/<uuid>.<扩展名>
def product_image_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    if ext not in {'.jpg', '.jpeg', '.png', '.webp'}:
        ext = '.jpg'
    return 'product_images/{}/{}{}'.format(instance.product_id, uuid.uuid4().hex, ext)


class ProductImage(models.Model):
    """产品图片附件"""
    product = models.ForeignKey(verbose_name='产品', to='Product',
                                on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(verbose_name='产品图片', upload_to=product_image_path)
    sort = models.IntegerField(verbose_name='排序', default=0)
    create_time = models.DateTimeField(verbose_name='上传时间', auto_now_add=True)

    class Meta:
        db_table = 'product_image'
        ordering = ['sort', 'id']

    def __str__(self):
        return '{} - {}'.format(self.product_id, os.path.basename(self.image.name))

#合同附件上传路径：media/contract/<年份>/<序号>-<合同号>-<客户名称>.<扩展名>
def contract_attachment_path(instance, filename):
    year = instance.date.year if instance.date else datetime.date.today().year
    customer_name = ''
    if instance.customer_id:
        customer = Customer.objects.filter(id=instance.customer_id).first()
        if customer:
            customer_name = customer.company_name
    base, ext = os.path.splitext(filename)
    fname = "{}-{}-{}".format(instance.order_number, instance.contract_number, customer_name)
    fname = re.sub(r'[\\/:*?"<>|\s]+', '_', fname).strip('_') or "contract"
    return "contract/{}/{}{}".format(year, fname, ext or "")

#合同跟踪表
class Contract(ModelBase):
    """ 合同跟踪表 """
    #合同顺序号
    order_number = models.IntegerField(verbose_name="合同号",validators=[MinValueValidator(1)],default=1)
    # 合同日期
    date = models.DateField(verbose_name="日期")
    # 客户名称
    customer = models.ForeignKey(verbose_name="客户名称" ,to="Customer",on_delete=models.PROTECT)
    # 合同编号
    contract_number = models.CharField(verbose_name="合同号码",max_length=20, unique=True)
    # 合同数量
    quantity = models.IntegerField(verbose_name="合同数量",default=1)
    # 合同金额
    total_price = models.DecimalField(verbose_name="合同金额", max_digits=10, decimal_places=2,default=0.00)
    # 货款完结状态
    payment_completed = models.BooleanField(default=False, verbose_name="货款完结状态")
    # 发票完结状态
    invoice_completed = models.BooleanField(default=False, verbose_name="发票完结状态")
    # 历史合同没有逐条发货记录时，用该标记表示发货已完结
    shipping_completed = models.BooleanField(default=False, verbose_name="发货完结状态")
    # 合同附件
    attachment = models.FileField(upload_to=contract_attachment_path, verbose_name="合同附件", blank=True, null=True)
    # 合同备注，可记录改合同等信息，非必填
    remark = models.TextField(verbose_name="备注", blank=True, null=True)

    class Meta:
        # 定义数据库表名为'contract'
        db_table = 'contract'
        indexes = [
            models.Index(fields=['is_delete', 'date'], name='contract_del_date_idx'),
            models.Index(fields=['customer', 'is_delete'], name='contract_cust_del_idx'),
        ]

    # 返回合同编号
    def __str__(self):
        return str(self.contract_number)
    # 计算合同已收金额（软删除的回款不计入）
    def total_collection(self):
        cached = getattr(self, '_prefetched_objects_cache', {}).get('collection_set')
        if cached is not None:
            return sum((item.amount for item in cached if not item.is_delete), 0)
        return self.collection_set.filter(is_delete=False).aggregate(
            models.Sum('amount'))['amount__sum'] or 0
    # 合同已开发票金额（软删除的发票不计入）
    def total_invoice(self):
        cached = getattr(self, '_prefetched_objects_cache', {}).get('invoice_set')
        if cached is not None:
            return sum((item.amount for item in cached if not item.is_delete), 0)
        return self.invoice_set.filter(is_delete=False).aggregate(
            models.Sum('amount'))['amount__sum'] or 0

    # 合同回款百分比
    def collection_ratio(self):
        total_paid = self.total_collection()
        if self.total_price == 0:
            return 0
        return (total_paid / self.total_price) * 100
    # 合同发票百分比
    def invoice_ratio(self):
        total_invoiced = self.total_invoice()
        if self.total_price == 0:
            return 0
        return (total_invoiced / self.total_price) * 100
    # 合同未收金额
    def outstanding_balance(self):
        return self.total_price - self.total_collection()
    # 更新回款完结状态
    def update_payment_completed_status(self):
        # 计算已付款金额（必须排除软删除的回款，否则删掉的回款仍然算已收）
        total_paid = Collection.objects.filter(
            contract=self, is_delete=False
        ).aggregate(models.Sum('amount'))['amount__sum'] or 0
        # 更新完结状态：用 update 避免再次触发 save 造成递归
        self.payment_completed = total_paid >= self.total_price
        Contract.objects.filter(pk=self.pk).update(
            payment_completed=self.payment_completed)
    # 更新发票完结状态
    def update_invoice_completed_status(self):
        # 计算已开票金额（排除软删除的发票）
        total_paid = Invoice.objects.filter(
            contract=self, is_delete=False
        ).aggregate(models.Sum('amount'))['amount__sum'] or 0
        # 更新完结状态
        self.invoice_completed = total_paid >= self.total_price
        Contract.objects.filter(pk=self.pk).update(
            invoice_completed=self.invoice_completed)
    # 按合同产品明细重算合同数量/金额，并同步回款/开票完结状态
    def refresh_totals(self):
        totals = self.contract_product_set.aggregate(
            quantity=models.Sum('quantity'),
            total_price=models.Sum('total_price'),
        )
        self.quantity = totals['quantity'] or 0
        self.total_price = totals['total_price'] or Decimal('0.00')
        Contract.objects.filter(pk=self.pk).update(
            quantity=self.quantity, total_price=self.total_price)
        self.update_payment_completed_status()
        self.update_invoice_completed_status()

#合同产品表
class Contract_Product(models.Model):
    # 合同编号
    contract = models.ForeignKey(verbose_name="合同编号", to="Contract", on_delete=models.PROTECT)
    # 产品名称
    category = models.ForeignKey(verbose_name="产品名称", to="ProductCategory", on_delete=models.PROTECT)
    # 产品型号
    product = models.ForeignKey(verbose_name="产品型号", to="Product", on_delete=models.PROTECT)
    #是维修还是销售
    contract_type = models.CharField(verbose_name="合同类型", max_length=16, choices=(("sale", "销售服务"), ("repair", "维修服务")),default="sale")
    # 产品数量 正数
    quantity = models.IntegerField(verbose_name="数量" ,validators=[MinValueValidator(1)])
    # 产品单价
    price = models.DecimalField(verbose_name="产品单价", max_digits=10, decimal_places=2)
    # 产品总价
    total_price = models.DecimalField(verbose_name="产品总价", max_digits=10, decimal_places=2)
    # 备注
    description = models.CharField(verbose_name="备注", max_length=128, blank=True, null=True)

    class Meta:
        # 定义数据库表名为'contract_product'
        db_table = 'contract_product'

    def __str__(self):
        # 返回合同编号
        return str(self.contract)

#产品报价单
class Quotation(ModelBase):
    """ 产品报价单表 """
    # 报价日期
    date = models.DateField(verbose_name="日期")
    # 客户名称
    customer = models.ForeignKey(verbose_name="客户名称", to="Customer", on_delete=models.PROTECT)
    # 报价总金额
    total_amount = models.DecimalField(
        verbose_name="报价总金额", max_digits=12, decimal_places=2, default=0)

    class Meta:
        db_table = 'quotation'
        ordering = ['-date', '-id']
        indexes = [
            models.Index(fields=['is_delete', 'date'], name='quotation_del_date_idx'),
        ]

    def __str__(self):
        return f'报价单 {self.id}'


class QuotationItem(ModelBase):
    """ 产品报价单明细 """
    SERVICE_TYPE_CHOICES = (
        ("sale", "销售服务"),
        ("repair", "维修服务"),
    )
    quotation = models.ForeignKey(
        verbose_name="报价单", to="Quotation", on_delete=models.CASCADE,
        related_name="items")
    # 产品名称
    productcategory = models.ForeignKey(
        verbose_name="产品名称", to="ProductCategory", on_delete=models.PROTECT)
    # 产品型号
    product = models.ForeignKey(
        verbose_name="产品型号", to="Product", on_delete=models.PROTECT)
    # 销售服务 / 维修服务
    service_type = models.CharField(
        verbose_name="服务类型", max_length=16,
        choices=SERVICE_TYPE_CHOICES, default="sale")
    # 数量
    quantity = models.IntegerField(
        verbose_name="数量", validators=[MinValueValidator(1)])
    # 单价
    unit_price = models.DecimalField(
        verbose_name="单价", max_digits=10, decimal_places=2)
    # 金额
    amount = models.DecimalField(
        verbose_name="金额", max_digits=12, decimal_places=2)
    # 备注
    remark = models.CharField(
        verbose_name="备注", max_length=128, blank=True, null=True)

    class Meta:
        db_table = 'quotation_item'
        ordering = ['id']

    def __str__(self):
        return f'{self.quotation_id}-{self.product_id}'


#合同回款表
class Collection(ModelBase):
    """ 回款表 """
    # 合同编号
    contract = models.ForeignKey(verbose_name="合同编号", to="Contract", on_delete=models.PROTECT)
    # 回款日期
    date = models.DateField(verbose_name="回款日期", )
    # 回款金额
    amount = models.DecimalField(verbose_name="回款金额", max_digits=10, decimal_places=2)
    # 回款方式
    collection_method_choices = (
        (1, "电汇"),
        (2, "银承"),
        (3, "现金"),
        (4, "万纳信"),
        (5, "迪链")
    )
    collection_method = models.IntegerField(verbose_name="回款方式", choices=collection_method_choices, default=1)

    class Meta:
        # 定义数据库表名为'collection'
        db_table = 'collection'
        indexes = [
            models.Index(fields=['contract', 'is_delete'], name='collection_ct_del_idx'),
            models.Index(fields=['date'], name='collection_date_idx'),
        ]

    # 更新合同状态
    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        self.contract.update_payment_completed_status()

    def __str__(self):
        return f"Collection {self.id} for Contract {self.contract.contract_number}"

#合同发票
class Invoice(ModelBase):
    """ 发票登记表 """
    #日期
    date = models.DateField(verbose_name="日期")
    #合同编号
    contract = models.ForeignKey(verbose_name="合同编号", to="Contract", on_delete=models.PROTECT)
    #发票号码
    invoice_number = models.CharField(verbose_name="发票号码", max_length=20)
    #开票金额
    amount = models.DecimalField(verbose_name="开票金额", max_digits=10, decimal_places=2)
    #开票人
    invoice_man = models.ForeignKey(verbose_name="开票人", to="User", on_delete=models.PROTECT)
    class Meta:
        # 定义数据库表名为'invoice'
        db_table = 'invoice'
        indexes = [
            models.Index(fields=['contract', 'is_delete'], name='invoice_ct_del_idx'),
            models.Index(fields=['date'], name='invoice_date_idx'),
            models.Index(fields=['invoice_number'], name='invoice_number_idx'),
        ]

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        self.contract.update_invoice_completed_status()

    def __str__(self):
        return f"Invoice {self.id} for Contract {self.contract.contract_number}"

# 售后服务
class Service(ModelBase):
    """ 服务表 """
    # 客户名称
    customer = models.ForeignKey(verbose_name="客户名称", to="Customer", on_delete=models.PROTECT)
    # 产品名称
    productcategory = models.ForeignKey(verbose_name="产品名称", to="ProductCategory", on_delete=models.PROTECT)
    # 产品型号
    product = models.ForeignKey(verbose_name="产品型号", to="Product", on_delete=models.PROTECT)
    #维修编号（唯一：并发开单时靠数据库兜底，应用层重试）
    service_number = models.CharField(verbose_name="维修编号", max_length=20, unique=True)
    #产品编号（与售后流转的产品档案序列号是同一个号，长度对齐 ProductArchive.serial_number）
    product_number = models.CharField(verbose_name="产品编号", max_length=64, blank=True, null=True)
    WARRANTY_CHOICES = (
        (1, "质保外"),
        (2, "质保内"),
    )
    # 质保状态
    warranty = models.IntegerField(verbose_name="质保状态", choices=WARRANTY_CHOICES, default=1)
    #售后完结
    WARRANTY_END_CHOICES = (
        (1, "正在维修"),
        (2, "维修完成"),
    )
    # 售后完结状态
    warranty_end = models.IntegerField(verbose_name="售后完结", choices=WARRANTY_END_CHOICES, default=1)
    #返件状态
    RETURN_CHOICES = (
        (1, "未发货"),
        (2, "已发货"),
    )
    return_status = models.IntegerField(verbose_name="返件状态", choices=RETURN_CHOICES, default=1)

    @classmethod
    def pending_return_services(cls):
        """维修完成、尚未返件，且属于 2025 年起的维修单。"""
        return cls.objects.filter(
            is_delete=False, warranty_end=2, return_status=1,
            date__gte=RETURN_PRODUCT_START_DATE)

    #接收日期
    date = models.DateField(verbose_name="接收日期")
    #责任人
    repairman = models.ForeignKey(verbose_name="责任人", to="User", on_delete=models.PROTECT,default=17)
    #备注
    description = models.CharField(verbose_name="备注", max_length=128, blank=True, null=True)

    class Meta:
        # 定义数据库表名为'service'
        db_table = 'service'

    def __str__(self):
        return str(self.service_number)

#售后维修
class ServiceDetail(ModelBase):
    """ 服务明细表 """
    #服务编号
    service = models.ForeignKey(verbose_name="维修编号", to="Service", on_delete=models.PROTECT)
    #产品名称
    productcategory = models.ForeignKey(verbose_name="产品名称", to="ProductCategory", on_delete=models.PROTECT,blank=True, null=True)
    #产品型号
    product = models.ForeignKey(verbose_name="产品型号", to="Product", on_delete=models.PROTECT,blank=True, null=True)
    #维修人
    repairman = models.ForeignKey(verbose_name="维修人", to="User", on_delete=models.PROTECT)
    #故障现象
    fault_text = models.TextField(verbose_name="故障现象")
    #故障原因
    fault_reason = models.TextField(verbose_name="故障原因")
    #维修方法
    repair_method = models.TextField(verbose_name="维修方法")
    #维修时间
    repair_date = models.DateField(verbose_name="维修完成时间")
    class Meta:
        db_table = 'service_detail'
    def __str__(self):
        return str(self.service)

#售后返件
class ReturnProduct(ModelBase):
    """ 售后返件登记表 """
    #服务编号
    service = models.ForeignKey(verbose_name="维修编号", to="Service", on_delete=models.PROTECT,)
    #自动日期
    date = models.DateField(verbose_name="日期")
    #发货人
    user = models.ForeignKey(verbose_name="发货人", to="User", on_delete=models.PROTECT,default=17)
    #备注
    remark = models.TextField(verbose_name="备注", blank=True, null=True)
    class Meta:
        db_table = 'return_product'

#备用编号批次：无合同计划的临时身份，等正式合同到了再关联
class ReserveBatch(ModelBase):
    """ 备用编号批次

    合同还没签下来时先按备用编号排产，一个备用编号对应一批计划行。
    合同到位后把 contract 填上，批次下的计划行随之改挂正式合同，
    code 保留不清空，作为「这批货当初按哪个编号备的」的审计线索。
    """
    # 备用编号，手工录入，全库唯一（含与合同编号跨表查重）
    code = models.CharField(verbose_name="备用编号", max_length=20, unique=True)
    # 关联的正式合同，未关联时为空
    contract = models.ForeignKey(verbose_name="关联合同", to="Contract", on_delete=models.PROTECT,
                                 blank=True, null=True, related_name='reserve_batches')
    # 关联时间与关联人
    linked_at = models.DateTimeField(verbose_name="关联时间", blank=True, null=True)
    linked_by = models.ForeignKey(verbose_name="关联人", to="User", on_delete=models.PROTECT,
                                  blank=True, null=True, related_name='linked_reserve_batches')

    class Meta:
        db_table = 'reserve_batch'
        ordering = ['-id']

    def __str__(self):
        return str(self.code)

#生产计划表
class Plan(ModelBase):
    """ 生产计划表 """
    #合同编号：无合同时为空，改用 reserve_batch 标识
    contract = models.ForeignKey(verbose_name="合同编号", to="Contract", on_delete=models.PROTECT,
                                 blank=True, null=True, related_name='plans')
    #备用编号批次
    reserve_batch = models.ForeignKey(verbose_name="备用编号", to="ReserveBatch", on_delete=models.PROTECT,
                                      blank=True, null=True, related_name='plans')
    # 旧版备用编号文本列，仅供老程序（8000）读取，三期下线后删除
    contract_reserve = models.CharField(verbose_name="备用编号", max_length=20,blank=True, null=True)
    #产品名称
    productcategory = models.ForeignKey(verbose_name="产品名称", to="ProductCategory", on_delete=models.PROTECT)
    #产品型号
    product = models.ForeignKey(verbose_name="产品型号", to="Product", on_delete=models.PROTECT)
    #数量
    quantity = models.IntegerField(verbose_name="数量",validators=[MinValueValidator(1)])
    #制单人
    production_man = models.ForeignKey(verbose_name="制单人", to="User", on_delete=models.PROTECT,default=1)
    #单位
    UNIT_CHOICES = (
        (1, "台"),
        (2, "套"),
        (3, "个"),
    )
    unit = models.IntegerField(verbose_name="单位", choices=UNIT_CHOICES, default=1)
    #备注信息；合同产品自动带出的计划行可能暂时没有备注，允许先留空
    configuration = models.TextField(verbose_name="备注信息", blank=True, default='')
    #项目参数选项：参数值存在 PlanProjectParameter，一个项目一套
    CABINET_COLOR_CHOICES = (
        ('RAL7035(偏白)', 'RAL7035(偏白)'),
        ('RAL7045-灰', 'RAL7045-灰'),
    )
    DIRECTION_CHOICES = (
        ('left', '左侧'),
        ('right', '右侧'),
    )
    DISPLAY_MODE_CHOICES = (
        ('open', '柜门开孔'),
        ('closed', '柜门不开孔'),
    )
    DISPLAY_DEVICE_CHOICES = (
        ('10inch', '10寸触摸屏'),
        ('12inch', '12寸工控机'),
    )
    industry_attachment_name = models.CharField(
        verbose_name="行业附件名称", max_length=128, blank=True, default='')
    industry_attachment_code = models.CharField(
        verbose_name="行业附件编码", max_length=16, blank=True, default='')
    #合同生效日期
    effective_date = models.DateField(verbose_name="生效日期")
    #交货日期
    delivery_date = models.DateField(verbose_name="交货日期")
    #任务单状态：由已派单量与已发量推导，不接受手改
    # 编码沿用历史值（3 = 已完成）以免影响存量数据，4 是新增的「部分完成」。
    # choices 的展示顺序取决于元组顺序，与数值大小无关。
    STATUS_PENDING = 1
    STATUS_PRODUCING = 2
    STATUS_PARTIAL = 4
    STATUS_COMPLETED = 3
    STATUS_CHOICES = (
        (STATUS_PENDING, "待排产"),
        (STATUS_PRODUCING, "生产中"),
        (STATUS_PARTIAL, "部分完成"),
        (STATUS_COMPLETED, "已完成"),
    )
    completed_status = models.IntegerField(verbose_name="任务单状态", choices=STATUS_CHOICES, default=1)
    #完结状态
    completed = models.BooleanField(default=False, verbose_name="完结状态")

    class Meta:
        # 定义数据库表名为'plan'
        db_table = 'plan'
        indexes = [
            models.Index(fields=['contract', 'is_delete'], name='plan_ct_del_idx'),
            models.Index(fields=['is_delete', 'delivery_date'], name='plan_del_date_idx'),
            models.Index(fields=['completed_status'], name='plan_status_idx'),
        ]

    @property
    def plan_number(self):
        """展示用编号：有合同显示合同号，否则显示备用编号。"""
        if self.contract_id:
            return self.contract.contract_number
        if self.reserve_batch_id:
            return self.reserve_batch.code
        return ''

    @property
    def is_temp_plan(self):
        """无合同计划：结构判断，不再比对占位合同编号。"""
        return self.contract_id is None

    def __str__(self):
        # 返回合同编号
        return str(self.contract or self.reserve_batch or '')

#项目级生产参数：一个合同/备用编号一套，项目下多个产品共用
class PlanProjectParameter(ModelBase):
    """生产计划项目参数

    柜体颜色、安装方向和线缆按项目保存，不随产品行拆分。
    合同与备用编号二选一：有合同时挂合同，无合同时挂备用批次。
    """
    contract = models.OneToOneField(
        verbose_name="合同编号", to="Contract", on_delete=models.PROTECT,
        blank=True, null=True, related_name='plan_parameter')
    reserve_batch = models.OneToOneField(
        verbose_name="备用编号", to="ReserveBatch", on_delete=models.PROTECT,
        blank=True, null=True, related_name='plan_parameter')
    cabinet_color = models.CharField(
        verbose_name="电源柜体颜色", max_length=20,
        choices=Plan.CABINET_COLOR_CHOICES, blank=True, default='')
    air_condition_direction = models.CharField(
        verbose_name="空调在柜体方向（面向柜体）", max_length=8,
        choices=Plan.DIRECTION_CHOICES, blank=True, default='')
    water_port_direction = models.CharField(
        verbose_name="电源柜体进出水口方向（面向柜体）", max_length=8,
        choices=Plan.DIRECTION_CHOICES, blank=True, default='')
    display_mode = models.CharField(
        verbose_name="显示方式", max_length=16,
        choices=Plan.DISPLAY_MODE_CHOICES, blank=True, default='')
    display_device = models.CharField(
        verbose_name="显示设备", max_length=16,
        choices=Plan.DISPLAY_DEVICE_CHOICES, blank=True, default='')
    cable_set_count = models.PositiveSmallIntegerField(
        verbose_name="线缆配置总套数", default=1)

    class Meta:
        db_table = 'plan_project_parameter'

    def __str__(self):
        return str(self.contract or self.reserve_batch or self.pk)


#项目线缆明细：同一项目可配置多种规格、长度和根数
class PlanCable(ModelBase):
    CABLE_TYPE_CHOICES = (
        ('load', '负载线'),
        ('communication', '通讯线'),
        ('feedback', '反馈线'),
    )
    parameter = models.ForeignKey(
        verbose_name="项目参数", to="PlanProjectParameter",
        on_delete=models.CASCADE, related_name='cables')
    cable_type = models.CharField(
        verbose_name="线缆类型", max_length=16,
        choices=CABLE_TYPE_CHOICES, default='load')
    specification = models.CharField(
        verbose_name="规格", max_length=50, blank=True, default='')
    length = models.DecimalField(
        verbose_name="单根长度(米)", max_digits=8, decimal_places=2)
    count = models.PositiveSmallIntegerField(verbose_name="根数")
    remark = models.CharField(verbose_name="备注", max_length=200, blank=True, default='')

    class Meta:
        db_table = 'plan_cable'
        ordering = ['id']

    def __str__(self):
        return ' '.join(part for part in (
            self.get_cable_type_display(), self.specification,
            '{}m x {}'.format(self.length, self.count)) if part)


#生产计划数量变更留痕
class PlanQuantityLog(ModelBase):
    """ 生产计划数量变更记录

    计划量可改（客户取消一部分时把计划量调小，状态自然收敛到已完成），
    但每次改动都要留痕，否则等于变相手改状态。
    """
    plan = models.ForeignKey(verbose_name="生产计划", to="Plan", on_delete=models.PROTECT,
                             related_name='quantity_logs')
    old_quantity = models.IntegerField(verbose_name="原数量")
    new_quantity = models.IntegerField(verbose_name="新数量")
    reason = models.CharField(verbose_name="变更原因", max_length=200)
    operator = models.ForeignKey(verbose_name="操作人", to="User", on_delete=models.PROTECT)

    class Meta:
        db_table = 'plan_quantity_log'
        ordering = ['-id']

    def __str__(self):
        return '{} {} -> {}'.format(self.plan_id, self.old_quantity, self.new_quantity)

#生产任务单
class ProductionTask(ModelBase):
    # 合同编号
    contract = models.ForeignKey(verbose_name="合同编号", to="Plan", on_delete=models.PROTECT)
    #日期
    date = models.DateField(verbose_name="日期")
    # 产品名称
    productcategory = models.CharField(verbose_name="产品名称",max_length=32,blank=True, null=True)
    # 产品型号
    product = models.CharField(verbose_name="产品型号",max_length=32,blank=True, null=True)
    # 数量
    quantity = models.IntegerField(verbose_name="数量",blank=True, null=True)
    # 负责人
    production_man = models.ForeignKey(verbose_name="负责人", to="User", on_delete=models.PROTECT,default=1)
    class Meta:
        db_table = 'production_task'
        indexes = [
            models.Index(fields=['contract', 'date'], name='ptask_ct_date_idx'),
        ]

# 合同文件路径
def contract_file_path(instance, filename):
    # 获取合同编号
    contract_number = instance.contract
    # 返回合同编号和文件名
    return f'{contract_number}/{filename}'

# 合同文件
class ContractFile(ModelBase):
    """ 合同文件表 """
    # 合同编号
    contract = models.ForeignKey(verbose_name="合同编号", to="Plan", on_delete=models.PROTECT )
    #电气原理图
    electrical_drawings = models.FileField(upload_to=contract_file_path,verbose_name='电气原理图', blank=True, null=True)
    #说明书
    instruction = models.FileField(upload_to=contract_file_path,verbose_name='说明书', blank=True, null=True)
    #装箱清单
    packing_list = models.FileField(upload_to=contract_file_path,verbose_name='装箱清单', blank=True, null=True)
    #机械图纸
    mechanical_drawings = models.FileField(upload_to=contract_file_path,verbose_name='机械图纸', blank=True, null=True)
    #其他文件
    other_file = models.FileField(upload_to=contract_file_path,verbose_name='其他文件', blank=True, null=True)

    class Meta:
        # 定义数据库表名为'contractfile'
        db_table = 'contractfile'

# 产品标牌
class ProductLabel(ModelBase):
    """ 产品标牌 """
    # 型号
    product = models.ForeignKey(verbose_name="型号", to="Product", on_delete=models.PROTECT)
    # 功率
    power = models.CharField(verbose_name="电源功率(kW)", max_length=20)
    # 频率
    frequency = models.CharField(verbose_name="电源频率(kHz)", max_length=20)
    # 供电容量
    sup_capacity = models.CharField(verbose_name="供电容量(kVA)", max_length=20)
    # 供电电压
    sup_voltage = models.CharField(verbose_name="供电电压(V)", max_length=20)
    # 供电频率
    sup_frequency = models.CharField(verbose_name="供电频率(Hz)", max_length=20)
    # 供电电流
    sup_current = models.CharField(verbose_name="供电电流(A)", max_length=20)
    # 最高进水温度
    max_in_temp = models.CharField(verbose_name="最高进水温度(°C)", max_length=20)
    # 最大压力
    max_pressure = models.CharField(verbose_name="最大压力(MPa)", max_length=20)
    # 最小流量
    min_flow = models.CharField(verbose_name="最小流量(L/min)", max_length=20)
    # 最小压力
    min_pressure = models.CharField(verbose_name="最小压力(MPa)", max_length=20)

    class Meta:
        db_table = 'productlabel'

# 产品发货
class ProductDelivery(ModelBase):
    """ 产品发货 """
    #发货日期
    date = models.DateField(verbose_name="发货日期")
    #合同编号
    contract = models.ForeignKey(verbose_name="合同编号", to="Plan", on_delete=models.PROTECT)
    # 产品名称
    productcategory = models.CharField(verbose_name="产品名称", max_length=32, blank=True, null=True)
    # 产品型号
    product = models.CharField(verbose_name="产品型号", max_length=32, blank=True, null=True)
    # 数量
    quantity = models.IntegerField(verbose_name="数量", blank=True, null=True)
    #发货人
    delivery_man = models.ForeignKey(verbose_name="发货人", to="User", on_delete=models.PROTECT)
    # 收货信息快照：发货那一刻定格，之后客户档案怎么改都不影响历史单据
    receiver = models.CharField(verbose_name="收货人", max_length=32, blank=True, null=True)
    receiver_phone = models.CharField(verbose_name="收货人电话", max_length=32, blank=True, null=True)
    receiver_address = models.CharField(verbose_name="收货地址", max_length=128, blank=True, null=True)

    class Meta:
        # 定义数据库表名为'product_delivery'
        db_table = 'product_delivery'


class MyCompany(models.Model):
    """ 公司信息 """
    # 公司名称
    company_name = models.CharField(verbose_name="公司名称", max_length=32)
    #公司税号
    company_tax_number = models.CharField(verbose_name="公司税号", max_length=32)
    #银行账号
    company_bank_account = models.CharField(verbose_name="银行账号", max_length=32)
    #开户行
    company_bank = models.CharField(verbose_name="开户行", max_length=32)
    #银行行号
    company_bank_code = models.CharField(verbose_name="银行行号", max_length=32)
    # 公司地址
    company_address = models.CharField(verbose_name="公司地址", max_length=128)
    # 公司电话
    company_phone = models.CharField(verbose_name="公司电话", max_length=32)
    # 公司传真
    company_fax = models.CharField(verbose_name="公司传真", max_length=32)
    # 公司邮箱
    company_email = models.CharField(verbose_name="公司邮箱", max_length=32)
    # 公司网址
    company_website = models.CharField(verbose_name="公司网址", max_length=32)


class UserLog(models.Model):
    user = models.ForeignKey(verbose_name="用户", to="User", on_delete=models.PROTECT)
    action = models.CharField(verbose_name="操作内容", max_length=255)
    ip = models.CharField(verbose_name="IP 地址", max_length=64, default="192.168.1.1")
    timestamp = models.DateTimeField(verbose_name="操作时间", auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['user', 'timestamp'], name='userlog_user_ts_idx'),
            models.Index(fields=['timestamp'], name='userlog_ts_idx'),
        ]

    def __str__(self):
        return f'{self.user.username} - {self.action}'


class AuthRole(models.Model):
    """ 网页端可管理的角色配置 """
    key = models.CharField(verbose_name="角色标识", max_length=32, unique=True)
    name = models.CharField(verbose_name="角色名称", max_length=64)
    permissions = models.JSONField(verbose_name="权限编码", default=list, blank=True)
    menus = models.JSONField(verbose_name="顶部栏目", default=list, blank=True)
    create_time = models.DateTimeField(verbose_name="创建时间", auto_now_add=True)
    update_time = models.DateTimeField(verbose_name="更新时间", auto_now=True)

    class Meta:
        db_table = 'auth_role'
        ordering = ['key']

    def __str__(self):
        return self.name


class AuthUserProfile(models.Model):
    """ 单个用户相对角色的权限/栏目覆盖 """
    user = models.OneToOneField(User, verbose_name="用户", on_delete=models.CASCADE, related_name="auth_profile")
    extra_permissions = models.JSONField(verbose_name="额外权限", default=list, blank=True)
    denied_permissions = models.JSONField(verbose_name="禁用权限", default=list, blank=True)
    menus = models.JSONField(verbose_name="顶部栏目", default=list, blank=True)
    menu_customize = models.BooleanField(verbose_name="自定义栏目", default=False)
    update_time = models.DateTimeField(verbose_name="更新时间", auto_now=True)

    class Meta:
        db_table = 'auth_user_profile'

    def __str__(self):
        return self.user.username


class AccountVault(ModelBase):
    """ 平台账号密码备忘 """
    CATEGORY_MYSELF = 'myself'
    CATEGORY_CONO = 'cono'
    CATEGORY_CHOICES = (
        (CATEGORY_MYSELF, 'myself'),
        (CATEGORY_CONO, 'cono'),
    )
    DEFAULT_CATEGORY = CATEGORY_MYSELF
    # 分类，内置 myself / cono；历史自由文本仍保留兼容
    category = models.CharField(verbose_name="分类", max_length=32, blank=True, null=True)
    # 平台名称
    name = models.CharField(verbose_name="平台名称", max_length=64)
    # 平台网址
    url = models.CharField(verbose_name="网址", max_length=255, blank=True, null=True)
    # 登录用户名
    account = models.CharField(verbose_name="登录账号", max_length=128, blank=True, null=True)
    # 登录密码
    # Fernet 密文比明文长，128 会截断较长密码，必须留足空间
    password = models.CharField(verbose_name="登录密码", max_length=255, blank=True, null=True)
    # 其他备忘文本，如密保问题、绑定的手机邮箱等
    remark = models.TextField(verbose_name="备注", blank=True, null=True)

    class Meta:
        # 定义数据库表名为'account_vault'
        db_table = 'account_vault'
        ordering = ['-id']

    def save(self, *args, **kwargs):
        from cono.tools.secret_box import encrypt_secret
        if self.password:
            self.password = encrypt_secret(self.password)
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.name


# ===== 售后流转（实物台账） ====#
class ProductArchive(ModelBase):
    """ 售后流转 - 产品档案

    与售后服务（Service）的区别：Service 是工单视角（修了什么），
    产品档案是实物视角（这块板现在在哪、经谁手）。两者用序列号关联。
    档案不提供删除，只能停用：删了会断掉流转历史。
    """
    # 产品名称
    productcategory = models.ForeignKey(verbose_name="产品名称", to="ProductCategory", on_delete=models.PROTECT)
    # 产品型号
    product = models.ForeignKey(verbose_name="产品型号", to="Product", on_delete=models.PROTECT)
    # 产品序列号，手动输入，全局唯一
    serial_number = models.CharField(verbose_name="产品序列号", max_length=64, unique=True)
    # 经手人
    handler = models.ForeignKey(verbose_name="经手人", to="User", on_delete=models.PROTECT)
    # 入库日期
    stock_date = models.DateField(verbose_name="入库日期")
    STATUS_CHOICES = (
        (1, "公司库存"),
        (2, "客户试用中"),
        (3, "维修中"),
        # 换板后旧板留在客户手里：客户退回的是另一块板，原板并未回公司
        (4, "客户留用"),
    )
    status = models.IntegerField(verbose_name="当前状态", choices=STATUS_CHOICES, default=1)
    LOCATION_CHOICES = (
        (1, "公司"),
        (2, "客户"),
    )
    location_type = models.IntegerField(verbose_name="所在位置类型", choices=LOCATION_CHOICES, default=1)
    # 在客户处时的客户
    customer = models.ForeignKey(verbose_name="客户", to="Customer", on_delete=models.PROTECT,
                                 blank=True, null=True)
    # 换板后旧档案置 True（前端置灰），并指向新档案
    is_superseded = models.BooleanField(verbose_name="已被换板接替", default=False)
    superseded_by = models.ForeignKey(verbose_name="接替档案", to="self", on_delete=models.SET_NULL,
                                      blank=True, null=True, related_name="superseded_from")
    # 停用标记（代替删除）
    is_active = models.BooleanField(verbose_name="启用", default=True)

    class Meta:
        db_table = 'product_archive'
        ordering = ['-id']

    def __str__(self):
        return self.serial_number


class FlowOut(ModelBase):
    """ 售后流转 - 寄给客户登记 """
    # 流转编号 CN2026LZ112301（唯一：并发开单时靠数据库兜底，应用层重试）
    flow_number = models.CharField(verbose_name="流转编号", max_length=32, unique=True)
    archive = models.ForeignKey(verbose_name="产品档案", to="ProductArchive", on_delete=models.PROTECT)
    customer = models.ForeignKey(verbose_name="客户名称", to="Customer", on_delete=models.PROTECT)
    # 地址、联系人、电话均为快照：客户档案后续改动不影响历史单据
    customer_address = models.CharField(verbose_name="客户地址", max_length=128, blank=True, null=True)
    contact_name = models.CharField(verbose_name="联系人", max_length=32, blank=True, null=True)
    contact_phone = models.CharField(verbose_name="联系电话", max_length=32, blank=True, null=True)
    ship_date = models.DateField(verbose_name="寄出日期")
    express_company = models.CharField(verbose_name="快递公司", max_length=64, blank=True, null=True)
    express_number = models.CharField(verbose_name="快递单号", max_length=64, blank=True, null=True)
    expected_return_date = models.DateField(verbose_name="预计返回日期", blank=True, null=True)
    # 寄板缘由与判断，供后续追溯这次为什么寄出
    situation = models.CharField(verbose_name="情况描述", max_length=255, blank=True, null=True)
    STATUS_CHOICES = (
        (1, "在客户处"),
        (2, "已返回"),
    )
    status = models.IntegerField(verbose_name="流转状态", choices=STATUS_CHOICES, default=1)

    class Meta:
        db_table = 'flow_out'
        ordering = ['-id']

    def __str__(self):
        return self.flow_number


class FlowReturn(ModelBase):
    """ 售后流转 - 客户返回登记 """
    # 不用 OneToOneField：撤销返回登记是软删除，旧行仍占着 flow_out_id，
    # 数据库唯一索引会让同一张寄出单无法再次登记。唯一性由序列化器按未删除记录校验。
    flow_out = models.ForeignKey(verbose_name="流转编号", to="FlowOut", on_delete=models.PROTECT,
                                 related_name="returns")
    # 返回那一刻的快照
    snapshot_serial = models.CharField(verbose_name="序列号快照", max_length=64)
    snapshot_model = models.CharField(verbose_name="型号快照", max_length=64, blank=True, null=True)
    actual_return_date = models.DateField(verbose_name="实际返回日期")
    is_board_swapped = models.BooleanField(verbose_name="是否换板", default=False)
    new_archive = models.ForeignKey(verbose_name="换板后新档案", to="ProductArchive", on_delete=models.PROTECT,
                                    blank=True, null=True, related_name="swapped_from_returns")
    # 与「是否送修」对应：返回后这块板去哪
    RESULT_CHOICES = (
        (1, "公司库存"),
        (2, "维修中"),
    )
    result_status = models.IntegerField(verbose_name="返回后状态", choices=RESULT_CHOICES, default=1)
    # 送修时自动生成的售后服务单，撤销返回登记时一并回收
    service = models.ForeignKey(verbose_name="售后服务单", to="Service", on_delete=models.PROTECT,
                                blank=True, null=True, related_name="flow_returns")

    class Meta:
        db_table = 'flow_return'
        ordering = ['-id']

    def __str__(self):
        return str(self.flow_out.flow_number if self.flow_out else '')


class SerialTransition(ModelBase):
    """ 售后流转 - 序列号转换记录 """
    old_archive = models.ForeignKey(verbose_name="旧档案", to="ProductArchive", on_delete=models.PROTECT,
                                    related_name="transitions_out")
    new_archive = models.ForeignKey(verbose_name="新档案", to="ProductArchive", on_delete=models.PROTECT,
                                    related_name="transitions_in")
    old_serial = models.CharField(verbose_name="旧序列号", max_length=64)
    new_serial = models.CharField(verbose_name="新序列号", max_length=64)
    flow_return = models.ForeignKey(verbose_name="返回登记", to="FlowReturn", on_delete=models.PROTECT,
                                    blank=True, null=True)
    operator = models.ForeignKey(verbose_name="操作人", to="User", on_delete=models.PROTECT)
    date = models.DateField(verbose_name="转换日期")

    class Meta:
        db_table = 'serial_transition'
        ordering = ['-id']

    def __str__(self):
        return '{} -> {}'.format(self.old_serial, self.new_serial)


class FlowStatusLog(ModelBase):
    """ 售后流转 - 状态变更日志

    现有售后体系的状态变更没有审计，出争议查不到人；所有流转状态变更都写一条。
    """
    archive = models.ForeignKey(verbose_name="产品档案", to="ProductArchive", on_delete=models.PROTECT,
                                related_name="status_logs")
    from_status = models.IntegerField(verbose_name="原状态", blank=True, null=True)
    to_status = models.IntegerField(verbose_name="新状态")
    operator = models.ForeignKey(verbose_name="操作人", to="User", on_delete=models.PROTECT)
    date = models.DateField(verbose_name="变更日期")
    remark = models.CharField(verbose_name="备注", max_length=128, blank=True, null=True)

    class Meta:
        db_table = 'flow_status_log'
        ordering = ['-id']



class Announcement(ModelBase):
    """ 系统公告 / 通知

    未读状态按人记录（见 AnnouncementRead），因此公告本身不存已读信息。
    下架用 is_active，不删数据：删了会把所有人的已读记录一起带走。
    """
    KIND_CHOICES = (
        (1, "公告"),
        (2, "通知"),
    )
    title = models.CharField(verbose_name="标题", max_length=128)
    content = models.TextField(verbose_name="内容")
    kind = models.IntegerField(verbose_name="类型", choices=KIND_CHOICES, default=1)
    # 置顶：重要的公告排在列表最前
    is_top = models.BooleanField(verbose_name="置顶", default=False)
    # 发布状态：草稿/下架时为 False，前端列表不展示
    is_active = models.BooleanField(verbose_name="已发布", default=True)
    publisher = models.ForeignKey(verbose_name="发布人", to="User", on_delete=models.PROTECT)
    publish_time = models.DateTimeField(verbose_name="发布时间", auto_now_add=True)

    class Meta:
        db_table = 'announcement'
        ordering = ['-is_top', '-publish_time', '-id']

    def __str__(self):
        return self.title


def announcement_attachment_path(instance, filename):
    """公告附件按 announcement/<年>/<月>/<随机前缀>_<原文件名> 存放。

    加随机前缀是因为公告标题可重复、也可能重名上传，直接按原名存会互相覆盖。
    """
    ext = os.path.splitext(filename)[1]
    base = os.path.splitext(os.path.basename(filename))[0]
    base = re.sub(r'[\\/:*?"<>|\s]+', '_', base).strip('_') or 'attachment'
    today = datetime.date.today()
    return 'announcement/{}/{}/{}_{}{}'.format(
        today.year, today.month, uuid.uuid4().hex[:8], base[:60], ext)


class AnnouncementAttachment(ModelBase):
    """ 公告附件

    token 是下载地址的唯一标识：公告还没保存（id 尚不存在）时就要能把附件传
    上去并插入正文链接，所以下载地址不能依赖 announcement_id。附件先以
    announcement=None 落库，公告保存时再回填。

    announcement 为空且超过一天未绑定，视为用户放弃的草稿附件，由清理命令删除。
    """
    token = models.UUIDField(verbose_name="下载标识", default=uuid.uuid4,
                             unique=True, editable=False)
    announcement = models.ForeignKey(verbose_name="公告", to="Announcement",
                                     on_delete=models.CASCADE, related_name="attachments",
                                     null=True, blank=True)
    file = models.FileField(upload_to=announcement_attachment_path, verbose_name="附件")
    name = models.CharField(verbose_name="显示名称", max_length=255, blank=True, default='')
    size = models.BigIntegerField(verbose_name="字节数", default=0)
    download_count = models.IntegerField(verbose_name="下载次数", default=0)

    class Meta:
        db_table = 'announcement_attachment'
        ordering = ['id']

    def __str__(self):
        return self.name or os.path.basename(self.file.name)

    @property
    def ext(self):
        return os.path.splitext(self.name or self.file.name)[1].lower().lstrip('.')

    @property
    def download_path(self):
        """下载路径（不含前缀）。

        新版挂在 /api/announcement/ 下，老版挂在 /announcement/ 下，两端各自
        拼前缀，避免老版点开新版地址时 404。
        """
        return 'attachment/{}/download/'.format(self.token)


class AnnouncementRead(models.Model):
    """ 公告已读记录：一条 = 某用户读过某公告 """
    announcement = models.ForeignKey(verbose_name="公告", to="Announcement",
                                     on_delete=models.CASCADE, related_name="reads")
    user = models.ForeignKey(verbose_name="用户", to="User", on_delete=models.CASCADE,
                             related_name="announcement_reads")
    read_time = models.DateTimeField(verbose_name="阅读时间", auto_now_add=True)

    class Meta:
        db_table = 'announcement_read'
        # 同一用户对同一公告只留一条，重复标记已读用 get_or_create 兜住
        unique_together = (('announcement', 'user'),)
        ordering = ['-id']


class SystemSetting(models.Model):
    """ 系统设置（全局单行配置）

    只存全局开关类参数。用固定主键 id=1 保证只有一行：
    读取时 get_or_create，保存时 update_or_create，无需额外的单例逻辑。
    分页大小放在这里而不是 settings.py，是为了让管理员在页面上改完立即生效，
    不必改代码重启服务。
    """
    # 列表页默认每页条数
    page_size = models.PositiveIntegerField(
        verbose_name="列表每页条数", default=50,
        help_text="新版各列表页默认显示的行数，可被单次请求的 page_size 参数覆盖")

    # 浏览器标签页标题。留空则前端退回内置默认值
    site_title = models.CharField(
        verbose_name="网站标题", max_length=60, blank=True, default='',
        help_text="浏览器标签页显示的标题，留空则使用默认「科诺智能管理平台」")

    maintenance_mode = models.BooleanField(
        verbose_name="维护模式", default=False,
        help_text="开启后除超级管理员外的用户访问接口会跳转到维护页面")

    class Meta:
        db_table = 'system_setting'
        verbose_name = '系统设置'
        verbose_name_plural = verbose_name
        # 分页要求查询集有序，否则 DRF 报 UnorderedObjectListWarning
        ordering = ['id']

    def save(self, *args, **kwargs):
        # 强制单行：任何新建都落到 id=1
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


# ===== 电源型号选型 =====#
class PowerType(models.Model):
    """电源类型，如 IGBT 电源。"""
    name = models.CharField(verbose_name='名称', max_length=64)
    code = models.CharField(verbose_name='编码', max_length=16, unique=True)
    description = models.CharField(verbose_name='描述', max_length=255, blank=True, null=True)
    sort = models.IntegerField(verbose_name='排序', default=0)
    is_active = models.BooleanField(verbose_name='是否启用', default=True)
    create_time = models.DateTimeField(verbose_name='创建时间', auto_now_add=True)
    update_time = models.DateTimeField(verbose_name='更新时间', auto_now=True)

    class Meta:
        db_table = 'power_types'
        ordering = ['sort', 'id']

    def __str__(self):
        return '{} ({})'.format(self.name, self.code)


class PowerMultiRule(models.Model):
    """一拖多数量格式规则。数量为 1 时可省略整段。"""
    name = models.CharField(verbose_name='名称', max_length=64)
    code_format = models.CharField(verbose_name='编码格式', max_length=32, default='{count}-')
    min_count = models.PositiveSmallIntegerField(verbose_name='最小数量', default=2)
    max_count = models.PositiveSmallIntegerField(verbose_name='最大数量', default=99)
    digit_length = models.PositiveSmallIntegerField(
        verbose_name='固定位数', default=0, help_text='0 表示不补零')
    padding_char = models.CharField(verbose_name='补位字符', max_length=1, blank=True, default='')
    omit_when_one = models.BooleanField(verbose_name='一拖一时省略', default=True)
    sort = models.IntegerField(verbose_name='排序', default=0)
    is_active = models.BooleanField(verbose_name='是否启用', default=True)
    create_time = models.DateTimeField(verbose_name='创建时间', auto_now_add=True)
    update_time = models.DateTimeField(verbose_name='更新时间', auto_now=True)

    class Meta:
        db_table = 'power_multi_rules'
        ordering = ['sort', 'id']

    def __str__(self):
        return self.name


class PowerRating(models.Model):
    """额定功率字典。"""
    name = models.CharField(verbose_name='功率名称', max_length=64)
    code = models.CharField(verbose_name='编码', max_length=32, unique=True)
    unit = models.CharField(verbose_name='单位', max_length=16, default='kW')
    allow_custom = models.BooleanField(verbose_name='是否允许自定义', default=True)
    sort = models.IntegerField(verbose_name='排序', default=0)
    is_active = models.BooleanField(verbose_name='是否启用', default=True)
    create_time = models.DateTimeField(verbose_name='创建时间', auto_now_add=True)
    update_time = models.DateTimeField(verbose_name='更新时间', auto_now=True)

    class Meta:
        db_table = 'power_ratings'
        ordering = ['sort', 'id']

    def __str__(self):
        return '{} {}'.format(self.name, self.unit)


class PowerTopology(models.Model):
    """拓扑结构，如并联、串联、直流。"""
    name = models.CharField(verbose_name='名称', max_length=64)
    code = models.CharField(verbose_name='编码', max_length=16, unique=True)
    description = models.CharField(verbose_name='描述', max_length=255, blank=True, null=True)
    sort = models.IntegerField(verbose_name='排序', default=0)
    is_active = models.BooleanField(verbose_name='是否启用', default=True)
    create_time = models.DateTimeField(verbose_name='创建时间', auto_now_add=True)
    update_time = models.DateTimeField(verbose_name='更新时间', auto_now=True)

    class Meta:
        db_table = 'power_topologies'
        ordering = ['sort', 'id']

    def __str__(self):
        return '{} ({})'.format(self.name, self.code)


class PowerControlMode(models.Model):
    """控制方式，A=模拟控制，D=数字控制。"""
    name = models.CharField(verbose_name='名称', max_length=64)
    code = models.CharField(verbose_name='编码', max_length=16, unique=True)
    description = models.CharField(verbose_name='描述', max_length=255, blank=True, null=True)
    sort = models.IntegerField(verbose_name='排序', default=0)
    is_active = models.BooleanField(verbose_name='是否启用', default=True)
    create_time = models.DateTimeField(verbose_name='创建时间', auto_now_add=True)
    update_time = models.DateTimeField(verbose_name='更新时间', auto_now=True)

    class Meta:
        db_table = 'power_control_modes'
        ordering = ['sort', 'id']

    def __str__(self):
        return '{} ({})'.format(self.name, self.code)


class PowerOutputParameter(models.Model):
    """最高频率/最大电流参数说明；50 只是示例值，不落库。"""
    PARAMETER_TYPE_CHOICES = (
        ('frequency', '频率'),
        ('current', '电流'),
    )
    parameter_type = models.CharField(
        verbose_name='参数类型', max_length=16, choices=PARAMETER_TYPE_CHOICES)
    name = models.CharField(verbose_name='参数名称', max_length=64)
    unit = models.CharField(verbose_name='单位', max_length=16)
    allow_custom = models.BooleanField(verbose_name='是否允许自定义', default=True)
    description = models.CharField(verbose_name='说明', max_length=255, blank=True, null=True)
    sort = models.IntegerField(verbose_name='排序', default=0)
    is_active = models.BooleanField(verbose_name='是否启用', default=True)
    create_time = models.DateTimeField(verbose_name='创建时间', auto_now_add=True)
    update_time = models.DateTimeField(verbose_name='更新时间', auto_now=True)

    class Meta:
        db_table = 'power_output_parameters'
        ordering = ['sort', 'id']

    def __str__(self):
        return '{} ({})'.format(self.name, self.unit)


class PowerRegulationMode(models.Model):
    """调功方式，C=斩波，P=相控，I=逆变。"""
    name = models.CharField(verbose_name='名称', max_length=64)
    code = models.CharField(verbose_name='编码', max_length=16, unique=True)
    description = models.CharField(verbose_name='描述', max_length=255, blank=True, null=True)
    sort = models.IntegerField(verbose_name='排序', default=0)
    is_active = models.BooleanField(verbose_name='是否启用', default=True)
    create_time = models.DateTimeField(verbose_name='创建时间', auto_now_add=True)
    update_time = models.DateTimeField(verbose_name='更新时间', auto_now=True)

    class Meta:
        db_table = 'power_regulation_modes'
        ordering = ['sort', 'id']

    def __str__(self):
        return '{} ({})'.format(self.name, self.code)


class PowerIndustry(models.Model):
    """应用行业。"""
    name = models.CharField(verbose_name='行业名称', max_length=64)
    code = models.CharField(verbose_name='行业编码', max_length=16, unique=True)
    description = models.CharField(verbose_name='说明', max_length=255, blank=True, null=True)
    sort = models.IntegerField(verbose_name='排序', default=0)
    is_active = models.BooleanField(verbose_name='是否启用', default=True)
    create_time = models.DateTimeField(verbose_name='创建时间', auto_now_add=True)
    update_time = models.DateTimeField(verbose_name='更新时间', auto_now=True)

    class Meta:
        db_table = 'power_industries'
        ordering = ['sort', 'id']

    def __str__(self):
        return '{} ({})'.format(self.name, self.code)


class PowerIndustryAttachment(models.Model):
    """行业附件编码。"""
    industry = models.ForeignKey(
        verbose_name='所属行业', to='PowerIndustry', on_delete=models.PROTECT,
        related_name='attachments')
    code = models.CharField(verbose_name='附件编码', max_length=2)
    name = models.CharField(verbose_name='附件名称', max_length=128)
    description = models.CharField(verbose_name='说明', max_length=255, blank=True, null=True)
    sort = models.IntegerField(verbose_name='排序', default=0)
    is_active = models.BooleanField(verbose_name='是否启用', default=True)
    create_time = models.DateTimeField(verbose_name='创建时间', auto_now_add=True)
    update_time = models.DateTimeField(verbose_name='更新时间', auto_now=True)

    class Meta:
        db_table = 'power_industry_attachments'
        unique_together = (('industry', 'code'),)
        ordering = ['industry__sort', 'sort', 'id']

    def __str__(self):
        return '{} {}'.format(self.code, self.name)


class PowerModelRule(models.Model):
    """型号组成字段规则，当前配置立即生效。"""
    DATA_SOURCE_CHOICES = (
        ('constant', '固定值'),
        ('power_type', '电源类型'),
        ('multi_rule', '一拖多数量'),
        ('rating', '额定功率'),
        ('topology', '拓扑结构'),
        ('control_mode', '控制方式'),
        ('output_parameter', '输出参数'),
        ('regulation_mode', '调功方式'),
        ('industry', '应用行业'),
        ('industry_attachment', '行业附件'),
        ('manual', '手工输入'),
    )
    field_key = models.CharField(verbose_name='字段标识', max_length=32, unique=True)
    field_name = models.CharField(verbose_name='字段名称', max_length=64)
    sequence = models.PositiveSmallIntegerField(verbose_name='拼接顺序', blank=True, null=True)
    is_encoded = models.BooleanField(verbose_name='是否进入型号', default=True)
    data_source = models.CharField(
        verbose_name='数据来源', max_length=32, choices=DATA_SOURCE_CHOICES)
    is_required = models.BooleanField(verbose_name='是否必填', default=True)
    format_rule = models.JSONField(verbose_name='格式规则', default=dict, blank=True)
    condition = models.JSONField(verbose_name='适用条件', default=dict, blank=True)
    placeholder = models.CharField(verbose_name='输入提示', max_length=128, blank=True, default='')
    help_text = models.CharField(verbose_name='帮助说明', max_length=255, blank=True, default='')
    is_active = models.BooleanField(verbose_name='是否启用', default=True)
    create_time = models.DateTimeField(verbose_name='创建时间', auto_now_add=True)
    update_time = models.DateTimeField(verbose_name='更新时间', auto_now=True)

    class Meta:
        db_table = 'power_model_rules'
        ordering = ['sequence', 'id']

    def __str__(self):
        return '{} {}'.format(self.sequence or '', self.field_name)


class PowerModelRuleVersion(models.Model):
    """配置变更后自动生成的规则快照。"""
    version_no = models.CharField(verbose_name='版本号', max_length=32, unique=True)
    is_current = models.BooleanField(verbose_name='是否当前版本', default=False)
    rule_snapshot = models.JSONField(verbose_name='规则快照', default=dict, blank=True)
    change_note = models.CharField(verbose_name='变更说明', max_length=255, blank=True, default='')
    created_by = models.ForeignKey(
        verbose_name='创建人', to='User', on_delete=models.PROTECT,
        blank=True, null=True, related_name='power_model_versions')
    created_at = models.DateTimeField(verbose_name='创建时间', auto_now_add=True)

    class Meta:
        db_table = 'power_model_rule_versions'
        ordering = ['-id']

    def __str__(self):
        return self.version_no


class PowerModelRecord(models.Model):
    """生成的电源型号记录；同一型号只允许一条。"""
    model_code = models.CharField(verbose_name='完整型号', max_length=64, unique=True)
    industry_code = models.CharField(
        verbose_name='应用行业编码', max_length=16, blank=True, default='', db_index=True)
    parameter_snapshot = models.JSONField(verbose_name='参数快照', default=dict, blank=True)
    rule_version = models.ForeignKey(
        verbose_name='规则版本', to='PowerModelRuleVersion', on_delete=models.PROTECT,
        related_name='records')
    created_by = models.ForeignKey(
        verbose_name='创建人', to='User', on_delete=models.PROTECT,
        blank=True, null=True, related_name='power_model_records')
    created_at = models.DateTimeField(verbose_name='创建时间', auto_now_add=True)
    remark = models.CharField(verbose_name='备注', max_length=255, blank=True, default='')
    source = models.CharField(verbose_name='来源', max_length=16, default='wizard')

    class Meta:
        db_table = 'power_model_records'
        ordering = ['-created_at', '-id']

    def __str__(self):
        return self.model_code


class PowerModelAuditLog(models.Model):
    """电源型号配置变更审计。"""
    OPERATION_CHOICES = (
        ('create', '新增'),
        ('update', '修改'),
        ('disable', '停用'),
        ('enable', '启用'),
        ('import', '导入'),
    )
    operator = models.ForeignKey(
        verbose_name='操作人', to='User', on_delete=models.PROTECT,
        blank=True, null=True, related_name='power_model_audit_logs')
    operation_type = models.CharField(verbose_name='操作类型', max_length=16, choices=OPERATION_CHOICES)
    target_type = models.CharField(verbose_name='对象类型', max_length=32)
    target_id = models.CharField(verbose_name='对象 ID', max_length=64, blank=True, default='')
    before_data = models.JSONField(verbose_name='修改前', default=dict, blank=True)
    after_data = models.JSONField(verbose_name='修改后', default=dict, blank=True)
    remark = models.CharField(verbose_name='说明', max_length=255, blank=True, default='')
    ip = models.CharField(verbose_name='操作 IP', max_length=64, blank=True, default='')
    created_at = models.DateTimeField(verbose_name='操作时间', auto_now_add=True)

    class Meta:
        db_table = 'power_model_audit_logs'
        ordering = ['-created_at', '-id']

    def __str__(self):
        return '{} {}'.format(self.operation_type, self.target_type)
