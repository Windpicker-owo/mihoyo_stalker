"""米游社视奸核心服务。

提供体力数据拉取、阈值检查、提醒触发等核心业务逻辑。
由调度器周期性调用 check_and_notify()。
"""

from __future__ import annotations

import asyncio
from datetime import datetime, time
from typing import TYPE_CHECKING

from src.app.plugin_system.api.log_api import get_logger
from src.app.plugin_system.api.send_api import send_text
from src.app.plugin_system.base import BaseService

from .api.client import MihoyoClient, MihoyoAPIError
from .games.base import GameNotes
from .games.genshin import GenshinNotesFetcher
from .games.hkrpg import HkrpgNotesFetcher
from .games.zzz import ZzzNotesFetcher
from .store import StalkerStore

if TYPE_CHECKING:
    from src.core.components.base.plugin import BasePlugin

    from .config import MihoyoStalkerConfig

logger = get_logger("mihoyo_stalker.service")

# 游戏标识 → 获取器映射
_GAME_FETCHERS: dict[str, GenshinNotesFetcher | HkrpgNotesFetcher | ZzzNotesFetcher] = {
    "genshin": GenshinNotesFetcher(),
    "hkrpg": HkrpgNotesFetcher(),
    "zzz": ZzzNotesFetcher(),
}

# 游戏中文名映射
_GAME_DISPLAY_NAMES: dict[str, str] = {
    "genshin": "原神",
    "hkrpg": "星穹铁道",
    "zzz": "绝区零",
}


class MihoyoStalkerService(BaseService):
    """米游社视奸核心服务。

    负责：拉取便笺、判断阈值、发送提醒。
    注册为 service，可供 Tool 和 Command 组件调用。
    """

    service_name: str = "mihoyo_stalker"
    service_description: str = "米游社体力监控与提醒核心服务"

    def __init__(self, plugin: "BasePlugin") -> None:  # type: ignore[override]
        super().__init__(plugin)
        self._store: StalkerStore = StalkerStore()
        self._client: MihoyoClient | None = None
        self._scheduler_task_id: str | None = None

    # ── 属性 ──────────────────────────────────────────────

    @property
    def config(self) -> "MihoyoStalkerConfig":
        """插件配置快捷访问。"""
        return self.plugin.config  # type: ignore[return-value]

    @property
    def store(self) -> StalkerStore:
        """状态存储（供 Tool 检查暂停状态）。"""
        return self._store

    # ── 客户端管理 ────────────────────────────────────────

    async def _get_client(self) -> MihoyoClient:
        """获取或创建米游社客户端。"""
        if self._client is None:
            cookie = self.config.auth.cookie.strip()
            if not cookie:
                raise ValueError("未配置米游社 Cookie，请在 config.toml [auth] 中设置")
            self._client = MihoyoClient(cookie)
        return self._client

    async def close_client(self) -> None:
        """关闭 HTTP 客户端。"""
        if self._client is not None:
            await self._client.close()
            self._client = None

    # ── 数据拉取 ──────────────────────────────────────────

    async def fetch_all(self) -> list[GameNotes]:
        """拉取所有绑定账号的最新便笺数据。

        Returns:
            GameNotes 列表，单个账号失败不影响其他账号
        """
        accounts = self.config.accounts.uid_list
        if not accounts:
            logger.warning("没有绑定任何账号，跳过拉取")
            return []

        client = await self._get_client()
        tasks: list[asyncio.Task[GameNotes | None]] = []
        for acc in accounts:
            fetcher = _GAME_FETCHERS.get(acc.game)
            if fetcher is None:
                logger.warning(f"未知游戏类型: {acc.game}，跳过 UID={acc.uid}")
                continue
            tasks.append(asyncio.create_task(
                self._fetch_one(client, fetcher, acc.uid, acc.server, acc.alias)
            ))

        results: list[GameNotes] = []
        async for task in asyncio.as_completed(tasks):
            try:
                result = await task
                if result is not None:
                    results.append(result)
            except Exception as e:
                logger.error(f"拉取便笺失败（任务异常）: {e}")

        return results

    async def _fetch_one(
        self,
        client: MihoyoClient,
        fetcher: GenshinNotesFetcher | HkrpgNotesFetcher | ZzzNotesFetcher,
        uid: str,
        server: str,
        alias: str,
    ) -> GameNotes | None:
        """拉取单个账号的便笺，失败时返回 None 并记日志。

        Args:
            client: HTTP 客户端
            fetcher: 游戏获取器
            uid: 游戏 UID
            server: 服务器标识
            alias: 账号别名

        Returns:
            GameNotes 或 None（失败时）
        """
        try:
            notes = await fetcher.fetch(client, uid, server)
            logger.debug(
                f"[{alias or uid}] {_GAME_DISPLAY_NAMES.get(notes.game, notes.game)} "
                f"体力: {notes.current_stamina}/{notes.max_stamina}"
            )
            return notes
        except MihoyoAPIError as e:
            logger.error(f"API 错误 [{alias or uid}]: {e}")
        except Exception as e:
            logger.error(f"拉取失败 [{alias or uid}]: {e}")
        return None

    # ── 调度回调 ──────────────────────────────────────────

    async def check_and_notify(self) -> None:
        """拉取数据 → 检查阈值 → 发送提醒。

        由调度器周期性调用。包含时间窗口检查和防重复逻辑。
        """
        if self._store.paused:
            logger.debug("提醒已暂停，跳过检查")
            return

        if not self._is_in_time_window():
            logger.debug("当前不在允许提醒的时间窗口内，跳过")
            return

        notes_list = await self.fetch_all()
        if not notes_list:
            return

        for notes in notes_list:
            self._check_thresholds_and_notify(notes)

    def _is_in_time_window(self) -> bool:
        """检查当前时间是否在允许提醒的时间窗口内。

        Returns:
            True 如果在允许时间段内
        """
        reminder = self.config.reminder
        try:
            start_h, start_m = map(int, reminder.time_window_start.split(":"))
            end_h, end_m = map(int, reminder.time_window_end.split(":"))
        except (ValueError, AttributeError):
            logger.warning("时间窗口格式错误，使用默认 08:00-23:00")
            start_h, start_m = 8, 0
            end_h, end_m = 23, 0

        now = datetime.now().time()
        start = time(start_h, start_m)
        end = time(end_h, end_m)

        if start <= end:
            return start <= now <= end
        else:
            # 跨天窗口（如 22:00-02:00）
            return now >= start or now <= end

    def _check_thresholds_and_notify(self, notes: GameNotes) -> None:
        """检查单个账号的体力是否达到阈值，达到则发送提醒。

        Args:
            notes: 游戏便笺数据
        """
        uid = notes.uid
        display_name = _GAME_DISPLAY_NAMES.get(notes.game, notes.game)

        for threshold in sorted(self.config.reminder.thresholds):
            if notes.current_stamina >= threshold:
                if not self._store.is_reminded(uid, threshold):
                    # 新达到阈值 → 发提醒
                    self._store.mark_reminded(uid, threshold)
                    asyncio.create_task(
                        self._send_reminder(notes, threshold, display_name)
                    )
            else:
                # 体力低于阈值 → 清除标记（体力消耗后可重新触发）
                pass  # clear_below 在外层统一调用更高效

        # 统一清除低于当前体力的所有标记
        self._store.clear_below(uid, notes.current_stamina)

    async def _send_reminder(
        self, notes: GameNotes, threshold: int, display_name: str
    ) -> None:
        """发送体力提醒消息。

        Args:
            notes: 游戏便笺数据
            threshold: 触发的阈值
            display_name: 游戏中文显示名
        """
        from src.core.models.stream import ChatStream

        notif = self.config.notification
        if notif.target_type == "group":
            stream_id = ChatStream.generate_stream_id(
                notif.platform, group_id=notif.target_id
            )
        else:
            stream_id = ChatStream.generate_stream_id(
                notif.platform, user_id=notif.target_id
            )

        # 构建提醒文本
        lines = [
            f"⚡ {display_name} 体力提醒",
            f"UID: {notes.uid}",
            f"当前体力: {notes.current_stamina}/{notes.max_stamina}",
            f"达到阈值: {threshold}",
            f"恢复时间: {notes.recovery_time_str}",
        ]
        text = "\n".join(lines)

        # QQ 群聊 @ 某人
        if notif.at_user_id and notif.target_type == "group":
            text = f"[CQ:at,qq={notif.at_user_id}] {text}"

        try:
            success = await send_text(
                content=text,
                stream_id=stream_id,
                platform=notif.platform,
            )
            if success:
                logger.info(
                    f"已发送提醒: {display_name} {notes.current_stamina}/{notes.max_stamina} "
                    f"(阈值 {threshold})"
                )
            else:
                logger.error(f"提醒发送失败: stream_id={stream_id}")
        except Exception as e:
            logger.error(f"发送提醒异常: {e}")

    # ── 格式化 ────────────────────────────────────────────

    @staticmethod
    def format_notes(notes: GameNotes, alias: str = "") -> str:
        """格式化单个 GameNotes 为可读字符串。

        Args:
            notes: 游戏便笺数据
            alias: 账号别名（可选）

        Returns:
            格式化后的可读字符串
        """
        display_name = _GAME_DISPLAY_NAMES.get(notes.game, notes.game)
        label = alias or notes.uid
        return (
            f"{label}（{display_name}）: "
            f"{notes.current_stamina}/{notes.max_stamina}，"
            f"恢复: {notes.recovery_time_str}"
        )

    # ── 生命周期 ──────────────────────────────────────────

    async def start_scheduler(self) -> None:
        """注册调度任务。"""
        from src.kernel.scheduler import get_unified_scheduler, TriggerType

        scheduler = get_unified_scheduler()
        interval = self.config.scheduler.interval_seconds
        self._scheduler_task_id = await scheduler.create_schedule(
            callback=self.check_and_notify,
            trigger_type=TriggerType.TIME,
            trigger_config={"interval_seconds": interval},
            is_recurring=True,
            task_name="mihoyo_stalker_check",
            force_overwrite=True,
        )
        logger.info(f"调度任务已注册（间隔 {interval} 秒）")

    async def stop_scheduler(self) -> None:
        """取消调度任务。"""
        if self._scheduler_task_id:
            from src.kernel.scheduler import get_unified_scheduler

            scheduler = get_unified_scheduler()
            await scheduler.remove_schedule(self._scheduler_task_id)
            self._scheduler_task_id = None
            logger.info("调度任务已取消")
