"""
告警日志记录器
将每次告警事件记录到 JSON 文件
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple


class AlertLogger:
    """
    告警日志记录器
    按日期分文件存储 JSON 格式的告警记录
    """

    def __init__(self, output_dir: str = "outputs/alerts"):
        """
        :param output_dir: 告警日志输出目录
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def log(self, fatigue_index: float, state: str,
            face_box: Optional[Tuple] = None) -> None:
        """
        记录一次告警事件
        :param fatigue_index: 疲劳指数
        :param state: 疲劳状态
        :param face_box: 人脸边界框 (x1, y1, x2, y2)
        """
        now = datetime.now()
        date_str = now.strftime("%Y-%m-%d")
        time_str = now.strftime("%H:%M:%S.%f")[:-3]

        # 构建日志条目
        entry = {
            "timestamp": time_str,
            "fatigue_index": round(fatigue_index, 4),
            "state": state,
            "face_detected": face_box is not None
        }

        if face_box:
            entry["face_box"] = {
                "x1": face_box[0],
                "y1": face_box[1],
                "x2": face_box[2],
                "y2": face_box[3]
            }

        # 追加写入当日日志文件
        log_file = self.output_dir / f"{date_str}.jsonl"
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def get_today_count(self) -> int:
        """获取今日告警次数"""
        date_str = datetime.now().strftime("%Y-%m-%d")
        log_file = self.output_dir / f"{date_str}.jsonl"
        if not log_file.exists():
            return 0

        with open(log_file, "r", encoding="utf-8") as f:
            return sum(1 for _ in f)

    def get_recent_alerts(self, count: int = 10) -> list:
        """获取最近 N 条告警记录"""
        date_str = datetime.now().strftime("%Y-%m-%d")
        log_file = self.output_dir / f"{date_str}.jsonl"
        if not log_file.exists():
            return []

        alerts = []
        with open(log_file, "r", encoding="utf-8") as f:
            lines = f.readlines()
            for line in lines[-count:]:
                try:
                    alerts.append(json.loads(line.strip()))
                except json.JSONDecodeError:
                    continue
        return alerts
