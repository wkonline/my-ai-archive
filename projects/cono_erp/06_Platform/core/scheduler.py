# -*- coding: utf-8 -*-
"""定时同步调度。

不引入外部调度库：Windows Service 里跑一个循环即可，
依赖越少，出故障时越好排查。每个实体独立计时，互不阻塞。
"""
from __future__ import annotations

import logging
import time

logger = logging.getLogger(__name__)


class Scheduler:
    """按固定间隔依次触发各实体的同步。

    clock 可注入，测试里用假时钟，不真的等待。
    """

    def __init__(self, engine, entities, intervals, clock=time.time,
                 sleep=time.sleep, on_result=None):
        self.engine = engine
        self.entities = list(entities)
        self.intervals = dict(intervals)
        self.clock = clock
        self.sleep = sleep
        self.on_result = on_result
        self._due = {entity.name: 0.0 for entity in self.entities}

        missing = [e.name for e in self.entities if e.name not in self.intervals]
        if missing:
            raise ValueError("实体缺少同步间隔：%s" % ", ".join(missing))

    def due_at(self, name):
        return self._due[name]

    def next_due(self):
        return min(self._due.values()) if self._due else None

    def run_once(self, now=None):
        """跑一轮：把所有到期的实体同步一遍，返回本轮结果列表。"""
        now = self.clock() if now is None else now
        results = []
        for entity in self.entities:
            if self._due[entity.name] > now:
                continue
            self._due[entity.name] = now + self.intervals[entity.name]
            try:
                stats = self.engine.sync(entity)
            except Exception as exc:
                logger.error("实体 %s 同步失败：%s", entity.name, exc)
                results.append({"entity": entity.name, "ok": False, "error": str(exc)})
            else:
                logger.info("实体 %s 同步完成：%s", entity.name, stats)
                results.append({"entity": entity.name, "ok": True, "stats": stats})
            if self.on_result:
                self.on_result(results[-1])
        return results

    def run_forever(self, stop=None):
        """主循环。stop 是可调用对象，返回 True 时退出（服务停止用）。"""
        while True:
            if stop and stop():
                return
            results = self.run_once()
            wait = max(1.0, (self.next_due() or self.clock() + 60) - self.clock())
            if not results:
                self.sleep(min(wait, 60.0))
            else:
                self.sleep(min(wait, 5.0))
