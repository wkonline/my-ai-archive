import re

from django.db.models import Sum
from django.utils import timezone
from rest_framework import serializers
from api.core import models
from api.core.permissions import effective_role
from api.core.plan_parameters import get_project_parameter, save_project_parameters
from cono.tools.plan_categories import is_production_plan_category
from cono.tools.power_model import power_model_info


class OperatorFieldsMixin:
    """创建时用当前登录用户填充操作人字段。

    这些字段在模型上的 default=1 只是历史遗留，指向一个未必存在的用户：
    前端不传时会把记录挂到 id=1 名下，或者直接外键失败。老系统一直是用
    当前登录用户（request.info_dict_useid），这里恢复同样的行为。

    force_fields: 操作人语义，一律取当前登录用户，忽略前端传值。
    default_fields: 允许用户自己选（如业务员、经手人），没选才回退到当前用户。
    """

    force_fields = ()
    default_fields = ()

    def _current_user(self):
        request = self.context.get('request')
        user = getattr(request, 'user', None) if request else None
        return user if getattr(user, 'pk', None) else None

    def create(self, validated_data):
        user = self._current_user()
        if user is not None:
            for field in self.force_fields:
                validated_data[field] = user
            for field in self.default_fields:
                if not validated_data.get(field):
                    validated_data[field] = user
        return super().create(validated_data)


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.Department
        fields = '__all__'


class UserSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source='department.title', read_only=True)
    gender_display = serializers.CharField(source='get_gender_display', read_only=True)
    role_display = serializers.SerializerMethodField()
    # 角色来源改为 auth_role 表，模型上的 ROLE_CHOICES 只是老系统遗留的默认值，
    # 这里显式声明避免 DRF 按固定选项拒绝自定义角色。
    role = serializers.CharField(required=False, max_length=models.User._meta.get_field('role').max_length)
    password = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = models.User
        fields = '__all__'
        extra_kwargs = {
            'password': {'write_only': True, 'required': False, 'allow_blank': True},
            'username': {'required': False},
            'id_number': {'required': False},
            'address': {'required': False, 'allow_blank': True},
            'phone': {'required': False, 'allow_blank': True},
            'avatar': {'required': False, 'allow_blank': True, 'allow_null': True},
        }

    # 角色与密码属于提权敏感字段：只有管理员能通过 user_edit 修改。
    # 老版 UserModelForm 根本不含 role/password 字段，这里保持一致，
    # 否则任何拥有 user_edit 的账号都能把自己改成 admin 或重置管理员密码。
    ADMIN_ONLY_FIELDS = ('role', 'password')

    def validate_role(self, value):
        """角色取自 auth_role 表，因此不能沿用 User.ROLE_CHOICES 的固定选项校验。"""
        if not models.AuthRole.objects.filter(key=value).exists():
            raise serializers.ValidationError('角色不存在')
        return value

    def validate_avatar(self, value):
        """只接受系统头像或本人上传的头像地址，避免任意外链。"""
        if not value:
            return ''
        if len(value) > 255:
            raise serializers.ValidationError('头像地址过长')
        if value.startswith('/api/media/avatars/'):
            value = '/media/' + value[len('/api/media/'):].split('?', 1)[0]
        system = value.startswith('/QQimage/') and '..' not in value
        uploaded = re.fullmatch(r'/media/avatars/[A-Za-z0-9_.-]+\.(png|jpg|jpeg|webp|gif)', value)
        if system or uploaded:
            return value
        raise serializers.ValidationError('头像地址无效')

    def get_role_display(self, obj):
        """角色中文名：优先用 auth_role 表里配置的名称，兼容自定义角色。

        列表场景由 ViewSet 通过 context['role_names'] 注入一次性映射，
        否则每个用户都会单独查一次 auth_role（32 用户 = 32 次多余查询）。
        """
        names = self.context.get('role_names')
        if names is None:
            from cono.tools.auth_profile import role_name_map
            names = role_name_map()
        return names.get(obj.role, obj.role)

    def _is_admin(self):
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        return bool(user and effective_role(user) == 'admin')

    def validate(self, attrs):
        # 非管理员提交的角色一律丢弃：老版 UserModelForm 也没有 role 字段，
        # 前端新建/编辑用户时却总会带上 role，报错会让有 user_edit 权限的账号
        # 连普通资料都改不了。
        if not self._is_admin():
            attrs.pop('role', None)
            # 新建用户必须能设初始密码；修改他人密码则只有管理员可以做
            if self.instance is not None:
                attrs.pop('password', None)
        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)
        avatar = data.get('avatar') or ''
        if avatar.startswith('/media/'):
            from api.core.media_access import sign_media_url
            data['avatar'] = sign_media_url(avatar)
        return data

    def create(self, validated_data):
        from cono.tools.auth_profile import default_role_key, ensure_default_roles
        password = validated_data.pop('password', None) or '123456'
        if not validated_data.get('role'):
            ensure_default_roles()
            validated_data['role'] = default_role_key()
        obj = models.User(**validated_data)
        if password:
            obj.password = self._hash(password)
        obj.save()
        return obj

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        for k, v in validated_data.items():
            setattr(instance, k, v)
        if password:
            instance.password = self._hash(password)
        instance.save()
        return instance

    @staticmethod
    def _hash(password):
        # 必须与老系统一致：md5(老系统 SECRET_KEY + 明文)，否则新系统建/改的账号
        # 在老系统登录不了，反之亦然（两边共用 user 表）。见 cono.tools.password。
        from cono.tools.password import hash_password
        return hash_password(password)


class CustomerContactSerializer(serializers.ModelSerializer):
    # DRF 默认把 AutoField 主键设为只读，那样前端回传的 id 会被丢弃，
    # 每次保存都新建一条联系人，软删除也就失去意义。这里显式声明为可写。
    id = serializers.IntegerField(required=False, allow_null=True)

    class Meta:
        model = models.CustomerContact
        fields = ['id', 'name', 'phone', 'title', 'is_primary', 'remark']


class CustomerSerializer(OperatorFieldsMixin, serializers.ModelSerializer):
    default_fields = ('saler',)
    saler_name = serializers.CharField(source='saler.username', read_only=True)
    contacts = CustomerContactSerializer(many=True, required=False)

    class Meta:
        model = models.Customer
        fields = '__all__'

    def _write_contacts(self, customer, contacts):
        """整体替换联系人列表。

        删除采用软删除（is_delete=True）：发货单的收货人快照虽然独立保存，但
        仍需保留联系人本身的追溯记录，误删也能恢复。
        """
        existing = {c.pk: c for c in customer.contacts.all()}
        primary = None
        kept_ids = []
        for item in contacts or []:
            name = (item.get('name') or '').strip()
            if not name:
                continue
            pk = item.get('id')
            contact = existing.get(pk) if pk else None
            if contact is None:
                contact = models.CustomerContact(customer=customer)
            contact.name = name
            contact.phone = (item.get('phone') or '').strip()
            contact.title = (item.get('title') or '').strip()
            contact.remark = (item.get('remark') or '').strip()
            contact.is_primary = bool(item.get('is_primary'))
            contact.is_delete = False
            contact.save()
            kept_ids.append(contact.pk)
            # 前端若误传多个主联系人，只认第一个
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

    def create(self, validated_data):
        contacts = validated_data.pop('contacts', None)
        customer = super().create(validated_data)
        self._write_contacts(customer, contacts)
        return customer

    def update(self, instance, validated_data):
        contacts = validated_data.pop('contacts', None)
        customer = super().update(instance, validated_data)
        if contacts is not None:
            self._write_contacts(customer, contacts)
        return customer


class WarehouseSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.Warehouse
        fields = '__all__'


class ProductCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = models.ProductCategory
        fields = '__all__'


class ProductImageSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = models.ProductImage
        fields = ['id', 'url', 'sort', 'create_time']

    def get_url(self, obj):
        if not obj.image:
            return ''
        # 统一走 Django 媒体接口；签名 URL 让手机原生图片组件无需额外带 JWT。
        from api.core.media_access import sign_media_url
        return sign_media_url(obj.image.name)


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='productcategory.name', read_only=True)
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    images = ProductImageSerializer(many=True, read_only=True)

    class Meta:
        model = models.Product
        fields = '__all__'


class ContractProductRowSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    product_model = serializers.CharField(source='product.model', read_only=True)
    unit = serializers.CharField(source='product.unit', read_only=True)
    contract_type_display = serializers.CharField(
        source='get_contract_type_display', read_only=True)

    class Meta:
        model = models.Contract_Product
        fields = (
            'id', 'category', 'category_name', 'product', 'product_model',
            'unit', 'contract_type', 'contract_type_display', 'quantity', 'price',
            'total_price', 'description',
        )


class ContractSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source='customer.company_name', read_only=True)
    saler_name = serializers.CharField(source='customer.saler.username', read_only=True)
    attachment = serializers.CharField(read_only=True)
    products = serializers.SerializerMethodField()
    total_collection = serializers.SerializerMethodField()
    total_invoice = serializers.SerializerMethodField()
    payment_ratio = serializers.SerializerMethodField()
    invoice_ratio = serializers.SerializerMethodField()
    outstanding_balance = serializers.SerializerMethodField()

    class Meta:
        model = models.Contract
        fields = '__all__'

    def get_products(self, obj):
        return ContractProductRowSerializer(
            obj.contract_product_set.all(), many=True).data

    @staticmethod
    def _collected_total(obj):
        value = getattr(obj, 'collected_total', None)
        return value if value is not None else obj.total_collection()

    @staticmethod
    def _invoiced_total(obj):
        value = getattr(obj, 'invoiced_total', None)
        return value if value is not None else obj.total_invoice()

    def get_total_collection(self, obj):
        return float(self._collected_total(obj) or 0)

    def get_total_invoice(self, obj):
        return float(self._invoiced_total(obj) or 0)

    def get_payment_ratio(self, obj):
        total = self._collected_total(obj)
        if not obj.total_price:
            return 0
        return int((float(total or 0) / float(obj.total_price)) * 100)

    def get_invoice_ratio(self, obj):
        total = self._invoiced_total(obj)
        if not obj.total_price:
            return 0
        return int((float(total or 0) / float(obj.total_price)) * 100)

    def get_outstanding_balance(self, obj):
        return float((obj.total_price or 0) - (self._collected_total(obj) or 0))


class ContractProductSerializer(serializers.ModelSerializer):
    customer = serializers.IntegerField(source='contract.customer_id', read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)
    product_model = serializers.CharField(source='product.model', read_only=True)
    unit = serializers.CharField(source='product.unit', read_only=True)
    customer_name = serializers.CharField(source='contract.customer.company_name', read_only=True)
    contract_number = serializers.CharField(source='contract.contract_number', read_only=True)
    contract_date = serializers.DateField(source='contract.date', read_only=True)
    contract_order_number = serializers.IntegerField(source='contract.order_number', read_only=True)
    contract_type_display = serializers.CharField(source='get_contract_type_display', read_only=True)

    class Meta:
        model = models.Contract_Product
        fields = '__all__'


class QuotationItemSerializer(serializers.ModelSerializer):
    productcategory_name = serializers.CharField(
        source='productcategory.name', read_only=True)
    product_model = serializers.CharField(source='product.model', read_only=True)
    unit = serializers.CharField(source='product.unit', read_only=True)
    service_type_display = serializers.CharField(
        source='get_service_type_display', read_only=True)

    class Meta:
        model = models.QuotationItem
        fields = '__all__'


class QuotationSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(
        source='customer.company_name', read_only=True)
    items = serializers.SerializerMethodField()
    item_count = serializers.SerializerMethodField()
    total_quantity = serializers.SerializerMethodField()

    class Meta:
        model = models.Quotation
        fields = '__all__'

    def _items(self, obj):
        return [item for item in obj.items.all() if not item.is_delete]

    def get_items(self, obj):
        return QuotationItemSerializer(self._items(obj), many=True).data

    def get_item_count(self, obj):
        return len(self._items(obj))

    def get_total_quantity(self, obj):
        return sum(item.quantity for item in self._items(obj))


class CollectionSerializer(serializers.ModelSerializer):
    customer = serializers.IntegerField(source='contract.customer_id', read_only=True)
    customer_name = serializers.CharField(source='contract.customer.company_name', read_only=True)
    contract_number = serializers.CharField(source='contract.contract_number', read_only=True)
    collection_method_display = serializers.CharField(source='get_collection_method_display', read_only=True)
    saler_name = serializers.CharField(source='contract.customer.saler.username', read_only=True)
    contract_total_price = serializers.SerializerMethodField()
    contract_balance = serializers.SerializerMethodField()
    collection_ratio = serializers.SerializerMethodField()

    class Meta:
        model = models.Collection
        fields = '__all__'

    def validate_amount(self, value):
        if value is None or value <= 0:
            raise serializers.ValidationError('回款金额必须大于 0')
        return value

    def validate(self, attrs):
        contract = attrs.get('contract') or getattr(self.instance, 'contract', None)
        amount = attrs.get('amount')
        if contract is None:
            return attrs
        if amount is None:
            return attrs
        # 编辑时先把本条原有金额从已收里扣掉，再判断是否超出合同总额
        paid = models.Collection.objects.filter(
            contract=contract, is_delete=False).aggregate(
            total=Sum('amount'))['total'] or 0
        if self.instance is not None:
            paid -= self.instance.amount
        if paid + amount > contract.total_price:
            raise serializers.ValidationError(
                '回款金额超出合同未收余额（可回款 %.2f 元）' % (
                    contract.total_price - paid))
        return attrs

    def get_contract_total_price(self, obj):
        return float(obj.contract.total_price or 0)

    def get_contract_balance(self, obj):
        collected = getattr(obj, 'contract_collected_total', None)
        if collected is None:
            collected = obj.contract.total_collection()
        return float((obj.contract.total_price or 0) - (collected or 0))

    def get_collection_ratio(self, obj):
        if not obj.contract.total_price:
            return 0
        collected = getattr(obj, 'contract_collected_total', None)
        if collected is None:
            collected = obj.contract.total_collection()
        return int((float(collected or 0) / float(obj.contract.total_price)) * 100)


class InvoiceSerializer(OperatorFieldsMixin, serializers.ModelSerializer):
    force_fields = ('invoice_man',)
    customer = serializers.IntegerField(source='contract.customer_id', read_only=True)
    customer_name = serializers.CharField(source='contract.customer.company_name', read_only=True)
    contract_number = serializers.CharField(source='contract.contract_number', read_only=True)
    invoice_man_name = serializers.CharField(source='invoice_man.username', read_only=True)
    contract_total_price = serializers.SerializerMethodField()
    contract_invoice_ratio = serializers.SerializerMethodField()
    contract_balance = serializers.SerializerMethodField()
    contract_uninvoiced_amount = serializers.SerializerMethodField()

    class Meta:
        model = models.Invoice
        fields = '__all__'
        # invoice_man 由登录用户补全，前端编辑表单不传，否则编辑会因必填校验失败。
        extra_kwargs = {'invoice_man': {'required': False}}

    def validate_amount(self, value):
        if value is None or value <= 0:
            raise serializers.ValidationError('开票金额必须大于 0')
        return value

    def validate(self, attrs):
        contract = attrs.get('contract') or getattr(self.instance, 'contract', None)
        amount = attrs.get('amount')
        if contract is None:
            return attrs
        if not attrs.get('invoice_man') and self.instance is None:
            request = self.context.get('request')
            user = getattr(request, 'user', None)
            if user is not None and getattr(user, 'pk', None):
                attrs['invoice_man'] = user
        if amount is None:
            return attrs
        invoiced = models.Invoice.objects.filter(
            contract=contract, is_delete=False).aggregate(
            total=Sum('amount'))['total'] or 0
        if self.instance is not None:
            invoiced -= self.instance.amount
        if invoiced + amount > contract.total_price:
            raise serializers.ValidationError(
                '开票金额超出合同总额（可开票 %.2f 元）' % (
                    contract.total_price - invoiced))
        return attrs

    def get_contract_total_price(self, obj):
        return float(obj.contract.total_price or 0)

    def get_contract_invoice_ratio(self, obj):
        if not obj.contract.total_price:
            return 0
        invoiced = getattr(obj, 'contract_invoiced_total', None)
        if invoiced is None:
            invoiced = obj.contract.total_invoice()
        return int((float(invoiced or 0) / float(obj.contract.total_price)) * 100)

    def get_contract_balance(self, obj):
        collected = getattr(obj, 'contract_collected_total', None)
        if collected is None:
            collected = obj.contract.total_collection()
        return float((obj.contract.total_price or 0) - (collected or 0))

    def get_contract_uninvoiced_amount(self, obj):
        invoiced = getattr(obj, 'contract_invoiced_total', None)
        if invoiced is None:
            invoiced = obj.contract.total_invoice()
        remaining = (obj.contract.total_price or 0) - invoiced
        return float(max(remaining, 0))


class ServiceSerializer(OperatorFieldsMixin, serializers.ModelSerializer):
    force_fields = ('repairman',)
    customer_name = serializers.CharField(source='customer.company_name', read_only=True)
    productcategory_name = serializers.CharField(source='productcategory.name', read_only=True)
    product_model = serializers.CharField(source='product.model', read_only=True)
    repairman_name = serializers.CharField(source='repairman.username', read_only=True)
    warranty_display = serializers.CharField(source='get_warranty_display', read_only=True)
    warranty_end_display = serializers.CharField(source='get_warranty_end_display', read_only=True)
    return_status_display = serializers.CharField(source='get_return_status_display', read_only=True)

    class Meta:
        model = models.Service
        fields = '__all__'
        # 唯一性改由 validate_service_number 与数据库约束共同保证：
        # DRF 自动生成的 UniqueValidator 在校验阶段就把重复号判成 400，
        # 服务端自动生成编号时一旦并发撞号，视图里的 IntegrityError 重试
        # 就永远执行不到。这里关掉自动校验，把并发兜底留给数据库。
        extra_kwargs = {'service_number': {'required': False, 'validators': []}}

    def validate_service_number(self, value):
        """手填编号时给出明确提示；服务端生成走 save() 不经过这里。"""
        value = (value or '').strip()
        if not value:
            return value
        qs = models.Service.objects.filter(service_number=value)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('该维修编号已存在')
        return value


class ServiceDetailSerializer(OperatorFieldsMixin, serializers.ModelSerializer):
    force_fields = ('repairman',)
    customer = serializers.IntegerField(source='service.customer_id', read_only=True)
    customer_name = serializers.CharField(source='service.customer.company_name', read_only=True)
    service_number = serializers.CharField(source='service.service_number', read_only=True)
    productcategory_name = serializers.CharField(source='productcategory.name', read_only=True)
    product_model = serializers.CharField(source='product.model', read_only=True)
    repairman_name = serializers.CharField(source='repairman.username', read_only=True)
    product_number = serializers.CharField(source='service.product_number', read_only=True)
    warranty_display = serializers.CharField(source='service.get_warranty_display', read_only=True)
    service_date = serializers.DateField(source='service.date', read_only=True)
    repairman = serializers.PrimaryKeyRelatedField(queryset=models.User.objects.all(), required=False)

    class Meta:
        model = models.ServiceDetail
        fields = '__all__'


class ReturnProductSerializer(OperatorFieldsMixin, serializers.ModelSerializer):
    force_fields = ('user',)
    customer = serializers.IntegerField(source='service.customer_id', read_only=True)
    customer_name = serializers.CharField(source='service.customer.company_name', read_only=True)
    service_number = serializers.CharField(source='service.service_number', read_only=True)
    user_name = serializers.CharField(source='user.username', read_only=True)
    productcategory_name = serializers.CharField(source='service.productcategory.name', read_only=True)
    product_model = serializers.CharField(source='service.product.model', read_only=True)

    class Meta:
        model = models.ReturnProduct
        fields = '__all__'


class PlanCableSerializer(serializers.ModelSerializer):
    cable_type_display = serializers.CharField(
        source='get_cable_type_display', read_only=True)

    class Meta:
        model = models.PlanCable
        fields = ('id', 'cable_type', 'cable_type_display', 'specification',
                  'length', 'count', 'remark')
        read_only_fields = ('id',)

    def validate_specification(self, value):
        return (value or '').strip()

    def validate_length(self, value):
        if value is None or value <= 0:
            raise serializers.ValidationError('线缆长度必须大于 0')
        return value

    def validate_count(self, value):
        if value is None or value < 1:
            raise serializers.ValidationError('线缆根数必须大于 0')
        return value


class PlanProjectParameterSerializer(serializers.ModelSerializer):
    cables = PlanCableSerializer(many=True, required=False)
    cabinet_color_display = serializers.CharField(
        source='get_cabinet_color_display', read_only=True)
    air_condition_direction_display = serializers.CharField(
        source='get_air_condition_direction_display', read_only=True)
    water_port_direction_display = serializers.CharField(
        source='get_water_port_direction_display', read_only=True)
    display_mode_display = serializers.CharField(
        source='get_display_mode_display', read_only=True)
    display_device_display = serializers.CharField(
        source='get_display_device_display', read_only=True)

    class Meta:
        model = models.PlanProjectParameter
        fields = ('id', 'cabinet_color', 'cabinet_color_display',
                  'air_condition_direction', 'air_condition_direction_display',
                  'water_port_direction', 'water_port_direction_display',
                  'display_mode', 'display_mode_display',
                  'display_device', 'display_device_display',
                  'cable_set_count', 'cables')
        read_only_fields = ('id',)

    def validate_cable_set_count(self, value):
        if value is None or value < 1:
            raise serializers.ValidationError('线缆配置总套数必须大于 0')
        return value


class PlanSerializer(OperatorFieldsMixin, serializers.ModelSerializer):
    force_fields = ('production_man',)
    contract_number = serializers.CharField(source='contract.contract_number', read_only=True)
    customer_name = serializers.CharField(source='contract.customer.company_name', read_only=True)
    reserve_code = serializers.CharField(source='reserve_batch.code', read_only=True)
    # 只写字段：前端只拿到编号时由后端建/取批次，避免让界面先调一次建批次接口
    reserve_code_input = serializers.CharField(
        write_only=True, required=False, allow_blank=True, max_length=20)
    plan_number = serializers.CharField(read_only=True)
    productcategory_name = serializers.CharField(source='productcategory.name', read_only=True)
    product_model = serializers.CharField(source='product.model', read_only=True)
    production_man_name = serializers.CharField(source='production_man.username', read_only=True)
    unit_display = serializers.CharField(source='get_unit_display', read_only=True)
    project_parameters = serializers.SerializerMethodField()
    industry_attachment_display = serializers.SerializerMethodField()
    power_model_info = serializers.SerializerMethodField()
    completed_status_display = serializers.CharField(source='get_completed_status_display', read_only=True)
    is_temp_plan = serializers.SerializerMethodField()
    # 已派单量与已发量，列表直接展示缺口，不用前端另算
    tasked_quantity = serializers.SerializerMethodField()
    delivered_quantity = serializers.SerializerMethodField()

    class Meta:
        model = models.Plan
        fields = '__all__'
        # 状态由数量推导，不接受客户端指定
        read_only_fields = ('completed_status', 'completed')

    def get_is_temp_plan(self, obj):
        return obj.is_temp_plan

    def get_project_parameters(self, obj):
        parameter = get_project_parameter(obj)
        return PlanProjectParameterSerializer(parameter).data if parameter else None

    def get_power_model_info(self, obj):
        model_code = obj.product.model if obj.product_id else ''
        preloaded = self.context.get('power_model_info_map')
        if preloaded is not None and model_code in preloaded:
            return preloaded[model_code]
        cache = getattr(self, '_power_model_info_cache', None)
        if cache is None:
            cache = {}
            self._power_model_info_cache = cache
        if model_code not in cache:
            cache[model_code] = power_model_info(model_code)
        return cache[model_code]

    def get_industry_attachment_display(self, obj):
        info = self.get_power_model_info(obj)
        code = info.get('attachment_code') or obj.industry_attachment_code
        name = info.get('attachment_name') or obj.industry_attachment_name
        if not code and not name:
            return ''
        return '{} · {}'.format(code, name) if code else name

    def to_internal_value(self, data):
        raw = data.get('project_parameters') if isinstance(data, dict) else None
        attrs = super().to_internal_value(data)
        if raw is not None:
            nested = PlanProjectParameterSerializer(data=raw)
            nested.is_valid(raise_exception=True)
            attrs['project_parameters'] = nested.validated_data
        return attrs

    def get_tasked_quantity(self, obj):
        # 列表走 get_queryset 的注解，详情单条查询没有注解时实时算
        value = getattr(obj, 'tasked_total', None)
        if value is not None:
            return value
        return models.ProductionTask.objects.filter(
            contract=obj, is_delete=False,
        ).aggregate(total=Sum('quantity'))['total'] or 0

    def get_delivered_quantity(self, obj):
        value = getattr(obj, 'delivered_total', None)
        if value is not None:
            return value
        return models.ProductDelivery.objects.filter(
            contract=obj, is_delete=False,
        ).aggregate(total=Sum('quantity'))['total'] or 0

    def validate_productcategory(self, value):
        if is_production_plan_category(value):
            return value
        if self.instance is None or self.instance.productcategory_id != value.id:
            raise serializers.ValidationError(
                '生产计划只支持感应加热电源和感应斩波电源')
        return value

    def validate(self, attrs):
        # 保护①：计划量可以改，但不能改到比已经发生的业务量还小，
        # 否则「已派单/已发货」会凭空超出计划量，状态推导随之失真。
        instance = self.instance
        if instance is not None and 'quantity' in attrs:
            delivered = models.ProductDelivery.objects.filter(
                contract=instance, is_delete=False,
            ).aggregate(total=Sum('quantity'))['total'] or 0
            tasked = models.ProductionTask.objects.filter(
                contract=instance, is_delete=False,
            ).aggregate(total=Sum('quantity'))['total'] or 0
            floor = max(delivered, tasked)
            if attrs['quantity'] < floor:
                raise serializers.ValidationError({
                    'quantity': '计划数量不能小于已派单数量 {} / 已发货数量 {}'.format(
                        tasked, delivered)})

        contract = attrs.get('contract', getattr(self.instance, 'contract', None))
        batch = attrs.get('reserve_batch', getattr(self.instance, 'reserve_batch', None))
        code = (attrs.get('reserve_code_input') or '').strip().upper()
        if contract is None and batch is None and not code:
            raise serializers.ValidationError({
                'contract': '合同编号与备用编号必须填写一项'})
        # 编号与合同号共用「项目编号」展示位，必须在校验阶段就拦住重号，
        # 否则错误会拖到 create() 里抛，前端只能看到一个对不上的字段报错。
        if code and models.Contract.objects.filter(
                contract_number__iexact=code, is_delete=False).exists():
            raise serializers.ValidationError(
                {'reserve_code_input': '该编号已被合同使用，请换一个'})
        return attrs

    def _resolve_reserve_batch(self, attrs):
        """按 reserve_code_input 建或取备用批次。"""
        code = (attrs.pop('reserve_code_input', '') or '').strip().upper()
        if not code:
            return
        # code 是全库唯一（软删记录也占着），所以不能带 is_delete 过滤查，
        # 否则会漏掉软删批次再撞 UNIQUE 约束。
        batch = models.ReserveBatch.objects.filter(code=code).first()
        if batch is None:
            batch = models.ReserveBatch.objects.create(code=code)
        elif batch.is_delete:
            batch.is_delete = False
            batch.save(update_fields=['is_delete', 'update_time'])
        attrs['reserve_batch'] = batch

    def create(self, validated_data):
        project_parameters = validated_data.pop('project_parameters', None)
        self._resolve_reserve_batch(validated_data)
        plan = super().create(validated_data)
        if project_parameters is not None:
            save_project_parameters(plan, project_parameters)
        return plan

    def update(self, instance, validated_data):
        project_parameters = validated_data.pop('project_parameters', None)
        self._resolve_reserve_batch(validated_data)
        plan = super().update(instance, validated_data)
        if project_parameters is not None:
            save_project_parameters(plan, project_parameters)
        return plan


class ProjectProgressSerializer(serializers.ModelSerializer):
    """项目进度表：生产计划 + 图纸/派单/发货状态。"""

    plan_number = serializers.CharField(read_only=True)
    contract_id = serializers.IntegerField(read_only=True, allow_null=True)
    has_contract = serializers.SerializerMethodField()
    customer_id = serializers.SerializerMethodField()
    customer_name = serializers.SerializerMethodField()
    productcategory_name = serializers.CharField(
        source='productcategory.name', read_only=True)
    product_model = serializers.CharField(source='product.model', read_only=True)
    unit_display = serializers.CharField(source='get_unit_display', read_only=True)
    production_man_name = serializers.CharField(
        source='production_man.username', read_only=True)
    has_electrical = serializers.SerializerMethodField()
    has_mechanical = serializers.SerializerMethodField()
    has_task = serializers.SerializerMethodField()
    has_delivery = serializers.SerializerMethodField()
    progress_status = serializers.SerializerMethodField()
    progress_status_display = serializers.SerializerMethodField()
    progress_percent = serializers.SerializerMethodField()
    milestones = serializers.SerializerMethodField()
    missing_drawings = serializers.SerializerMethodField()
    missing_items = serializers.SerializerMethodField()
    is_overdue = serializers.SerializerMethodField()
    days_to_delivery = serializers.SerializerMethodField()

    class Meta:
        model = models.Plan
        fields = (
            'id', 'plan_number', 'contract_id', 'has_contract',
            'customer_id', 'customer_name', 'productcategory_name', 'product_model',
            'quantity', 'unit_display', 'effective_date', 'delivery_date',
            'production_man_name', 'has_electrical', 'has_mechanical',
            'has_task', 'has_delivery', 'progress_status',
            'progress_status_display', 'progress_percent', 'milestones',
            'missing_drawings', 'missing_items', 'is_overdue', 'days_to_delivery',
        )

    def get_has_contract(self, obj):
        return bool(obj.contract_id)

    def get_customer_id(self, obj):
        return obj.contract.customer_id if obj.contract_id else None

    def get_customer_name(self, obj):
        if obj.contract_id:
            customer_id = obj.contract.customer_id
            if obj.contract.customer:
                return obj.contract.customer.company_name or f'客户 #{customer_id}'
            return f'客户 #{customer_id}'
        return ''

    def _contract_info(self, obj):
        if not obj.contract_id:
            return False, None, False, None
        cache = self.context.setdefault('_progress_contract_info', {})
        if obj.contract_id not in cache:
            from api.core.project_files import (
                ELECTRICAL_FOLDER_KEYWORDS, ELECTRICAL_FOLDER_NAMES,
                MECHANICAL_FOLDER_KEYWORDS, MECHANICAL_FOLDER_NAMES,
                folder_files_info)
            electrical, electrical_at = folder_files_info(
                obj.contract, ELECTRICAL_FOLDER_NAMES,
                ELECTRICAL_FOLDER_KEYWORDS)
            mechanical, mechanical_at = folder_files_info(
                obj.contract, MECHANICAL_FOLDER_NAMES,
                MECHANICAL_FOLDER_KEYWORDS)
            cache[obj.contract_id] = (
                electrical, electrical_at, mechanical, mechanical_at)
        return cache[obj.contract_id]

    def get_has_electrical(self, obj):
        return self._contract_info(obj)[0]

    def get_has_mechanical(self, obj):
        return self._contract_info(obj)[2]

    def get_has_task(self, obj):
        value = getattr(obj, 'task_exists', None)
        if value is not None:
            return bool(value)
        return models.ProductionTask.objects.filter(
            contract=obj, is_delete=False).exists()

    def get_has_delivery(self, obj):
        value = getattr(obj, 'delivery_exists', None)
        if value is not None:
            return bool(value)
        return models.ProductDelivery.objects.filter(
            contract=obj, is_delete=False).exists()

    def _status(self, obj):
        if self.get_has_delivery(obj):
            return 'completed'
        if self.get_has_task(obj):
            return 'producing'
        electrical, _electrical_at, mechanical, _mechanical_at = (
            self._contract_info(obj))
        if not electrical:
            return 'pending'
        if not mechanical:
            return 'electrical'
        return 'mechanical'

    def get_progress_status(self, obj):
        return self._status(obj)

    def get_progress_status_display(self, obj):
        return {
            'pending': '待排产',
            'electrical': '电气图纸已上传',
            'mechanical': '机构图纸已上传',
            'producing': '生产中',
            'completed': '已完成',
        }[self._status(obj)]

    def get_progress_percent(self, obj):
        return {
            'pending': 20,
            'electrical': 40,
            'mechanical': 60,
            'producing': 80,
            'completed': 100,
        }[self._status(obj)]

    def get_milestones(self, obj):
        _electrical, electrical_at, _mechanical, mechanical_at = (
            self._contract_info(obj))

        def iso(value):
            return value.isoformat() if value else None

        # BOM 没有独立台账，项目筹备阶段一旦有图纸确认就视为 BOM 已确认；
        # 取电气/机械中较早的时间，避免 BOM 被错误地串在电气图纸之后。
        preparation_times = [
            value for value in (electrical_at, mechanical_at) if value]
        bom_at = min(preparation_times) if preparation_times else None
        return {
            'plan_created': iso(obj.create_time),
            'bom_confirmed': iso(bom_at),
            'electrical_uploaded': iso(electrical_at),
            'mechanical_uploaded': iso(mechanical_at),
            'purchase_confirmed': iso(getattr(obj, 'task_date', None)),
            'task_created': iso(getattr(obj, 'task_date', None)),
            'packaged': iso(getattr(obj, 'delivery_date_actual', None)),
            'delivery_created': iso(getattr(obj, 'delivery_date_actual', None)),
        }

    def get_missing_drawings(self, obj):
        electrical, _electrical_at, mechanical, _mechanical_at = (
            self._contract_info(obj))
        missing = []
        if not electrical:
            missing.append('电气图纸')
        if not mechanical:
            missing.append('机构图纸')
        return missing

    def get_missing_items(self, obj):
        missing = self.get_missing_drawings(obj)
        if missing:
            return missing
        if not self.get_has_task(obj):
            return ['派任务单']
        if not self.get_has_delivery(obj):
            return ['发货信息']
        return []

    def get_is_overdue(self, obj):
        if self.get_has_delivery(obj):
            return False
        return bool(obj.delivery_date and obj.delivery_date < timezone.localdate())

    def get_days_to_delivery(self, obj):
        if not obj.delivery_date:
            return None
        return (obj.delivery_date - timezone.localdate()).days


class ProductionTaskSerializer(OperatorFieldsMixin, serializers.ModelSerializer):
    force_fields = ('production_man',)
    production_man_name = serializers.CharField(source='production_man.username', read_only=True)
    plan_number = serializers.SerializerMethodField()
    customer_id = serializers.SerializerMethodField()
    customer_name = serializers.SerializerMethodField()
    plan_quantity = serializers.SerializerMethodField()
    plan_productcategory_name = serializers.SerializerMethodField()
    plan_product_model = serializers.SerializerMethodField()
    plan_status = serializers.SerializerMethodField()
    plan_status_display = serializers.SerializerMethodField()
    effective_date = serializers.SerializerMethodField()
    delivery_date = serializers.SerializerMethodField()
    unit_display = serializers.SerializerMethodField()
    tasked_quantity = serializers.SerializerMethodField()
    remaining_quantity = serializers.SerializerMethodField()
    is_temp_plan = serializers.SerializerMethodField()
    configuration = serializers.SerializerMethodField()
    project_parameters = serializers.SerializerMethodField()
    power_model_info = serializers.SerializerMethodField()
    industry_attachment_display = serializers.SerializerMethodField()

    class Meta:
        model = models.ProductionTask
        fields = '__all__'

    def get_plan_number(self, obj):
        plan = obj.contract
        return plan.plan_number if plan else ''

    def get_customer_id(self, obj):
        plan = obj.contract
        return plan.contract.customer_id if plan and plan.contract_id else None

    def get_customer_name(self, obj):
        plan = obj.contract
        if plan and plan.contract and plan.contract.customer:
            return plan.contract.customer.company_name
        return ''

    def get_plan_quantity(self, obj):
        return obj.contract.quantity if obj.contract else None

    def get_plan_productcategory_name(self, obj):
        plan = obj.contract
        return plan.productcategory.name if plan and plan.productcategory_id else ''

    def get_plan_product_model(self, obj):
        plan = obj.contract
        return plan.product.model if plan and plan.product_id else ''

    def get_plan_status(self, obj):
        return obj.contract.completed_status if obj.contract else None

    def get_plan_status_display(self, obj):
        return obj.contract.get_completed_status_display() if obj.contract else ''

    def get_effective_date(self, obj):
        return obj.contract.effective_date if obj.contract else None

    def get_delivery_date(self, obj):
        return obj.contract.delivery_date if obj.contract else None

    def get_unit_display(self, obj):
        return obj.contract.get_unit_display() if obj.contract else ''

    def get_tasked_quantity(self, obj):
        value = getattr(obj, 'plan_tasked_total', None)
        if value is not None:
            return value
        return models.ProductionTask.objects.filter(
            contract_id=obj.contract_id, is_delete=False,
        ).aggregate(total=Sum('quantity'))['total'] or 0

    def get_remaining_quantity(self, obj):
        plan_quantity = obj.contract.quantity if obj.contract else 0
        return max((plan_quantity or 0) - self.get_tasked_quantity(obj), 0)

    def get_is_temp_plan(self, obj):
        return obj.contract.is_temp_plan if obj.contract else False

    def get_configuration(self, obj):
        return obj.contract.configuration if obj.contract else ''

    def get_project_parameters(self, obj):
        parameter = get_project_parameter(obj.contract) if obj.contract else None
        return PlanProjectParameterSerializer(parameter).data if parameter else None

    def get_power_model_info(self, obj):
        plan = obj.contract
        model_code = plan.product.model if plan and plan.product_id else ''
        preloaded = self.context.get('power_model_info_map')
        if preloaded is not None and model_code in preloaded:
            return preloaded[model_code]
        cache = getattr(self, '_power_model_info_cache', None)
        if cache is None:
            cache = {}
            self._power_model_info_cache = cache
        if model_code not in cache:
            cache[model_code] = power_model_info(model_code)
        return cache[model_code]

    def get_industry_attachment_display(self, obj):
        plan = obj.contract
        info = self.get_power_model_info(obj)
        code = info.get('attachment_code') or (
            plan.industry_attachment_code if plan else '')
        name = info.get('attachment_name') or (
            plan.industry_attachment_name if plan else '')
        if not code and not name:
            return ''
        return '{} · {}'.format(code, name) if code else name

    def validate(self, attrs):
        # 派单量不能超过该计划行的剩余可派量，否则「已派单」会大于「计划量」，
        # 状态推导会把计划直接判成已完成，剩余量也再没有机会派出去。
        plan = attrs.get('contract') or getattr(self.instance, 'contract', None)
        quantity = attrs.get('quantity', getattr(self.instance, 'quantity', 0))
        if plan is None or not quantity:
            return attrs
        if not is_production_plan_category(plan.productcategory):
            raise serializers.ValidationError({
                'contract': '派任务单只支持感应加热电源和感应斩波电源'})

        tasked = models.ProductionTask.objects.filter(
            contract=plan, is_delete=False,
        ).exclude(pk=getattr(self.instance, 'pk', None)
                  ).aggregate(total=Sum('quantity'))['total'] or 0
        remaining = (plan.quantity or 0) - tasked
        if quantity > remaining:
            raise serializers.ValidationError({
                'quantity': '下单数量 {} 超过剩余可派数量 {}（计划 {}，已派 {}）'.format(
                    quantity, max(remaining, 0), plan.quantity, tasked)})
        return attrs


class ContractFileSerializer(serializers.ModelSerializer):
    plan_number = serializers.SerializerMethodField()
    productcategory_name = serializers.SerializerMethodField()
    product_model = serializers.SerializerMethodField()
    quantity = serializers.SerializerMethodField()

    class Meta:
        model = models.ContractFile
        fields = '__all__'

    def get_plan_number(self, obj):
        plan = obj.contract
        return plan.plan_number if plan else ''

    def get_productcategory_name(self, obj):
        plan = obj.contract
        if plan and plan.productcategory:
            return plan.productcategory.name
        return ''

    def get_product_model(self, obj):
        plan = obj.contract
        if plan and plan.product:
            return plan.product.model
        return ''

    def get_quantity(self, obj):
        return obj.contract.quantity if obj.contract else None


class ProductLabelSerializer(serializers.ModelSerializer):
    product_model = serializers.CharField(source='product.model', read_only=True)
    productcategory_name = serializers.SerializerMethodField()

    class Meta:
        model = models.ProductLabel
        fields = '__all__'

    def get_productcategory_name(self, obj):
        if obj.product and obj.product.productcategory:
            return obj.product.productcategory.name
        return ''


class ProjectNameplateSerializer(serializers.ModelSerializer):
    project_number = serializers.SerializerMethodField()
    product_name = serializers.SerializerMethodField()
    product_model = serializers.SerializerMethodField()
    label_available = serializers.SerializerMethodField()

    class Meta:
        model = models.ProjectNameplate
        fields = (
            'id', 'plan', 'project_number', 'product_name', 'product_model',
            'content', 'order_number', 'power', 'frequency', 'factory_date',
            'label_available', 'create_time', 'update_time',
        )
        read_only_fields = (
            'project_number', 'product_name', 'product_model', 'label_available',
            'create_time', 'update_time',
        )

    def get_project_number(self, obj):
        return obj.plan.plan_number if obj.plan_id else ''

    def get_product_name(self, obj):
        if obj.plan_id and obj.plan.productcategory_id:
            return obj.plan.productcategory.name
        return ''

    def get_product_model(self, obj):
        if obj.plan_id and obj.plan.product_id:
            return obj.plan.product.model
        return ''

    def get_label_available(self, obj):
        if not obj.plan_id or not obj.plan.product_id:
            return False
        return models.ProductLabel.objects.filter(
            product_id=obj.plan.product_id, is_delete=False).exists()

    def validate_plan(self, plan):
        if plan.is_delete:
            raise serializers.ValidationError('项目已删除')
        if not is_production_plan_category(plan.productcategory):
            raise serializers.ValidationError(
                '发货资料只支持感应加热电源和感应斩波电源')
        if not models.ProductLabel.objects.filter(
                product_id=plan.product_id, is_delete=False).exists():
            raise serializers.ValidationError(
                '请到铭牌管理中添加产品铭牌信息')
        qs = models.ProjectNameplate.objects.filter(
            plan=plan, is_delete=False)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('该项目产品已存在项目铭牌')
        return plan

    def validate(self, attrs):
        plan = attrs.get('plan') or getattr(self.instance, 'plan', None)
        if 'order_number' in attrs:
            attrs['order_number'] = (attrs['order_number'] or '').strip()
        elif self.instance is None and plan is not None and plan.contract_id:
            from api.core.project_files import project_order_number
            attrs['order_number'] = project_order_number(plan.contract)

        label = None
        if plan is not None and plan.product_id:
            label = models.ProductLabel.objects.filter(
                product_id=plan.product_id, is_delete=False,
            ).order_by('-id').first()
        for field in ('power', 'frequency'):
            if field in attrs:
                attrs[field] = (attrs[field] or '').strip()
            current = attrs.get(field) or getattr(self.instance, field, '')
            if not current and label is not None:
                attrs[field] = getattr(label, field, '') or ''
        return attrs


class ProductDeliverySerializer(OperatorFieldsMixin, serializers.ModelSerializer):
    force_fields = ('delivery_man',)
    customer = serializers.SerializerMethodField()
    customer_name = serializers.SerializerMethodField()
    delivery_man_name = serializers.CharField(source='delivery_man.username', read_only=True)
    contract_number = serializers.SerializerMethodField()
    contract_id = serializers.SerializerMethodField()
    plan_quantity = serializers.SerializerMethodField()
    contact_person = serializers.SerializerMethodField()
    phone = serializers.SerializerMethodField()
    address = serializers.SerializerMethodField()

    class Meta:
        model = models.ProductDelivery
        fields = '__all__'
        # 发货人由后端按当前登录用户写入，前端不传
        extra_kwargs = {'delivery_man': {'required': False}}

    def get_contract_number(self, obj):
        plan = obj.contract
        return plan.plan_number if plan else ''

    def get_contract_id(self, obj):
        return obj.contract.contract_id if obj.contract else None

    def get_plan_quantity(self, obj):
        return obj.contract.quantity if obj.contract else None

    def _customer(self, obj):
        contract = obj.contract.contract if obj.contract and obj.contract.contract else None
        return contract.customer if contract else None

    def get_customer(self, obj):
        customer = self._customer(obj)
        return customer.id if customer else None

    def get_customer_name(self, obj):
        customer = self._customer(obj)
        return customer.company_name if customer else ''

    def get_contact_person(self, obj):
        customer = self._customer(obj)
        return obj.receiver or (customer.primary_contact_name if customer else '')

    def get_phone(self, obj):
        customer = self._customer(obj)
        return obj.receiver_phone or (customer.primary_contact_phone if customer else '')

    def get_address(self, obj):
        customer = self._customer(obj)
        return obj.receiver_address or (customer.address if customer else '')

    def validate(self, attrs):
        plan = attrs.get('contract') or getattr(self.instance, 'contract', None)
        customer = plan.contract.customer if plan and plan.contract else None
        if not customer:
            return attrs

        fallbacks = {
            'receiver': customer.primary_contact_name,
            'receiver_phone': customer.primary_contact_phone,
            'receiver_address': customer.address or '',
        }
        for field, fallback in fallbacks.items():
            if field in attrs:
                if not attrs[field]:
                    attrs[field] = fallback
            elif self.instance is None:
                attrs[field] = fallback
        return attrs


class CompanySerializer(serializers.ModelSerializer):
    class Meta:
        model = models.MyCompany
        fields = '__all__'


class UserLogSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    user_name = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = models.UserLog
        fields = '__all__'


class AuthRoleSerializer(serializers.ModelSerializer):
    builtin = serializers.SerializerMethodField()

    class Meta:
        model = models.AuthRole
        fields = '__all__'

    def get_builtin(self, obj):
        from cono.tools.auth_profile import is_builtin_role
        return is_builtin_role(obj.key)

    def validate_key(self, value):
        # 角色标识会写进 user.role 并作为权限缓存键，限制为字母/数字/下划线/短横线。
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,32}', value or ''):
            raise serializers.ValidationError('角色标识只能包含字母、数字、下划线和短横线')
        return value

    def validate(self, attrs):
        if self.instance is not None:
            if 'key' in attrs and attrs['key'] != self.instance.key:
                raise serializers.ValidationError({'key': '角色标识创建后不可修改'})
            if self.instance.key == 'admin':
                # admin 的权限/菜单始终由 settings 同步（中间件与 API 也直接放行），
                # 允许改中文名，但忽略权限与栏目修改，避免前端以为改成功了。
                attrs.pop('permissions', None)
                attrs.pop('menus', None)
        return attrs


class AccountVaultSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.AccountVault
        fields = '__all__'

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if data.get('password'):
            from cono.tools.secret_box import decrypt_secret
            data['password'] = decrypt_secret(data['password'])
        return data


class ApiCredentialSerializer(serializers.ModelSerializer):
    """API 凭证。Secret 只在创建/重置时返回一次，库中只保存哈希。"""
    secret_masked = serializers.SerializerMethodField()
    secret_hashed = serializers.SerializerMethodField()
    created_by_name = serializers.SerializerMethodField()
    role_name = serializers.SerializerMethodField()
    expired = serializers.SerializerMethodField()

    class Meta:
        model = models.ApiCredential
        fields = (
            'id', 'name', 'app_key', 'secret_masked', 'secret_hashed',
            'role', 'role_name', 'rate_limit_per_minute', 'allowed_ips',
            'remark', 'is_active', 'expires_at', 'last_used_at',
            'created_by_name', 'expired', 'create_time', 'update_time',
        )
        read_only_fields = (
            'app_key', 'secret_masked', 'secret_hashed', 'role_name',
            'last_used_at', 'created_by_name', 'expired', 'create_time',
            'update_time',
        )

    def validate_role(self, value):
        from cono.tools.auth_profile import BUILTIN_ROLE_KEYS
        if value not in BUILTIN_ROLE_KEYS and not models.AuthRole.objects.filter(
                key=value).exists():
            raise serializers.ValidationError('角色不存在')
        request = self.context.get('request')
        if request is not None and effective_role(request.user) != 'admin':
            current = self.instance.role if self.instance is not None else 'upkeeper'
            if value != current:
                raise serializers.ValidationError('只有管理员可以修改凭证角色')
        return value

    def validate_allowed_ips(self, value):
        import ipaddress
        import re
        for token in re.split(r'[\s,]+', (value or '').strip()):
            if not token:
                continue
            try:
                ipaddress.ip_network(token, strict=False)
            except ValueError:
                raise serializers.ValidationError(
                    'IP 或 CIDR 格式不正确：{}'.format(token))
        return value

    def get_secret_masked(self, obj):
        if obj.app_secret_hint:
            return obj.app_secret_hint
        secret = obj.app_secret or ''
        if len(secret) <= 8:
            return '********'
        return '{}****{}'.format(secret[:4], secret[-4:])

    def get_secret_hashed(self, obj):
        return bool(obj.app_secret_hash)

    def get_created_by_name(self, obj):
        return obj.created_by.username if obj.created_by_id else ''

    def get_role_name(self, obj):
        from cono.tools.auth_profile import role_display_name
        return role_display_name(obj.role)

    def get_expired(self, obj):
        return bool(obj.expires_at and obj.expires_at <= timezone.now())


class AnnouncementAttachmentSerializer(serializers.ModelSerializer):
    """公告附件。下载走 token，地址不随公告 id 变化。"""
    download_url = serializers.SerializerMethodField()
    ext = serializers.CharField(read_only=True)

    class Meta:
        model = models.AnnouncementAttachment
        fields = ('id', 'token', 'name', 'size', 'ext', 'download_url', 'download_count')
        read_only_fields = fields

    def get_download_url(self, obj):
        # 新版前端挂在 /api 下，正文里插的也是这个完整路径，下载和正文保持一致
        return '/api/announcement/{}'.format(obj.download_path)


class AnnouncementSerializer(serializers.ModelSerializer):
    """公告/通知。is_read 由 ViewSet 通过 SerializerContext 注入当前用户视角。"""
    kind_display = serializers.CharField(source='get_kind_display', read_only=True)
    publisher_name = serializers.CharField(source='publisher.username', read_only=True)
    is_read = serializers.SerializerMethodField()
    attachments = AnnouncementAttachmentSerializer(many=True, read_only=True)

    class Meta:
        model = models.Announcement
        fields = '__all__'
        read_only_fields = ('publisher', 'publish_time', 'create_time', 'update_time')

    def get_is_read(self, obj):
        read_ids = self.context.get('read_ids')
        if read_ids is not None:
            return obj.id in read_ids
        user = getattr(self.context.get('request'), 'user', None)
        if not user or not getattr(user, 'pk', None):
            return False
        return models.AnnouncementRead.objects.filter(
            announcement=obj, user=user).exists()


class MenuColumnSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.MenuColumn
        fields = ('id', 'path', 'parent_path', 'title', 'sort', 'is_visible')
        read_only_fields = ('path', 'parent_path', 'sort')

    def validate_title(self, value):
        value = (value or '').strip()
        if not value:
            raise serializers.ValidationError('栏目名称不能为空')
        if len(value) > 50:
            raise serializers.ValidationError('栏目名称最多 50 个字符')
        return value


class SystemSettingSerializer(serializers.ModelSerializer):
    """系统设置。限制 page_size 取值范围，避免误填 0 或超大值拖垮列表页。"""

    class Meta:
        model = models.SystemSetting
        fields = '__all__'

    def validate_page_size(self, value):
        if value < 1:
            raise serializers.ValidationError('每页条数至少为 1')
        # 与 StandardPagination.max_page_size 保持一致：超过上限的请求会被静默截断，
        # 在这里拦住比让管理员以为设置生效却实际不生效要好
        if value > 200:
            raise serializers.ValidationError('每页条数最多 200 条')
        return value

    def validate_site_title(self, value):
        value = (value or '').strip()
        # 允许留空表示「用默认标题」，但不能只填空格——那会让标签页变成一片空白
        if value and len(value) > 60:
            raise serializers.ValidationError('网站标题最多 60 个字符')
        return value
