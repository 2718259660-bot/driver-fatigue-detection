"""
日志管理模块
基于 loguru，提供统一格式的日志输出
"""

import sys
import logging
from pathlib import Path
from loguru import logger as _logger


def setup_logger(name: str = "app", level: str = "INFO",
                log_dir: str = "outputs/logs") -> "logger":
    """
    配置 loguru 日志系统
    :param name: logger 名称
    :param level: 日志级别
    :param log_dir: 日志文件输出目录
    :return: 配置好的 logger 对象
    """
    # 移除默认的 stderr 输出（重新配置）
    _logger.remove()

    # 获取或创建 logger
    log = _logger

    # 控制台输出（带颜色）
    log.add(
        sys.stderr,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
               "<level>{level: <8}</level> | "
               "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
               "<level>{message}</level>",
        level=level,
        colorize=True
    )

    # 文件输出（带轮转）
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    log.add(
        str(log_path / "app_{time:YYYY-MM-DD}.log"),
        rotation="10 MB",
        retention=3,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
        level=level,
        enqueue=True
    )

    return log


# 默认 logger
log = setup_logger()
