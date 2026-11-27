"""GalTrivia 数据层：纯标准库实现，不依赖 AstrBot，便于独立测试。"""

from __future__ import annotations

import asyncio
import json
import os
import random
from datetime import date, datetime
from pathlib import Path
from typing import Any

DEFAULT_STATE: dict[str, Any] = {
    "last_push_date": "",
    "daily_trivia_id": None,
    "last_random_id": None,
    "history": [],
}


def _normalize_item(raw: Any) -> dict[str, Any] | None:
    """把任意历史格式的数据规范成统一结构。"""
    if not isinstance(raw, dict):
        return None
    try:
        item_id = int(raw.get("id"))
    except (TypeError, ValueError):
        return None
    content = str(raw.get("content") or "").strip()
    if not content:
        return None
    try:
        push_count = int(raw.get("push_count", 0) or 0)
    except (TypeError, ValueError):
        push_count = 0
    enabled = raw.get("enabled", True)
    if isinstance(enabled, str):
        enabled = enabled.strip().lower() in {"1", "true", "yes", "on"}
    else:
        enabled = bool(enabled)
        return {
            "id": item_id,
            "content": content,
            "source": str(raw.get("source") or "").strip(),
            "evidence": str(raw.get("evidence") or "").strip(),
            "push_count": max(0, push_count),
            "enabled": enabled,
        }


def _atomic_write_json(path: Path, payload: Any) -> None:
    """临时文件 + os.replace，避免中断时写坏数据。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as fp:
        json.dump(payload, fp, ensure_ascii=False, indent=2)
        fp.write("\n")
        fp.flush()
        os.fsync(fp.fileno())
    os.replace(tmp, path)


class TriviaStore:
    """冷知识仓库：负责加载、迁移、原子保存、抽取与统计。"""

    def __init__(
        self,
        data_dir: Path | str,
        legacy_file: Path | str | None = None,
    ) -> None:
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.data_file = self.data_dir / "gal_trivia_data.json"
        self.state_file = self.data_dir / "gal_trivia_state.json"
        self.legacy_file = Path(legacy_file) if legacy_file else None
        self._lock = asyncio.Lock()
        self.items: list[dict[str, Any]] = []
        self.state: dict[str, Any] = dict(DEFAULT_STATE)
        self._load()

    # ------------------------------------------------------------------ 加载

    def _load(self) -> None:
        if not self.data_file.exists() and self.legacy_file and self.legacy_file.exists():
            try:
                _atomic_write_json(
                    self.data_file,
                    json.loads(self.legacy_file.read_text(encoding="utf-8")),
                )
            except (OSError, ValueError):
                pass

        raw_items: Any = {}
        if self.data_file.exists():
            try:
                raw_items = json.loads(self.data_file.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                backup = self.data_file.with_suffix(".json.bad")
                try:
                    self.data_file.replace(backup)
                except OSError:
                    pass
                raw_items = {}

        source = raw_items.get("trivia", []) if isinstance(raw_items, dict) else []
        if not isinstance(source, list):
            source = []
        normalized = [_normalize_item(item) for item in source]
        self.items = [item for item in normalized if item is not None]
        seen: set[int] = set()
        self.items = [
            item
            for item in self.items
            if not (item["id"] in seen or seen.add(item["id"]))
        ]
        if not self.items:
            self._save_items_sync()

        raw_state: Any = {}
        if self.state_file.exists():
            try:
                raw_state = json.loads(self.state_file.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                raw_state = {}
        if isinstance(raw_state, dict):
            self.state.update(
                {
                    "last_push_date": str(raw_state.get("last_push_date") or ""),
                    "daily_trivia_id": raw_state.get("daily_trivia_id"),
                    "last_random_id": raw_state.get("last_random_id"),
                    "history": raw_state.get("history")
                    if isinstance(raw_state.get("history"), list)
                    else [],
                }
            )

    def _save_items_sync(self) -> None:
        _atomic_write_json(self.data_file, {"version": 1, "trivia": self.items})

    def _save_state_sync(self) -> None:
        _atomic_write_json(self.state_file, self.state)

    async def save(self) -> None:
        """同时落盘数据与状态。"""
        async with self._lock:
            self._save_items_sync()
            self._save_state_sync()

    # ------------------------------------------------------------------ 查询

    def get(self, item_id: int) -> dict[str, Any] | None:
        return next((item for item in self.items if item["id"] == item_id), None)

    def list_items(
        self,
        page: int = 1,
        page_size: int = 10,
        keyword: str = "",
        enabled_only: bool = False,
    ) -> dict[str, Any]:
        items = self.items
        if enabled_only:
            items = [item for item in items if item["enabled"]]
        keyword = (keyword or "").strip().lower()
        if keyword:
            items = [
                item
                for item in items
                if keyword in item["content"].lower()
                or keyword in item["source"].lower()
                or keyword in str(item["id"])
            ]
        total = len(items)
        page_size = min(max(1, int(page_size)), 100)
        max_page = max(1, (total + page_size - 1) // page_size)
        page = min(max(1, int(page)), max_page)
        start = (page - 1) * page_size
        return {
            "items": [dict(item) for item in items[start : start + page_size]],
            "total": total,
            "page": page,
            "page_size": page_size,
            "max_page": max_page,
        }

    def stats(self) -> dict[str, Any]:
        enabled = [item for item in self.items if item["enabled"]]
        pushes = sum(item["push_count"] for item in self.items)
        top = sorted(self.items, key=lambda x: x["push_count"], reverse=True)[:5]
        history = self.state.get("history", [])
        return {
            "total": len(self.items),
            "enabled": len(enabled),
            "disabled": len(self.items) - len(enabled),
            "total_pushes": pushes,
            "avg_pushes": round(pushes / len(self.items), 2) if self.items else 0,
            "last_push_date": self.state.get("last_push_date") or "",
            "daily_trivia_id": self.state.get("daily_trivia_id"),
            "top": [
                {"id": item["id"], "push_count": item["push_count"]}
                for item in top
            ],
            "recent": history[-8:][::-1],
        }

    def peek(self) -> dict[str, Any] | None:
        """随机预览一条，不改变任何计数或状态。"""
        pool = [item for item in self.items if item["enabled"]]
        return dict(random.choice(pool)) if pool else None

    def today(self, day: date | None = None) -> dict[str, Any] | None:
        day = day or date.today()
        if self.state.get("last_push_date") != day.isoformat():
            return None
        item = self.get(self.state.get("daily_trivia_id"))
        return dict(item) if item else None

    # ------------------------------------------------------------------ 变更

    async def add(self, content: str, source: str = "") -> dict[str, Any]:
        content = str(content or "").strip()
        if len(content) < 5:
            raise ValueError("内容太短，请至少输入 5 个字符。")
        async with self._lock:
            new_id = max((item["id"] for item in self.items), default=0) + 1
            item = {
                "id": new_id,
                "content": content,
                "source": str(source or "").strip(),
                "push_count": 0,
                "enabled": True,
            }
            self.items.append(item)
            self._save_items_sync()
            return dict(item)

    async def update(
        self,
        item_id: int,
        content: str | None = None,
        source: str | None = None,
        enabled: bool | None = None,
    ) -> bool:
        async with self._lock:
            item = self.get(item_id)
            if item is None:
                return False
            if content is not None:
                content = str(content).strip()
                if len(content) < 5:
                    raise ValueError("内容太短，请至少输入 5 个字符。")
                item["content"] = content
            if source is not None:
                item["source"] = str(source).strip()
            if enabled is not None:
                item["enabled"] = bool(enabled)
            self._save_items_sync()
            return True

    async def delete(self, item_id: int) -> bool:
        async with self._lock:
            before = len(self.items)
            self.items = [item for item in self.items if item["id"] != item_id]
            if len(self.items) == before:
                return False
            self._save_items_sync()
            return True

    async def pick(self, avoid_repeat: bool = True) -> dict[str, Any] | None:
        """加权抽取一条：优先次数少、避免连续重复，所有抽取都计数。"""
        async with self._lock:
            pool = [item for item in self.items if item["enabled"]]
            if not pool:
                return None
            if avoid_repeat and len(pool) > 1:
                filtered = [
                    item for item in pool if item["id"] != self.state.get("last_random_id")
                ]
                if filtered:
                    pool = filtered
            ordered = sorted(pool, key=lambda x: (x["push_count"], x["id"]))
            candidate_size = max(1, len(ordered) // 3)
            chosen = random.choice(ordered[:candidate_size])
            chosen["push_count"] += 1
            self.state["last_random_id"] = chosen["id"]
            self._save_items_sync()
            self._save_state_sync()
            return dict(chosen)

    async def mark_daily(self, item_id: int, day: date | None = None) -> None:
        day = day or date.today()
        async with self._lock:
            self.state["last_push_date"] = day.isoformat()
            self.state["daily_trivia_id"] = item_id
            history = self.state.get("history", [])
            history.append(
                {
                    "date": day.isoformat(),
                    "id": item_id,
                    "time": datetime.now().isoformat(timespec="seconds"),
                }
            )
            self.state["history"] = history[-100:]
            self._save_state_sync()
