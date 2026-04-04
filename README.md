📖 Galgame 冷知识插件（GalTriviaPlugin）介绍与用法

一、插件简介

这是一个为 AstrBot 开发的 Galgame 主题冷知识插件。内置超过 250 条（55 条初始 + 200 条新增）关于日本美少女游戏、视觉小说以及国产 Galgame 的冷门有趣知识，涵盖游戏开发秘闻、声优趣事、角色设定、业界历史等。

核心功能：

· 随机获取一条冷知识，丰富群聊氛围。
· 每日自动推送（定时 8:00），可手动查看今日内容。
· 管理员可增删、列表管理知识库。
· 所有数据本地存储（JSON 文件），无需外部 API。

---

二、安装与配置

1. 将插件文件夹放入 AstrBot 的 addons 目录
      目录结构示例：
   ```
   addons/
   └── astrbot_plugin_gal_trivia/
       ├── gal_trivia.py          # 插件主文件
       └── gal_trivia_data.json   # 冷知识数据文件
   ```
2. 修改管理员 ID（可选）
      打开 gal_trivia.py，找到 _is_admin 方法中的 admin_ids 列表，将里面的示例 QQ 号替换为你自己的（字符串格式）：
   ```python
   admin_ids = ["12345678", "87654321"]   # 改成你的 QQ 号
   ```
3. 启用定时推送（可选）
      默认每天 8:00 自动推送，若需要推送到特定群，请修改 _daily_push 方法中的注释部分，填入目标群号并取消注释。
4. 重载或重启 AstrBot
      在仪表盘点击「重载插件」或使用 !reload 命令。

---

三、命令列表（群聊/私聊通用）

命令 说明 示例
/gal_trivia 随机获取一条冷知识 /gal_trivia
/gal_trivia_today 查看今日已推送的冷知识 /gal_trivia_today
/gal_trivia_add 内容 [出处] 管理员：添加新冷知识 /gal_trivia_add 《CLANNAD》中... 麻枝准访谈
/gal_trivia_del <ID> 管理员：删除指定 ID 的冷知识 /gal_trivia_del 56
/gal_trivia_list [页码] 管理员：分页查看所有冷知识 /gal_trivia_list 2

注意：命令前导符 / 可能因 AstrBot 配置不同而改变（如使用 !），请以实际设置为准。

---

四、使用示例

普通用户：

```
用户：/gal_trivia
机器人：🎲 【Galgame冷知识】
        《CLANNAD》中古河渚的台词“だんご大家族”是声优中原麻衣在录音时即兴哼唱的旋律...
        📚 出处：KEY社访谈录
        💡 使用 /gal_trivia 再拿一条
```

管理员添加知识：

```
管理员：/gal_trivia_add 《缘之空》的春日野穹原设是傲娇，因画师初稿太文静才改成了无口。 画师推特
机器人：✅ 添加成功！新冷知识ID: 256
```

查看今日推送：

```
用户：/gal_trivia_today
机器人：📅 【今日冷知识回顾】
        《白色相簿2》冬马和纱的钢琴曲《届かない恋》实际演奏难度是业余8级...
```

---

五、数据文件说明

· 位置：插件目录下的 gal_trivia_data.json
· 格式：
  ```json
  {
    "trivia": [
      {
        "id": 56,
        "content": "冷知识正文",
        "source": "出处",
        "push_count": 0
      }
    ]
  }
  ```
· 手动维护：可以直接编辑 JSON 文件批量增删，注意保持 id 唯一且连续。

---

六、常见问题

Q：为什么我发送 /gal_trivia 没有反应？
A：请检查命令前缀是否正确（如 !gal_trivia），或插件是否已成功加载（仪表盘插件页面显示“已启用”）。

Q：管理员命令提示“只有管理员才能操作”
A：请修改 gal_trivia.py 中 _is_admin 方法里的 admin_ids 列表，填入你的 QQ 号（字符串形式）。

Q：如何让机器人每天自动推送到指定群？
A：编辑 gal_trivia.py，找到 _daily_push 方法中注释的部分：

```python
# await self.context.send_message("123456789", MessageChain([Plain(msg)]))
```

取消注释并将 "123456789" 换成你的群号。

Q：想重置推送计数，让冷知识均匀出现？
A：编辑 JSON 文件，将所有 push_count 改为 0 即可。

---
