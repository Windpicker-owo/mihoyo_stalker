"""游戏便笺数据模型与抽象基类。

定义统一的 GameNotes dataclass 和 BaseGameNotesFetcher 抽象，
各游戏实现只需关注 API 差异。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from plugins.mihoyo_stalker.api.client import MihoyoClient


@dataclass
class GameNotes:
    """游戏便笺统一数据模型。

    各游戏实现将 dailyNote 原始 JSON 解析为此结构，
    屏蔽游戏间字段名差异。
    """

    uid: str
    """游戏 UID"""
    game: str
    """游戏标识：genshin | hkrpg | zzz"""
    current_stamina: int
    """当前体力/树脂值"""
    max_stamina: int
    """体力上限"""
    recovery_seconds: int
    """完全恢复到上限所需的剩余秒数，0 表示已满"""
    raw: dict = field(default_factory=dict)
    """原始 API 响应数据，供扩展字段访问"""

    @property
    def is_full(self) -> bool:
        """体力是否已满。"""
        return self.current_stamina >= self.max_stamina

    @property
    def recovery_time_str(self) -> str:
        """恢复时间的可读字符串。

        Returns:
            如 "3小时25分" 或 "已满"
        """
        if self.recovery_seconds <= 0:
            return "已满"
        hours = self.recovery_seconds // 3600
        minutes = (self.recovery_seconds % 3600) // 60
        if hours > 0:
            return f"{hours}小时{minutes}分"
        return f"{minutes}分"


class BaseGameNotesFetcher(ABC):
    """游戏便笺获取器抽象基类。

    各游戏实现需提供 dailyNote 的 API 路径和字段映射。
    """

    # 子类应定义：
    #   game: str           — 游戏标识
    #   daily_note_path: str — dailyNote API 路径

    @abstractmethod
    async def fetch(
        self, client: "MihoyoClient", uid: str, server: str
    ) -> GameNotes:
        """获取指定账号的实时便笺数据。

        Args:
            client: 米游社 HTTP 客户端
            uid: 游戏 UID
            server: 服务器标识

        Returns:
            统一的 GameNotes 数据
        """
        ...
