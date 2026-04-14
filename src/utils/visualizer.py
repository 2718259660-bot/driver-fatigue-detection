"""
调试可视化工具
在画面上绘制检测框、EAR 值、疲劳指数等调试信息
"""

import cv2
import numpy as np
from typing import Tuple, Optional


class Visualizer:
    """
    调试可视化工具
    用于开发调试，在画面上绘制检测结果
    生产环境可禁用
    """

    def __init__(self, enabled: bool = False):
        """
        :param enabled: 是否启用可视化
        """
        self.enabled = enabled

    def draw_face_box(self, frame: np.ndarray, box: Tuple[int, int, int, int],
                     label: str = "", color: Tuple[int, int, int] = (0, 255, 0),
                     thickness: int = 2) -> None:
        """
        绘制人脸边界框
        :param frame: 原始 BGR 图像（会被原地修改）
        :param box: (x1, y1, x2, y2)
        :param label: 框上方显示的标签文字
        :param color: BGR 颜色
        :param thickness: 线宽
        """
        if not self.enabled:
            return

        x1, y1, x2, y2 = map(int, box)
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, thickness)

        if label:
            # 绘制标签背景
            (label_w, label_h), baseline = cv2.getTextSize(
                label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            cv2.rectangle(frame,
                        (x1, y1 - label_h - baseline - 5),
                        (x1 + label_w, y1),
                        color, -1)
            cv2.putText(frame, label,
                       (x1, y1 - baseline - 2),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                       (255, 255, 255), 1)

    def draw_ear_value(self, frame: np.ndarray, ear: float,
                      position: Tuple[int, int] = (10, 30),
                      color: Tuple[int, int, int] = (0, 255, 255)) -> None:
        """
        在画面上绘制 EAR 值
        """
        if not self.enabled:
            return

        text = f"EAR: {ear:.3f}"
        cv2.putText(frame, text, position,
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

    def draw_fatigue_index(self, frame: np.ndarray, index: float,
                          state: str,
                          position: Tuple[int, int] = (10, 70)) -> None:
        """
        在画面上绘制疲劳指数
        """
        if not self.enabled:
            return

        # 根据状态选择颜色
        if state == "severe":
            color = (0, 0, 255)   # 红色
        elif state == "mild":
            color = (0, 255, 255)  # 黄色
        else:
            color = (0, 255, 0)    # 绿色

        text = f"Fatigue: {index:.3f} ({state.upper()})"
        cv2.putText(frame, text, position,
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

    def draw_fps(self, frame: np.ndarray, fps: float,
                position: Tuple[int, int] = (10, 110)) -> None:
        """
        在画面上绘制 FPS
        """
        if not self.enabled:
            return

        text = f"FPS: {fps:.1f}"
        cv2.putText(frame, text, position,
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

    def draw_mouth_box(self, frame: np.ndarray,
                      mouth_top: int, mouth_bottom: int,
                      frame_top: int,
                      color: Tuple[int, int, int] = (255, 0, 0)) -> None:
        """
        绘制嘴部区域
        """
        if not self.enabled:
            return

        h = frame.shape[1]  # 图像宽度
        cv2.rectangle(frame, (0, frame_top + mouth_top),
                      (h, frame_top + mouth_bottom),
                      color, 1)

    def add_watermark(self, frame: np.ndarray, text: str = "DEBUG") -> None:
        """
        添加调试水印
        """
        if not self.enabled:
            return

        h, w = frame.shape[:2]
        cv2.putText(frame, text,
                   (w - 120, h - 10),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                   (128, 128, 128), 1)
