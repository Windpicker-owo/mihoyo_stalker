"""米游社视奸插件状态存储。

轻量内存存储，跟踪提醒去重和暂停状态：
- reminded: uid -> {已提醒的阈值集合}，防重复提醒
- paused: 全局暂停标志
"""

from __future__ import annotations


class StalkerStore:
    """插件运行时状态存储。

    追踪每个 UID 哪些阈值已经提醒过，避免重复推送。
    体力降到阈值以下时自动清除标记，允许重新触发。
    """

    def __init__(self) -> None:
        # uid -> set[int]：已提醒的阈值集合
        self._reminded: dict[str, set[int]] = {}
        # 全局暂停标志
        self.paused: bool = False

    def is_reminded(self, uid: str, threshold: int) -> bool:
        """检查某个 UID 的某个阈值是否已提醒过。

        Args:
            uid: 游戏 UID
            threshold: 体力阈值

        Returns:
            True 如果已提醒且无需重复
        """
        return threshold in self._reminded.get(uid, set())

    def mark_reminded(self, uid: str, threshold: int) -> None:
        """标记某个 UID 的某个阈值已提醒。

        Args:
            uid: 游戏 UID
            threshold: 体力阈值
        """
        if uid not in self._reminded:
            self._reminded[uid] = set()
        self._reminded[uid].add(threshold)

    def clear_below(self, uid: str, current_stamina: int) -> None:
        """清除所有低于当前体力值的提醒标记。

        体力消耗到阈值以下时调用，以便体力回升后能重新提醒。

        Args:
            uid: 游戏 UID
            current_stamina: 当前体力值
        """
        if uid not in self._reminded:
            return
        self._reminded[uid] = {
            t for t in self._reminded[uid] if t <= current_stamina
        }
        if not self._reminded[uid]:
            del self._reminded[uid]

    def clear_all(self, uid: str) -> None:
        """清除某个 UID 的所有提醒标记（用于手动刷新）。"""
        self._reminded.pop(uid, None)
