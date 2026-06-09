"""Tests for scheduler.py"""

import json
import pytest
from pathlib import Path
from app.core.scheduler import RulesScheduler, VideoRule, DiscoveredVideo


class TestVideoRule:
    def test_from_file_valid(self, tmp_path):
        rule_path = tmp_path / "rule.json"
        rule_path.write_text(json.dumps({
            "search_keywords": ["中医夏季养生"],
            "min_likes": 10000,
            "max_videos": 15,
            "content_hints": ["中医", "养生"],
        }))
        rule = VideoRule.from_file(rule_path)
        assert rule is not None
        assert rule.search_keywords == ["中医夏季养生"]
        assert rule.min_likes == 10000
        assert rule.max_videos == 15
        assert rule.content_hints == ["中医", "养生"]

    def test_from_file_minimal(self, tmp_path):
        rule_path = tmp_path / "minimal.json"
        rule_path.write_text(json.dumps({"search_keywords": ["test"]}))
        rule = VideoRule.from_file(rule_path)
        assert rule is not None
        assert rule.search_keywords == ["test"]
        assert rule.min_likes is None
        assert rule.max_videos == 20  # default
        assert rule.content_hints == []  # default

    def test_from_file_invalid_json(self, tmp_path):
        rule_path = tmp_path / "bad.json"
        rule_path.write_text("{not json")
        rule = VideoRule.from_file(rule_path)
        assert rule is None

    def test_from_file_missing_keywords(self, tmp_path):
        rule_path = tmp_path / "empty.json"
        rule_path.write_text(json.dumps({"min_likes": 100}))
        rule = VideoRule.from_file(rule_path)
        assert rule is not None
        assert rule.search_keywords == []


@pytest.mark.asyncio
class TestRulesScheduler:
    async def test_scan_finds_new_files(self, tmp_path):
        sched = RulesScheduler(rules_dir=tmp_path)

        # Create a rule file
        (tmp_path / "test.json").write_text(json.dumps({"search_keywords": ["key"]}))

        seen = set()
        found = sched._scan_for_new_rules(seen)
        assert len(found) == 1
        assert "test.json" in seen

        # Second scan finds nothing new
        found2 = sched._scan_for_new_rules(seen)
        assert len(found2) == 0

    async def test_moves_processed_file(self, tmp_path):
        sched = RulesScheduler(rules_dir=tmp_path)
        rule_path = tmp_path / "to_process.json"
        rule_path.write_text(json.dumps({"search_keywords": ["key"]}))

        sched._move_to_processed(rule_path)
        assert not rule_path.exists()
        assert len(list(sched.processed_dir.glob("*.json"))) == 1

    async def test_handle_invalid_rule_moves_to_processed(self, tmp_path):
        sched = RulesScheduler(rules_dir=tmp_path)
        rule_path = tmp_path / "bad.json"
        rule_path.write_text("{not json")

        await sched._handle_rule_file(rule_path)
        assert not rule_path.exists()
        assert len(list(sched.processed_dir.glob("*.json"))) == 1

    async def test_start_stop(self, tmp_path):
        sched = RulesScheduler(rules_dir=tmp_path)
        await sched.start()
        assert sched._watcher_task is not None
        await sched.stop()
        # Verify task is done
        assert sched._watcher_task.done()

    async def test_on_discovered_callback(self, tmp_path):
        called_videos = []
        async def handler(videos):
            called_videos.extend(videos)

        sched = RulesScheduler(rules_dir=tmp_path, on_discovered=handler)

        discovered = [
            DiscoveredVideo(author="@test", link="https://v.douyin.com/test/")
        ]
        await handler(discovered)
        assert len(called_videos) == 1
        assert called_videos[0].link == "https://v.douyin.com/test/"
