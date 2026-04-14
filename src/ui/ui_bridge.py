"""
UI 桥接模块
Python ↔ Electron IPC 通信管理
通过 WebSocket 与 Electron 前端实时通信
"""

import json
import threading
import time
from typing import Optional, Callable, Dict, Any
from loguru import logger

from .data_sender import DataSender
from .event_receiver import EventReceiver


class UIBridge:
    """
    Python 与 Electron UI 之间的桥接器
    管理 WebSocket 服务和数据收发
    """

    def __init__(self, ui_config: dict):
        """
        :param ui_config: UI 配置字典
        """
        self.config = ui_config
        self.port = ui_config.get('port', 8765)
        self.host = ui_config.get('host', 'localhost')
        self.push_interval_ms = ui_config.get('data', {}).get('push_interval_ms', 100)

        self.data_sender: Optional[DataSender] = None
        self.event_receiver: Optional[EventReceiver] = None
        self._running = False
        self._server_thread: Optional[threading.Thread] = None

        # 命令回调
        self._command_handlers: Dict[str, Callable] = {}

    def start(self) -> None:
        """启动 WebSocket 服务"""
        if self._running:
            return

        self._running = True

        # 启动数据发送器（WebSocket 服务端）
        self.data_sender = DataSender(host=self.host, port=self.port)
        self.data_sender.start()

        # 注册默认命令处理器
        self._register_default_handlers()

        logger.info(f"UI 桥接已启动 (ws://{self.host}:{self.port})")

    def stop(self) -> None:
        """停止 WebSocket 服务"""
        self._running = False
        if self.data_sender:
            self.data_sender.stop()
        if self.event_receiver:
            self.event_receiver.stop()
        logger.info("UI 桥接已停止")

    def send_frame_data(self, frame_id: int, fatigue_index: float,
                       ear: float, mar: float, pitch: float,
                       fps: float, state: str,
                       face_box: Optional[tuple] = None) -> None:
        """
        发送帧数据到 UI
        :param frame_id: 帧ID
        :param fatigue_index: 疲劳指数
        :param ear: EAR 值
        :param mar: MAR 值
        :param pitch: 头部俯仰角
        :param fps: 当前帧率
        :param state: 疲劳状态
        :param face_box: 人脸框坐标
        """
        if self.data_sender:
            self.data_sender.send_frame_data(
                frame_id=frame_id,
                fatigue_index=fatigue_index,
                ear=ear,
                mar=mar,
                pitch=pitch,
                fps=fps,
                state=state,
                face_box=face_box
            )

    def on_command(self, command: str, handler: Callable[[Dict], Any]) -> None:
        """
        注册命令处理器
        :param command: 命令名（如 "set_threshold"）
        :param handler: 处理函数，接收命令参数字典
        """
        self._command_handlers[command] = handler

    def _register_default_handlers(self) -> None:
        """注册默认命令处理器"""
        def handle_set_threshold(params):
            threshold = params.get('threshold', 0.5)
            logger.info(f"收到阈值设置命令: {threshold}")

        def handle_get_status(params):
            logger.info("收到状态查询命令")
            return {"status": "running"}

        self.on_command("set_threshold", handle_set_threshold)
        self.on_command("get_status", handle_get_status)
