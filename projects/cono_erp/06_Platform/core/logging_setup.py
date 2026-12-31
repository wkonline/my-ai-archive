# -*- coding: utf-8 -*-
"""日志：文件按天轮转 + 控制台。每条日志带 run_id，便于从一次同步追到 API 可见。"""
from __future__ import annotations

import logging
import logging.handlers
import os

_FORMAT = "%(asctime)s %(levelname)-7s %(name)s [run_id=%(run_id)s] %(message)s"


class _RunIdFilter(logging.Filter):
    def filter(self, record):
        if not hasattr(record, "run_id"):
            record.run_id = "-"
        return True


def setup_logging(log_dir, level="INFO", keep_days=90, console=True, filename_prefix="erp"):
    """初始化根日志。重复调用是幂等的。"""
    if not os.path.isdir(log_dir):
        os.makedirs(log_dir)

    root = logging.getLogger()
    root.setLevel(getattr(logging, str(level).upper(), logging.INFO))
    if getattr(root, "_cono_erp_configured", False):
        return root

    formatter = logging.Formatter(_FORMAT)
    run_id_filter = _RunIdFilter()

    file_handler = logging.handlers.TimedRotatingFileHandler(
        os.path.join(log_dir, "%s.log" % filename_prefix),
        when="midnight", backupCount=keep_days, encoding="utf-8")
    file_handler.setFormatter(formatter)
    file_handler.addFilter(run_id_filter)
    root.addHandler(file_handler)

    if console:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        console_handler.addFilter(run_id_filter)
        root.addHandler(console_handler)

    root._cono_erp_configured = True
    return root


def get_logger(name, run_id=None):
    logger = logging.getLogger(name)
    if run_id:
        logger = logging.LoggerAdapter(logger, {"run_id": run_id})
    return logger
