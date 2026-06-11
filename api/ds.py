"""米游社 DS 签名算法。

实现 HoYoLab API 所需的 DS（Dynamic Secret）签名生成，
用于 x-rpc-client_type=5 的移动端请求认证。

SALT_4X 用于游戏数据查询，历史上稳定不变。
"""

from __future__ import annotations

import hashlib
import random
import time

# 4X Salt — 用于游戏数据查询（原神/星铁/绝区零均使用此 Salt）
SALT_4X: str = "xV8v4Qu54lUKrEYFZkJhB8cuOh9Asafs"


def generate_ds(query: str = "", body: str = "") -> str:
    """生成 DS 签名（DS2 算法，用于 x-rpc-client_type=5）。

    算法：MD5(salt={SALT}&t={t}&r={r}&b={body}&q={query})

    Args:
        query: 请求 URL 的 query string（不含前导 ?）
        body: 请求体 JSON 字符串，GET 请求为空

    Returns:
        DS 签名字符串，格式为 "{timestamp},{random6},{md5_hex}"
    """
    t = str(int(time.time()))
    r = str(random.randint(100000, 999999))
    raw = f"salt={SALT_4X}&t={t}&r={r}&b={body}&q={query}"
    c = hashlib.md5(raw.encode()).hexdigest()
    return f"{t},{r},{c}"
