"""米游社体力查询 Tool 组件。

让 LLM 可以通过自然语言查询原神/星穹铁道/绝区零的当前体力状态。
可在配置中通过 feature.enable_tool 开关控制是否注册。
"""

from __future__ import annotations

from typing import Annotated

from src.app.plugin_system.base import BaseTool

_TOOL_DESCRIPTION = (
    "查询米哈游游戏（原神、星穹铁道、绝区零）的当前体力/树脂状态。"
    "支持指定游戏或查询全部。返回每个账号的体力值、上限和恢复时间。"
    "你可以用这个工具来回答用户关于体力查询之类的问题。"
)

# 游戏标识 → 中文显示名
_GAME_NAMES: dict[str, str] = {
    "genshin": "原神",
    "hkrpg": "星穹铁道",
    "zzz": "绝区零",
}


class MihoyoStalkerTool(BaseTool):
    """LLM 体力查询工具。

    通过自然语言调用，查询绑定的米游社账号体力数据。
    """

    tool_name: str = "query_stamina"
    tool_description: str = _TOOL_DESCRIPTION
    chatter_allow: list[str] = []  # 所有 Chatter 都可用

    @property
    def _service(self):
        """延迟获取服务实例。"""
        from src.app.plugin_system.api.service_api import get_service

        return get_service("mihoyo_stalker:service:mihoyo_stalker")

    async def execute(
        self,
        game: Annotated[
            str,
            "要查询的游戏：genshin（原神）、hkrpg（星穹铁道）、zzz（绝区零）。"
            "不填或为空则查询全部游戏。",
        ] = "",
    ) -> tuple[bool, str]:
        """执行体力查询。

        Args:
            game: 游戏标识过滤，空字符串表示全部

        Returns:
            (是否成功, 自然语言格式的体力状态)
        """
        service = self._service
        if service is None:
            return False, "体力监控服务当前不可用，请稍后再试。"

        try:
            notes_list = await service.fetch_all()
        except Exception as e:
            return False, f"拉取体力数据失败: {e}"

        # 按游戏过滤
        game_filter = game.strip().lower()
        if game_filter:
            notes_list = [n for n in notes_list if n.game == game_filter]

        if not notes_list:
            if game_filter:
                display = _GAME_NAMES.get(game_filter, game_filter)
                return True, f"当前没有绑定的 {display} 账号，或拉取数据失败。"
            return True, "当前没有绑定任何米哈游账号，或所有账号均拉取失败。"

        # 构建自然语言结果
        lines: list[str] = []
        for notes in notes_list:
            display_game = _GAME_NAMES.get(notes.game, notes.game)
            stamina_label = "树脂" if notes.game == "genshin" else "体力"

            line = (
                f"UID {notes.uid}（{display_game}）: "
                f"{notes.current_stamina}/{notes.max_stamina} {stamina_label}"
            )
            if notes.recovery_seconds > 0:
                line += f"，{notes.recovery_time_str}后回满"
            else:
                line += "，已满"
            lines.append(line)

        return True, "\n".join(lines)
