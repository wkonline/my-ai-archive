from django.http import JsonResponse
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from PIL import Image, ImageDraw, ImageFont
import io
import base64
import random
import time
from pathlib import Path
from django.conf import settings
from api.core.views.captcha import create_captcha, verify_captcha, record_attempt, CAPTCHA_CHARS
from api.core.http_utils import client_ip

FONT_NAME = 'Monaco.ttf'


def _find_font():
    """从本文件向上逐级查找 Monaco.ttf，找不到返回 None。

    不依赖 settings.BASE_DIR 的目录名：老逻辑靠「BASE_DIR 是否以 api 结尾」
    猜层级，部署路径一变（NAS 上可能是 /volume1/api 之类）就静默退回默认字体。
    """
    for parent in Path(__file__).resolve().parents:
        candidate = parent / FONT_NAME
        if candidate.is_file():
            return candidate
    return None


class CreateCaptchaView(APIView):
    """生成验证码并返回 base64 图片"""
    permission_classes = [AllowAny]

    def get(self, request):
        ip = client_ip(request)
        n = record_attempt(ip)
        if n == -1:
            return JsonResponse({'detail': '尝试次数过多，请稍后再试'}, status=429)

        key, code = create_captcha()
        img = _gen_image(code)
        buf = io.BytesIO()
        img.save(buf, format='PNG')
        b64 = base64.b64encode(buf.getvalue()).decode()

        return JsonResponse({
            'key': key,
            'image': f'data:image/png;base64,{b64}',
        })


def _gen_image(code: str) -> Image.Image:
    W, H = 120, 44
    img = Image.new('RGB', (W, H), color='#f0f4fa')
    draw = ImageDraw.Draw(img)
    # 干扰线
    for _ in range(3):
        x1, y1 = random.randint(0, W), random.randint(0, H)
        x2, y2 = random.randint(0, W), random.randint(0, H)
        draw.line([(x1, y1), (x2, y2)], fill='#c0d0e8', width=1)
    # 噪点
    for _ in range(40):
        px, py = random.randint(0, W-1), random.randint(0, H-1)
        draw.point((px, py), fill='#a0b8d0')
    # 文字：Monaco.ttf 在项目根目录（随 Docker COPY . . 进入容器）。
    # 不靠 BASE_DIR 目录名判断层级——部署到 NAS 时路径可能变化，
    # 这里从本文件向上逐级找，找不到再用默认字体。
    font_path = _find_font()
    try:
        font = ImageFont.truetype(str(font_path), 24) if font_path else ImageFont.load_default()
    except Exception:
        font = ImageFont.load_default()
    color = '#0078e0'
    spacing = W // 4
    for i, ch in enumerate(code):
        x = spacing * i + random.randint(2, 6)
        y = random.randint(6, 14)
        draw.text((x, y), ch, fill=color, font=font)
    return img
