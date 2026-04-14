"""
FPS 计数器
基于时间窗口的平滑帧率计算
"""

import time
from collections import deque


class FPSCounter:
    """
    FPS 计数器
    使用滑动时间窗口计算平均帧率
    """

    def __init__(self, window_size: int = 30):
        """
        :param window_size: 时间窗口大小（帧数）
        """
        self.window_size = window_size
        self._timestamps = deque(maxlen=window_size)
        self._last_fps = 0.0

    def update(self) -> float:
        """
        每帧调用，记录当前时间戳
        :return: 当前计算的 FPS
        """
        now = time.time()
        self._timestamps.append(now)

        if len(self._timestamps) < 2:
            return 0.0

        # 计算时间窗口内的平均 FPS
        elapsed = self._timestamps[-1] - self._timestamps[0]
        if elapsed <= 0:
            return self._last_fps

        fps = (len(self._timestamps) - 1) / elapsed
        self._last_fps = fps
        return fps

    def get_fps(self) -> float:
        """获取当前 FPS"""
        return self._last_fps

    def reset(self) -> None:
        """重置计数器"""
        self._timestamps.clear()
        self._last_fps = 0.0
