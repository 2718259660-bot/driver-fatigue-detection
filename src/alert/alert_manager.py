"""
告警管理器
统一调度声音告警、日志记录，防告警风暴
"""

import time
from pathlib import Path
from typing import Optional, Tuple

from .sound_alert import SoundAlert
from .alert_logger import AlertLogger


class AlertManager:
    """
    统一告警管理器
    接收疲劳指数，判断是否触发告警
    防告警风暴：最小间隔内不重复告警
    """

    def __init__(self, alert_config: dict, project_root: Path, perclos_threshold: float):
        """
        :param alert_config: 告警配置字典
        :param project_root: 项目根目录
        :param perclos_threshold: PERCLOS 阈值
        """
        self.config = alert_config
        self.enabled = alert_config.get('alert', {}).get('enabled', True)

        # 声音告警
        sound_cfg = alert_config.get('alert', {}).get('sound', {})
        self.sound_enabled = sound_cfg.get('enabled', True) and self.enabled
        if self.sound_enabled:
            sound_file = sound_cfg.get('sound_file', 'data/alert_sounds/warning.wav')
            sound_path = project_root / sound_file if not Path(sound_file).is_absolute() else Path(sound_file)
            volume = sound_cfg.get('volume', 0.8)
            duration = sound_cfg.get('duration_seconds', 3)
            self.sound_alert = SoundAlert(str(sound_path), volume=volume, duration=duration)
        else:
            self.sound_alert = None

        # 日志记录
        log_cfg = alert_config.get('alert', {}).get('logging', {})
        self.logging_enabled = log_cfg.get('enabled', True) and self.enabled
        if self.logging_enabled:
            output_dir = log_cfg.get('output_dir', 'outputs/alerts')
            self.alert_logger = AlertLogger(str(project_root / output_dir))
        else:
            self.alert_logger = None

        # 防告警风暴
        self.min_interval = alert_config.get('alert', {}).get('min_interval_seconds', 3)
        self.last_alert_time = 0.0
        self.last_state = "normal"

        # 当前状态
        self.perclos_threshold = perclos_threshold

    def check_and_alert(self, fatigue_index: float, state: str,
                        face_box: Optional[Tuple] = None) -> bool:
        """
        检查是否需要触发告警
        :param fatigue_index: 当前疲劳指数
        :param state: 当前疲劳状态 ("normal" | "mild" | "severe")
        :param face_box: 人脸边界框（可选）
        :return: True 表示触发了告警
        """
        if not self.enabled:
            return False

        # 只有在疲劳状态且人脸被检测到时才告警
        if state == "normal" or face_box is None:
            return False

        # 检查告警间隔
        now = time.time()
        if now - self.last_alert_time < self.min_interval:
            return False

        # 重度疲劳立即告警
        if state == "severe":
            self._trigger_alert(fatigue_index, state, face_box)
            return True

        # 轻度疲劳也告警（可配置）
        if state == "mild":
            self._trigger_alert(fatigue_index, state, face_box)
            return True

        return False

    def _trigger_alert(self, fatigue_index: float, state: str,
                     face_box: Optional[Tuple]) -> None:
        """触发告警"""
        self.last_alert_time = time.time()
        self.last_state = state

        # 声音告警
        if self.sound_enabled and self.sound_alert:
            try:
                self.sound_alert.play()
            except Exception as e:
                print(f"声音告警播放失败: {e}")

        # 日志记录
        if self.logging_enabled and self.alert_logger:
            try:
                self.alert_logger.log(fatigue_index, state, face_box)
            except Exception as e:
                print(f"告警日志记录失败: {e}")

    def set_enabled(self, enabled: bool) -> None:
        """开关告警"""
        self.enabled = enabled

    def set_mute(self, muted: bool) -> None:
        """静音"""
        self.sound_enabled = not muted

    def get_last_alert_time(self) -> float:
        """获取上次告警时间"""
        return self.last_alert_time
