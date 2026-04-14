"""
Fatigue Scorer - Multi-index fusion for fatigue assessment.
Combines PERCLOS, EAR, MAR (yawning), and head pose into one fatigue index.
"""

from collections import deque
from typing import Dict, Optional
from detection.perclos import PERCLOS


class FatigueScorer:
    """
    Multi-indicator fatigue scorer.
    Fuses PERCLOS, EAR, MAR, and head pose into a 0~1 fatigue index.
    """

    def __init__(self,
                 perclos_window_seconds: float = 30.0,
                 fps: int = 30,
                 weights: Optional[Dict[str, float]] = None,
                 thresholds: Optional[Dict[str, float]] = None):
        """
        Args:
            perclos_window_seconds: PERCLOS time window
            fps: Camera FPS
            weights: Dict of weights {perclos, ear, mar, pitch}
            thresholds: Dict of thresholds for each indicator
        """
        if weights is None:
            weights = {'perclos': 0.40, 'ear': 0.30, 'mar': 0.15, 'pitch': 0.15}
        if thresholds is None:
            thresholds = {
                'ear': 0.25,
                'mar': 0.6,
                'perclos': 0.15,
                'pitch': 30.0
            }

        self.weights = weights
        self.thresholds = thresholds
        self.fps = fps

        # PERCLOS tracker
        self.perclos = PERCLOS(window_seconds=perclos_window_seconds, fps=fps)

        # Rolling history for other indicators
        history_size = fps * 5  # 5 second rolling window
        self.ear_history = deque(maxlen=history_size)
        self.mar_history = deque(maxlen=history_size)
        self.pitch_history = deque(maxlen=history_size)

    def update(self,
                ear: float,
                mar: float,
                pitch: float,
                is_eye_closed: bool) -> float:
        """
        Update with current frame's indicators.

        Args:
            ear: Eye Aspect Ratio (avg of both eyes)
            mar: Mouth Aspect Ratio
            pitch: Head pitch angle in degrees (positive = looking down)
            is_eye_closed: True if eye is closed

        Returns:
            Fatigue index [0.0, 1.0]
        """
        # Update history
        self.ear_history.append(ear)
        self.mar_history.append(mar)
        self.pitch_history.append(pitch)

        # Update PERCLOS
        self.perclos.update(is_eye_closed)
        perclos_val = self.perclos.get_perclos()

        # Calculate individual scores [0=normal, 1=fatigued]
        p_score = min(perclos_val / max(self.thresholds['perclos'], 0.001), 1.0)

        # EAR score: lower EAR = more fatigued
        e_score = 1.0 - min(ear / max(self.thresholds['ear'], 0.001), 1.0)

        # MAR score: higher MAR = more fatigued (yawning)
        m_score = min(mar / max(self.thresholds['mar'], 0.001), 1.0)

        # Pitch score: larger absolute pitch = possible nodding
        pitch_score = min(abs(pitch) / max(self.thresholds['pitch'], 0.001), 1.0)

        # Weighted fusion
        fatigue = (
            self.weights['perclos'] * p_score +
            self.weights['ear'] * e_score +
            self.weights['mar'] * m_score +
            self.weights['pitch'] * pitch_score
        )

        return float(min(max(fatigue, 0.0), 1.0))

    def get_stats(self) -> Dict:
        """Get current indicator statistics"""
        return {
            'perclos': self.perclos.get_perclos(),
            'ear_avg': sum(self.ear_history) / max(len(self.ear_history), 1),
            'mar_avg': sum(self.mar_history) / max(len(self.mar_history), 1),
            'pitch_avg': sum(self.pitch_history) / max(len(self.pitch_history), 1),
        }

    def reset(self) -> None:
        """Reset all state"""
        self.perclos.reset()
        self.ear_history.clear()
        self.mar_history.clear()
        self.pitch_history.clear()
