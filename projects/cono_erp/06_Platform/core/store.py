# -*- coding: utf-8 -*-
"""平台独立库：存放标准化后的数据、同步状态与运行记录。

只写自己的库，绝不回写金蝶。所有写入都按 (entity, source_table, source_key)
做幂等 upsert，重复执行不会产生重复记录。
"""
from __future__ import annotations

import datetime

from sqlalchemy import (JSON, BigInteger, Boolean, Column, DateTime, Integer, MetaData,
                        String, Table, Text, UniqueConstraint, and_, create_engine, delete,
                        func, insert, select, update)

SCHEMA_VERSION = 1

metadata = MetaData()

# 金蝶原始标识 + 数据来源，逐行保留，用于追溯
sync_record = Table(
    "sync_record", metadata,
    Column("entity", String(64), primary_key=True),
    Column("source_table", String(128), primary_key=True),
    Column("source_key", String(256), primary_key=True),
    Column("row_hash", String(64), nullable=False),
    Column("source_watermark", String(64), nullable=True),
    Column("payload", JSON, nullable=False),
    Column("first_seen_at", DateTime, nullable=False),
    Column("last_seen_at", DateTime, nullable=False),
    Column("is_deleted", Boolean, nullable=False, default=False),
)

sync_state = Table(
    "sync_state", metadata,
    Column("entity", String(64), primary_key=True),
    Column("last_watermark", String(64), nullable=True),
    Column("last_mode", String(16), nullable=True),
    Column("last_status", String(16), nullable=True),
    Column("last_run_at", DateTime, nullable=True),
    Column("last_success_at", DateTime, nullable=True),
    Column("row_count", Integer, nullable=False, default=0),
)

sync_run = Table(
    "sync_run", metadata,
    Column("id", BigInteger().with_variant(Integer, "sqlite"), primary_key=True,
           autoincrement=True),
    Column("entity", String(64), nullable=False),
    Column("mode", String(16), nullable=False),
    Column("status", String(16), nullable=False),
    Column("started_at", DateTime, nullable=False),
    Column("finished_at", DateTime, nullable=True),
    Column("rows_read", Integer, nullable=False, default=0),
    Column("rows_inserted", Integer, nullable=False, default=0),
    Column("rows_updated", Integer, nullable=False, default=0),
    Column("rows_unchanged", Integer, nullable=False, default=0),
    Column("rows_deleted", Integer, nullable=False, default=0),
    Column("attempts", Integer, nullable=False, default=1),
    Column("error_message", Text, nullable=True),
)

sync_error = Table(
    "sync_error", metadata,
    Column("id", BigInteger().with_variant(Integer, "sqlite"), primary_key=True,
           autoincrement=True),
    Column("entity", String(64), nullable=False),
    Column("source_table", String(128), nullable=True),
    Column("source_key", String(256), nullable=True),
    Column("stage", String(32), nullable=False),
    Column("message", Text, nullable=False),
    Column("occurred_at", DateTime, nullable=False),
    UniqueConstraint("entity", "source_table", "source_key", "stage",
                     name="uq_sync_error_key"),
)

audit_log = Table(
    "audit_log", metadata,
    Column("id", BigInteger().with_variant(Integer, "sqlite"), primary_key=True,
           autoincrement=True),
    Column("occurred_at", DateTime, nullable=False),
    Column("actor", String(64), nullable=False),
    Column("action", String(64), nullable=False),
    Column("target", String(128), nullable=True),
    Column("detail", Text, nullable=True),
)


def now():
    return datetime.datetime.now().replace(microsecond=0)


class TargetStore:
    """平台库访问层。传入 SQLAlchemy URL，测试用 sqlite，生产用 mssql+pyodbc。"""

    def __init__(self, url, echo=False):
        self.engine = create_engine(url, echo=echo, future=True)

    # ---------------------------------------------------------------- 建表

    def create_schema(self):
        metadata.create_all(self.engine)

    def drop_schema(self):
        metadata.drop_all(self.engine)

    # ---------------------------------------------------------------- 写入

    def upsert_rows(self, entity, source_table, rows, watermark_column=None,
                    hash_column=None):
        """幂等写入：按 (entity, source_table, source_key) 判定新增/更新/未变。

        rows: [(source_key, payload_dict, row_hash), ...]
        返回统计字典。
        """
        stats = {"inserted": 0, "updated": 0, "unchanged": 0}
        if not rows:
            return stats

        keys = [row[0] for row in rows]
        existing = self.get_hashes(entity, source_table, keys)
        stamp = now()

        to_insert, to_update = [], []
        for source_key, payload, row_hash in rows:
            current = existing.get(source_key)
            if current is None:
                to_insert.append({
                    "entity": entity, "source_table": source_table,
                    "source_key": source_key, "row_hash": row_hash,
                    "source_watermark": _as_text(payload.get(watermark_column))
                    if watermark_column else None,
                    "payload": payload, "first_seen_at": stamp,
                    "last_seen_at": stamp, "is_deleted": False,
                })
            elif current["row_hash"] != row_hash or current["is_deleted"]:
                to_update.append({
                    "entity": entity, "source_table": source_table,
                    "source_key": source_key, "row_hash": row_hash,
                    "source_watermark": _as_text(payload.get(watermark_column))
                    if watermark_column else None,
                    "payload": payload, "last_seen_at": stamp, "is_deleted": False,
                })
            else:
                stats["unchanged"] += 1

        with self.engine.begin() as conn:
            if to_insert:
                conn.execute(insert(sync_record), to_insert)
            for row in to_update:
                conn.execute(
                    update(sync_record)
                    .where(and_(sync_record.c.entity == entity,
                                sync_record.c.source_table == source_table,
                                sync_record.c.source_key == row["source_key"]))
                    .values(row_hash=row["row_hash"], payload=row["payload"],
                            source_watermark=row["source_watermark"],
                            last_seen_at=row["last_seen_at"], is_deleted=False))

        stats["inserted"] = len(to_insert)
        stats["updated"] = len(to_update)
        return stats

    def get_hashes(self, entity, source_table, keys=None):
        """取已存行的哈希，用于比对。keys 为空表示整表。"""
        query = select(sync_record.c.source_key, sync_record.c.row_hash,
                       sync_record.c.is_deleted).where(
            and_(sync_record.c.entity == entity,
                 sync_record.c.source_table == source_table))
        if keys is not None:
            if not keys:
                return {}
            query = query.where(sync_record.c.source_key.in_(list(keys)))
        with self.engine.connect() as conn:
            return {row.source_key: {"row_hash": row.row_hash,
                                     "is_deleted": bool(row.is_deleted)}
                    for row in conn.execute(query)}

    def mark_deleted(self, entity, source_table, keys):
        """源端已不存在的行做软删除，不物理删除，便于追溯。"""
        if not keys:
            return 0
        with self.engine.begin() as conn:
            result = conn.execute(
                update(sync_record)
                .where(and_(sync_record.c.entity == entity,
                            sync_record.c.source_table == source_table,
                            sync_record.c.source_key.in_(list(keys)),
                            sync_record.c.is_deleted.is_(False)))
                .values(is_deleted=True, last_seen_at=now()))
            return result.rowcount or 0

    def fetch_records(self, entity, include_deleted=False):
        query = select(sync_record).where(sync_record.c.entity == entity)
        if not include_deleted:
            query = query.where(sync_record.c.is_deleted.is_(False))
        with self.engine.connect() as conn:
            return [dict(row._mapping) for row in conn.execute(query)]

    # ---------------------------------------------------------------- 状态

    def get_state(self, entity):
        with self.engine.connect() as conn:
            row = conn.execute(select(sync_state).where(
                sync_state.c.entity == entity)).first()
            return dict(row._mapping) if row else None

    def save_state(self, entity, watermark=None, mode=None, status=None,
                   row_count=None, success=False):
        stamp = now()
        values = {"last_run_at": stamp, "last_mode": mode, "last_status": status}
        if watermark is not None:
            values["last_watermark"] = watermark
        if row_count is not None:
            values["row_count"] = row_count
        if success:
            values["last_success_at"] = stamp

        existing = self.get_state(entity)
        with self.engine.begin() as conn:
            if existing is None:
                conn.execute(insert(sync_state).values(entity=entity, **values))
            else:
                conn.execute(update(sync_state)
                             .where(sync_state.c.entity == entity)
                             .values(**values))

    # ---------------------------------------------------------------- 运行记录

    def start_run(self, entity, mode):
        with self.engine.begin() as conn:
            result = conn.execute(insert(sync_run).values(
                entity=entity, mode=mode, status="running", started_at=now()))
            return result.inserted_primary_key[0]

    def finish_run(self, run_id, status, stats=None, attempts=1, error_message=None):
        stats = stats or {}
        values = {
            "status": status,
            "finished_at": now(),
            "attempts": attempts,
            "rows_read": stats.get("read", 0),
            "rows_inserted": stats.get("inserted", 0),
            "rows_updated": stats.get("updated", 0),
            "rows_unchanged": stats.get("unchanged", 0),
            "rows_deleted": stats.get("deleted", 0),
            "error_message": error_message,
        }
        with self.engine.begin() as conn:
            conn.execute(update(sync_run).where(sync_run.c.id == run_id).values(**values))

    def recent_runs(self, limit=50):
        with self.engine.connect() as conn:
            rows = conn.execute(select(sync_run)
                                .order_by(sync_run.c.id.desc()).limit(limit))
            return [dict(row._mapping) for row in rows]

    def record_error(self, entity, stage, message, source_table=None, source_key=None):
        with self.engine.begin() as conn:
            conn.execute(delete(sync_error).where(and_(
                sync_error.c.entity == entity,
                sync_error.c.stage == stage,
                sync_error.c.source_table.is_(None) if source_table is None
                else sync_error.c.source_table == source_table,
                sync_error.c.source_key.is_(None) if source_key is None
                else sync_error.c.source_key == source_key)))
            conn.execute(insert(sync_error).values(
                entity=entity, source_table=source_table, source_key=source_key,
                stage=stage, message=str(message)[:2000], occurred_at=now()))

    def record_audit(self, actor, action, target=None, detail=None):
        """管理界面的关键操作留痕：谁、什么时候、做了什么。"""
        with self.engine.begin() as conn:
            conn.execute(insert(audit_log).values(
                occurred_at=now(), actor=str(actor)[:64], action=str(action)[:64],
                target=(str(target)[:128] if target is not None else None),
                detail=(str(detail)[:2000] if detail is not None else None)))

    def recent_audit(self, limit=50):
        with self.engine.connect() as conn:
            rows = conn.execute(select(audit_log)
                                .order_by(audit_log.c.id.desc()).limit(limit))
            return [dict(row._mapping) for row in rows]

    def recent_errors(self, limit=50):
        with self.engine.connect() as conn:
            rows = conn.execute(select(sync_error)
                                .order_by(sync_error.c.id.desc()).limit(limit))
            return [dict(row._mapping) for row in rows]

    def count_records(self, entity, source_table=None):
        query = select(func.count()).select_from(sync_record).where(
            and_(sync_record.c.entity == entity,
                 sync_record.c.is_deleted.is_(False)))
        if source_table:
            query = query.where(sync_record.c.source_table == source_table)
        with self.engine.connect() as conn:
            return conn.execute(query).scalar_one()


def _as_text(value):
    if value is None:
        return None
    return str(value)[:64]
