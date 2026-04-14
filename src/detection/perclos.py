"""
PERCLOS (Percentage of Eye Closure) calculator.
Measures the proportion of time in a window where eyes are closed.
Industry-standard fatigue metric: PERCLOS > 0.15 indicates fatigue.
"""

import time
from collections import deque
from typing import Deque


class PERCLOS:
    """
    PERCLOS fatigue detector.
    Tracks eye closure over a rolling time window.
    """

    def __init__(self, window_seconds: float = 30.0, fps: int = 30):
        """
        Args:
            window_seconds: Size of the rolling time window (seconds)
            fps: Camera frames per second (for calculating frame capacity)
        """
        self.window_seconds = window_seconds
        self.fps = fps
        self.frame_window = int(window_seconds * fps)

        # Rolling records: each entry is (timestamp, is_closed_bool)
        self._records: Deque = deque(maxlen=self.frame_window)

        # For precise time-based PERCLOS
        self._timestamps: Deque = deque(maxlen=self.frame_window)

    def update(self, is_eye_closed: bool) -> None:
        """
        Record one frame's eye closure state.

        Args:
            is_eye_closed: True if eye is closed this frame
        """
        now = time.time()
        self._records.append(is_eye_closed)
        self._timestamps.append(now)

    def get_perclos(self) -> float:
        """
        Get current PERCLOS value.

        Returns:
            Proportion of closed time in the window [0.0, 1.0]
            e.g., 0.15 = 15% of time eyes were closed
        """
        if len(self._records) < 2:
            return 0.0

        # Time-based PERCLOS (more accurate)
        now = time.time()
        cutoff = now - self.window_seconds

        valid_records = [(ts, closed) for ts, closed in
                         zip(self._timestamps, self._records) if ts >= cutoff]

        if not valid_records:
            return 0.0

        closed_count = sum(1 for _, closed in valid_records if closed)
        return closed_count / len(valid_records)

    def get_eye_open_ratio(self) -> float:
        """
        Get proportion of time eyes were open (1 - PERCLOS).

        Returns:
            Proportion of open time [0.0, 1.0]
        """
        return 1.0 - self.get_perclos()

    def reset(self) -> None:
        """Clear all history"""
        self._records.clear()
        self._timestamps.clear()

    def get_stats(self) -> dict:
        """Get detailed statistics"""
        perclos = self.get_perclos()
        total = len(self._records)
        closed = sum(1 for v in self._records if v)
        open_ = total - closed

        return {
            'perclos': perclos,
            'eye_open_ratio': 1.0 - perclos,
            'total_frames': total,
            'closed_frames': closed,
            'open_frames': open_,
            'window_seconds': self.window_seconds
        }
