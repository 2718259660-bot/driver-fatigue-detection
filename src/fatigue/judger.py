"""
Fatigue Judger - State machine for fatigue level determination.
Applies thresholds with anti-chattering to prevent rapid state switching.
"""

from typing import Optional
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))


class FatigueJudger:
    """
    Fatigue state classifier with anti-chattering.
    Maps fatigue index to: normal / mild / severe
    """

    def __init__(self,
                 mild_threshold: float = 0.4,
                 severe_threshold: float = 0.7,
                 stable_frames: int = 3):
        """
        Args:
            mild_threshold: Fatigue index above this = mild fatigue
            severe_threshold: Fatigue index above this = severe fatigue
            stable_frames: Consecutive frames needed before state change
        """
        self.mild_threshold = mild_threshold
        self.severe_threshold = severe_threshold
        self.stable_frames = stable_frames

        self._last_state = 'normal'
        self._state_counter = 0
        self._total_frames = 0

    def judge(self, fatigue_index: float) -> str:
        """
        Determine fatigue state from fatigue index.

        Args:
            fatigue_index: Fatigue score [0.0, 1.0]

        Returns:
            State: 'normal' | 'mild' | 'severe'
        """
        self._total_frames += 1

        # Determine raw state
        if fatigue_index >= self.severe_threshold:
            raw_state = 'severe'
        elif fatigue_index >= self.mild_threshold:
            raw_state = 'mild'
        else:
            raw_state = 'normal'

        # Anti-chattering: only change state after N consecutive frames
        if raw_state == self._last_state:
            self._state_counter += 1
        else:
            self._state_counter = 1
            self._last_state = raw_state

        if self._state_counter >= self.stable_frames:
            return raw_state
        else:
            # Not enough consecutive frames, keep previous state
            return self._last_state

    def judge_raw(self, fatigue_index: float) -> str:
        """
        Raw judgment without anti-chattering.
        Useful for debugging.
        """
        if fatigue_index >= self.severe_threshold:
            return 'severe'
        elif fatigue_index >= self.mild_threshold:
            return 'mild'
        return 'normal'

    def get_state_info(self) -> dict:
        """Get detailed state machine info"""
        return {
            'current_state': self._last_state,
            'consecutive_frames': self._state_counter,
            'total_frames': self._total_frames,
            'mild_threshold': self.mild_threshold,
            'severe_threshold': self.severe_threshold
        }

    def reset(self) -> None:
        """Reset state machine"""
        self._last_state = 'normal'
        self._state_counter = 0
        self._total_frames = 0
