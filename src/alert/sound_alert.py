"""
声音告警模块
使用 pygame 或 winsound 播放告警音效
"""

import time
import threading
from pathlib import Path


class SoundAlert:
    """
    声音告警播放器
    自动选择 pygame 或 winsound（Windows）
    """

    def __init__(self, sound_file: str = None, volume: float = 0.8, duration: float = 3.0):
        """
        :param sound_file: WAV 音效文件路径（绝对路径或相对路径）
        :param volume: 音量 0.0 ~ 1.0
        :param duration: 播放持续时长（秒）
        """
        self.sound_file = sound_file
        self.volume = volume
        self.duration = duration
        self._player = None
        self._init_player()

    def _init_player(self):
        """初始化音频播放器"""
        # 优先尝试 pygame
        try:
            import pygame
            pygame.mixer.init()
            self._player = 'pygame'
        except ImportError:
            # 回退到 winsound（仅 Windows）
            import platform
            if platform.system() == 'Windows':
                self._player = 'winsound'
            else:
                self._player = None

    def play(self) -> None:
        """播放告警音（异步，不阻塞主循环）"""
        if self._player is None:
            print("无可用的音频播放器")
            return

        if self._player == 'pygame':
            self._play_pygame()
        elif self._player == 'winsound':
            self._play_winsound()

    def _play_pygame(self):
        """使用 pygame 播放"""
        def _play():
            try:
                import pygame
                if not Path(self.sound_file).exists():
                    # 生成简单的蜂鸣音作为备用
                    print(f"警告: 音效文件不存在: {self.sound_file}")
                    return

                pygame.mixer.init()
                sound = pygame.mixer.Sound(self.sound_file)
                sound.set_volume(self.volume)
                sound.play()
                time.sleep(self.duration)
            except Exception as e:
                print(f"pygame 播放失败: {e}")

        thread = threading.Thread(target=_play, daemon=True)
        thread.start()

    def _play_winsound(self):
        """使用 winsound 播放（Windows 蜂鸣）"""
        def _play():
            try:
                import winsound
                import platform
                if platform.system() != 'Windows':
                    return
                # winsound 只能播放系统音效，使用简单蜂鸣
                winsound.Beep(880, int(self.duration * 500))  # A5 音，duration ms
            except Exception as e:
                print(f"winsound 播放失败: {e}")

        thread = threading.Thread(target=_play, daemon=True)
        thread.start()
