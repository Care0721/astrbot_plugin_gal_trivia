"""统一的消息文案模板。纯文本，不依赖平台富媒体能力。"""

from __future__ import annotations

import re
from typing import Any

LINE = "━━━━━━━━━━━━━━━━━━━━━━━━━━━━"


def _source(item: dict[str, Any]) -> str:
    return str(item.get("source") or "未标注")


def _source_parts(item: dict[str, Any]) -> tuple[str, str]:
    """把「标签 · URL」拆成两行，消息里出处清晰但不挤。"""
    text = _source(item)
    matched = re.search(r"\s·\s(https?://\S+)", text)
    if matched:
        return text[: matched.start()].strip() or "出处", matched.group(1)
    return text, ""


def _source_lines(item: dict[str, Any]) -> str:
    label, url = _source_parts(item)
    return f"出处  {label}" + (f"\n来源  {url}" if url else "")


def render_trivia(item: dict[str, Any], style: str = "classic", title: str = "Galgame 冷知识") -> str:
    content = str(item.get("content") or "").strip()
    item_id = int(item.get("id", 0))
    count = int(item.get("push_count", 0) or 0)
    source_lines = _source_lines(item)
    if style == "compact":
        return (
            f"[{title} #{item_id:03d}]\n"
            f"{content}\n"
            f"{source_lines}\n"
            f"已抽出 {count} 次  ·  /gal 再来一条"
        )
    return (
        f"┏━━ {title} ━━━━━━━━━━━━━\n"
        f"┃ {content}\n"
        f"┗{LINE}\n"
        f"\n"
        f"{source_lines}\n"
        f"编号  #{item_id:03d}  ·  已抽出 {count} 次\n"
        f"\n"
        f"/gal 再来一条  ·  /gal today 查看今日"
    )


def daily_push(item: dict[str, Any], style: str = "classic") -> str:
    body = render_trivia(item, style=style, title="今日 Galgame 冷知识")
    return f"{body}\n\n每日 08:00 自动送达"


def today_recall(item: dict[str, Any], style: str = "classic") -> str:
    return render_trivia(item, style=style, title="今日冷知识回顾")


def added(item: dict[str, Any]) -> str:
    return (
        f"┏━━ 添加成功 ━━━━━━━━━━━━━\n"
        f"┃ 编号  #{int(item.get('id', 0)):03d}\n"
        f"┃ 出处  {_source_parts(item)[0]}\n"
        f"┗{LINE}\n"
        f"\n{str(item.get('content') or '')}\n\n/gal 查看效果"
    )


def updated(item: dict[str, Any]) -> str:
    return f"已更新 #{int(item.get('id', 0)):03d}\n{str(item.get('content') or '')}"


def deleted(item_id: int) -> str:
    return f"已删除 #{item_id:03d}，知识库已保存。"


def not_found(item_id: int | None = None) -> str:
    if item_id is None:
        return "没有找到匹配的冷知识。"
    return f"没有找到编号 #{item_id:03d}。"


def denied() -> str:
    return "该操作需要管理员权限。请让管理员在插件配置中添加你的用户 ID。"


def empty() -> str:
    return "冷知识库为空。请先添加内容，或检查数据文件是否损坏。"


def error_message(message: str) -> str:
    return f"操作失败：{message}"


def list_page(result: dict[str, Any]) -> str:
    lines = [
        f"┏━━ 冷知识列表 ━━━━━━━━━━━━━",
        f"┃ 第 {result['page']}/{result['max_page']} 页  ·  共 {result['total']} 条",
        f"┗{LINE}",
        "",
    ]
    for item in result["items"]:
        flag = "" if item.get("enabled", True) else " [已停用]"
        lines.append(f"#{int(item['id']):03d}{flag}  {str(item['content'])[:34]}")
        if item.get("source"):
            lines.append(f"      出处 {item['source']}")
    lines.append("")
    lines.append("/gal list <页码> 翻页  ·  /gal del <编号> 删除")
    return "\n".join(lines)


def search(result: dict[str, Any], keyword: str) -> str:
    if not result["items"]:
        return f"没有找到与“{keyword}”相关的冷知识。"
    lines = [f"┏━━ 搜索结果 ━━━━━━━━━━━━━", f"┃ 关键词  {keyword}  ·  {result['total']} 条", f"┗{LINE}", ""]
    for item in result["items"][:8]:
        lines.append(f"#{int(item['id']):03d}  {str(item['content'])[:40]}")
    if result["total"] > 8:
        lines.append(f"...另有 {result['total'] - 8} 条，请用 WebUI 查看")
    return "\n".join(lines)


def stats(data: dict[str, Any]) -> str:
    return (
        f"┏━━ 知识库概览 ━━━━━━━━━━━━━\n"
        f"┃ 总数    {data['total']}\n"
        f"┃ 启用    {data['enabled']}\n"
        f"┃ 累计抽出  {data['total_pushes']}\n"
        f"┃ 上次推送  {data['last_push_date'] or '尚未推送'}\n"
        f"┗{LINE}\n"
        f"\n/gal help 查看全部命令"
    )


def help_text() -> str:
    return (
        "┏━━ Galgame 冷知识 ━━━━━━━━━━━\n"
        "┃ /gal              随机一条\n"
        "┃ /gal today        今日回顾\n"
        "┃ /gal search <词>  搜索\n"
        "┃ /gal stats        知识库概览\n"
        "┃ /gal help         帮助\n"
        "┃ /gal add <内容> | <出处>\n"
        "┃ /gal del <编号>   删除\n"
        "┃ /gal list [页码]  列表\n"
        "┃ /gal_push_here    添加推送目标\n"
        "┃ /gal_push_list    推送目标列表\n"
        "┗" + LINE + "\n"
        "\n管理命令需要管理员权限。"
    )


def target_added(umo: str, platform: str) -> str:
    return (
        f"┏━━ 推送目标已添加 ━━━━━━━━━\n"
        f"┃ 平台  {platform}\n"
        f"┃ 会话  {umo[:48]}\n"
        f"┗{LINE}\n"
        f"\n每日推送将发送到此会话。"
    )


def target_removed(umo: str) -> str:
    return f"已移除推送目标：{umo[:48]}"


def target_list(targets: list[str]) -> str:
    if not targets:
        return "尚无推送目标。管理员发送 /gal push here 即可添加当前会话。"
    lines = ["┏━━ 推送目标 ━━━━━━━━━━━━━", f"┃ 共 {len(targets)} 个", f"┗{LINE}", ""]
    for index, umo in enumerate(targets, 1):
        lines.append(f"{index}. {umo[:64]}")
    lines.append("")
    lines.append("/gal push off <序号> 移除")
    return "\n".join(lines)
