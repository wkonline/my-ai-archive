"""基础资料模块：部门/用户/客户/仓库/产品分类/产品"""
import datetime
import uuid
from io import BytesIO
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.db.models import Q, Sum, Count, Max
from rest_framework import filters, status
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response
from PIL import Image, ImageOps

try:
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:
    pass
try:
    import pillow_avif  # noqa: F401
except ImportError:
    pass

from api.core import models
from api.core.serializers.common import (
    DepartmentSerializer, UserSerializer, CustomerSerializer,
    WarehouseSerializer, ProductCategorySerializer, ProductSerializer,
    ProductImageSerializer,
)
from api.core.views.base import BaseModelViewSet
from api.core.permissions import permission_catalog
from cono.tools.auth_profile import canonical_menus, role_name_map
from cono.tools.password import generate_password, hash_password


SUPPORTED_PRODUCT_IMAGE_FORMATS = {
    'jpeg', 'png', 'webp', 'gif', 'bmp', 'tiff', 'heif', 'heic', 'avif', 'ico',
}
PRODUCT_IMAGE_MAX_SIDE = 2400


class UnsupportedImageFormat(Exception):
    pass


def _normalize_product_image(upload):
    """Convert common image formats to browser-friendly JPEG/PNG."""
    image = Image.open(upload)
    image.verify()
    upload.seek(0)
    image = Image.open(upload)
    fmt = (image.format or '').lower()
    if fmt not in SUPPORTED_PRODUCT_IMAGE_FORMATS:
        raise UnsupportedImageFormat(fmt)
    image = ImageOps.exif_transpose(image)
    image.load()
    has_alpha = image.mode in ('RGBA', 'LA') or (
        image.mode == 'P' and 'transparency' in image.info)
    if has_alpha:
        out = image.convert('RGBA')
        ext, out_format, content_type = 'png', 'PNG', 'image/png'
    else:
        out = image.convert('RGB')
        ext, out_format, content_type = 'jpg', 'JPEG', 'image/jpeg'
    if max(out.size) > PRODUCT_IMAGE_MAX_SIDE:
        out.thumbnail((PRODUCT_IMAGE_MAX_SIDE, PRODUCT_IMAGE_MAX_SIDE), Image.LANCZOS)
    buf = BytesIO()
    if out_format == 'JPEG':
        out.save(buf, out_format, quality=90, optimize=True)
    else:
        out.save(buf, out_format, optimize=True)
    return SimpleUploadedFile(
        'product_{}.{}'.format(uuid.uuid4().hex[:12], ext),
        buf.getvalue(),
        content_type=content_type,
    )


class DepartmentViewSet(BaseModelViewSet):
    queryset = models.Department.objects.all()
    serializer_class = DepartmentSerializer
    permission_codes = 'department_list'
    filter_backends = [filters.SearchFilter]
    search_fields = ['title']


class UserViewSet(BaseModelViewSet):
    queryset = models.User.objects.select_related('department').all()
    serializer_class = UserSerializer
    permission_codes = 'user_list'
    filter_backends = [filters.SearchFilter]
    search_fields = ['username', 'phone']
    # 个人中心接口是“本人操作”，不应要求 user_list 权限
    action_permission_codes = {
        'me': [], 'update_profile': [], 'profile_options': [], 'options': [], 'upload_avatar': [],
        'permission': ['auth_user_permission'],
        # 重置密码只允许管理员：user_reset 权限码在库里由 upkeeper 等角色持有，
        # 若按权限码放行，这些账号就能重置 admin 密码并接管系统（与 UserSerializer
        # 对 password 的 ADMIN_ONLY 立场一致）。真正的校验在 reset_password 里。
        'reset_password': [],
    }

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        # 角色显示名整表取一次，否则列表里每个用户都会查一次 auth_role
        ctx['role_names'] = role_name_map()
        return ctx

    @action(detail=False, methods=['get'], url_path='options')
    def options(self, request):
        """业务表单的「业务经理 / 经手人」下拉：只返回 id 和用户名。

        老系统这些下拉是服务端直接渲染的，不受用户管理权限约束；
        新接口若复用 /user/ 就会要求 user_list，业务员填客户资料时下拉是空的。
        """
        return Response(list(
            models.User.objects.order_by('id').values('id', 'username')))

    @action(detail=False, methods=['get'], url_path='me')
    def me(self, request):
        """当前登录用户资料（个人中心 / 修改资料页）"""
        return Response(self.get_serializer(request.user).data)

    @action(detail=False, methods=['get'], url_path='profile-options')
    def profile_options(self, request):
        """修改资料页的下拉数据。都属本人操作，不能要求 department_list 等管理权限。"""
        return Response({
            'departments': list(
                models.Department.objects.order_by('id').values('id', 'title')),
        })

    @action(detail=False, methods=['post'], url_path='profile')
    def update_profile(self, request):
        """修改个人资料：只允许改本人可编辑的字段"""
        allowed = {'phone', 'id_number', 'address', 'gender', 'avatar'}
        data = {k: v for k, v in request.data.items() if k in allowed}
        serializer = self.get_serializer(request.user, data=data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(self.get_serializer(request.user).data)

    @action(detail=False, methods=['post'], url_path='avatar',
            parser_classes=[MultiPartParser, FormParser])
    def upload_avatar(self, request):
        """上传本人头像：2MB 以内的 PNG/JPG/WEBP/GIF，保存到 media/avatars。"""
        upload = request.FILES.get('file')
        if not upload:
            return Response({'detail': '请选择图片文件'}, status=status.HTTP_400_BAD_REQUEST)
        if upload.size > 2 * 1024 * 1024:
            return Response({'detail': '图片不能超过 2MB'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            image = Image.open(upload)
            image.verify()
            upload.seek(0)
            image = Image.open(upload)
            fmt = (image.format or '').lower()
            image.load()
            upload.seek(0)
        except Exception:
            return Response({'detail': '文件不是有效图片'}, status=status.HTTP_400_BAD_REQUEST)
        ext = {'png': 'png', 'jpeg': 'jpg', 'webp': 'webp', 'gif': 'gif'}.get(fmt)
        if not ext:
            return Response({'detail': '仅支持 PNG/JPG/WEBP/GIF 图片'},
                            status=status.HTTP_400_BAD_REQUEST)
        old = request.user.avatar or ''
        filename = 'avatar_{}_{}.{}'.format(request.user.pk, uuid.uuid4().hex[:12], ext)
        saved = default_storage.save('avatars/{}'.format(filename), upload)
        url = default_storage.url(saved)
        request.user.avatar = url
        request.user.save(update_fields=['avatar'])
        if old.startswith('/media/avatars/'):
            old_name = old[len('/media/avatars/'):]
            if old_name and old_name != filename:
                try:
                    default_storage.delete('avatars/{}'.format(old_name))
                except Exception:
                    pass
        return Response({'avatar': url})

    @action(detail=True, methods=['get', 'post'], url_path='permission')
    def permission(self, request, pk=None):
        """单个用户的权限配置（对应老版 /auth/user/<id>/permission/）。

        权限模型是「角色权限 + 个人额外允许 - 个人禁止」，
        所以这里保存的是相对角色的差异，而不是完整权限清单。
        """
        user = self.get_object()
        if request.method == 'POST':
            return self._save_permission(request, user)
        return Response(self._permission_payload(user))

    def _permission_payload(self, user):
        profile = models.AuthUserProfile.objects.filter(user=user).first()
        groups, menu_groups = permission_catalog()
        roles = [
            {'key': r.key, 'name': r.name}
            for r in models.AuthRole.objects.all().order_by('id')
        ]
        # 角色被删除后账号仍可能指向它：补一个占位项，否则下拉会静默落到第一个角色上
        if user.role and not any(r['key'] == user.role for r in roles):
            roles.insert(0, {
                'key': user.role,
                'name': '{}（角色已删除）'.format(user.role_display),
                'deleted': True,
            })
        return {
            'user': {
                'id': user.id,
                'username': user.username,
                'role': user.role,
                'role_display': user.role_display,
            },
            'roles': roles,
            'permission_groups': groups,
            'menu_groups': menu_groups,
            'extra_permissions': list(profile.extra_permissions or []) if profile else [],
            'denied_permissions': list(profile.denied_permissions or []) if profile else [],
            'menus': [m.get('title') for m in (profile.menus or []) if m.get('title')] if profile else [],
            'menu_customize': bool(profile.menu_customize) if profile else False,
        }

    def _save_permission(self, request, user):
        data = request.data
        role_key = (data.get('role') or '').strip()
        if role_key:
            # 改角色等于提权，与 UserSerializer 保持一致只允许管理员操作
            if getattr(request.user, 'role', '') != 'admin':
                return Response({'detail': '只有管理员可以修改用户角色'}, status=403)
            if not models.AuthRole.objects.filter(key=role_key).exists():
                return Response({'role': '角色不存在'}, status=400)
            if user.role != role_key:
                user.role = role_key
                user.save(update_fields=['role'])

        groups, _ = permission_catalog()
        known = {item['code'] for g in groups for item in g['items']}
        extra = [c for c in (data.get('extra_permissions') or []) if c in known]
        denied = [c for c in (data.get('denied_permissions') or []) if c in known]
        # 同一权限既允许又禁止时以禁止为准，避免两条规则打架
        denied_set = set(denied)
        extra = [c for c in extra if c not in denied_set]

        menu_map = {item['title']: item for item in canonical_menus()}
        menus = [menu_map[t] for t in (data.get('menus') or []) if t in menu_map]

        profile, _ = models.AuthUserProfile.objects.get_or_create(user=user)
        profile.extra_permissions = sorted(set(extra))
        profile.denied_permissions = sorted(denied_set)
        profile.menus = menus
        profile.menu_customize = bool(data.get('menu_customize'))
        profile.save()
        return Response(self._permission_payload(user))

    @action(detail=True, methods=['post'], url_path='reset-password')
    def reset_password(self, request, pk=None):
        """重置密码：生成随机密码并返回明文，供管理员转交用户。

        只有管理员能操作。用 hash_password() 写入（新旧系统共享的盐），
        否则密码在老系统登不上——老系统不认新 API 的 SECRET_KEY。
        """
        if getattr(request.user, 'role', '') != 'admin':
            return Response({'detail': '只有管理员可以重置密码'}, status=403)
        user = self.get_object()
        password = generate_password()
        user.password = hash_password(password)
        user.save(update_fields=['password'])
        return Response({
            'username': user.username,
            'password': password,
        })


class CustomerViewSet(BaseModelViewSet):
    queryset = models.Customer.objects.select_related('saler').prefetch_related('contacts').all()
    serializer_class = CustomerSerializer
    permission_codes = 'customer_list'
    filter_backends = [filters.SearchFilter]
    search_fields = ['company_name', 'contact_person', 'contacts__name', 'contacts__phone']

    def get_queryset(self):
        qs = super().get_queryset()
        keyword = self.request.query_params.get('keyword')
        if keyword:
            # 联系人子表联查会放大结果集，必须去重
            qs = qs.filter(
                Q(company_name__icontains=keyword) |
                Q(contact_person__icontains=keyword) |
                Q(contacts__name__icontains=keyword) |
                Q(contacts__phone__icontains=keyword) |
                Q(saler__username__icontains=keyword)).distinct()
        return qs.order_by('company_name')

    @action(detail=False, methods=['get'])
    def stats(self, request):
        qs = self.get_queryset()
        by_saler = {}
        for c in qs:
            name = c.saler.username if c.saler else 'unknown'
            by_saler[name] = by_saler.get(name, 0) + 1
        return Response({'total': qs.count(), 'by_saler': by_saler})

    @action(detail=False, methods=['get'], url_path='export')
    def export(self, request):
        """客户数据导出"""
        import pandas as pd
        qs = self.get_queryset()
        qs = self.filter_queryset(qs)

        def all_contacts(customer):
            return '；'.join(
                '{}{}'.format(ct.name, ' ' + ct.phone if ct.phone else '')
                for ct in customer.contacts.all())

        data = [{
            '客户名称': c.company_name,
            '联系人': c.contact_person or '',
            '电话': c.phone or '',
            '全部联系人': all_contacts(c),
            '地址': c.address or '',
            '业务员': c.saler.username if c.saler else '',
        } for c in qs]
        df = pd.DataFrame(data)
        output = BytesIO()
        df.to_excel(output, index=False, engine='openpyxl')
        output.seek(0)
        response = HttpResponse(
            output.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        filename = 'customer_data_{}.xlsx'.format(datetime.datetime.now().strftime('%Y%m%d'))
        response['Content-Disposition'] = 'attachment; filename="{}"'.format(filename)
        return response


class WarehouseViewSet(BaseModelViewSet):
    queryset = models.Warehouse.objects.order_by('id')
    serializer_class = WarehouseSerializer
    permission_codes = 'warehouse_list'
    filter_backends = [filters.SearchFilter]
    search_fields = ['name']


class ProductCategoryViewSet(BaseModelViewSet):
    queryset = models.ProductCategory.objects.all()
    serializer_class = ProductCategorySerializer
    permission_codes = 'productcategory_list'
    filter_backends = [filters.SearchFilter]
    search_fields = ['name']

    def get_queryset(self):
        qs = super().get_queryset()
        keyword = self.request.query_params.get('keyword')
        if keyword:
            qs = qs.filter(
                Q(name__icontains=keyword) |
                Q(description__icontains=keyword))
        return qs.order_by('name')

    @action(detail=False, methods=['post'], url_path='batch')
    def batch_upload(self, request):
        """批量上传产品分类（Excel）"""
        import pandas as pd
        uploaded_file = request.FILES.get('file')
        if not uploaded_file:
            return Response({'detail': '请选择文件'}, status=400)
        try:
            df = pd.read_excel(uploaded_file)
        except Exception as e:
            return Response({'detail': '文件解析失败: {}'.format(e)}, status=400)
        created = 0
        skipped = 0
        for _, row in df.iterrows():
            name = str(row.get('产品名称', '')).strip() if '产品名称' in row else str(row.get('name', '')).strip()
            if not name:
                continue
            if models.ProductCategory.objects.filter(name=name).exists():
                skipped += 1
                continue
            description = ''
            if '产品描述' in row:
                description = str(row.get('产品描述', ''))
            elif 'description' in row:
                description = str(row.get('description', ''))
            models.ProductCategory.objects.create(name=name, description=description or None)
            created += 1
        return Response({'created': created, 'skipped': skipped})

    @action(detail=False, methods=['get'], url_path='export')
    def export(self, request):
        import pandas as pd
        qs = self.get_queryset()
        qs = self.filter_queryset(qs)
        data = [{'产品名称': c.name, '产品描述': c.description or ''} for c in qs]
        df = pd.DataFrame(data)
        output = BytesIO()
        df.to_excel(output, index=False, engine='openpyxl')
        output.seek(0)
        response = HttpResponse(
            output.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        filename = 'productcategory_data_{}.xlsx'.format(datetime.datetime.now().strftime('%Y%m%d'))
        response['Content-Disposition'] = 'attachment; filename="{}"'.format(filename)
        return response


class ProductViewSet(BaseModelViewSet):
    queryset = models.Product.objects.select_related(
        'productcategory', 'warehouse').prefetch_related('images').all()
    serializer_class = ProductSerializer
    permission_codes = 'product_list'
    action_permission_codes = {
        'upload_image': 'product_edit',
        'delete_image': 'product_edit',
    }
    filter_backends = [filters.SearchFilter, DjangoFilterBackend]
    filterset_fields = ['productcategory', 'warehouse']
    search_fields = ['model', 'productcategory__name']

    def get_queryset(self):
        qs = super().get_queryset()
        keyword = self.request.query_params.get('keyword')
        if keyword:
            qs = qs.filter(
                Q(model__icontains=keyword) |
                Q(productcategory__name__icontains=keyword) |
                Q(description__icontains=keyword))
        return qs.order_by('model')

    @action(detail=True, methods=['post'], url_path='images',
            parser_classes=[MultiPartParser, FormParser])
    def upload_image(self, request, pk=None):
        """产品图片上传：手机端从相册选择或拍照后调用。"""
        product = self.get_object()
        upload = request.FILES.get('file')
        if not upload:
            return Response({'detail': '请选择图片文件'}, status=status.HTTP_400_BAD_REQUEST)
        if upload.size > 20 * 1024 * 1024:
            return Response({'detail': '图片不能超过 20MB'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            upload = _normalize_product_image(upload)
        except UnsupportedImageFormat:
            return Response({'detail': '仅支持 JPG/PNG/WEBP/GIF/BMP/TIFF/HEIC/AVIF 图片'},
                            status=status.HTTP_400_BAD_REQUEST)
        except Exception:
            return Response({'detail': '文件不是有效图片'}, status=status.HTTP_400_BAD_REQUEST)
        last_sort = product.images.aggregate(value=Max('sort'))['value'] or 0
        item = models.ProductImage.objects.create(
            product=product, image=upload, sort=last_sort + 1)
        return Response(
            ProductImageSerializer(item, context={'include_data': True}).data,
            status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['delete'], url_path=r'images/(?P<image_id>\d+)')
    def delete_image(self, request, pk=None, image_id=None):
        product = self.get_object()
        item = get_object_or_404(models.ProductImage, id=image_id, product=product)
        item.image.delete(save=False)
        item.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False, methods=['get'])
    def stats(self, request):
        qs = self.get_queryset()
        by_cat = {}
        for p in qs:
            name = p.productcategory.name if p.productcategory else 'unknown'
            by_cat[name] = by_cat.get(name, 0) + 1
        return Response({
            'total': qs.count(),
            'by_category': by_cat,
        })

    @action(detail=False, methods=['get'], url_path='export')
    def export(self, request):
        """产品数据导出"""
        import pandas as pd
        qs = self.get_queryset()
        qs = self.filter_queryset(qs)
        data = [{
            '产品名称': p.productcategory.name if p.productcategory else '',
            '产品型号': p.model,
            '仓库': p.warehouse.name if p.warehouse else '',
            '产品描述': p.description or '',
        } for p in qs]
        df = pd.DataFrame(data)
        output = BytesIO()
        df.to_excel(output, index=False, engine='openpyxl')
        output.seek(0)
        response = HttpResponse(
            output.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        filename = 'product_data_{}.xlsx'.format(datetime.datetime.now().strftime('%Y%m%d'))
        response['Content-Disposition'] = 'attachment; filename="{}"'.format(filename)
        return response
