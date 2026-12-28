"""生成全站数据库字段说明。

说明以 Django 模型为准，输出 Markdown。字段的中文名取 verbose_name，
补充说明优先取 help_text，其次取本文件里的 FIELD_NOTES。
表级说明取 TABLE_NOTES + 模型 docstring。
"""

from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import models


TABLE_GROUPS = (
    ('组织、账号与权限', (
        'department', 'user', 'auth_role', 'auth_user_profile', 'cono_userlog',
        'api_credential', 'menu_column', 'system_setting',
    )),
    ('客户与产品', (
        'customer', 'customer_contact', 'warehouse', 'productcategory',
        'product', 'product_image', 'productlabel',
    )),
    ('合同、报价、回款与发票', (
        'contract', 'contract_product', 'quotation', 'quotation_item',
        'collection', 'invoice',
    )),
    ('生产计划与任务', (
        'reserve_batch', 'plan', 'plan_project_parameter', 'plan_cable',
        'plan_quantity_log', 'production_task', 'contractfile',
    )),
    ('发货', ('product_delivery',)),
    ('售后与实物流转', (
        'service', 'service_detail', 'return_product', 'product_archive',
        'flow_out', 'flow_return', 'serial_transition', 'flow_status_log',
    )),
    ('项目跟踪与铭牌', (
        'project_folder', 'project_document', 'project_workflow',
        'project_stage', 'project_stage_log', 'project_nameplate',
    )),
    ('公告、公司与账号备忘', (
        'announcement', 'announcement_attachment', 'announcement_read',
        'account_vault', 'cono_mycompany',
    )),
    ('电源型号选型', (
        'power_types', 'power_multi_rules', 'power_ratings', 'power_topologies',
        'power_control_modes', 'power_output_parameters', 'power_regulation_modes',
        'power_industries', 'power_industry_attachments', 'power_model_rules',
        'power_model_rule_versions', 'power_model_records', 'power_model_audit_logs',
    )),
)


TABLE_NOTES = {
    'department': '部门字典。只做物理删除，删除前受 user.department 的 PROTECT 约束保护。',
    'user': '员工/登录账号主表。role 是角色标识，具体权限和栏目在 auth_role / auth_user_profile。',
    'auth_role': '网页端可配置角色。permissions / menus 存 JSON 编码列表，不在数据库里做多表关联。',
    'auth_user_profile': '单个用户相对角色的权限和栏目覆盖。一个用户最多一行。',
    'cono_userlog': '登录/操作审计日志。只追加，不参与业务关联。',
    'api_credential': '外部系统调用 API 的凭证。secret 不应在列表接口返回。',
    'menu_column': '网站栏目显示配置。path 是稳定标识，title/sort/is_visible 只影响展示。',
    'system_setting': '全局单行系统设置，固定主键 id=1。',
    'customer': '客户主表。contact_person/phone 是早期单联系人字段，现优先使用 customer_contact。',
    'customer_contact': '客户联系人。同一客户可多行，is_primary 标记主联系人。',
    'warehouse': '仓库字典。只做物理删除。',
    'productcategory': '产品大类字典，例如感应加热电源、非电源配件。',
    'product': '产品型号主表。model 全局唯一，productcategory 决定产品分类。',
    'product_image': '产品图片附件，按产品 ID 分目录存文件。',
    'productlabel': '产品铭牌默认参数。项目铭牌只覆盖功率和频率，其余仍读本表。',
    'contract': '合同主表。quantity / total_price 是合同明细的汇总快照，payment_completed / invoice_completed / shipping_completed 是状态缓存。',
    'contract_product': '合同产品明细。customer 是历史冗余字段，应与 contract.customer 一致。',
    'quotation': '产品报价单主表。total_amount 是明细金额汇总快照。',
    'quotation_item': '报价单明细。productcategory / product 同时保存，便于历史展示和分类统计。',
    'collection': '合同回款登记。customer 应与 contract.customer 一致，保存后重算合同回款完结状态。',
    'invoice': '合同发票登记。customer 应与 contract.customer 一致，保存后重算合同发票完结状态。',
    'reserve_batch': '备用编号批次。合同未签时先用备用编号排产，合同到位后回填 contract。',
    'plan': '生产计划行。一个合同/备用编号可有多行产品；completed_status 是唯一状态来源，completed 是兼容旧系统的布尔缓存。',
    'plan_project_parameter': '项目级生产参数，一个合同或备用编号一套，项目下多行产品共用。',
    'plan_cable': '项目线缆配置明细，挂在 plan_project_parameter 下。',
    'plan_quantity_log': '生产计划数量变更留痕。',
    'production_task': '生产任务单。contract 字段名沿用旧代码，实际指向 plan.id；产品名称/型号/数量是下单时快照。',
    'contractfile': '旧版合同文件表，正在迁移到 project_document。新功能优先写项目跟踪表。',
    'product_delivery': '产品发货流水。contract 字段名沿用旧代码，实际指向 plan.id；收货信息是发货时快照。',
    'service': '售后服务工单主表。一个工单对应一台返修产品，明细在 service_detail。',
    'service_detail': '售后维修明细。customer 是历史冗余字段，应与 service.customer 一致。',
    'return_product': '售后返件登记。customer 是历史冗余字段，应与 service.customer 一致。',
    'product_archive': '售后实物档案，按序列号跟踪一块板当前在谁手里。',
    'flow_out': '售后流转-寄出登记。客户地址/联系人/电话是寄出时快照。',
    'flow_return': '售后流转-返回登记。序列号/型号是返回时快照，换板时指向新档案。',
    'serial_transition': '售后换板序列号转换记录。旧/新序列号同时留痕。',
    'flow_status_log': '售后实物档案状态变更日志。',
    'project_folder': '项目跟踪表目录索引，共享目录仍是唯一事实来源。',
    'project_document': '项目跟踪表文件索引。relative_path 唯一，folder 只用于加速目录查询。',
    'project_workflow': '项目级生产交付工作流根表。一个合同或备用编号一条。',
    'project_stage': '项目阶段节点。scope_key=project 是项目共享节点，plan:<id> 是产品级节点。',
    'project_stage_log': '项目阶段状态变更日志。',
    'project_nameplate': '项目铭牌。只覆盖电源功率、频率、订单号、出厂日期和正文，其余参数实时读 productlabel。',
    'announcement': '系统公告/通知主表。下架用 is_active，不删数据。',
    'announcement_attachment': '公告附件。token 是下载地址唯一标识，允许先上传后绑定公告。',
    'announcement_read': '公告已读记录，一条 = 某用户读过某公告。',
    'account_vault': '平台账号密码备忘。category 内置 myself/cono，历史自由文本继续兼容。',
    'cono_mycompany': '公司抬头信息，用于合同/单据打印。',
    'power_types': '电源类型字典，例如 IGBT 电源。',
    'power_multi_rules': '一拖多数量编码规则。',
    'power_ratings': '额定功率字典。',
    'power_topologies': '拓扑结构字典，例如并联、串联、直流。',
    'power_control_modes': '控制方式字典，A=模拟控制，D=数字控制。',
    'power_output_parameters': '输出参数说明字典（最高频率/最大电流等）。',
    'power_regulation_modes': '调功方式字典，C=斩波，P=相控，I=逆变。',
    'power_industries': '应用行业字典。',
    'power_industry_attachments': '行业附件编码字典，同一行业下 code 唯一。',
    'power_model_rules': '型号组成字段规则，当前配置立即生效。',
    'power_model_rule_versions': '型号规则版本快照，每次配置变更生成一条。',
    'power_model_records': '已生成的完整电源型号记录。parameter_snapshot 保存生成时参数。',
    'power_model_audit_logs': '电源型号配置变更审计日志。',
}


FIELD_NOTES = {
    'contract.quantity': '合同明细数量合计，保存合同时由 contract_product 汇总；列表和报表可直接读，明细仍以 contract_product 为准。',
    'contract.total_price': '合同明细金额合计，保存合同时由 contract_product 汇总；回款/开票比例以此为分母。',
    'contract.payment_completed': '回款完结缓存：已回款金额 >= 合同金额。由 Collection 保存后重算，不是人工开关。',
    'contract.invoice_completed': '发票完结缓存：已开票金额 >= 合同金额。由 Invoice 保存后重算。',
    'contract.shipping_completed': '发货完结缓存。历史合同没有逐条发货记录时，也用它表示发货已完结。',
    'contract_product.customer_id': '历史冗余列。应与 contract.customer_id 一致；新代码查询客户时优先走 contract.customer。',
    'contract_product.total_price': '行金额，正常应等于 quantity * price；导入和表单会校验/重算。',
    'contract_product.contract_type': '销售服务/维修服务。名称叫 contract_type，值域与 quotation_item.service_type 相同。',
    'plan.contract_reserve': '旧版备用编号文本列，仅供老系统 8000 读写；新代码使用 reserve_batch.code。',
    'plan.completed': '兼容旧系统的完结布尔值，应与 completed_status=3（已完成）一致；状态唯一来源是 completed_status。',
    'plan.completed_status': '任务单状态唯一来源：1 待排产、2 生产中、4 部分完成、3 已完成。由派单量和发货量推导。',
    'plan.industry_attachment_name': '下单时行业附件名称快照，避免行业附件字典改名影响历史计划。',
    'plan.industry_attachment_code': '下单时行业附件编码快照。',
    'plan_project_parameter.contract_id': '与 reserve_batch_id 二选一：有正式合同挂合同，无合同挂备用批次。',
    'plan_project_parameter.reserve_batch_id': '与 contract_id 二选一。',
    'production_task.contract_id': '字段名叫 contract，实际外键指向 plan.id；历史命名，新代码请按生产计划理解。',
    'production_task.productcategory': '下单时产品名称快照。',
    'production_task.product': '下单时产品型号快照。',
    'production_task.quantity': '下单时数量快照。',
    'contractfile.contract_id': '字段名叫 contract，实际外键指向 plan.id；本表是旧版合同文件表。',
    'product_delivery.contract_id': '字段名叫 contract，实际外键指向 plan.id；一张发货单对应一行生产计划。',
    'product_delivery.customer_id': '发货客户冗余列，正常应等于 plan.contract.customer_id；用于列表筛选和按批次分组。',
    'product_delivery.productcategory': '发货时产品名称快照，分类后来改名不影响历史单据。',
    'product_delivery.product': '发货时产品型号快照。',
    'product_delivery.receiver': '收货人快照；为空时前端回退到客户主联系人。',
    'product_delivery.receiver_phone': '收货电话快照；为空时回退到客户主联系人电话。',
    'product_delivery.receiver_address': '收货地址快照；为空时回退到客户地址。',
    'service_detail.customer_id': '历史冗余列。应与 service.customer_id 一致；新代码查询客户时优先走 service.customer。',
    'return_product.customer_id': '历史冗余列。应与 service.customer_id 一致；新代码查询客户时优先走 service.customer。',
    'service.return_status': '返件状态缓存：存在未删除的 return_product 时为已发货。',
    'service.product_number': '与 product_archive.serial_number 对应，用于把工单和实物档案串起来。',
    'product_archive.is_active': '停用标记，代替删除；停用后不参与新流转，但保留历史。',
    'product_archive.is_superseded': '换板后旧档案置 True，前端置灰，并指向 superseded_by。',
    'flow_return.snapshot_serial': '返回时序列号快照，之后档案换号也不改历史。',
    'flow_return.snapshot_model': '返回时型号快照。',
    'project_workflow.project_number': '项目编号快照，正常等于 contract.contract_number 或 reserve_batch.code。',
    'project_workflow.current_phase': '当前阶段缓存，阶段明细以 project_stage 为准。',
    'project_workflow.status': '项目状态缓存（active/completed 等），用于列表筛选。',
    'project_document.folder_id': '所在目录索引；relative_path 才是文件唯一标识。',
    'project_document.sha256': '文件内容哈希，用于扫描时判断是否变更。',
    'announcement_attachment.size': '上传时记录的文件字节数，避免每次下载都读磁盘。',
    'power_model_record.industry_code': '生成型号时冗余的行业编码，便于按行业筛选。',
    'power_model_rule_version.is_current': '当前生效版本标记；业务上应只有一条为 True。',
    'customer.contact_person': '早期单联系人字段，现作为 customer_contact 为空时的回退值。',
    'customer.phone': '早期单联系电话字段，现作为 customer_contact 为空时的回退值。',
    'user.role': '角色标识，对应 auth_role.key；不设外键，以支持自定义角色。',
    'auth_user_profile.menus': '用户级顶部栏目覆盖列表（JSON）。',
}


def _one_line(text):
    return ' '.join((text or '').strip().split())


def _default_text(field):
    if getattr(field, 'auto_now_add', False) or getattr(field, 'auto_now', False):
        return '自动'
    if not field.has_default():
        return ''
    default = field.default
    if callable(default):
        return '函数/自动生成'
    if default is None:
        return 'NULL'
    if default == '':
        return "''"
    return str(default)


def _mysql_type(field):
    if field.is_relation:
        return 'int（外键）'
    if isinstance(field, models.AutoField):
        return 'int AUTO_INCREMENT'
    if isinstance(field, models.BigAutoField):
        return 'bigint AUTO_INCREMENT'
    if isinstance(field, models.BigIntegerField):
        return 'bigint'
    if isinstance(field, models.PositiveSmallIntegerField):
        return 'smallint unsigned'
    if isinstance(field, models.PositiveIntegerField):
        return 'int unsigned'
    if isinstance(field, models.SmallIntegerField):
        return 'smallint'
    if isinstance(field, models.IntegerField):
        return 'int'
    if isinstance(field, models.DecimalField):
        return 'decimal({},{})'.format(field.max_digits, field.decimal_places)
    if isinstance(field, models.BooleanField):
        return 'tinyint(1)'
    if isinstance(field, models.DateTimeField):
        return 'datetime(6)'
    if isinstance(field, models.DateField):
        return 'date'
    if isinstance(field, models.TimeField):
        return 'time(6)'
    if isinstance(field, models.TextField):
        return 'longtext'
    if isinstance(field, models.JSONField):
        return 'json'
    if isinstance(field, models.UUIDField):
        return 'char(32)'
    if isinstance(field, (models.FileField, models.ImageField)):
        return 'varchar(100)'
    if isinstance(field, models.CharField):
        return 'varchar({})'.format(field.max_length)
    return field.get_internal_type()


def _constraints(field):
    parts = []
    if field.primary_key:
        parts.append('PK')
    if field.unique:
        parts.append('UNIQUE')
    if field.db_index and not field.unique:
        parts.append('INDEX')
    if field.is_relation:
        target = field.related_model._meta.db_table
        parts.append('FK→{}'.format(target))
        parts.append('on_delete={}'.format(field.remote_field.on_delete.__name__))
    if field.choices:
        values = '/'.join(str(choice[0]) for choice in field.choices)
        parts.append('可选值: {}'.format(values))
    return '；'.join(parts)


def _description(model, field):
    for suffix in (field.name, field.column):
        key = '{}.{}'.format(model._meta.db_table, suffix)
        if key in FIELD_NOTES:
            return FIELD_NOTES[key]
    if field.help_text:
        return _one_line(field.help_text)
    verbose = str(field.verbose_name or '').strip()
    if verbose and verbose != field.name:
        return verbose
    return ''


def _model_by_table():
    result = {}
    for model in apps.get_models():
        if model._meta.abstract or model._meta.proxy or model._meta.auto_created:
            continue
        if model._meta.app_label not in {'cono', 'core'}:
            continue
        result[model._meta.db_table] = model
    return result


def _table_section(table, model):
    lines = []
    model_doc = _one_line(model.__doc__)
    note = TABLE_NOTES.get(table, '')
    title = note.split('。', 1)[0] if note else model_doc.split('。', 1)[0]
    lines.append('### `{}` — {}'.format(table, title or model.__name__))
    lines.append('')
    lines.append('- 模型：`{}.{}`'.format(model.__module__, model.__name__))
    if note:
        lines.append('- 用途：{}'.format(note))
    if model_doc and model_doc not in note:
        lines.append('- 模型说明：{}'.format(model_doc))
    lines.append('')
    lines.append('| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |')
    lines.append('| --- | --- | --- | --- | --- | --- | --- | --- |')
    for field in model._meta.concrete_fields:
        lines.append('| `{}` | `{}` | {} | {} | {} | {} | {} | {} |'.format(
            field.name,
            field.column,
            _mysql_type(field),
            '是' if field.null else '否',
            _default_text(field),
            _constraints(field),
            field.verbose_name or '',
            _description(model, field),
        ))
    lines.append('')
    constraints = []
    for index in model._meta.indexes:
        constraints.append('INDEX `{}` ({})'.format(index.name, ', '.join(index.fields)))
    for fields in model._meta.unique_together:
        constraints.append('UNIQUE ({})'.format(', '.join(fields)))
    for constraint in model._meta.constraints:
        constraints.append('CONSTRAINT `{}`: {}'.format(constraint.name, constraint))
    if constraints:
        lines.append('**表级约束/索引**')
        lines.append('')
        for item in constraints:
            lines.append('- {}'.format(item))
        lines.append('')
    return lines


class Command(BaseCommand):
    help = '生成全站数据库字段说明（Markdown）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--output', default='',
            help='输出文件，默认 docs/database_schema.md')
        parser.add_argument(
            '--print', action='store_true', dest='print_only',
            help='只输出到终端，不写文件')

    def handle(self, *args, **options):
        models_by_table = _model_by_table()
        field_count = sum(len(model._meta.concrete_fields)
                          for model in models_by_table.values())
        lines = [
            '# 全站数据库字段说明',
            '',
            '> 本文件由 `python api/manage.py db_schema_doc` 生成，字段以 Django 模型为准。',
            '> 修改模型后请重新生成，不要手工维护字段清单。',
            '',
            '- 统计：{} 张业务表，{} 个字段。'.format(len(models_by_table), field_count),
            '',
            '数据库为 MySQL，老系统 8000 与新 API 8002 共用同一套表。',
            '“类型（MySQL 参考）”是 Django 字段在 MySQL 下的常见落库类型；',
            '实际类型以线上 `SHOW CREATE TABLE` 为准。',
            '',
            '## 字段约定',
            '',
            '- `id`：Django 默认自增主键。',
            '- `create_time` / `update_time` / `is_delete`：继承 `ModelBase` 的表才有的审计字段；',
            '  `is_delete=True` 是软删除，查询必须带 `is_delete=False`。',
            '- 外键列名统一为 `<字段名>_id`；`contract_id` 在不同表里可能指向 `contract` 或 `plan`，',
            '  具体看“约束/索引”列。',
            '- 金额字段是 `decimal`，不要用浮点数做精确比较。',
            '',
        ]

        used = set()
        for group_title, tables in TABLE_GROUPS:
            group_models = [(table, models_by_table[table]) for table in tables if table in models_by_table]
            if not group_models:
                continue
            lines.append('## {}'.format(group_title))
            lines.append('')
            for table, model in group_models:
                used.add(table)
                lines.extend(_table_section(table, model))

        remaining = sorted(set(models_by_table) - used)
        if remaining:
            lines.append('## 其他表')
            lines.append('')
            for table in remaining:
                lines.extend(_table_section(table, models_by_table[table]))

        content = '\n'.join(lines).rstrip() + '\n'
        if options['print_only']:
            self.stdout.write(content)
            return

        output = options['output']
        if not output:
            output = str(Path(settings.PROJECT_ROOT) / 'docs' / 'database_schema.md')
        path = Path(output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')
        self.stdout.write(self.style.SUCCESS(
            '已生成 {}（{} 张表）'.format(path, len(models_by_table))))
