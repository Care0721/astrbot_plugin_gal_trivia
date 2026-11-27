"""Galgame 冷知识插件 v2.1.0

一套代码同时适配 OneBot v11 (aiocqhttp) 与 QQ 官方机器人
(WebSocket / Webhook)。平台差异统一收敛到 AstrBot 的
unified_msg_origin，业务层只处理纯文本与配置。
"""

from __future__ import annotations

import asyncio
import re
from datetime import date, datetime, time as dt_time, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, MessageChain, filter
from astrbot.api.star import Context, Star, StarTools

from . import templates as T
from .store import TriviaStore

PLUGIN_NAME = "astrbot_plugin_gal_trivia"
PLUGIN_VERSION = "v2.1.0"


class GalTriviaPlugin(Star):
    """Galgame 冷知识插件主类。"""

    def __init__(self, context: Context, config: dict | None = None) -> None:
        super().__init__(context, config)
        self.config = config or {}

        try:
            data_dir = StarTools.get_data_dir(PLUGIN_NAME)
        except Exception:  # 低版本兼容
            data_dir = Path(__file__).parent / "data"
        legacy_file = Path(__file__).parent / "gal_trivia_data.json"
        self.store = TriviaStore(data_dir, legacy_file=legacy_file)

        self._json_response: Any = None
        self._error_response: Any = None
        self._request: Any = None
        self._cron_job: Any = None
        self._fallback_task: asyncio.Task | None = None
        self._registered_api_count = 0

    # ------------------------------------------------------------ 生命周期

    async def initialize(self) -> None:
        """插件启用时调用：注册 Web API 与定时任务。"""
        self._register_web_apis()
        await self._start_scheduler()

    async def terminate(self) -> None:
        """插件停用或重载时调用：清理任务，避免重复推送。"""
        if self._fallback_task and not self._fallback_task.done():
            self._fallback_task.cancel()
            try:
                await self._fallback_task
            except asyncio.CancelledError:
                pass
        self._fallback_task = None

        if self._cron_job is not None:
            try:
                manager = getattr(self.context, "cron_manager", None)
                if manager and hasattr(manager, "delete_job"):
                    await manager.delete_job(self._cron_job.job_id)
            except Exception as exc:
                logger.warning(f"gal_trivia 清理定时任务失败: {exc}")
        self._cron_job = None

    # ------------------------------------------------------------ 配置工具

    def _cfg(self, key: str, default: Any = None) -> Any:
        try:
            return self.config.get(key, default)
        except Exception:
            return default

    def _cfg_list(self, key: str) -> list[str]:
        value = self._cfg(key, [])
        if isinstance(value, str):
            return [part.strip() for part in value.replace("，", ",").split(",") if part.strip()]
        if isinstance(value, (list, tuple, set)):
            return [str(part).strip() for part in value if str(part).strip()]
        return []

    def _style(self) -> str:
        return "compact" if self._cfg("reply_style", "classic") == "compact" else "classic"

    def _tz(self) -> Any:
        name = str(self._cfg("push_timezone", "Asia/Shanghai") or "Asia/Shanghai")
        try:
            return ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError, OSError):
            pass
        if name == "Asia/Shanghai":
            return timezone(timedelta(hours=8), "Asia/Shanghai")
        if name == "Asia/Tokyo":
            return timezone(timedelta(hours=9), "Asia/Tokyo")
        if name == "UTC":
            return timezone.utc
        return datetime.now().astimezone().tzinfo or timezone.utc

    def _today(self) -> date:
        return datetime.now(self._tz()).date()

    def _hour_minute(self) -> tuple[int, int]:
        raw = str(self._cfg("push_time", "08:00") or "08:00").strip()
        matched = re.fullmatch(r"(\d{1,2}):(\d{2})", raw)
        if not matched:
            return 8, 0
        hour, minute = int(matched.group(1)), int(matched.group(2))
        if hour > 23 or minute > 59:
            return 8, 0
        return hour, minute

    def _cron_expression(self) -> str:
        hour, minute = self._hour_minute()
        return f"{minute} {hour} * * *"

    def _targets(self) -> list[str]:
        result: list[str] = []
        for target in self._cfg_list("push_targets"):
            if target not in result:
                result.append(target)
        return result

    def _set_targets(self, targets: list[str]) -> None:
        self.config["push_targets"] = list(dict.fromkeys(targets))
        self._save_config_safely()

    def _save_config_safely(self) -> bool:
        save = getattr(self.config, "save_config", None)
        if not callable(save):
            return False
        try:
            save()
            return True
        except Exception as exc:
            logger.warning(f"gal_trivia 保存配置失败: {exc}")
            return False

    def _is_admin(self, event: AstrMessageEvent) -> bool:
        try:
            if event.is_admin():
                return True
        except Exception:
            pass
        try:
            sender = str(event.get_sender_id() or "")
        except Exception:
            sender = ""
        admins = {str(item).strip() for item in self._cfg_list("admin_ids")}
        return bool(sender and sender in admins)

    @staticmethod
    def _args(event: AstrMessageEvent) -> str:
        text = str(getattr(event, "message_str", "") or "").strip()
        parts = text.split(maxsplit=1)
        return parts[1].strip() if len(parts) > 1 else ""

    @staticmethod
    def _platform_of(umo: str) -> str:
        text = str(umo or "")
        if "qq_official_webhook" in text:
            return "QQ 官方 Webhook"
        if "qq_official" in text:
            return "QQ 官方机器人"
        if "aiocqhttp" in text or "OneBot" in text:
            return "OneBot v11"
        if ":" in text:
            return text.split(":", 1)[0]
        return "未知平台"

    def _stop(self, event: AstrMessageEvent) -> None:
        try:
            event.stop_event()
        except Exception:
            pass

    # ------------------------------------------------------------ 定时任务

    async def _start_scheduler(self) -> None:
        manager = getattr(self.context, "cron_manager", None)
        if manager is not None and hasattr(manager, "add_basic_job"):
            try:
                self._cron_job = await manager.add_basic_job(
                    name="gal_trivia_daily_push",
                    cron_expression=self._cron_expression(),
                    handler=self._scheduled_push,
                    description="Galgame 每日冷知识推送",
                    timezone=str(self._cfg("push_timezone", "Asia/Shanghai")),
                    persistent=False,
                )
                logger.info("gal_trivia 已注册每日定时任务")
                return
            except Exception as exc:
                logger.warning(f"gal_trivia 定时任务注册失败，改用内置计时器: {exc}")
        self._fallback_task = asyncio.create_task(self._fallback_loop())

    def _next_run_datetime(self) -> datetime:
        tz = self._tz()
        now = datetime.now(tz)
        hour, minute = self._hour_minute()
        candidate = datetime.combine(now.date(), dt_time(hour, minute), tzinfo=tz)
        if candidate <= now:
            candidate += timedelta(days=1)
        return candidate

    async def _fallback_loop(self) -> None:
        while True:
            delay = max(60, (self._next_run_datetime() - datetime.now(self._tz())).total_seconds())
            await asyncio.sleep(delay)
            try:
                await self._scheduled_push()
            except Exception as exc:
                logger.warning(f"gal_trivia 定时推送异常: {exc}")

    async def _scheduled_push(self) -> None:
        """每日推送入口。可被 cron manager 或内置计时器调用。"""
        if not bool(self._cfg("push_enabled", False)):
            return
        today = self._today()
        if self.store.state.get("last_push_date") == today.isoformat():
            return
        item = await self.store.pick(avoid_repeat=bool(self._cfg("avoid_repeat", True)))
        if item is None:
            logger.warning("gal_trivia 每日推送跳过：知识库为空")
            return
        await self.store.mark_daily(item["id"], today)
        text = T.daily_push(item, style=self._style())

        targets = self._targets()
        if not targets:
            logger.info("gal_trivia 今日内容已生成，但未配置推送目标")
            return
        sent = 0
        for umo in targets:
            try:
                result = await self.context.send_message(umo, MessageChain().message(text))
                if result is not False:
                    sent += 1
            except Exception as exc:
                logger.warning(f"gal_trivia 推送到 {umo[:40]} 失败: {exc}")
        logger.info(f"gal_trivia 每日推送完成：{sent}/{len(targets)} 个目标")

    # ------------------------------------------------------------ 普通命令

    @filter.command("gal_trivia", alias={"gal", "galrandom", "冷知识"})
    async def get_random_trivia(self, event: AstrMessageEvent):
        """随机获取一条 Galgame 冷知识"""
        self._stop(event)
        item = await self.store.pick(avoid_repeat=bool(self._cfg("avoid_repeat", True)))
        if item is None:
            yield event.plain_result(T.empty())
            return
        yield event.plain_result(T.render_trivia(item, style=self._style()))

    @filter.command("gal_trivia_today", alias={"gal_today", "今日冷知识"})
    async def get_today_trivia(self, event: AstrMessageEvent):
        """查看今日推送过的冷知识"""
        self._stop(event)
        item = self.store.today(self._today())
        if item is None:
            yield event.plain_result("今日还没有推送记录。发送 /gal 先拿一条吧。")
            return
        yield event.plain_result(T.today_recall(item, style=self._style()))

    @filter.command("gal_trivia_search", alias={"gal_search"})
    async def search_trivia(self, event: AstrMessageEvent):
        """搜索冷知识：/gal_search 关键词"""
        self._stop(event)
        keyword = self._args(event)
        if not keyword:
            yield event.plain_result("用法：/gal_search 关键词")
            return
        result = self.store.list_items(keyword=keyword, page_size=8)
        yield event.plain_result(T.search(result, keyword))

    @filter.command("gal_trivia_stats", alias={"gal_stats"})
    async def trivia_stats(self, event: AstrMessageEvent):
        """查看知识库概览"""
        self._stop(event)
        yield event.plain_result(T.stats(self.store.stats()))

    @filter.command("gal_trivia_help", alias={"gal_help", "gal帮助"})
    async def trivia_help(self, event: AstrMessageEvent):
        """查看命令帮助"""
        self._stop(event)
        yield event.plain_result(T.help_text())

    # ------------------------------------------------------------ 管理命令

    @filter.command("gal_trivia_add", alias={"gal_add"})
    async def add_trivia(self, event: AstrMessageEvent):
        """添加冷知识：/gal_add 内容 | 出处"""
        self._stop(event)
        if not self._is_admin(event):
            yield event.plain_result(T.denied())
            return
        raw = self._args(event)
        if not raw:
            yield event.plain_result("用法：/gal_add 内容 | 出处")
            return
        if "|" in raw:
            content, source = (part.strip() for part in raw.split("|", 1))
        else:
            content, source = raw, ""
        try:
            item = await self.store.add(content, source)
        except ValueError as exc:
            yield event.plain_result(T.error_message(str(exc)))
            return
        yield event.plain_result(T.added(item))

    @filter.command("gal_trivia_del", alias={"gal_del"})
    async def delete_trivia(self, event: AstrMessageEvent):
        """删除冷知识：/gal_del 编号"""
        self._stop(event)
        if not self._is_admin(event):
            yield event.plain_result(T.denied())
            return
        raw = self._args(event)
        try:
            item_id = int(raw.split()[0])
        except (ValueError, IndexError):
            yield event.plain_result("用法：/gal_del 编号")
            return
        if await self.store.delete(item_id):
            yield event.plain_result(T.deleted(item_id))
        else:
            yield event.plain_result(T.not_found(item_id))

    @filter.command("gal_trivia_list", alias={"gal_list"})
    async def list_trivia(self, event: AstrMessageEvent):
        """分页查看冷知识：/gal_list [页码]"""
        self._stop(event)
        if not self._is_admin(event):
            yield event.plain_result(T.denied())
            return
        raw = self._args(event)
        try:
            page = int(raw.split()[0]) if raw else 1
        except ValueError:
            page = 1
        result = self.store.list_items(page=page, page_size=10)
        if result["total"] == 0:
            yield event.plain_result(T.empty())
            return
        yield event.plain_result(T.list_page(result))

    @filter.command("gal_trivia_push_here", alias={"gal_push_here"})
    async def push_here(self, event: AstrMessageEvent):
        """把当前会话加入每日推送目标"""
        self._stop(event)
        if not self._is_admin(event):
            yield event.plain_result(T.denied())
            return
        umo = str(getattr(event, "unified_msg_origin", "") or "")
        if not umo:
            yield event.plain_result("当前事件没有可用的会话标识，无法添加推送目标。")
            return
        targets = self._targets()
        if umo in targets:
            yield event.plain_result("当前会话已经是推送目标。")
            return
        targets.append(umo)
        self._set_targets(targets)
        yield event.plain_result(T.target_added(umo, self._platform_of(umo)))

    @filter.command("gal_trivia_push_list", alias={"gal_push_list"})
    async def push_list(self, event: AstrMessageEvent):
        """查看每日推送目标"""
        self._stop(event)
        if not self._is_admin(event):
            yield event.plain_result(T.denied())
            return
        yield event.plain_result(T.target_list(self._targets()))

    @filter.command("gal_trivia_push_off", alias={"gal_push_off"})
    async def push_off(self, event: AstrMessageEvent):
        """移除推送目标：/gal_push_off 序号"""
        self._stop(event)
        if not self._is_admin(event):
            yield event.plain_result(T.denied())
            return
        targets = self._targets()
        raw = self._args(event)
        try:
            index = int(raw.split()[0]) - 1
        except (ValueError, IndexError):
            yield event.plain_result("用法：/gal_push_off 序号")
            return
        if index < 0 or index >= len(targets):
            yield event.plain_result("序号超出范围。发送 /gal_push_list 查看目标。")
            return
        removed = targets.pop(index)
        self._set_targets(targets)
        yield event.plain_result(T.target_removed(removed))

    # ------------------------------------------------------------ Web API

    def _register_web_apis(self) -> None:
        register = getattr(self.context, "register_web_api", None)
        if not callable(register):
            logger.warning("当前 AstrBot 版本不支持插件 Web API，WebUI 功能不可用")
            return
        try:
            from astrbot.api.web import error_response, json_response, request
        except ImportError:
            logger.warning("astrbot.api.web 不可用，WebUI 功能已跳过")
            return

        self._json_response = json_response
        self._error_response = error_response
        self._request = request

        routes = [
            ("stats", self.web_stats, ["GET"], "GalTrivia 概览统计"),
            ("preview", self.web_preview, ["GET"], "GalTrivia 消息预览"),
            ("items", self.web_items, ["GET"], "GalTrivia 知识列表"),
            ("items/add", self.web_item_add, ["POST"], "GalTrivia 新增知识"),
            ("items/update", self.web_item_update, ["POST"], "GalTrivia 编辑知识"),
            ("items/delete", self.web_item_delete, ["POST"], "GalTrivia 删除知识"),
            ("targets", self.web_targets, ["GET"], "GalTrivia 推送目标"),
            ("targets/add", self.web_target_add, ["POST"], "GalTrivia 添加推送目标"),
            ("targets/remove", self.web_target_remove, ["POST"], "GalTrivia 移除推送目标"),
            ("targets/test", self.web_target_test, ["POST"], "GalTrivia 测试推送"),
            ("settings", self.web_settings, ["GET"], "GalTrivia 设置"),
            ("settings/save", self.web_settings_save, ["POST"], "GalTrivia 保存设置"),
        ]
        for route, handler, methods, desc in routes:
            try:
                register(f"/{PLUGIN_NAME}/{route}", handler, methods, desc)
                self._registered_api_count += 1
            except Exception as exc:
                logger.warning(f"gal_trivia 注册 Web API {route} 失败: {exc}")
        logger.info(f"gal_trivia 已注册 {self._registered_api_count} 个 Web API")

    def _json(self, payload: Any):
        return self._json_response(payload)

    def _error(self, message: str, status_code: int = 400):
        return self._error_response(message, status_code=status_code)

    async def _payload(self) -> dict[str, Any]:
        if self._request is None:
            return {}
        try:
            data = await self._request.json(default={})
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    async def web_stats(self):
        data = self.store.stats()
        data.update(
            {
                "version": PLUGIN_VERSION,
                "push_enabled": bool(self._cfg("push_enabled", False)),
                "push_time": str(self._cfg("push_time", "08:00")),
                "timezone": str(self._cfg("push_timezone", "Asia/Shanghai")),
                "targets": len(self._targets()),
                "web_apis": self._registered_api_count,
            }
        )
        return self._json(data)

    async def web_preview(self):
        query = self._request.query if self._request is not None else None
        style = query.get("style") if query else None
        if style not in {"classic", "compact"}:
            style = self._style()
        item = self.store.peek()
        if item is None:
            return self._json({"text": T.empty()})
        return self._json({"text": T.render_trivia(item, style=style)})

    async def web_items(self):
        query = self._request.query if self._request is not None else None
        page = query.get("page", 1, type=int) if query else 1
        page_size = query.get("page_size", 10, type=int) if query else 10
        keyword = query.get("q", "") if query else ""
        return self._json(self.store.list_items(page=page, page_size=page_size, keyword=keyword))

    async def web_item_add(self):
        payload = await self._payload()
        try:
            item = await self.store.add(payload.get("content", ""), payload.get("source", ""))
        except ValueError as exc:
            return self._error(str(exc))
        return self._json({"ok": True, "item": item})

    async def web_item_update(self):
        payload = await self._payload()
        try:
            item_id = int(payload.get("id"))
        except (TypeError, ValueError):
            return self._error("编号无效")
        changes: dict[str, Any] = {}
        if "content" in payload:
            changes["content"] = payload.get("content")
        if "source" in payload:
            changes["source"] = payload.get("source")
        if "enabled" in payload:
            changes["enabled"] = bool(payload.get("enabled"))
        try:
            updated = await self.store.update(item_id, **changes)
        except ValueError as exc:
            return self._error(str(exc))
        if not updated:
            return self._error("编号不存在", status_code=404)
        return self._json({"ok": True, "item": self.store.get(item_id)})

    async def web_item_delete(self):
        payload = await self._payload()
        try:
            item_id = int(payload.get("id"))
        except (TypeError, ValueError):
            return self._error("编号无效")
        if not await self.store.delete(item_id):
            return self._error("编号不存在", status_code=404)
        return self._json({"ok": True})

    async def web_targets(self):
        targets = self._targets()
        return self._json(
            {
                "targets": [
                    {"umo": umo, "platform": self._platform_of(umo)} for umo in targets
                ]
            }
        )

    async def web_target_add(self):
        payload = await self._payload()
        umo = str(payload.get("umo", "") or "").strip()
        if not umo:
            return self._error("会话标识不能为空")
        targets = self._targets()
        if umo in targets:
            return self._json({"ok": True, "duplicate": True})
        targets.append(umo)
        self._set_targets(targets)
        return self._json({"ok": True, "platform": self._platform_of(umo)})

    async def web_target_remove(self):
        payload = await self._payload()
        umo = str(payload.get("umo", "") or "").strip()
        targets = self._targets()
        if umo not in targets:
            return self._error("目标不存在", status_code=404)
        targets.remove(umo)
        self._set_targets(targets)
        return self._json({"ok": True})

    async def web_target_test(self):
        payload = await self._payload()
        umo = str(payload.get("umo", "") or "").strip() or (self._targets() or [""])[0]
        if not umo:
            return self._error("请先添加推送目标")
        item = self.store.peek()
        if item is None:
            return self._error("知识库为空")
        try:
            result = await self.context.send_message(
                umo, MessageChain().message(T.render_trivia(item, style=self._style()))
            )
        except Exception as exc:
            return self._error(f"发送失败：{exc}")
        return self._json({"ok": result is not False, "id": item["id"]})

    async def web_settings(self):
        return self._json(
            {
                "admin_ids": self._cfg_list("admin_ids"),
                "push_enabled": bool(self._cfg("push_enabled", False)),
                "push_time": str(self._cfg("push_time", "08:00")),
                "push_timezone": str(self._cfg("push_timezone", "Asia/Shanghai")),
                "avoid_repeat": bool(self._cfg("avoid_repeat", True)),
                "reply_style": str(self._cfg("reply_style", "classic")),
                "can_save": callable(getattr(self.config, "save_config", None)),
            }
        )

    async def web_settings_save(self):
        payload = await self._payload()
        allowed = {"push_enabled", "push_time", "push_timezone", "avoid_repeat", "reply_style"}
        if "admin_ids" in payload:
            admins = payload.get("admin_ids", [])
            if isinstance(admins, str):
                self.config["admin_ids"] = [
                    item.strip() for item in admins.replace("，", ",").split(",") if item.strip()
                ]
            elif isinstance(admins, list):
                self.config["admin_ids"] = [str(item).strip() for item in admins if str(item).strip()]
        for key in allowed:
            if key in payload:
                self.config[key] = payload[key]
        if not self._save_config_safely():
            return self._error("配置保存失败，请检查 data/config 目录权限")
        return self._json({"ok": True})
