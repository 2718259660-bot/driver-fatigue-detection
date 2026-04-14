"""
Face Mesh detection using MediaPipe Tasks API (v0.10+).
Extracts 478 facial landmarks for eye, mouth, and head pose analysis.
Uses FaceLandmarker from mediapipe.tasks.python.vision.
"""

import cv2
import numpy as np
from typing import Optional, List, Tuple, Dict, Any
from pathlib import Path


class FaceMeshDetector:
    """
    MediaPipe FaceLandmarker wrapper for real-time facial landmark detection.
    Provides 478 landmarks per face using the new Tasks API.
    """

    # Landmark indices for left and right eyes
    LEFT_EYE_INDICES = [362, 385, 387, 263, 373, 380]
    RIGHT_EYE_INDICES = [33, 160, 158, 133, 153, 144]

    # Landmark indices for mouth
    MOUTH_INDICES = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270]

    def __init__(self,
                 max_num_faces: int = 1,
                 refine_landmarks: bool = True,
                 min_detection_confidence: float = 0.5,
                 min_tracking_confidence: float = 0.5):
        try:
            import mediapipe as mp
            from mediapipe.tasks.python.vision import FaceLandmarker
            from mediapipe.tasks.python.vision import FaceLandmarkerOptions
            from mediapipe.tasks.python.core import base_options as mp_base
            from mediapipe.tasks.python.vision import RunningMode
            self.mp = mp
            self.FaceLandmarker = FaceLandmarker
            self.FaceLandmarkerOptions = FaceLandmarkerOptions
            self.base_options = mp_base
            self.RunningMode = RunningMode
        except ImportError as e:
            raise ImportError(
                "MediaPipe not installed. Run: pip install mediapipe>=0.10"
            ) from e

        # Find or download model file
        project_root = Path(__file__).parent.parent.parent
        model_path = project_root / "models" / "face_landmarker.task"

        if not model_path.exists():
            print(f"[FaceMesh] Downloading face landmarker model...")
            self._download_model(model_path)

        # Create FaceLandmarker
        base_opts = self.base_options.BaseOptions(model_asset_path=str(model_path))
        options = self.FaceLandmarkerOptions(
            base_options=base_opts,
            num_faces=max_num_faces,
            running_mode=self.RunningMode.VIDEO,
            min_face_detection_confidence=min_detection_confidence,
            min_face_presence_confidence=min_tracking_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )
        self.detector = self.FaceLandmarker.create_from_options(options)
        self._last_timestamp_ms = 0
        print("[FaceMesh] FaceLandmarker initialized")

    def _download_model(self, dest_path: Path) -> None:
        import urllib.request
        url = (
            "https://storage.googleapis.com/mediapipe-models/"
            "face_landmarker/face_landmarker/float16/1/"
            "face_landmarker.task"
        )
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(url, str(dest_path))

    def detect(self, frame: np.ndarray, timestamp_ms: int = 0) -> Optional[List[Dict[str, Any]]]:
        """Detect face landmarks in a frame."""
        from mediapipe.tasks.python.vision.core import image as mp_image

        # Convert BGR to RGB
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # Create MediaPipe Image (expects uint8 RGB)
        mp_img = mp_image.Image(image_format=mp_image.ImageFormat.SRGB, data=rgb)

        # Timestamp for video mode
        timestamp_ms = self._last_timestamp_ms + 33
        self._last_timestamp_ms = timestamp_ms

        result = self.detector.detect_for_video(mp_img, timestamp_ms)

        if not result.face_landmarks or len(result.face_landmarks) == 0:
            return None

        faces = []
        h, w = frame.shape[:2]

        for face_landmarks in result.face_landmarks:
            landmarks = [(lm.x, lm.y, lm.z) for lm in face_landmarks]

            xs = [lm.x for lm in face_landmarks]
            ys = [lm.y for lm in face_landmarks]
            x1 = int(min(xs) * w)
            y1 = int(min(ys) * h)
            x2 = int(max(xs) * w)
            y2 = int(max(ys) * h)

            cx = (x1 + x2) / 2 / w
            cy = (y1 + y2) / 2 / h

            faces.append({
                'landmarks': landmarks,
                'bounding_box': (x1, y1, x2, y2),
                'face_center': (cx, cy),
                'h': h,
                'w': w
            })

        return faces

    def get_eye_landmarks(self, face: Dict, side: str = "left") -> List[Tuple]:
        indices = self.LEFT_EYE_INDICES if side == "left" else self.RIGHT_EYE_INDICES
        return [face['landmarks'][i] for i in indices]

    def get_mouth_landmarks(self, face: Dict) -> List[Tuple]:
        return [face['landmarks'][i] for i in self.MOUTH_INDICES]

    def draw_landmarks(self, frame: np.ndarray, face: Dict) -> np.ndarray:
        annotated = frame.copy()
        h, w = frame.shape[:2]

        for i, (x, y, z) in enumerate(face['landmarks']):
            px, py = int(x * w), int(y * h)
            if i in self.LEFT_EYE_INDICES or i in self.RIGHT_EYE_INDICES:
                color = (0, 255, 0)
            elif i in self.MOUTH_INDICES:
                color = (0, 0, 255)
            else:
                color = (80, 80, 80)
            cv2.circle(annotated, (px, py), 1, color, -1)

        x1, y1, x2, y2 = face['bounding_box']
        cv2.rectangle(annotated, (x1, y1), (x2, y2), (0, 255, 0), 1)
        return annotated

    def close(self):
        if hasattr(self.detector, 'close'):
            self.detector.close()
