"""绝区零 (Zenless Zone Zero) 实时便笺获取器。

API: GET /game_record/app/zzz/api/note

响应字段（待上线后验证）：
- energy 相关字段，当前基于星铁模式假设字段名。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .base import BaseGameNotesFetcher, GameNotes

if TYPE_CHECKING:
    from plugins.mihoyo_stalker.api.client import MihoyoClient


class ZzzNotesFetcher(BaseGameNotesFetcher):
    """绝区零实时便笺获取器。"""

    game: str = "zzz"
    daily_note_path: str = "/game_record/app/zzz/api/note"

    async def fetch(
        self, client: "MihoyoClient", uid: str, server: str
    ) -> GameNotes:
        """获取绝区零每日便笺。

        Args:
            client: 米游社 HTTP 客户端
            uid: 绝区零 UID
            server: 服务器（prod_gf_cn 官服）

        Returns:
            GameNotes 统一数据
        """
        query = f"role_id={uid}&server={server}"
        data = await client.get(self.daily_note_path, query=query)
        notes = data.get("data", {})

        # ZZZ 字段名与星铁类似（待上线后验证）
        return GameNotes(
            uid=uid,
            game=self.game,
            current_stamina=notes.get("current_stamina",
                                     notes.get("energy", {}).get("current", 0)),
            max_stamina=notes.get("max_stamina",
                                  notes.get("energy", {}).get("max", 240)),
            recovery_seconds=int(notes.get("stamina_recover_time", "0")),
            raw=notes,
        )
