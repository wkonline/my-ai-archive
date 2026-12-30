"""敏感字段的对称加密工具。

老系统和新 API 共用同一张 account_vault 表，必须使用同一个密钥。
生产环境通过 CONO_SECRET_KEY 注入；本地未设置时退回当前项目密钥。
历史明文没有前缀，读取时原样返回，下一次保存会自动加密。
"""
import base64
import hashlib
import logging
import os

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings

PREFIX = 'enc:v1:'
logger = logging.getLogger(__name__)


def _fernet():
    raw = (
        os.environ.get('CONO_SECRET_KEY')
        or getattr(settings, 'CONO_SECRET_KEY', '')
        or settings.SECRET_KEY
    )
    key = base64.urlsafe_b64encode(hashlib.sha256(raw.encode('utf-8')).digest())
    return Fernet(key)


def is_encrypted(value):
    return isinstance(value, str) and value.startswith(PREFIX)


def encrypt_secret(value):
    if value is None:
        return value
    text = str(value)
    if not text or is_encrypted(text):
        return text
    return PREFIX + _fernet().encrypt(text.encode('utf-8')).decode('ascii')


def decrypt_secret(value):
    if value is None:
        return value
    text = str(value)
    if not is_encrypted(text):
        return text
    try:
        return _fernet().decrypt(text[len(PREFIX):].encode('ascii')).decode('utf-8')
    except (InvalidToken, ValueError):
        logger.warning('账号密码解密失败：密钥不一致或密文被截断')
        return ''
