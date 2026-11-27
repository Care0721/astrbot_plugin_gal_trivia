# Galgame 冷知识插件

AstrBot 插件。内置 437 条带出处的 Galgame / 视觉小说趣闻冷知识，支持 OneBot v11 与 QQ 官方机器人，提供 WebUI 管理面板、每日定时推送与消息模板。

- 版本：`v2.1.0`
- 要求：AstrBot `>=4.30.0,<5`
- 支持平台：`aiocqhttp`（NapCat / Lagrange / go-cqhttp）、`qq_official`、`qq_official_webhook`
- 协议：AGPL-3.0

## 功能

- 随机抽取、今日回顾、关键词搜索、知识库概览、命令帮助。
- 管理员通过命令或 WebUI 增删、编辑、启停知识条目。
- 每日定时主动推送到多个会话，会话用 `unified_msg_origin` 标识，跨平台通用。
- 4 个 WebUI 页面：数据概览、知识库管理、推送目标、插件设置。
- 消息模板：classic（带边框标题）与 compact（紧凑单行），纯文本，不依赖平台富媒体能力。
- 数据存在 `data/plugin_data/astrbot_plugin_gal_trivia/`，更新插件不会覆盖；首次启动自动从插件目录迁移旧数据。

## 安装

1. 把插件目录放到 AstrBot 的 `data/plugins/` 下：

   ```text
   data/plugins/astrbot_plugin_gal_trivia/
     main.py
     store.py
     templates.py
     metadata.yaml
     _conf_schema.json
     gal_trivia_data.json
     views/
   ```

2. 在 WebUI 插件页重载插件。元数据、命令与 Web API 会自动注册。

3. 打开插件详情页，进入「插件设置」填写管理员 ID；需要每日推送时开启「启用每日推送」并添加推送目标。

## 平台配置

### OneBot v11

- 使用 NapCat / Lagrange 等协议端，AstrBot 中添加 `aiocqhttp` 适配器。
- 群聊、私聊均可使用；主动推送走协议端的 `send_group_msg` / `send_private_msg`。
- `/gal_push_here` 会记录类似 `aiocqhttp:GroupMessage:123456` 的会话标识。

### QQ 官方机器人

- WebSocket 模式：AstrBot 中扫码创建 `QQ 官方机器人（WebSocket）`。
- Webhook 模式：扫码创建 `QQ 官方机器人（Webhook）`，配置 HTTPS 回调，并在开放平台勾选 `GROUP_MESSAGE_CREATE`。
- 群聊需在手机 QQ 的机器人设置中：
  - 开启「机器人主动在群聊内发言」；
  - 将「机器人可获取的群聊消息范围」设为「获取群内全部消息」。
- 目前只能把机器人添加到自己是群主的群。
- 本插件只发送纯文本，规避 QQ 官方对 At / Reply / 表情 / 合并转发等消息段的限制。

## 配置

| 配置项 | 默认值 | 说明 |
| --- | --- | --- |
| `admin_ids` | `["3524815759"]` | 管理员用户 ID 列表。AstrBot 自身的管理员权限也可用。 |
| `push_enabled` | `false` | 是否启用每日推送。 |
| `push_time` | `08:00` | 每日推送时间，24 小时制。 |
| `push_timezone` | `Asia/Shanghai` | IANA 时区名。 |
| `push_targets` | `[]` | 推送目标 UMO 列表，通常由命令或 WebUI 写入。 |
| `avoid_repeat` | `true` | 避免连续抽到同一条。 |
| `reply_style` | `classic` | `classic` 或 `compact`。 |

配置可通过 WebUI「插件设置」页修改，无需手改文件。

## 命令

旧命令名全部保留，同时提供短别名。命令前缀取决于 AstrBot 配置（`/` 或 `!`）。

| 命令 | 别名 | 说明 |
| --- | --- | --- |
| `/gal_trivia` | `/gal`、`/冷知识` | 随机一条冷知识 |
| `/gal_trivia_today` | `/gal_today` | 查看今日推送内容 |
| `/gal_trivia_search 关键词` | `/gal_search` | 搜索正文、出处或编号 |
| `/gal_trivia_stats` | `/gal_stats` | 知识库概览 |
| `/gal_trivia_help` | `/gal_help` | 命令帮助 |
| `/gal_trivia_add 内容 \| 出处` | `/gal_add` | 管理员添加，出处可省略 |
| `/gal_trivia_del 编号` | `/gal_del` | 管理员删除 |
| `/gal_trivia_list [页码]` | `/gal_list` | 管理员分页查看 |
| `/gal_trivia_push_here` | `/gal_push_here` | 管理员把当前会话加入推送目标 |
| `/gal_trivia_push_list` | `/gal_push_list` | 管理员查看推送目标 |
| `/gal_trivia_push_off 序号` | `/gal_push_off` | 管理员移除推送目标 |

示例：

```text
用户：/gal
机器人：
┏━━ Galgame 冷知识 ━━━━━━━━━━━━━
┃ 《eden*》是minori于2009年发售的全年龄恋爱冒险作品，以末日为背景，采用无选项的单线叙事。
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━

出处  百度百科·eden*
来源  https://baike.baidu.com/item/eden*/9227015
编号  #038  ·  已抽出 12 次

/gal 再来一条  ·  /gal today 查看今日
```

## WebUI

插件详情页提供 4 个视图：

| 页面 | 功能 |
| --- | --- |
| 数据概览 | 总量、启用数、累计抽出、推送目标数、推送计划、最近记录、高频条目、消息预览 |
| 知识库管理 | 搜索分页、新增、编辑弹窗、启停、删除 |
| 推送目标 | 添加/移除 UMO、平台识别、单目标测试发送 |
| 插件设置 | 管理员、推送开关、时间、时区、去重、消息样式 |

页面通过 `window.AstrBotPluginView` bridge 调用插件 Web API，接口路径为 `/astrbot_plugin_gal_trivia/*`。

## 数据

- 运行数据：`data/plugin_data/astrbot_plugin_gal_trivia/gal_trivia_data.json`
- 状态数据：`data/plugin_data/astrbot_plugin_gal_trivia/gal_trivia_state.json`
- 仓库内 `gal_trivia_data.json` 是 437 条种子数据，每条 `source` 都带具体 URL；编号保留原值并有缺口，新增条目从 #256 起。审计明细见 [FACT_CHECK.md](FACT_CHECK.md)。

写入采用临时文件 + `os.replace` 原子替换，并用 `asyncio.Lock` 串行化变更。

## 更新日志

见 [CHANGELOG.md](CHANGELOG.md)。AstrBot 插件详情页会直接读取该文件展示更新日志。

## 许可

AGPL-3.0，见 [LICENSE](LICENSE)。
