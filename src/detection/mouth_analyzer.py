"""
Mouth state analyzer using MediaPipe Face Mesh landmarks.
Detects yawning and mouth opening via MAR (Mouth Aspect Ratio).
"""

import numpy as np
from typing import Dict, List, Tuple
import time


class MouthAnalyzer:
    """
    Mouth state analyzer for yawning and mouth opening detection.
    Uses MAR (Mouth Aspect Ratio) based on upper/lower lip distances.
    """

    # Key mouth landmark indices (MediaPipe Face Mesh)
    # Upper inner lip: 13 (top center)
    # Lower inner lip: 14 (bottom center)
    # Left corner: 61
    # Right corner: 291
    UPPER_LIP_INNER = 13
    LOWER_LIP_INNER = 14
    MOUTH_LEFT = 61
    MOUTH_RIGHT = 291

    # Alternative outer lip points for wider detection
    UPPER_LIP_OUTER = 0
    LOWER_LIP_OUTER = 17

    def __init__(self, mar_threshold: float = 0.6, yawn_min_duration: float = 1.0):
        """
        Args:
            mar_threshold: MAR above this = mouth significantly open
            yawn_min_duration: Minimum seconds of sustained mouth open = yawn
        """
        self.mar_threshold = mar_threshold
        self.yawn_min_duration = yawn_min_duration
        self._yawn_start_time: float = 0.0
        self._is_yawning: bool = False
        self._mouth_open_start: float = 0.0
        self._was_open: bool = False

    def _distance_2d(self, p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
        """2D Euclidean distance between two points (pixel coords)"""
        return np.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)

    def calculate_mar(self, landmarks: List[Tuple[float, float, float]],
                      image_w: int, image_h: int) -> float:
        """
        Calculate Mouth Aspect Ratio (MAR).

        MAR = vertical_distance / horizontal_distance
            = |upper_lip - lower_lip| / |left_corner - right_corner|

        Args:
            landmarks: List of 468 landmark tuples (x, y, z)
            image_w: Image width in pixels
            image_h: Image height in pixels

        Returns:
            MAR value (higher = more open)
        """
        pts = {i: landmarks[i] for i in [
            self.UPPER_LIP_INNER, self.LOWER_LIP_INNER,
            self.MOUTH_LEFT, self.MOUTH_RIGHT
        ]}

        # Convert to pixel coords
        upper = (pts[self.UPPER_LIP_INNER][0] * image_w,
                 pts[self.UPPER_LIP_INNER][1] * image_h)
        lower = (pts[self.LOWER_LIP_INNER][0] * image_w,
                 pts[self.LOWER_LIP_INNER][1] * image_h)
        left = (pts[self.MOUTH_LEFT][0] * image_w,
                pts[self.MOUTH_LEFT][1] * image_h)
        right = (pts[self.MOUTH_RIGHT][0] * image_w,
                 pts[self.MOUTH_RIGHT][1] * image_h)

        # Vertical distance (mouth opening)
        vertical = self._distance_2d(upper, lower)

        # Horizontal distance (mouth width)
        horizontal = self._distance_2d(left, right)

        if horizontal == 0:
            return 0.0

        mar = vertical / horizontal
        return mar

    def is_mouth_open(self, mar: float) -> bool:
        """Check if mouth is significantly open"""
        return mar > self.mar_threshold

    def analyze(self, face: Dict) -> Dict:
        """
        Analyze mouth state from face detection result.

        Returns:
            Dict with:
            - mar: Mouth Aspect Ratio
            - is_open: True if significantly open
            - is_yawning: True if yawning detected (sustained open)
            - yawn_duration: Seconds of current yawn (0 if not yawning)
        """
        landmarks = face['landmarks']
        w, h = face['w'], face['h']

        mar = self.calculate_mar(landmarks, w, h)
        is_open = self.is_mouth_open(mar)

        now = time.time()

        # Yawn detection: sustained mouth open for > yawn_min_duration
        if is_open and not self._was_open:
            self._mouth_open_start = now
        elif not is_open:
            self._was_open = False
            self._is_yawning = False

        if is_open:
            duration = now - self._mouth_open_start
            if duration >= self.yawn_min_duration:
                self._is_yawning = True
            self._was_open = True
        else:
            self._is_yawning = False
            duration = 0.0

        return {
            'mar': mar,
            'is_open': is_open,
            'is_yawning': self._is_yawning,
            'yawn_duration': duration if self._is_yawning else 0.0,
            'open_degree': min(mar / (self.mar_threshold * 1.5), 1.0)
        }

    def reset(self):
        """Reset yawn detection state"""
        self._is_yawning = False
        self._was_open = False
        self._mouth_open_start = 0.0
