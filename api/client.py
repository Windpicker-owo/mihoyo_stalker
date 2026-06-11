"""米游社 HTTP 客户端。

基于 httpx.AsyncClient 封装米游社 API 请求，自动附带认证头
（Cookie、DS 签名、User-Agent 等），处理常见错误码。
"""

from __future__ import annotations

import httpx

from .ds import generate_ds

# 米游社游戏记录 API 基础 URL
BASE_URL: str = "https://api-takumi-record.mihoyo.com"

# 请求头模板
_DEFAULT_HEADERS: dict[str, str] = {
    "x-rpc-app_version": "2.11.1",
    "x-rpc-client_type": "5",
    "Referer": "https://webstatic.mihoyo.com/",
    "User-Agent": (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 13_2_3 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) "
        "Version/13.0.3 Mobile/15E148 Safari/604.1"
    ),
}
# 默认超时（秒）
_DEFAULT_TIMEOUT: float = 15.0


class MihoyoClient:
    """米游社 HTTP 客户端。

    封装 cookie、DS 签名和重试逻辑。
    """

    def __init__(self, cookie: str) -> None:
        """初始化客户端。

        Args:
            cookie: 米游社完整 Cookie 字符串
        """
        self._cookie: str = cookie.strip()
        self._client: httpx.AsyncClient | None = None

    async def _ensure_client(self) -> httpx.AsyncClient:
        """延迟创建 httpx 客户端。"""
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(_DEFAULT_TIMEOUT),
                follow_redirects=True,
            )
        return self._client

    def _build_headers(self, query_str: str = "", body_str: str = "") -> dict[str, str]:
        """构建请求头，包含 Cookie 和 DS 签名。

        Args:
            query_str: URL query string（不含前导 ?）
            body_str: 请求体字符串（GET 为空）

        Returns:
            完整请求头字典
        """
        headers = dict(_DEFAULT_HEADERS)
        headers["Cookie"] = self._cookie
        headers["DS"] = generate_ds(query=query_str, body=body_str)
        return headers

    async def get(self, path: str, query: str = "") -> dict:
        """发起 GET 请求。

        Args:
            path: API 路径，如 "/game_record/app/genshin/api/dailyNote"
            query: query string（不含前导 ?），如 "role_id=123456789&server=cn_gf01"

        Returns:
            解析后的 JSON 响应字典

        Raises:
            MihoyoAPIError: API 返回错误码时
            httpx.HTTPError: 网络请求失败时
        """
        client = await self._ensure_client()
        headers = self._build_headers(query_str=query)
        url = f"{BASE_URL}{path}"
        if query:
            url = f"{url}?{query}"
        resp = await client.get(url, headers=headers)
        resp.raise_for_status()
        data: dict = resp.json()
        self._check_retcode(data)
        return data

    def _check_retcode(self, data: dict) -> None:
        """检查 API 返回码，对已知错误码抛出友好异常。

        Args:
            data: API 响应 JSON 字典

        Raises:
            MihoyoAPIError: retcode != 0 时
        """
        retcode = data.get("retcode", 0)
        if retcode == 0:
            return
        message = data.get("message", "未知错误")

        error_hints: dict[int, str] = {
            -100: "登录失效，请更新 Cookie",
            1034: "触发风控验证，请降低请求频率或手动通过验证",
            10001: "参数错误，请检查 UID/Server 配置",
        }
        hint = error_hints.get(retcode, "")
        raise MihoyoAPIError(retcode, message, hint)

    async def close(self) -> None:
        """关闭 HTTP 客户端。"""
        if self._client is not None:
            await self._client.aclose()
            self._client = None


class MihoyoAPIError(Exception):
    """米游社 API 错误。"""

    def __init__(self, retcode: int, message: str, hint: str = "") -> None:
        self.retcode: int = retcode
        self.message: str = message
        self.hint: str = hint
        detail = f"[{retcode}] {message}"
        if hint:
            detail = f"{detail}（{hint}）"
        super().__init__(detail)
