"""
摄像头管理模块
封装 OpenCV VideoCapture，提供统一的接口
支持笔记本自带摄像头（DirectShow）、外接USB摄像头、视频文件
"""

import cv2
import time
import numpy as np
from typing import Optional


class Camera:
    """
    统一摄像头管理接口
    自动尝试多种后端以找到可用的摄像头
    """

    # Windows 上常用的 VideoCapture 后端，按优先级排列
    # CAP_DSHOW  = DirectShow (Windows 默认，最稳定)
    # CAP_MSMF   = Microsoft Media Foundation (Windows 10+)
    # CAP_VFW    = Video for Windows (旧)
    # CAP_ANY    = 自动选择
    BACKENDS = [
        (0, cv2.CAP_DSHOW),   # DirectShow — 笔记本内置摄像头首选
        (0, cv2.CAP_MSMF),    # Microsoft Media Foundation
        (0, cv2.CAP_ANY),     # 自动
    ]

    def __init__(self, source: int = 0, width: int = 640, height: int = 480, fps: int = 30,
                 reconnect_attempts: int = 5):
        """
        :param source:  摄像头编号（0=内置，1=外接）或视频文件路径
        :param width:   采集分辨率宽
        :param height:  采集分辨率高
        :param fps:    目标帧率
        :param reconnect_attempts: 捕获失败时最大重试次数
        """
        self.source = source
        self.width = width
        self.height = height
        self.fps = fps
        self.reconnect_attempts = reconnect_attempts

        self.cap: Optional[cv2.VideoCapture] = None
        self._reconnect_count = 0
        self._backend_used = None
        self._open()

    def _open(self) -> bool:
        """打开摄像头，尝试多种后端直到成功"""
        if self.cap is not None:
            self.cap.release()

        # 如果是视频文件路径，直接打开
        if isinstance(self.source, str):
            self.cap = cv2.VideoCapture(self.source)
            if self.cap.isOpened():
                self._backend_used = 'file'
                self._configure()
                return True
            return False

        # 尝试不同的后端
        backends_to_try = [
            (self.source, cv2.CAP_DSHOW, 'CAP_DSHOW'),
            (self.source, cv2.CAP_MSMF, 'CAP_MSMF'),
            (self.source, cv2.CAP_ANY,  'CAP_ANY'),
        ]

        for src, backend, name in backends_to_try:
            cap = cv2.VideoCapture(src, backend)
            if cap.isOpened():
                print(f"[Camera] Opened with backend: {name} (index={src})")
                self.cap = cap
                self._backend_used = name
                self._configure()
                self._reconnect_count = 0
                return True
            else:
                cap.release()

        print(f"[Camera] WARNING: Could not open camera index={self.source}")
        return False

    def _configure(self):
        """配置摄像头分辨率和帧率"""
        if self.cap is None:
            return

        # 尝试设置分辨率和帧率
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        self.cap.set(cv2.CAP_PROP_FPS, self.fps)

        # 验证
        actual_width  = self.cap.get(cv2.CAP_PROP_FRAME_WIDTH)
        actual_height = self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
        actual_fps    = self.cap.get(cv2.CAP_PROP_FPS)

        print(f"[Camera] Requested: {self.width}x{self.height} @ {self.fps}fps")
        print(f"[Camera] Actual:     {actual_width:.0f}x{actual_height:.0f} @ {actual_fps:.0f}fps")

        # 如果分辨率差距太大，尝试自动配置
        if abs(actual_width - self.width) > 10 or abs(actual_height - self.height) > 10:
            self._try_auto_config()

    def _try_auto_config(self):
        """自动寻找摄像头支持的分辨率配置"""
        common_configs = [
            (640,  480),
            (1280, 720),
            (1920, 1080),
            (320,  240),
            (640,  360),
        ]

        for w, h in common_configs:
            test_cap = cv2.VideoCapture(self.source, cv2.CAP_DSHOW)
            test_cap.set(cv2.CAP_PROP_FRAME_WIDTH,  w)
            test_cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
            if test_cap.isOpened():
                aw = test_cap.get(cv2.CAP_PROP_FRAME_WIDTH)
                ah = test_cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
                if abs(aw - w) < 10 and abs(ah - h) < 10:
                    print(f"[Camera] Auto-config: selected {int(aw)}x{int(ah)}")
                    self.width  = int(aw)
                    self.height = int(ah)
                    self.cap.release()
                    self.cap = test_cap
                    return
            test_cap.release()

        # 回退
        print(f"[Camera] Falling back to 640x480")
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH,  640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.width  = 640
        self.height = 480

    def get_frame(self) -> Optional[np.ndarray]:
        """
        获取当前帧
        :return: BGR 格式的 numpy 数组，失败返回 None
        """
        if self.cap is None or not self.cap.isOpened():
            return None

        ret, frame = self.cap.read()
        if not ret:
            # Just return None on failure - let the caller decide what to do
            return None

        return frame

    def release(self):
        """释放摄像头资源"""
        if self.cap is not None:
            self.cap.release()
            self.cap = None
            print("[Camera] Released")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.release()

    def is_opened(self) -> bool:
        """检查摄像头是否已打开"""
        return self.cap is not None and self.cap.isOpened()
