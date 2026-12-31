# -*- coding: utf-8 -*-
"""同步编排：全量、增量、重比对、失败重试。

三条不变式：
  1. 只读：源库只发 SELECT。
  2. 幂等：同一批数据重复同步不产生重复记录，内容未变则不计入更新。
  3. 可追溯：每行保留金蝶原始主键与来源表，运行结果落库。
"""
from __future__ import annotations

import datetime
import decimal
import hashlib
import json
import logging
import time
from dataclasses import dataclass

from connector.query import quote

logger = logging.getLogger(__name__)

MODE_FULL = "full"
MODE_INCREMENTAL = "incremental"

STATUS_SUCCESS = "success"
STATUS_FAILED = "failed"


class SyncError(Exception):
    """同步失败。"""


@dataclass(frozen=True)
class RetryPolicy:
    """失败重试：指数退避，次数与间隔都可配。"""
    attempts: int = 3
    base_delay: float = 1.0
    max_delay: float = 30.0

    def delay_for(self, attempt):
        return min(self.base_delay * (2 ** (attempt - 1)), self.max_delay)


def normalise(value):
    """把源库值转成可 JSON 序列化、可稳定比较的形式。

    datetime 用 ISO 字符串、Decimal 用字符串（避免浮点误差）、
    rowversion 的 bytes 用十六进制——这三类是比对时最容易出错的。
    """
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, decimal.Decimal):
        return str(value)
    if isinstance(value, datetime.datetime):
        return value.isoformat()
    if isinstance(value, datetime.date):
        return value.isoformat()
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).hex()
    return str(value)


def row_hash(payload):
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def make_source_key(row, keys):
    return "|".join(str(normalise(row.get(key))) for key in keys)


class SyncEngine:
    def __init__(self, source, store, retry=None, sleep=time.sleep):
        self.source = source
        self.store = store
        self.retry = retry or RetryPolicy()
        self._sleep = sleep

    # ------------------------------------------------------------ 入口

    def sync(self, entity, mode="auto"):
        """mode: auto | full | incremental。

        auto 时：有水位列走增量，没有水位列走全量重比对
        （无法确认增量依据时，全量比对是唯一安全的选择）。
        """
        if mode == "auto":
            mode = MODE_INCREMENTAL if entity.watermark else MODE_FULL
        if mode == MODE_INCREMENTAL and not entity.watermark:
            logger.warning("%s 没有水位列，增量改为全量重比对", entity.name)
            mode = MODE_FULL

        run_id = self.store.start_run(entity.name, mode)
        try:
            stats = (self._sync_incremental(entity) if mode == MODE_INCREMENTAL
                     else self._sync_full(entity))
        except Exception as exc:
            self.store.finish_run(run_id, STATUS_FAILED, error_message=str(exc))
            self.store.save_state(entity.name, mode=mode, status=STATUS_FAILED)
            self.store.record_error(entity.name, "sync", str(exc))
            raise

        self.store.save_state(
            entity.name,
            watermark=stats.pop("watermark", None),
            mode=mode, status=STATUS_SUCCESS,
            row_count=self.store.count_records(entity.name), success=True)
        self.store.finish_run(run_id, STATUS_SUCCESS, stats=stats)
        return dict(stats, mode=mode, entity=entity.name)

    # ------------------------------------------------------------ 全量

    def _sync_full(self, entity):
        stats = {"read": 0, "inserted": 0, "updated": 0, "unchanged": 0, "deleted": 0}
        for table in entity.tables:
            columns = list(table.columns)
            keys = [key for key in entity.keys if key in columns] or columns
            seen = set()
            watermark_column = self._watermark_column(entity, table)

            for page in self._pages(table, columns, keys):
                rows = []
                for row in page:
                    source_key = make_source_key(row, keys)
                    seen.add(source_key)
                    payload = {column: normalise(row.get(column)) for column in columns}
                    rows.append((source_key, payload, row_hash(payload)))
                stats["read"] += len(rows)
                self._accumulate(stats, self.store.upsert_rows(
                    entity.name, table.name, rows, watermark_column=watermark_column))

            # 源端已删除的行：软删除，不物理删，保留追溯
            existing = self.store.get_hashes(entity.name, table.name)
            missing = [key for key in existing if key not in seen]
            stats["deleted"] += self.store.mark_deleted(entity.name, table.name, missing)

        stats["watermark"] = self._max_watermark(entity)
        return stats

    # ------------------------------------------------------------ 增量

    def _sync_incremental(self, entity):
        """主表按水位取变更，其余表按键回捞，保证一次同步拿到完整实体。"""
        stats = {"read": 0, "inserted": 0, "updated": 0, "unchanged": 0, "deleted": 0}
        state = self.store.get_state(entity.name) or {}
        since = state.get("last_watermark")

        watermark_table = entity.watermark_table
        # 主表命中的实体主键原值，用于回捞其余表；source_key 是拼接串，不能用于查询
        changed_ids = set()
        max_watermark = since

        for table in entity.tables:
            columns = list(table.columns)
            keys = [key for key in entity.keys if key in columns] or columns
            watermark_column = self._watermark_column(entity, table)

            if table.name == watermark_table and watermark_column and since:
                pages = self._watermark_pages(table, columns, keys,
                                              watermark_column, since)
            elif table.name == watermark_table:
                pages = self._pages(table, columns, keys)
            else:
                # 非主表：等主表读完再按键回捞，这里先占位
                pages = None

            if pages is None:
                continue

            for page in pages:
                rows = []
                for row in page:
                    source_key = make_source_key(row, keys)
                    if len(entity.keys) == 1:
                        changed_ids.add(row.get(entity.keys[0]))
                    payload = {column: normalise(row.get(column)) for column in columns}
                    rows.append((source_key, payload, row_hash(payload)))
                    if watermark_column:
                        max_watermark = _max_binary(max_watermark,
                                                    row.get(watermark_column))
                stats["read"] += len(rows)
                self._accumulate(stats, self.store.upsert_rows(
                    entity.name, table.name, rows, watermark_column=watermark_column))

        # 主表命中的实体，把其余表的相关行一并刷新
        for table in entity.tables:
            if table.name == watermark_table:
                continue
            columns = list(table.columns)
            keys = [key for key in entity.keys if key in columns] or columns
            if len(keys) != 1:
                # 复合键的表无法用单列 IN 回捞，交给下一次全量重比对
                continue
            rows = []
            for row in self._rows_by_keys(table, columns, keys[0],
                                          sorted(changed_ids, key=str)):
                source_key = make_source_key(row, keys)
                payload = {column: normalise(row.get(column)) for column in columns}
                rows.append((source_key, payload, row_hash(payload)))
            stats["read"] += len(rows)
            self._accumulate(stats, self.store.upsert_rows(
                entity.name, table.name, rows,
                watermark_column=self._watermark_column(entity, table)))

        stats["watermark"] = max_watermark
        return stats

    # ------------------------------------------------------------ 读取

    def _pages(self, table, columns, keys):
        return self._with_retry(
            lambda: self._drain(self.source.paginate(table.schema, table.name,
                                                     columns, keys)))

    def _watermark_pages(self, table, columns, keys, watermark_column, since):
        def run():
            return self._drain(self.source.paginate_where(
                table.schema, table.name, columns, keys,
                where="CONVERT(binary(8), ?) < %s" % quote(watermark_column),
                params=(since,)))
        return self._with_retry(run)

    def _rows_by_keys(self, table, columns, key_column, values):
        if not values:
            return []
        return self._with_retry(
            lambda: list(self.source.read_by_keys(table.schema, table.name,
                                                  columns, key_column, values)))

    @staticmethod
    def _drain(generator):
        """把分页生成器整体读出来，返回页列表。

        重试需要从头再读，生成器一旦开始消费就无法回退，
        所以这里一次性物化；单实体数据量在万级，内存可控。
        """
        return list(generator)

    def _with_retry(self, func):
        last = None
        for attempt in range(1, self.retry.attempts + 1):
            try:
                return func()
            except Exception as exc:
                last = exc
                if attempt >= self.retry.attempts:
                    break
                delay = self.retry.delay_for(attempt)
                logger.warning("读取失败（第 %d 次），%.1f 秒后重试：%s",
                               attempt, delay, exc)
                self._sleep(delay)
        raise SyncError("重试 %d 次后仍失败：%s" % (self.retry.attempts, last))

    # ------------------------------------------------------------ 辅助

    @staticmethod
    def _watermark_column(entity, table):
        if entity.watermark_table == table.name:
            return entity.watermark_column
        return None

    @staticmethod
    def _accumulate(stats, partial):
        for key in ("inserted", "updated", "unchanged"):
            stats[key] += partial.get(key, 0)

    def _max_watermark(self, entity):
        """全量结束后把水位推到当前最大值，供后续增量使用。"""
        if not entity.watermark:
            return None
        table_name, column = entity.watermark
        table = next((t for t in entity.tables if t.name == table_name), None)
        if table is None or column not in table.columns:
            return None
        rows = self._with_retry(lambda: self.source.fetch(
            "SELECT MAX(%s) AS max_value FROM %s.%s WITH (NOLOCK)"
            % (quote(column), quote(table.schema), quote(table.name))))
        if not rows:
            return None
        value = rows[0].get("max_value")
        return normalise(value)


def _max_binary(current, candidate):
    if candidate is None:
        return current
    value = normalise(candidate)
    if current is None:
        return value
    return max(current, value)

