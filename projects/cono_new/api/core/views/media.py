"""媒体文件视图：通过 Django 提供 media 文件。"""
import base64
import io
import os

from django.conf import settings
from django.http import HttpResponse, Http404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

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
@permission_classes([AllowAny])
def serve_media(request, path):
    """提供媒体文件。支持 ?format=json 返回 base64 data URL。"""
    try:
        requested, _ = _resolve_path(path)
    except Http404:
        return Response({'error': 'Bad path'}, status=404)

    if not os.path.isfile(requested):
        return Response({'error': 'File not found'}, status=404)

    ext = os.path.splitext(requested)[1].lower()

    # JSON 模式：返回 base64 data URL（用于前端直接渲染）
    if request.GET.get('format') == 'json':
        data, mime = _read_for_browser(requested, ext)
        b64 = base64.b64encode(data).decode('ascii')
        return Response({'data_url': f'data:{mime};base64,{b64}'})

    data, mime = _read_for_browser(requested, ext)
    response = HttpResponse(data, content_type=mime)
    response['Content-Length'] = len(data)
    return response
