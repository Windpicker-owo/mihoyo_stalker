# mihoyo_stalker — 米游社视奸

定时拉取米游社（HoYoLab）实时便笺数据，在原神/星穹铁道/绝区零的体力达到阈值时通过 QQ 发送提醒。同时提供 Tool 组件让 LLM 可以用自然语言查询体力。

## 功能概述

1. **定时监控**：每 N 分钟拉取一次米游社每日便笺 API，获取当前体力/树脂数据
2. **阈值提醒**：体力达到配置的阈值（如 120、160）时，自动向指定聊天流发送提醒
3. **多游戏多账号**：支持原神、星穹铁道、绝区零，可同时绑定多个 UID
4. **LLM 自然语言查询**：提供 `query_stamina` Tool，AI 可以直接帮用户查体力
5. **时间窗口**：可配置允许提醒的时间段（如 08:00-23:00），避免半夜骚扰
6. **命令控制**：`/米游社` 命令可手动查状态、刷新、暂停/恢复提醒

## 目录结构

```text
mihoyo_stalker/
├── __init__.py
├── manifest.json       # 插件元数据与组件声明
├── plugin.py           # 插件入口，注册组件 + 调度任务
├── config.py           # 配置模型
├── service.py          # 核心服务：拉取、阈值检查、提醒发送
├── command.py          # /米游社 命令
├── tool.py             # LLM 体力查询 Tool
├── store.py            # 内存状态存储（防重复提醒）
├── api/
│   ├── __init__.py
│   ├── ds.py           # 米游社 DS 签名算法
│   └── client.py       # HTTP 客户端封装
└── games/
    ├── __init__.py
    ├── base.py         # GameNotes 数据模型 + 抽象基类
    ├── genshin.py      # 原神 dailyNote 解析
    ├── hkrpg.py        # 星穹铁道 dailyNote 解析
    └── zzz.py          # 绝区零 dailyNote 解析
```

## 配置说明

配置文件路径：`config/plugins/mihoyo_stalker/config.toml`

```toml
[auth]
cookie = "ltoken=xxx; ltuid=xxx; ..."   # 米游社 Cookie（必填）

# 多账号绑定
[[accounts.uid_list]]
game = "genshin"        # genshin | hkrpg | zzz
uid = "123456789"
server = "cn_gf01"
alias = "大号"           # 可选，用于提醒中区分账号

[[accounts.uid_list]]
game = "hkrpg"
uid = "987654321"
server = "prod_gf_cn"
alias = "星铁号"

[scheduler]
interval_seconds = 300   # 检查间隔（秒），默认 5 分钟，建议 ≥ 120

[reminder]
thresholds = [120, 160]  # 体力达到这些值时触发提醒
time_window_start = "08:00"  # 允许提醒的起始时间
time_window_end = "23:00"    # 允许提醒的结束时间

[notification]
platform = "qq"
target_type = "group"       # group（群聊）或 private（私聊）
target_id = "123456789"     # 群号或 QQ 号（原始，非哈希）
at_user_id = "987654321"    # 群聊中要 @ 的用户 ID，可选

[feature]
enable_tool = true          # 是否启用 LLM 体力查询 Tool
```

## 获取 Cookie

1. 用浏览器打开 [米游社](https://www.miyoushe.com/) 或 [HoYoLab](https://www.hoyolab.com/) 并登录
2. 按 F12 打开开发者工具 → Application/存储 → Cookies
3. 找到 `ltoken` 和 `ltuid`，拼接为 `ltoken=xxx; ltuid=xxx`
4. 将完整 Cookie 字符串填入配置的 `[auth]` 节

> ⚠️ Cookie 含敏感信息，请勿分享给他人。Cookie 过期后（错误码 -100）需要在配置中更新。

## 命令参考

所有命令权限：`OWNER`

| 命令 | 说明 |
|------|------|
| `/米游社` | 查看所有绑定账号的当前体力状态 |
| `/米游社 状态` | 同上 |
| `/米游社 刷新` | 手动触发一次检查并显示结果 |
| `/米游社 关闭` | 暂停体力提醒 |
| `/米游社 开启` | 恢复体力提醒 |

## LLM Tool 使用

当 `feature.enable_tool = true` 时，LLM 可以使用 `query_stamina` 工具查询体力。

调用示例（自然语言触发）：
- "帮我看看我原神体力多少了"
- "查一下所有游戏的体力状态"
- "星穹铁道开拓力恢复了吗"

Tool 会返回格式化的体力信息，LLM 直接转述给用户。

## 提醒机制

### 防重复

每个阈值对每个 UID **只提醒一次**。体力消耗到阈值以下后，标记自动清除，回升到阈值时会重新提醒。

示例：
- 体力从 110 → 120：触发 120 阈值提醒
- 体力在 120-159 之间波动：不会再提醒 120
- 体力消耗到 100 再回到 120：重新触发 120 阈值提醒

### 时间窗口

提醒只在配置的 `time_window_start` 至 `time_window_end` 之间发送。支持跨天配置（如 `22:00-02:00`）。

## 支持的服务器

| 游戏 | 服务器选项 |
|------|-----------|
| 原神 | `cn_gf01`（官服）、`cn_qd01`（B服） |
| 星穹铁道 | `prod_gf_cn`（官服） |
| 绝区零 | `prod_gf_cn`（官服） |

## 注意事项

- 本插件使用米游社非公开 API，仅供学习与个人使用
- 请求间隔建议 ≥ 2 分钟，过频可能触发风控（错误码 1034）
- DS 签名使用的 4X Salt 历史上稳定，但无法保证永不改变
- 绝区零 dailyNote 字段名为推测值（`energy.current` / `energy.max`），上线后需验证
- 提醒状态（已提醒标记、暂停状态）存储在内存中，重启后丢失
- 若未配置 `at_user_id`，群聊提醒不 @ 任何人；私聊提醒直接发送
