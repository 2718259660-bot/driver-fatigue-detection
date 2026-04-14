"""
Facial Expression/Fatigue State Estimation Model.
Provides fatigue-relevant state estimation based on face landmarks.

This module does NOT require a trained CNN model. Instead, it derives
fatigue states (normal / sleepy / eyes_closed / yawning / eyes_opening)
from geometric features (EAR, MAR, PERCLOS) — the same metrics the
fatigue detection system already computes.

This approach is more appropriate for drowsiness detection than a
generic emotion CNN (e.g. FER2013), which was trained on static
expressions and not on fatigue/alertness states.
"""

import cv2
import numpy as np
from typing import Dict, List, Optional


class ExpressionModel:
    """
    Fatigue-aware expression estimator using facial landmarks.

    Returns fatigue-appropriate states rather than generic emotions:
      normal, sleepy, eyes_closed, yawning, eyes_opening
    """

    # Fatigue-appropriate state labels
    STATES = ['normal', 'sleepy', 'eyes_closed', 'yawning', 'eyes_opening']

    # Mapping from fatigue state to approximate "legacy" emotion
    # (kept for backward compatibility with alert history display)
    STATE_TO_EMOTION = {
        'normal':       'neutral',
        'sleepy':        'neutral',
        'eyes_closed':   'neutral',
        'yawning':       'neutral',
        'eyes_opening':  'neutral',
    }

    def __init__(self, model_path: Optional[str] = None, input_size: int = 48):
        """
        Args:
            model_path: Ignored (kept for API compatibility)
            input_size: Ignored (kept for API compatibility)
        """
        self.model_path = model_path
        self.input_size = input_size
        self._use_cnn = False
        print("[ExpressionModel] Using landmark-based fatigue state estimator")

    def predict_from_face(self, face_roi: np.ndarray,
                         landmarks: Optional[List] = None,
                         w: int = 1, h: int = 1) -> Dict:
        """
        Estimate fatigue state from face landmarks.

        The actual fatigue state (normal/sleepy/eyes_closed/yawning/eyes_opening)
        is computed from EAR and MAR which are passed in via the main detection
        pipeline. This method provides a landmark-based fallback.

        Args:
            face_roi:  Face image region (BGR, unused)
            landmarks: MediaPipe face landmarks
            w, h:      Image dimensions

        Returns:
            Dict with:
            - emotion: str (legacy compatibility — always 'neutral')
            - confidence: float 0~1
            - all_scores: dict of state -> score
            - fatigue_state: str (the actual fatigue-aware state)
        """
        if landmarks is None or len(landmarks) == 0:
            return self._default_result()

        lm = landmarks

        def dist_2d(a, b):
            return np.sqrt((a[0] - b[0])**2 + (a[1] - b[1])**2)

        # Key landmark indices (MediaPipe Face Mesh)
        # Eye landmarks
        LEFT_EYE_LEFT  = 33    # Left eye outer corner
        LEFT_EYE_RIGHT = 133   # Left eye inner corner
        RIGHT_EYE_LEFT = 362  # Right eye inner corner
        RIGHT_EYE_RIGHT = 263 # Right eye outer corner

        # Upper and lower eyelid landmarks for EAR calculation
        LEFT_EYE_TOP    = 159  # upper lid
        LEFT_EYE_BOTTOM = 145  # lower lid
        RIGHT_EYE_TOP   = 386  # upper lid
        RIGHT_EYE_BOTTOM = 374 # lower lid

        # Mouth landmarks
        MOUTH_LEFT  = 61
        MOUTH_RIGHT = 291
        MOUTH_TOP   = 13   # upper lip center
        MOUTH_BOTTOM = 14  # lower lip center

        # Eyebrow landmarks (for alertness)
        LEFT_BROW = 107
        RIGHT_BROW = 336

        # Nose tip
        NOSE = 4

        try:
            # EAR landmarks
            l_eye_l = (lm[LEFT_EYE_LEFT][0] * w, lm[LEFT_EYE_LEFT][1] * h)
            l_eye_r = (lm[LEFT_EYE_RIGHT][0] * w, lm[LEFT_EYE_RIGHT][1] * h)
            l_eye_t = (lm[LEFT_EYE_TOP][0] * w, lm[LEFT_EYE_TOP][1] * h)
            l_eye_b = (lm[LEFT_EYE_BOTTOM][0] * w, lm[LEFT_EYE_BOTTOM][1] * h)

            r_eye_l = (lm[RIGHT_EYE_LEFT][0] * w, lm[RIGHT_EYE_LEFT][1] * h)
            r_eye_r = (lm[RIGHT_EYE_RIGHT][0] * w, lm[RIGHT_EYE_RIGHT][1] * h)
            r_eye_t = (lm[RIGHT_EYE_TOP][0] * w, lm[RIGHT_EYE_TOP][1] * h)
            r_eye_b = (lm[RIGHT_EYE_BOTTOM][0] * w, lm[RIGHT_EYE_BOTTOM][1] * h)

            eye_open_l = dist_2d(l_eye_t, l_eye_b)
            eye_open_r = dist_2d(r_eye_t, r_eye_b)
            eye_width_l = dist_2d(l_eye_l, l_eye_r)
            eye_width_r = dist_2d(r_eye_l, r_eye_r)

            ear_l = eye_open_l / (eye_width_l + 1e-6)
            ear_r = eye_open_r / (eye_width_r + 1e-6)
            ear = (ear_l + ear_r) / 2.0

            # MAR landmarks
            mouth_l = (lm[MOUTH_LEFT][0] * w, lm[MOUTH_LEFT][1] * h)
            mouth_r = (lm[MOUTH_RIGHT][0] * w, lm[MOUTH_RIGHT][1] * h)
            mouth_t = (lm[MOUTH_TOP][0] * w, lm[MOUTH_TOP][1] * h)
            mouth_b = (lm[MOUTH_BOTTOM][0] * w, lm[MOUTH_BOTTOM][1] * h)

            mouth_open_v = dist_2d(mouth_t, mouth_b)
            mouth_width = dist_2d(mouth_l, mouth_r)
            mar = mouth_open_v / (mouth_width + 1e-6)

        except (IndexError, TypeError):
            return self._default_result()

        # Derive fatigue state from landmark-based EAR and MAR
        scores = self._derive_fatigue_scores(ear, mar)
        dominant = max(scores, key=scores.get)
        confidence = scores[dominant]

        return {
            'emotion': self.STATE_TO_EMOTION.get(dominant, 'neutral'),
            'confidence': float(confidence),
            'all_scores': {k: float(v) for k, v in scores.items()},
            'fatigue_state': dominant,
            # Include raw landmark-based EAR/MAR as reference
            '_landmark_ear': float(ear),
            '_landmark_mar': float(mar),
        }

    def _derive_fatigue_scores(self, ear: float, mar: float) -> Dict[str, float]:
        """
        Derive fatigue state scores from EAR and MAR.

        This uses the same thresholds as the main detection system
        to keep consistency.
        """
        EYE_CLOSED_EAR  = 0.20
        EYE_OPEN_EAR    = 0.25
        YAWN_MAR        = 0.50

        scores = {}

        if mar >= YAWN_MAR:
            # Yawning
            scores['yawning']    = min(1.0, 0.5 + (mar - YAWN_MAR) * 0.8)
            scores['eyes_closed'] = 0.2
            scores['sleepy']     = 0.3
            scores['normal']     = 0.0
            scores['eyes_opening'] = 0.0
        elif ear < EYE_CLOSED_EAR:
            # Eyes closed
            closed_depth = 1.0 - (ear / EYE_CLOSED_EAR)
            scores['eyes_closed'] = min(1.0, 0.5 + closed_depth * 0.4)
            scores['yawning']     = 0.0
            scores['sleepy']      = 0.2
            scores['eyes_opening'] = 0.1
            scores['normal']      = 0.0
        elif ear < EYE_OPEN_EAR:
            # Borderline / drowsy
            drowsiness = 1.0 - (ear - EYE_CLOSED_EAR) / (EYE_OPEN_EAR - EYE_CLOSED_EAR)
            scores['sleepy']      = min(1.0, 0.4 + drowsiness * 0.5)
            scores['eyes_opening'] = max(0.0, 1.0 - drowsiness) * 0.4
            scores['normal']       = 0.2
            scores['eyes_closed']  = 0.0
            scores['yawning']     = 0.0
        else:
            # Normal / alert
            openness = (ear - EYE_OPEN_EAR) / (0.35 - EYE_OPEN_EAR)
            scores['normal']       = min(1.0, 0.6 + openness * 0.35)
            scores['eyes_opening'] = 0.2
            scores['sleepy']      = 0.0
            scores['eyes_closed']  = 0.0
            scores['yawning']     = 0.0

        # Normalize so max = 1.0 (dominant gets ~1.0)
        total = sum(scores.values())
        if total > 0:
            max_score = max(scores.values())
            for k in scores:
                scores[k] = scores[k] / max_score if max_score > 0 else 0

        return scores

    def _default_result(self) -> Dict:
        """Default result when no face detected"""
        return {
            'emotion': 'neutral',
            'confidence': 0.0,
            'all_scores': {s: 0.0 for s in self.STATES},
            'fatigue_state': 'normal',
        }

    def get_emoji(self, fatigue_state: str) -> str:
        """Get emoji for a fatigue state"""
        emoji_map = {
            'normal':       '\U0001F60A',  # 😊
            'sleepy':       '\U0001F634',  # 😴
            'eyes_closed':  '\U0001F636',  # 😶
            'yawning':      '\U0001F62B',  # 😫
            'eyes_opening': '\U0001F644',  # 🙄
        }
        return emoji_map.get(fatigue_state, '\U0001F610')
