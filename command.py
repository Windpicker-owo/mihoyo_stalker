"""米游社视奸用户命令。

提供 /米游社 命令，支持状态查询、手动刷新、暂停/恢复。
"""

from __future__ import annotations

from src.app.plugin_system.api.log_api import get_logger
from src.app.plugin_system.base import BaseCommand, cmd_route
from src.core.components.types import PermissionLevel

logger = get_logger("mihoyo_stalker.command")


class MihoyoStalkerCommand(BaseCommand):
    """米游社视奸用户命令。

    根命令：/米游社
    子命令：状态、刷新、关闭、开启
    """

    command_name: str = "米游社"
    command_description: str = "米游社体力查询与管理"
    command_prefix: str = "/"
    permission_level: PermissionLevel = PermissionLevel.OWNER

    @property
    def _service(self):
        """延迟获取服务实例。"""
        from src.app.plugin_system.api.service_api import get_service

        return get_service("mihoyo_stalker:service:mihoyo_stalker")

    # ── 根命令 & "状态" ───────────────────────────────────

    @cmd_route()
    async def _handle_default(self) -> tuple[bool, str]:
        """查看所有绑定账号的当前体力状态。"""
        return await self._handle_status()

    @cmd_route("状态")
    async def _handle_status(self) -> tuple[bool, str]:
        """查看所有绑定账号的当前体力。"""
        service = self._service
        if service is None:
            return False, "服务未就绪，请稍后再试"

        try:
            notes_list = await service.fetch_all()
        except Exception as e:
            logger.error(f"拉取体力数据失败: {e}")
            return False, f"拉取失败: {e}"

        if not notes_list:
            return True, "当前没有绑定的账号，或所有账号拉取失败。"

        lines = ["📊 当前体力状态：", ""]
        for notes in notes_list:
            lines.append(service.format_notes(notes))
        return True, "\n".join(lines)

    # ── "刷新" ────────────────────────────────────────────

    @cmd_route("刷新")
    async def _handle_refresh(self) -> tuple[bool, str]:
        """手动触发一次体力检查并显示结果。"""
        service = self._service
        if service is None:
            return False, "服务未就绪"

        try:
            await service.check_and_notify()
            notes_list = await service.fetch_all()
        except Exception as e:
            logger.error(f"手动刷新失败: {e}")
            return False, f"刷新失败: {e}"

        if not notes_list:
            return True, "拉取完成但无数据，可能所有账号均拉取失败。"

        lines = ["✅ 已刷新，当前体力状态：", ""]
        for notes in notes_list:
            lines.append(service.format_notes(notes))
        return True, "\n".join(lines)

    # ── "关闭" / "开启" ───────────────────────────────────

    @cmd_route("关闭")
    async def _handle_pause(self) -> tuple[bool, str]:
        """暂停体力提醒。"""
        service = self._service
        if service is None:
            return False, "服务未就绪"
        service.store.paused = True
        return True, "⏸️ 体力提醒已暂停"

    @cmd_route("开启")
    async def _handle_resume(self) -> tuple[bool, str]:
        """恢复体力提醒。"""
        service = self._service
        if service is None:
            return False, "服务未就绪"
        service.store.paused = False
        return True, "▶️ 体力提醒已恢复"
