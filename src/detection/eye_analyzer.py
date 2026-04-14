"""
Eye state analyzer using MediaPipe Face Mesh landmarks.
Calculates Eye Aspect Ratio (EAR) for blink and fatigue detection.
"""

import numpy as np
from typing import Dict, List, Tuple, Optional


class EyeAnalyzer:
    """
    Eye state analyzer using facial landmarks from MediaPipe Face Mesh.
    Calculates EAR (Eye Aspect Ratio) to detect blinks and eye closure.
    """

    # Landmark indices for EAR calculation (MediaPipe Face Mesh)
    # Left eye: [p1, p2, p3, p4, p5, p6] - horizontal + vertical
    LEFT_EYE_INDICES = [362, 385, 387, 263, 373, 380]
    RIGHT_EYE_INDICES = [33, 160, 158, 133, 153, 144]

    def __init__(self, ear_threshold: float = 0.25, closed_threshold: float = 0.2):
        """
        Args:
            ear_threshold: EAR below this = eye potentially closed
            closed_threshold: EAR below this = definitely closed
        """
        self.ear_threshold = ear_threshold
        self.closed_threshold = closed_threshold

    def _distance_2d(self, p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
        """Euclidean distance between two 2D points"""
        return np.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)

    def _distance_3d(self, p1: Tuple[float, float, float], p2: Tuple[float, float, float]) -> float:
        """Euclidean distance between two 3D points"""
        return np.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2 + (p1[2] - p2[2])**2)

    def calculate_ear(self, landmarks: List[Tuple[float, float, float]],
                     image_w: int, image_h: int) -> Tuple[float, float]:
        """
        Calculate Eye Aspect Ratio for both eyes.

        EAR = (|p2-p6| + |p3-p5|) / (2 * |p1-p4|)

        Args:
            landmarks: List of 468 landmark tuples (x, y, z) in normalized [0, 1]
            image_w: Image width in pixels
            image_h: Image height in pixels

        Returns:
            (left_ear, right_ear) tuple
        """
        def ear_for_eye(indices):
            """Calculate EAR for one eye given landmark indices"""
            pts = [landmarks[i] for i in indices]
            # Convert to pixel coords
            pts = [(p[0] * image_w, p[1] * image_h) for p in pts]

            # EAR formula: vertical distances / (2 * horizontal distance)
            # p1=left corner, p4=right corner (horizontal)
            # p2,p3=upper lid, p5,p6=lower lid (vertical)
            A = self._distance_2d(pts[1], pts[5])  # |p2-p6| upper-lower
            B = self._distance_2d(pts[2], pts[4])  # |p3-p5| upper-lower
            C = self._distance_2d(pts[0], pts[3])  # |p1-p4| horizontal

            if C == 0:
                return 0.0

            ear = (A + B) / (2.0 * C)
            return ear

        left_ear = ear_for_eye(self.LEFT_EYE_INDICES)
        right_ear = ear_for_eye(self.RIGHT_EYE_INDICES)

        return left_ear, right_ear

    def is_eye_closed(self, ear: float) -> bool:
        """Check if eye is closed based on EAR"""
        return ear < self.closed_threshold

    def is_eye_partially_closed(self, ear: float) -> bool:
        """Check if eye is partially closed"""
        return ear < self.ear_threshold

    def get_open_ratio(self, ear: float) -> float:
        """
        Get normalized eye open ratio [0=closed, 1=fully open]
        """
        if ear >= self.ear_threshold:
            # Above threshold = open, map to [threshold, threshold*2] -> [0.5, 1.0]
            ratio = 0.5 + 0.5 * min((ear - self.ear_threshold) / (self.ear_threshold + 0.1), 1.0)
        else:
            # Below threshold = closed, map to [0, threshold] -> [0, 0.5]
            ratio = 0.5 * (ear / self.ear_threshold)
        return max(0.0, min(1.0, ratio))

    def analyze(self, face: Dict) -> Dict[str, float]:
        """
        Analyze eye state from a face detection result.

        Args:
            face: Face result dict from FaceMeshDetector.detect()

        Returns:
            Dict with:
            - left_ear: Left eye EAR
            - right_ear: Right eye EAR
            - avg_ear: Average EAR of both eyes
            - is_closed: True if average EAR < closed_threshold
            - open_ratio: Normalized eye open ratio
        """
        landmarks = face['landmarks']
        w, h = face['w'], face['h']

        left_ear, right_ear = self.calculate_ear(landmarks, w, h)
        avg_ear = (left_ear + right_ear) / 2.0

        return {
            'left_ear': left_ear,
            'right_ear': right_ear,
            'avg_ear': avg_ear,
            'is_closed': self.is_eye_closed(avg_ear),
            'open_ratio': self.get_open_ratio(avg_ear)
        }
