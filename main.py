import json
import os
import random
from datetime import datetime
from pathlib import Path

from astrbot.api.all import *
from astrbot.api.event import AstrMessageEvent
from astrbot.api.provider import ProviderRequest
from astrbot.api.message_components import *
from astrbot.core.platform.sources.astrbot_message_event import AstrBotMessageEvent

# 插件元数据
@register("astrbot_plugin_gal_trivia", "Care", "Galgame每日冷知识插件", "1.3.0")
class GalTriviaPlugin(Star):
    def __init__(self, context: Context):
        super().__init__(context)
        # 数据文件路径（与插件同目录）
        self.data_file = Path(__file__).parent / "gal_trivia_data.json"
        self.trivia_list = []      # 冷知识列表 [{id, content, source, push_count}]
        self.last_push_date = None # 记录上次推送日期（用于每日推送）
        self.daily_trivia_id = None # 今日推送的知识ID
        
        # 加载数据
        self._load_data()
        
        # 注册定时任务（每天早上8点推送）
        self._register_scheduled_job()

    def _load_data(self):
        """从JSON文件加载冷知识"""
        if not self.data_file.exists():
            # 如果文件不存在，创建一个空的（但建议预先放置）
            self.trivia_list = []
            self._save_data()
            self.logger.warning(f"冷知识数据文件不存在，已创建空文件：{self.data_file}")
        else:
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.trivia_list = data.get("trivia", [])
                self.logger.info(f"加载了 {len(self.trivia_list)} 条冷知识")
            except Exception as e:
                self.logger.error(f"加载冷知识数据失败: {e}")
                self.trivia_list = []

    def _save_data(self):
        """保存冷知识到JSON文件"""
        try:
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump({"trivia": self.trivia_list}, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            self.logger.error(f"保存冷知识数据失败: {e}")
            return False

    def _register_scheduled_job(self):
        """注册定时任务：每天早上8:00推送一条冷知识"""
        try:
            from apscheduler.schedulers.asyncio import AsyncIOScheduler
            scheduler = self.context.get("scheduler")
            if scheduler:
                scheduler.add_job(
                    self._daily_push,
                    'cron',
                    hour=8,
                    minute=0,
                    id='gal_trivia_daily_push',
                    replace_existing=True
                )
                self.logger.info("已注册每日冷知识推送任务（每天8:00）")
            else:
                self.logger.warning("无法获取调度器，每日推送功能未启用")
        except Exception as e:
            self.logger.error(f"注册定时任务失败: {e}")

    async def _daily_push(self):
        """定时推送的异步方法"""
        # 获取当前日期
        today = datetime.now().date()
        # 检查今天是否已经推送过（避免重复）
        if self.last_push_date == today:
            return
        
        # 随机选择一条冷知识（优先选择推送次数少的）
        if not self.trivia_list:
            return
        
        # 按push_count升序排序，取前30%作为候选，再随机选择（确保均衡）
        sorted_list = sorted(self.trivia_list, key=lambda x: x['push_count'])
        candidate_count = max(1, len(sorted_list) // 3)
        candidates = sorted_list[:candidate_count]
        chosen = random.choice(candidates)
        
        # 更新推送计数
        chosen['push_count'] += 1
        self._save_data()
        
        # 记录推送信息
        self.last_push_date = today
        self.daily_trivia_id = chosen['id']
        
        # 组装消息
        msg = f"📖 【Galgame每日冷知识】\n\n{chosen['content']}"
        if chosen.get('source'):
            msg += f"\n\n📚 出处：{chosen['source']}"
        msg += f"\n\n✨ 使用 /gal_trivia 获取更多冷知识"
        
        # 需要获取所有活跃群组并发送
        # 注意：AstrBot中获取所有群组可能需要通过context，这里简化：依赖调用者传入群组
        # 实际定时任务需要知道要推送到哪些群。建议在配置中指定群号，或通过context.broadcast
        # 为了简单，这里暂时只打印日志，实际可扩展为从数据库读取订阅群列表
        self.logger.info(f"今日冷知识推送: {chosen['content'][:50]}...")
        # 若要真正发送，需要调用broadcast方法，但需要获取所有message_event的上下文
        # 以下为示例，需根据你的AstrBot版本调整
        try:
            # 假设我们有一个全局的群组列表（需要在插件中维护订阅功能）
            # 这里跳过具体实现，因为需要额外的订阅管理
            # 用户可以在群内手动触发 /gal_trivia 代替定时推送
            pass
        except Exception as e:
            self.logger.error(f"推送失败: {e}")

    # 命令：随机获取一条冷知识
    @command("gal_trivia")
    async def get_random_trivia(self, event: AstrMessageEvent):
        """随机获取一条Galgame冷知识"""
        if not self.trivia_list:
            yield event.plain_result("❌ 冷知识库为空，请联系管理员添加数据。")
            return
        
        trivia = random.choice(self.trivia_list)
        msg = f"🎲 【Galgame冷知识】\n\n{trivia['content']}"
        if trivia.get('source'):
            msg += f"\n\n📚 出处：{trivia['source']}"
        msg += f"\n\n💡 使用 /gal_trivia 再拿一条"
        yield event.plain_result(msg)

    # 命令：查看今日已推送的冷知识
    @command("gal_trivia_today")
    async def get_today_trivia(self, event: AstrMessageEvent):
        """查看今日推送过的冷知识"""
        if self.daily_trivia_id is None:
            yield event.plain_result("📭 今天还没有推送过冷知识，试试 /gal_trivia 吧。")
            return
        
        trivia = next((t for t in self.trivia_list if t['id'] == self.daily_trivia_id), None)
        if not trivia:
            yield event.plain_result("⚠️ 找不到今日冷知识记录。")
            return
        
        msg = f"📅 【今日冷知识回顾】\n\n{trivia['content']}"
        if trivia.get('source'):
            msg += f"\n\n📚 出处：{trivia['source']}"
        yield event.plain_result(msg)

    # 管理员命令：添加冷知识
    @command("gal_trivia_add")
    async def add_trivia(self, event: AstrMessageEvent, content: str, source: str = None):
        """添加一条冷知识（需要管理员权限）\n用法：/gal_trivia_add 内容 [出处]"""
        # 简单的权限检查（可改为检查是否为群主/管理员）
        if not self._is_admin(event):
            yield event.plain_result("❌ 只有管理员才能添加冷知识。")
            return
        
        if not content or len(content) < 5:
            yield event.plain_result("❌ 内容太短，请提供完整的冷知识（至少5个字符）。")
            return
        
        # 生成新ID
        new_id = max([t['id'] for t in self.trivia_list]) + 1 if self.trivia_list else 1
        new_trivia = {
            "id": new_id,
            "content": content,
            "source": source or "",
            "push_count": 0
        }
        self.trivia_list.append(new_trivia)
        if self._save_data():
            yield event.plain_result(f"✅ 添加成功！新冷知识ID: {new_id}\n可使用 /gal_trivia 查看。")
        else:
            yield event.plain_result("❌ 保存失败，请检查文件权限。")

    # 管理员命令：删除冷知识
    @command("gal_trivia_del")
    async def delete_trivia(self, event: AstrMessageEvent, trivia_id: int):
        """删除指定ID的冷知识\n用法：/gal_trivia_del <ID>"""
        if not self._is_admin(event):
            yield event.plain_result("❌ 只有管理员才能删除冷知识。")
            return
        
        original_len = len(self.trivia_list)
        self.trivia_list = [t for t in self.trivia_list if t['id'] != trivia_id]
        if len(self.trivia_list) == original_len:
            yield event.plain_result(f"❌ 未找到ID为 {trivia_id} 的冷知识。")
            return
        
        if self._save_data():
            yield event.plain_result(f"🗑️ 已删除ID为 {trivia_id} 的冷知识。")
        else:
            yield event.plain_result("❌ 保存失败。")

    # 管理员命令：列出所有冷知识（分页）
    @command("gal_trivia_list")
    async def list_trivia(self, event: AstrMessageEvent, page: int = 1):
        """列出所有冷知识（分页，每页10条）\n用法：/gal_trivia_list [页码]"""
        if not self._is_admin(event):
            yield event.plain_result("❌ 只有管理员才能查看列表。")
            return
        
        per_page = 10
        total = len(self.trivia_list)
        if total == 0:
            yield event.plain_result("📭 冷知识库为空。")
            return
        
        max_page = (total + per_page - 1) // per_page
        if page < 1:
            page = 1
        if page > max_page:
            page = max_page
        
        start = (page - 1) * per_page
        end = start + per_page
        page_data = self.trivia_list[start:end]
        
        msg = f"📋 冷知识列表（第{page}/{max_page}页，共{total}条）\n\n"
        for t in page_data:
            msg += f"ID:{t['id']} | 推送:{t['push_count']}次\n{t['content'][:40]}...\n"
            if t.get('source'):
                msg += f"📚 {t['source']}\n"
            msg += "\n"
        msg += "💡 使用 /gal_trivia_del <ID> 删除"
        yield event.plain_result(msg)

    def _is_admin(self, event: AstrMessageEvent) -> bool:
        """简单判断是否为管理员（可自行扩展）"""
        # 这里假设发送者ID为特定管理员QQ号，或者检查群管理员角色
        # 简化：仅允许某个固定用户（例如插件作者自己）
        # 实际生产环境应使用AstrBot的权限系统或检查群管理员列表
        sender_id = event.get_sender_id()
        # 例如：只允许 QQ 12345678 和 87654321
        admin_ids = ["12345678", "87654321"]  # 请替换为实际管理员QQ号字符串
        if sender_id in admin_ids:
            return True
        
        # 还可以检查是否为群主/管理员（需要获取群成员信息，暂不实现）
        return False