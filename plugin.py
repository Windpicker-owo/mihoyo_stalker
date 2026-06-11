"""mihoyo_stalker — 米游社视奸插件入口。

注册配置、服务、命令、Tool 组件，并在加载后通过后台任务注册调度。
调度回调通过 service_api 获取 service 实例执行检查。
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from src.app.plugin_system.api.log_api import get_logger
from src.app.plugin_system.base import BasePlugin, register_plugin
from src.kernel.concurrency import get_task_manager

from .command import MihoyoStalkerCommand
from .config import MihoyoStalkerConfig
from .service import MihoyoStalkerService
from .tool import MihoyoStalkerTool

if TYPE_CHECKING:
    from src.core.components.base.config import BaseConfig

logger = get_logger("mihoyo_stalker")


@register_plugin
class MihoyoStalkerPlugin(BasePlugin):
    """米游社视奸插件。

    定时拉取米游社实时便笺数据，在体力/树脂达到阈值时发送 QQ 提醒。
    同时提供 Tool 让 LLM 用自然语言查询体力。
    """

    plugin_name: str = "mihoyo_stalker"
    plugin_description: str = (
        "米游社视奸插件：定时监控原神/星穹铁道/绝区零体力，"
        "达到阈值时发送 QQ 提醒，支持 LLM 自然语言查询"
    )
    plugin_version: str = "2.0.0"

    configs: list[type["BaseConfig"]] = [MihoyoStalkerConfig]
    dependent_components: list[str] = []

    def __init__(self, config: "BaseConfig | None" = None) -> None:
        super().__init__(config)
        self._schedule_id: str | None = None
        self._register_task_id: str | None = None

    def get_components(self) -> list[type]:
        """获取插件内所有组件类。

        根据配置中的 feature.enable_tool 动态决定是否包含 Tool。
        """
        components: list[type] = [MihoyoStalkerService, MihoyoStalkerCommand]
        if self.config and self.config.feature.enable_tool:  # type: ignore[union-attr]
            components.append(MihoyoStalkerTool)
        return components

    async def on_plugin_loaded(self) -> None:
        """插件加载完成钩子：启动后台任务，等待 scheduler 就绪后注册周期检查。

        不能在此直接通过 get_service 获取 service，因为组件注册
        可能在 on_plugin_loaded 之后才完成。参考 emoji_sender 的做法，
        通过 task_manager 创建后台任务轮询等待。
        """
        tm = get_task_manager()
        task = tm.create_task(
            self._register_schedule_when_ready(),
            name="mihoyo_stalker_register_schedule",
            daemon=True,
        )
        self._register_task_id = task.task_id
        logger.info("米游社视奸插件已加载")

    async def on_plugin_unloaded(self) -> None:
        """插件卸载钩子：取消调度任务、关闭 HTTP 客户端。"""
        from src.kernel.scheduler import get_unified_scheduler
        from src.app.plugin_system.api.service_api import get_service

        # 取消调度任务
        if self._schedule_id:
            scheduler = get_unified_scheduler()
            try:
                await scheduler.remove_schedule(self._schedule_id)
            except Exception:
                pass
            self._schedule_id = None

        # 取消后台注册任务
        if self._register_task_id:
            try:
                get_task_manager().cancel_task(self._register_task_id)
            except Exception:
                pass
            self._register_task_id = None

        # 关闭 HTTP 客户端
        service = get_service("mihoyo_stalker:service:mihoyo_stalker")
        if service is not None:
            try:
                await service.close_client()
            except Exception:
                pass

        logger.info("米游社视奸插件已卸载")

    async def _register_schedule_when_ready(self) -> None:
        """等待 scheduler 运行后注册周期任务。"""
        from src.kernel.scheduler import get_unified_scheduler, TriggerType

        if not isinstance(self.config, MihoyoStalkerConfig):
            logger.warning("mihoyo_stalker config 未加载，无法注册调度")
            return

        scheduler = get_unified_scheduler()
        interval = int(self.config.scheduler.interval_seconds)

        # scheduler.start() 发生在 Bot.run()；这里等待其就绪
        for attempt in range(600):
            try:
                schedule_id = await scheduler.create_schedule(
                    callback=self._check_job,
                    trigger_type=TriggerType.TIME,
                    trigger_config={"interval_seconds": interval},
                    is_recurring=True,
                    task_name="mihoyo_stalker_check",
                    force_overwrite=True,
                )
                self._schedule_id = schedule_id
                logger.info(f"米游社体力检查任务已注册（间隔 {interval} 秒）")
                return
            except RuntimeError:
                await asyncio.sleep(0.5)
            except Exception as e:
                logger.warning(f"注册体力检查任务失败: {e}")
                await asyncio.sleep(2.0)

        logger.warning("等待 scheduler 就绪超时，体力检查任务未注册")

    async def _check_job(self) -> None:
        """scheduler 回调：获取 service 实例并执行体力检查。"""
        from src.app.plugin_system.api.service_api import get_service

        service = get_service("mihoyo_stalker:service:mihoyo_stalker")
        if service is None:
            return
        await service.check_and_notify()
