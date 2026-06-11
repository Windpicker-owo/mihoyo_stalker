"""原神 (Genshin Impact) 实时便笺获取器。

API: GET /game_record/app/genshin/api/dailyNote

响应字段：
- current_resin: 当前树脂
- max_resin: 树脂上限
- resin_recovery_time: 完全恢复剩余秒数
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .base import BaseGameNotesFetcher, GameNotes

if TYPE_CHECKING:
    from plugins.mihoyo_stalker.api.client import MihoyoClient


class GenshinNotesFetcher(BaseGameNotesFetcher):
    """原神实时便笺获取器。"""

    game: str = "genshin"
    daily_note_path: str = "/game_record/app/genshin/api/dailyNote"

    async def fetch(
        self, client: "MihoyoClient", uid: str, server: str
    ) -> GameNotes:
        """获取原神每日便笺。

        Args:
            client: 米游社 HTTP 客户端
            uid: 原神 UID
            server: 服务器（cn_gf01 官服 / cn_qd01 B服）

        Returns:
            GameNotes 统一数据
        """
        query = f"role_id={uid}&server={server}"
        data = await client.get(self.daily_note_path, query=query)
        notes = data.get("data", {})

        return GameNotes(
            uid=uid,
            game=self.game,
            current_stamina=notes.get("current_resin", 0),
            max_stamina=notes.get("max_resin", 160),
            recovery_seconds=int(notes.get("resin_recovery_time", "0")),
            raw=notes,
        )
