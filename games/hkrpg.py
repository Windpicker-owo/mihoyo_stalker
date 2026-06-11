"""崩坏：星穹铁道 (Honkai: Star Rail) 实时便笺获取器。

API: GET /game_record/app/hkrpg/api/note

响应字段：
- current_stamina: 当前开拓力
- max_stamina: 开拓力上限
- stamina_recover_time: 完全恢复剩余秒数
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .base import BaseGameNotesFetcher, GameNotes

if TYPE_CHECKING:
    from plugins.mihoyo_stalker.api.client import MihoyoClient


class HkrpgNotesFetcher(BaseGameNotesFetcher):
    """星穹铁道实时便笺获取器。"""

    game: str = "hkrpg"
    daily_note_path: str = "/game_record/app/hkrpg/api/note"

    async def fetch(
        self, client: "MihoyoClient", uid: str, server: str
    ) -> GameNotes:
        """获取星穹铁道每日便笺。

        Args:
            client: 米游社 HTTP 客户端
            uid: 星铁 UID
            server: 服务器（prod_gf_cn 官服）

        Returns:
            GameNotes 统一数据
        """
        query = f"role_id={uid}&server={server}"
        data = await client.get(self.daily_note_path, query=query)
        notes = data.get("data", {})

        return GameNotes(
            uid=uid,
            game=self.game,
            current_stamina=notes.get("current_stamina", 0),
            max_stamina=notes.get("max_stamina", 240),
            recovery_seconds=int(notes.get("stamina_recover_time", "0")),
            raw=notes,
        )
