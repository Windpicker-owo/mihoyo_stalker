"""米游社视奸插件配置模型。

定义插件所需的全部配置节：账号绑定、调度参数、提醒策略、通知目标。
"""

from __future__ import annotations

from pydantic import BaseModel as PydanticBaseModel

from src.app.plugin_system.base import BaseConfig, Field, SectionBase, config_section


class AccountEntry(PydanticBaseModel):
    """单个账号绑定条目。

    对应 TOML 中 [[accounts.uid_list]] 的每一项。
    """

    game: str = Field(
        default="genshin",
        description="游戏标识：genshin（原神）、hkrpg（星穹铁道）、zzz（绝区零）",
    )
    uid: str = Field(
        default="",
        description="游戏 UID",
    )
    server: str = Field(
        default="cn_gf01",
        description="服务器标识（原神：cn_gf01/cn_qd01；星铁/绝区零：prod_gf_cn）",
    )
    alias: str = Field(
        default="",
        description="账号别名（可选，用于在提醒中区分不同账号）",
    )


class MihoyoStalkerConfig(BaseConfig):
    """米游社视奸插件配置。

    配置自动加载自 config/plugins/mihoyo_stalker/config.toml。
    """

    config_name = "config"
    config_description = "米游社视奸插件配置：Cookie、账号绑定、提醒策略"

    # ── 认证 ──────────────────────────────────────────────

    @config_section("auth", title="认证设置", description="米游社 Cookie 配置", tag="security")
    class AuthSection(SectionBase):
        cookie: str = Field(
            default="",
            description="米游社完整 Cookie（ltoken=xxx; ltuid=xxx; ...），获取方式见插件文档",
            input_type="password",
        )

    auth: AuthSection = Field(default_factory=AuthSection)

    # ── 账号列表 ──────────────────────────────────────────

    @config_section("accounts", title="账号绑定", description="米游社账号绑定列表", tag="user")
    class AccountsSection(SectionBase):
        uid_list: list[AccountEntry] = Field(
            default_factory=list,
            description="账号绑定列表，每个条目包含 game/uid/server/alias",
        )

    accounts: AccountsSection = Field(default_factory=AccountsSection)

    # ── 调度 ──────────────────────────────────────────────

    @config_section("scheduler", title="调度设置", description="定时检查参数", tag="timer")
    class SchedulerSection(SectionBase):
        interval_seconds: int = Field(
            default=300,
            description="体力检查间隔（秒），默认 5 分钟",
            ge=60,
            le=3600,
        )

    scheduler: SchedulerSection = Field(default_factory=SchedulerSection)

    # ── 提醒策略 ──────────────────────────────────────────

    @config_section("reminder", title="提醒设置", description="阈值、时间窗口等提醒策略", tag="notification")
    class ReminderSection(SectionBase):
        thresholds: list[int] = Field(
            default_factory=lambda: [120, 160],
            description="体力达到这些值时发送提醒",
        )
        time_window_start: str = Field(
            default="08:00",
            description="允许提醒的起始时间（24小时制，HH:MM）",
            pattern=r"^\d{2}:\d{2}$",
        )
        time_window_end: str = Field(
            default="23:00",
            description="允许提醒的结束时间（24小时制，HH:MM）",
            pattern=r"^\d{2}:\d{2}$",
        )

    reminder: ReminderSection = Field(default_factory=ReminderSection)

    # ── 通知目标 ──────────────────────────────────────────

    @config_section("notification", title="通知设置", description="提醒消息发送目标", tag="notification")
    class NotificationSection(SectionBase):
        platform: str = Field(
            default="qq",
            description="目标平台（如 qq）",
        )
        target_type: str = Field(
            default="group",
            description="目标类型：group（群聊）或 private（私聊）",
        )
        target_id: str = Field(
            default="",
            description="目标群号或 QQ 号（原始未哈希）",
        )
        at_user_id: str = Field(
            default="",
            description="群聊中要 @ 的用户 QQ 号（可选，不填则不 @）",
        )

    notification: NotificationSection = Field(default_factory=NotificationSection)

    # ── 功能开关 ──────────────────────────────────────────

    @config_section("feature", title="功能开关", description="可选功能启用/禁用", tag="general")
    class FeatureSection(SectionBase):
        enable_tool: bool = Field(
            default=True,
            description="是否启用 LLM 体力查询 Tool（开启后 LLM 可通过自然语言查询体力）",
        )

    feature: FeatureSection = Field(default_factory=FeatureSection)
