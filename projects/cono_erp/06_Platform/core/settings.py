# -*- coding: utf-8 -*-
"""配置加载。

配置优先级：环境变量 > 配置文件 > 默认值。
密码不进配置文件，只记录环境变量名（password_env）。
"""
from __future__ import annotations

import configparser
import os
from dataclasses import dataclass

from core.textio import TextDecodeError, read_text

DEFAULT_CONFIG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "config.ini")


class ConfigError(Exception):
    """配置缺失或不合法。"""


@dataclass(frozen=True)
class SourceSettings:
    """金蝶源库。只读。"""
    server: str
    database: str
    driver: str
    user: str
    password_env: str
    timeout_seconds: int = 15
    page_size: int = 2000
    encrypt: str = ""

    @property
    def password(self):
        value = os.environ.get(self.password_env)
        if not value:
            raise ConfigError("环境变量 %s 未设置（源库密码）" % self.password_env)
        return value

    def validate(self):
        if self.user.strip().lower() in ("sa",):
            raise ConfigError("源库账号不能是 sa，必须使用只读账号")
        if self.page_size <= 0 or self.page_size > 10000:
            raise ConfigError("page_size 必须在 1..10000 之间")
        if self.timeout_seconds <= 0:
            raise ConfigError("timeout_seconds 必须为正数")


@dataclass(frozen=True)
class TargetSettings:
    """平台独立库。只写自己的库。"""
    server: str
    database: str
    driver: str
    user: str
    password_env: str
    timeout_seconds: int = 15
    url_override: str = ""
    encrypt: str = ""

    @property
    def password(self):
        value = os.environ.get(self.password_env)
        if not value:
            raise ConfigError("环境变量 %s 未设置（平台库密码）" % self.password_env)
        return value

    def url(self, password=None):
        """SQLAlchemy 连接串。

        用 URL.create 而不是手拼字符串：密码里的 @ / : / ; 等字符
        会破坏连接串，这类问题在 ODBC 上已经踩过一次。

        `url_override` 来自配置里的 `[target] url`，只给本地开发用
        （例如 sqlite:///./dev.db），生产不要配。
        """
        if self.url_override:
            return self.url_override
        from sqlalchemy.engine import URL
        query = {"driver": self.driver, "TrustServerCertificate": "yes"}
        if self.encrypt:
            # ODBC Driver 18 默认强制加密，连 SQL Server 2008 R2 时要显式关掉
            query["Encrypt"] = self.encrypt
        return URL.create(
            "mssql+pyodbc",
            username=self.user,
            password=password if password is not None else self.password,
            host=self.server,
            database=self.database,
            query=query,
        )


@dataclass(frozen=True)
class ApiSettings:
    host: str = "0.0.0.0"
    port: int = 8001
    api_key_env: str = "CONO_ERP_API_KEY"
    admin_key_env: str = "CONO_ERP_ADMIN_KEY"
    allowed_networks: str = ""
    cors_origins: str = ""


@dataclass(frozen=True)
class LogSettings:
    directory: str
    level: str = "INFO"
    keep_days: int = 90


@dataclass(frozen=True)
class Settings:
    source: SourceSettings
    target: TargetSettings
    api: ApiSettings
    logging: LogSettings
    config_path: str

    @classmethod
    def load(cls, path=None):
        path = path or os.environ.get("CONO_ERP_CONFIG") or DEFAULT_CONFIG_PATH
        if not os.path.exists(path):
            raise ConfigError("配置文件不存在：%s（可从 config/config.example.ini 复制）" % path)

        # 记事本可能把配置存成 GBK，按实际编码读，别直接假设 UTF-8
        try:
            text, _encoding = read_text(path)
        except TextDecodeError as exc:
            raise ConfigError("%s；用 config\\config.example.ini 重建一份配置" % exc)
        parser = configparser.ConfigParser()
        parser.read_string(text, source=path)

        source = SourceSettings(
            server=_get(parser, "source", "server"),
            database=_get(parser, "source", "database"),
            driver=_get(parser, "source", "driver", "SQL Server Native Client 10.0"),
            user=_get(parser, "source", "user"),
            password_env=_get(parser, "source", "password_env", "CONO_ERP_SOURCE_PASSWORD"),
            timeout_seconds=_get_int(parser, "source", "timeout_seconds", 15),
            page_size=_get_int(parser, "source", "page_size", 2000),
            encrypt=_get(parser, "source", "encrypt", ""),
        )
        source.validate()

        target = TargetSettings(
            server=_get(parser, "target", "server"),
            database=_get(parser, "target", "database"),
            driver=_get(parser, "target", "driver", "ODBC Driver 17 for SQL Server"),
            user=_get(parser, "target", "user"),
            password_env=_get(parser, "target", "password_env", "CONO_ERP_TARGET_PASSWORD"),
            timeout_seconds=_get_int(parser, "target", "timeout_seconds", 15),
            url_override=_get(parser, "target", "url", ""),
            encrypt=_get(parser, "target", "encrypt", ""),
        )

        api = ApiSettings(
            host=_get(parser, "api", "host", "0.0.0.0"),
            port=_get_int(parser, "api", "port", 8001),
            api_key_env=_get(parser, "api", "api_key_env", "CONO_ERP_API_KEY"),
            admin_key_env=_get(parser, "api", "admin_key_env", "CONO_ERP_ADMIN_KEY"),
            allowed_networks=_get(parser, "api", "allowed_networks", ""),
            cors_origins=_get(parser, "api", "cors_origins", ""),
        )

        log_dir = _get(parser, "logging", "directory", "logs")
        if not os.path.isabs(log_dir):
            log_dir = os.path.join(_base_dir(path), log_dir)
        log_dir = os.path.normpath(log_dir)
        log = LogSettings(
            directory=log_dir,
            level=_get(parser, "logging", "level", "INFO").upper(),
            keep_days=_get_int(parser, "logging", "keep_days", 90),
        )

        return cls(source=source, target=target, api=api, logging=log, config_path=path)


PLACEHOLDER_HINTS = ("change_me", "change-me", "changeme", "占位", "example")


def looks_like_placeholder(value):
    """密钥是否还是 env.example.bat 里的示例占位值。"""
    lowered = (value or "").strip().lower()
    return bool(lowered) and any(hint in lowered for hint in PLACEHOLDER_HINTS)


def _base_dir(path):
    """配置文件所在目录；如果它在 config/ 下，就用上一级（项目根）。

    --config 可以指向任意位置，不能假设一定在 <root>/config/ 里。
    """
    base = os.path.dirname(os.path.abspath(path))
    if os.path.basename(base).lower() == "config":
        return os.path.dirname(base)
    return base


def _get(parser, section, option, default=None):
    if parser.has_option(section, option):
        return parser.get(section, option).strip()
    if default is None:
        raise ConfigError("配置缺少 [%s] %s" % (section, option))
    return default


def _get_int(parser, section, option, default):
    raw = _get(parser, section, option, str(default))
    try:
        return int(raw)
    except ValueError:
        raise ConfigError("[%s] %s 必须是整数，当前值：%s" % (section, option, raw))
