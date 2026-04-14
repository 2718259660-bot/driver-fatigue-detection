"""
事件接收器
接收来自 Electron UI 的控制命令
"""

import json
import sys
import threading
from typing import Callable, Dict, Any
from loguru import logger


class EventReceiver:
    """
    事件接收器
    通过 stdio 接收来自 Electron 的命令（Electron 作为父进程通过 stdin 写入 JSON）
    """

    def __init__(self):
        self._running = False
        self._command_handlers: Dict[str, Callable] = {}

    def start(self) -> None:
        """开始监听 stdin（通常由 Electron spawn 时开启）"""
        if self._running:
            return

        self._running = True
        self._thread = threading.Thread(target=self._read_loop, daemon=True)
        self._thread.start()
        logger.info("事件接收器已启动（监听 stdin）")

    def _read_loop(self) -> None:
        """持续读取 stdin 并解析命令"""
        try:
            for line in sys.stdin:
                if not self._running:
                    break
                line = line.strip()
                if not line:
                    continue

                try:
                    cmd = json.loads(line)
                    self._dispatch(cmd)
                except json.JSONDecodeError:
                    logger.warning(f"无效的 JSON 命令: {line}")
        except Exception as e:
            logger.debug(f"事件接收器退出: {e}")

    def _dispatch(self, cmd: Dict[str, Any]) -> None:
        """分发命令到对应的处理器"""
        command = cmd.get("command", "")
        params = cmd.get("params", {})

        handler = self._command_handlers.get(command)
        if handler:
            try:
                handler(params)
            except Exception as e:
                logger.error(f"命令处理器执行失败: {e}")
        else:
            logger.warning(f"未知命令: {command}")

    def on_command(self, command: str, handler: Callable) -> None:
        """
        注册命令处理器
        :param command: 命令名
        :param handler: 处理函数，接收 params 字典参数
        """
        self._command_handlers[command] = handler

    def send_response(self, command: str, success: bool = True,
                      data: Any = None, error: str = None) -> None:
        """
        向 stdout 写入响应（Electron 可读取）
        """
        resp = {
            "type": "response",
            "command": command,
            "success": success,
            "data": data,
            "error": error
        }
        try:
            print(json.dumps(resp), flush=True)
        except Exception as e:
            logger.error(f"发送响应失败: {e}")

    def stop(self) -> None:
        """停止接收"""
        self._running = False
