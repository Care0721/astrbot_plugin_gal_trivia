# 更新日志

本文件由 AstrBot 插件详情页直接读取并展示，保持 UTF-8 编码。

## v2.0.0 — 2026-11-27

全面升级，适配 OneBot v11 与 QQ 官方机器人。

### 新增

- 新增 WebUI 管理面板，包含「数据概览」「知识库管理」「推送目标」「插件设置」四个页面。
- 新增 12 个插件 Web API，页面通过 `window.AstrBotPluginView` bridge 调用。
- 新增配置文件 `_conf_schema.json`：管理员、推送开关/时间/时区、推送目标、去重开关、消息样式均可在 WebUI 修改。
- 新增 `CHANGELOG.md`，AstrBot 插件详情页可直接展示。
- 新增关键词搜索 `/gal_search`、知识库概览 `/gal_stats`、命令帮助 `/gal_help`。
- 新增推送目标管理：`/gal_push_here`、`/gal_push_list`、`/gal_push_off`，以 `unified_msg_origin` 跨平台标识会话。
- 新增 classic / compact 两套纯文本消息模板。
- 新增条目启停开关，可在 WebUI 中临时停用某条知识。
- 新增中英文 i18n 资源。

### 修复

- 修复 `self.context.get("scheduler")` 调用不存在的 `Context.get()` 导致每日推送从未启用的问题。
- 修复每日推送代码被注释、只写日志不实际发消息的问题。
- 修复把裸群号当作 `send_message` 会话标识导致推送失败的问题，改用 UMO。
- 修复管理员 QQ 号硬编码在源码中的问题。
- 修复数据文件写在插件目录、插件更新时被覆盖的问题，迁移到 `data/plugin_data/`。
- 修复 README 中所述文件名 `gal_trivia.py` 与实际 `main.py` 不一致的问题。
- 恢复历史提交中丢失的初始 55 条数据，知识库由 200 条恢复为 255 条（编号 1–255）。
- 修复随机抽取不更新 `push_count`、重启后今日回顾失效的问题。

### 变更

- 移除已废弃的 `@register(...)` 装饰器，改用 `metadata.yaml`。
- `@command` 统一为 `@filter.command`，旧命令名全部保留为别名。
- 数据写入改为 `asyncio.Lock` + 临时文件 + `os.replace` 原子替换。
- 抽取策略改为「优先低推送次数 + 避免连续重复」，所有抽取均计数。
- 消息中的 emoji 改为纯文本排版符号，避免跨平台兼容问题。
- 定时任务优先使用 `cron_manager.add_basic_job`，低版本自动回退到内置 asyncio 计时器。
- 插件卸载/重载时清理定时任务，避免重复推送。
- 最低 AstrBot 版本提升至 `>=4.30.0,<5`（WebUI 视图与 Web API 所需）。

## v1.3.0 — 2026-04-04

- 新增 200 条冷知识，README 宣称总量 250+（实际数据文件仅保留编号 56–255）。
- 新增每日 8:00 定时推送代码，但目标发送逻辑未实现。
- 新增管理员增删与分页查看命令。

## v1.0.0 — 2026-04-04

- 初始版本：55 条冷知识、随机抽取、今日回顾。
