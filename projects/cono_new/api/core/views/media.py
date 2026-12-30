"""媒体文件视图：鉴权后通过 Django/Nginx 提供 media 文件。"""
import io
import os
from urllib.parse import quote

from django.conf import settings
from django.http import FileResponse, HttpResponse, Http404
from rest_framework.decorators import (
    api_view, authentication_classes, permission_classes,
)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from api.core.authentication import ApiKeyAuthentication, CoreUserJWTAuthentication
from api.core.media_access import media_user, verify_media_signature

# 浏览器普遍不能直接显示的格式，读取时转成 JPEG/PNG
CONVERT_EXTS = {'.heic', '.heif', '.tif', '.tiff', '.bmp', '.ico', '.avif'}


def _resolve_path(path):
    """解析并验证路径，返回 (real_path, safe_root)。"""
    safe_root = os.path.realpath(settings.MEDIA_ROOT)
    requested = os.path.realpath(os.path.join(safe_root, path))
    if not requested.startswith(safe_root + os.sep) and requested != safe_root:
        raise Http404('Bad path')
    return requested, safe_root


def _get_mime(ext):
    mapping = {
        '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png',
        '.gif': 'image/gif', '.pdf': 'application/pdf',
        '.svg': 'image/svg+xml', '.webp': 'image/webp', '.mp4': 'video/mp4',
        '.bmp': 'image/bmp', '.tif': 'image/tiff', '.tiff': 'image/tiff',
        '.heic': 'image/heic', '.heif': 'image/heif', '.avif': 'image/avif',
        '.ico': 'image/x-icon',
        '.mp3': 'audio/mpeg', '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        '.zip': 'application/zip',
    }
    return mapping.get(ext.lower(), 'application/octet-stream')


def _convert_image(path):
    from PIL import Image, ImageOps
    img = ImageOps.exif_transpose(Image.open(path))
    out = io.BytesIO()
    if img.mode in ('RGBA', 'LA', 'P'):
        img.convert('RGBA').save(out, 'PNG', optimize=True)
        return out.getvalue(), 'image/png'
    img.convert('RGB').save(out, 'JPEG', quality=85, optimize=True)
    return out.getvalue(), 'image/jpeg'


def _read_for_browser(path, ext):
    """返回浏览器可直接显示的 (bytes, mime)。"""
    if ext in CONVERT_EXTS:
        try:
            return _convert_image(path)
        except Exception:
            pass
    with open(path, 'rb') as f:
        return f.read(), _get_mime(ext)


@api_view(['GET'])
@authentication_classes([CoreUserJWTAuthentication, ApiKeyAuthentication])
@permission_classes([AllowAny])
def serve_media(request, path):
    """提供媒体文件；HEIC/TIFF/BMP 等读取时转成 JPEG/PNG。

    浏览器用登录 cookie，移动端/外部集成用 API 返回的临时签名 URL。
    未登录且签名无效时一律 401。生产环境普通文件走 Nginx
    X-Accel-Redirect，只有需要转换的图片才经过 Django 读入内存。
    """
    signed = verify_media_signature(path, request.query_params.get('sig'))
    if not signed and media_user(request) is None:
        return Response({'detail': '请先登录'}, status=401)

    try:
        requested, _ = _resolve_path(path)
    except Http404:
        return Response({'error': 'Bad path'}, status=404)

    if not os.path.isfile(requested):
        return Response({'error': 'File not found'}, status=404)

    ext = os.path.splitext(requested)[1].lower()
    if ext in CONVERT_EXTS:
        data, mime = _read_for_browser(requested, ext)
        response = HttpResponse(data, content_type=mime)
        response['Content-Length'] = len(data)
        response['Cache-Control'] = 'private, max-age=300'
        return response

    mime = _get_mime(ext)
    accel_prefix = getattr(settings, 'MEDIA_X_ACCEL_PREFIX', '')
    if accel_prefix:
        response = HttpResponse(content_type=mime)
        response['X-Accel-Redirect'] = accel_prefix + quote(path, safe='/')
        response['Content-Length'] = os.path.getsize(requested)
        response['Cache-Control'] = 'private, max-age=300'
        return response

    response = FileResponse(open(requested, 'rb'), content_type=mime)
    response['Cache-Control'] = 'private, max-age=300'
    return response
