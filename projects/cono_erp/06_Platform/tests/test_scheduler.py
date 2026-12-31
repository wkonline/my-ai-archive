# -*- coding: utf-8 -*-
"""调度与命令行测试。用假时钟和临时 SQLite，不依赖外部服务。"""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import manage  # noqa: E402
from connector.objects import Entity, SourceTable  # noqa: E402
from core.scheduler import Scheduler  # noqa: E402
from core.store import TargetStore  # noqa: E402

A = Entity(name="a", tables=(SourceTable("dbo", "t_a", ("FID",)),),
           keys=("FID",), watermark=None)
B = Entity(name="b", tables=(SourceTable("dbo", "t_b", ("FID",)),),
           keys=("FID",), watermark=None)


class FakeEngine:
    def __init__(self, fail=()):
        self.calls = []
        self.fail = set(fail)

    def sync(self, entity, mode="auto"):
        self.calls.append(entity.name)
        if entity.name in self.fail:
            raise RuntimeError("模拟失败")
        return {"read": 1, "inserted": 1, "updated": 0, "unchanged": 0, "deleted": 0}


class SchedulerTest(unittest.TestCase):
    def test_runs_due_entities(self):
        engine = FakeEngine()
        scheduler = Scheduler(engine, [A, B], {"a": 60, "b": 60}, clock=lambda: 0)
        results = scheduler.run_once()
        self.assertEqual(engine.calls, ["a", "b"])
        self.assertTrue(all(item["ok"] for item in results))

    def test_interval_respected(self):
        engine = FakeEngine()
        now = [0.0]
        scheduler = Scheduler(engine, [A], {"a": 60}, clock=lambda: now[0])
        scheduler.run_once()
        now[0] = 30
        scheduler.run_once()
        self.assertEqual(engine.calls, ["a"])
        now[0] = 60
        scheduler.run_once()
        self.assertEqual(engine.calls, ["a", "a"])

    def test_one_failure_does_not_block_others(self):
        engine = FakeEngine(fail={"a"})
        scheduler = Scheduler(engine, [A, B], {"a": 60, "b": 60}, clock=lambda: 0)
        results = scheduler.run_once()
        self.assertEqual(engine.calls, ["a", "b"])
        self.assertFalse(results[0]["ok"])
        self.assertTrue(results[1]["ok"])

    def test_failure_is_reported_to_callback(self):
        seen = []
        engine = FakeEngine(fail={"a"})
        scheduler = Scheduler(engine, [A, B], {"a": 60, "b": 60},
                              clock=lambda: 0, on_result=seen.append)
        scheduler.run_once()
        self.assertEqual(len(seen), 2)
        self.assertFalse(seen[0]["ok"])

    def test_missing_interval_is_rejected(self):
        with self.assertRaises(ValueError):
            Scheduler(FakeEngine(), [A, B], {"a": 60})

    def test_next_due_tracks_schedule(self):
        scheduler = Scheduler(FakeEngine(), [A, B], {"a": 60, "b": 120},
                              clock=lambda: 0)
        scheduler.run_once()
        self.assertEqual(scheduler.next_due(), 60)


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.store = TargetStore("sqlite:///" + self.tmp.name)
        self.store.create_schema()

    def tearDown(self):
        self.store.drop_all = None
        self.store.engine.dispose()
        os.unlink(self.tmp.name)

    def test_sync_requires_target(self):
        parser = manage.build_parser()
        with self.assertRaises(SystemExit):
            parser.parse_args(["sync"])

    def test_sync_accepts_all(self):
        args = manage.build_parser().parse_args(["sync", "--all"])
        self.assertTrue(args.all)
        self.assertEqual(args.mode, "auto")

    def test_mode_choices_are_limited(self):
        parser = manage.build_parser()
        with self.assertRaises(SystemExit):
            parser.parse_args(["sync", "--entity", "product", "--mode", "bogus"])

    def test_status_lists_all_entities(self):
        text = manage.format_status(self.store)
        self.assertIn("实体", text)
        for entity in manage.ENTITIES:
            self.assertIn(entity.name, text)
        self.assertIn("未同步", text)

    def test_status_shows_counts_after_data(self):
        self.store.upsert_rows("product", "t_ICItemCore",
                               [("1", {"FItemID": 1}, "h1")])
        text = manage.format_status(self.store)
        product_line = [line for line in text.splitlines()
                        if line.startswith("product")][0]
        self.assertTrue(product_line.rstrip().endswith("1"))

    def test_status_includes_recent_runs(self):
        run_id = self.store.start_run("product", "full")
        self.store.finish_run(run_id, "success", stats={"read": 3, "inserted": 3})
        text = manage.format_status(self.store)
        self.assertIn("最近运行", text)
        self.assertIn("success", text)

    def test_default_intervals_cover_every_entity(self):
        for entity in manage.ENTITIES:
            self.assertIn(entity.name, manage.DEFAULT_INTERVALS)


if __name__ == "__main__":
    unittest.main()
