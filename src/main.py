"""
Driver Fatigue Detection System - Main Entry Point
Launches Flask server and camera processing loop in parallel.
"""

import sys
import os
import time
import signal
import argparse
import threading
import cv2
from pathlib import Path
from datetime import datetime

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from detection.face_mesh import FaceMeshDetector
from detection.eye_analyzer import EyeAnalyzer
from detection.mouth_analyzer import MouthAnalyzer
from detection.expression_model import ExpressionModel
from fatigue.scorer import FatigueScorer
from fatigue.judger import FatigueJudger
from server.app import create_app
from capture.camera import Camera


# ======================== Configuration ========================

def load_config(config_path: str) -> dict:
    """Load YAML config"""
    import yaml
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def parse_args():
    parser = argparse.ArgumentParser(description="Driver Fatigue Detection System")
    parser.add_argument('--config', type=str, default='config/detection_config.yaml',
                        help='Path to detection config YAML')
    parser.add_argument('--model-config', type=str, default='config/model_config.yaml',
                        help='Path to model config YAML')
    parser.add_argument('--app-config', type=str, default='config/app_config.yaml',
                        help='Path to Flask app config YAML')
    parser.add_argument('--no-ui', action='store_true',
                        help='Run without web UI (CLI output only)')
    parser.add_argument('--debug', action='store_true',
                        help='Enable debug mode (draw overlays on video)')
    parser.add_argument('--host', type=str, default=None,
                        help='Flask host (default from app_config.yaml)')
    parser.add_argument('--port', type=int, default=None,
                        help='Flask port (default from app_config.yaml)')
    return parser.parse_args()


# ======================== Camera Processing ========================

class CameraProcessor:
    """Processes camera frames in a separate thread"""

    def __init__(self,
                 det_config: dict,
                 model_config: dict,
                 debug: bool = False):
        self.det_config = det_config
        self.model_config = model_config
        self.debug = debug

        # State shared with Flask
        self.shared_state = {
            'fps': 0.0,
            'camera_ok': False,
            'model_loaded': False,
            'uptime': 0.0,
            'latest': {},
            'latest_frame': None,  # JPEG bytes for video streaming
            'expression_history': [],
            'alert_history': [],
            'settings': {},
        }
        self._lock = threading.Lock()
        self._video_lock = threading.Lock()
        self.latest_frame = None  # Latest annotated frame for video streaming
        self._frame_times = []
        self._frame_window = 30

        # Detection control
        self.running = True  # Detection running flag (True = processing frames)
        self._detection_cv = threading.Condition(self._lock)
        self._source = 'camera'
        self._file_path = ''
        self._camera = None  # Will hold the Camera or VideoCapture object

        # Initialize detectors
        self._init_detectors()

    def _init_detectors(self):
        """Initialize all detection models"""
        print("[CameraProcessor] Initializing face mesh detector...")
        fm_config = self.model_config.get('face_mesh', {})
        self.face_mesh = FaceMeshDetector(
            max_num_faces=fm_config.get('max_num_faces', 1),
            refine_landmarks=fm_config.get('refine_landmarks', True),
            min_detection_confidence=fm_config.get('min_detection_confidence', 0.5),
            min_tracking_confidence=fm_config.get('min_tracking_confidence', 0.5)
        )
        print("[CameraProcessor] Face mesh ready")

        # Eye analyzer
        ear_cfg = self.det_config.get('ear', {})
        self.eye_analyzer = EyeAnalyzer(
            ear_threshold=ear_cfg.get('threshold', 0.25),
            closed_threshold=ear_cfg.get('closed_threshold', 0.2)
        )

        # Mouth analyzer
        mouth_cfg = self.det_config.get('mouth', {})
        self.mouth_analyzer = MouthAnalyzer(
            mar_threshold=mouth_cfg.get('mar_threshold', 0.6),
            yawn_min_duration=mouth_cfg.get('yawn_min_duration', 1.0)
        )

        # Expression model
        expr_cfg = self.model_config.get('expression', {})
        self.expression_model = ExpressionModel(
            model_path=expr_cfg.get('model_path'),
            input_size=expr_cfg.get('input_size', 48)
        )
        model_loaded = False  # landmark-based expression (no CNN needed for fatigue)
        print(f"[CameraProcessor] Expression model: landmark-based fatigue estimator")

        with self._lock:
            self.shared_state['model_loaded'] = model_loaded

        # Fatigue scorer
        fatigue_cfg = self.det_config.get('fatigue', {})
        perclos_cfg = self.det_config.get('perclos', {})
        cam_cfg = self.det_config.get('camera', {})

        self.fatigue_scorer = FatigueScorer(
            perclos_window_seconds=perclos_cfg.get('window_seconds', 30.0),
            fps=cam_cfg.get('fps', 30),
            weights=fatigue_cfg.get('weights'),
            thresholds={
                'ear': ear_cfg.get('threshold', 0.25),
                'mar': mouth_cfg.get('mar_threshold', 0.6),
                'perclos': perclos_cfg.get('threshold', 0.15),
                'pitch': self.det_config.get('head_pose', {}).get('pitch_threshold', 30.0)
            }
        )

        # Fatigue judger
        thresholds_cfg = fatigue_cfg.get('thresholds', {})
        self.fatigue_judger = FatigueJudger(
            mild_threshold=thresholds_cfg.get('mild', 0.4),
            severe_threshold=thresholds_cfg.get('severe', 0.7)
        )

    # ===================== Detection Control =====================

    def start_detection(self, source='camera', file_path=''):
        """Start or resume detection processing"""
        with self._detection_cv:
            self._source = source
            self._file_path = file_path
            self.running = True
            # Reinitialize only if source changed
            self._reinit_camera(force=False)
            self._detection_cv.notify_all()
        print(f"[CameraProcessor] Detection started: source={source}")

    def stop_detection(self):
        """Pause detection processing (camera feed keeps going)"""
        with self._detection_cv:
            self.running = False
        print("[CameraProcessor] Detection paused")

    def _reinit_camera(self, force=False):
        """Reinitialize camera or video file source"""
        cam_cfg = self.det_config.get('camera', {})

        # Check if already on the right source (skip if not forced)
        if not force:
            if self._source == 'file' and self._file_path:
                if self._camera is not None and isinstance(self._camera, cv2.VideoCapture) and self._camera.isOpened():
                    return
            elif self._source == 'camera':
                if self._camera is not None and self._camera.is_opened():
                    return

        # Close existing camera
        if self._camera is not None:
            try:
                self._camera.release()
            except Exception:
                pass
            self._camera = None

        if self._source == 'file' and self._file_path:
            # Open video file
            print(f"[CameraProcessor] Opening video file: {self._file_path}")
            self._camera = cv2.VideoCapture(self._file_path)
            if not self._camera.isOpened():
                print(f"[ERROR] Cannot open video file: {self._file_path}")
                self._camera = None
                with self._lock:
                    self.shared_state['camera_ok'] = False
                return
            with self._lock:
                self.shared_state['camera_ok'] = True
            print(f"[CameraProcessor] Video file opened successfully")
        else:
            # Open webcam
            cam_source = cam_cfg.get('source', 0)
            print(f"[CameraProcessor] Opening camera {cam_source}...")
            self._camera = Camera(
                source=cam_source,
                width=cam_cfg.get('width', 640),
                height=cam_cfg.get('height', 480),
                fps=cam_cfg.get('fps', 30),
                reconnect_attempts=5
            )
            if not self._camera.is_opened():
                print("[ERROR] Camera not accessible!")
                with self._lock:
                    self.shared_state['camera_ok'] = False
                return
            with self._lock:
                self.shared_state['camera_ok'] = True
            print(f"[CameraProcessor] Camera ready: {self._camera.width}x{self._camera.height}")

    def _get_frame(self):
        """Get a frame from current source (camera or video file)"""
        if self._camera is None:
            return None

        if isinstance(self._camera, cv2.VideoCapture):
            # Video file
            ret, frame = self._camera.read()
            if not ret:
                # Loop video
                self._camera.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ret, frame = self._camera.read()
            return frame if ret else None
        else:
            # Camera object
            return self._camera.get_frame()

    def process_frame(self, frame):
        """Process one frame and return analysis result"""
        result = {
            'timestamp': time.time(),
            'has_face': False,
            'fatigue_index': 0.0,
            'state': 'normal',
            'ear': 0.3,
            'mar': 0.0,
            'perclos': 0.0,
            'pitch': 0.0,
            'expression': 'neutral',
            'expression_confidence': 0.0,
            'is_yawning': False,
            'face_box': None,
            'fps': 0.0
        }

        # Detect face mesh
        faces = self.face_mesh.detect(frame)

        if not faces:
            return result

        face = faces[0]
        result['has_face'] = True

        x1, y1, x2, y2 = face['bounding_box']
        result['face_box'] = [int(v) for v in [x1, y1, x2, y2]]

        # Crop face ROI for expression model
        face_roi = frame[y1:y2, x1:x2]
        if face_roi.size == 0:
            return result

        # Eye analysis
        eye_result = self.eye_analyzer.analyze(face)
        result['ear'] = round(eye_result['avg_ear'], 4)

        # Mouth analysis
        mouth_result = self.mouth_analyzer.analyze(face)
        result['mar'] = round(mouth_result['mar'], 4)
        result['is_yawning'] = mouth_result['is_yawning']

        # Expression recognition
        expr_result = self.expression_model.predict_from_face(
            face_roi, face['landmarks'], face['w'], face['h']
        )
        result['expression'] = expr_result['emotion']
        result['expression_confidence'] = round(expr_result['confidence'], 3)
        result['expression_scores'] = {k: round(v, 4) for k, v in expr_result.get('all_scores', {}).items()}

        # Head pitch estimation (simplified)
        cx, cy = face['face_center']
        # Ideal face center is ~40% from top; deviation suggests pitch
        ideal_cy = 0.4
        pitch = (cy - ideal_cy) * 90.0  # Rough conversion to degrees
        pitch = max(-45, min(45, pitch))
        result['pitch'] = round(pitch, 2)

        # Fatigue scoring
        fatigue_index = self.fatigue_scorer.update(
            ear=eye_result['avg_ear'],
            mar=mouth_result['mar'],
            pitch=pitch,
            is_eye_closed=eye_result['is_closed']
        )
        result['fatigue_index'] = round(fatigue_index, 4)

        # Fatigue state judgment
        state = self.fatigue_judger.judge(fatigue_index)
        result['state'] = state

        # Stats
        stats = self.fatigue_scorer.get_stats()
        result['perclos'] = round(stats['perclos'], 4)

        return result

    def run(self, cam_source: int = 0, flask_app=None):
        """Main camera processing loop (runs in thread)"""
        cam_cfg = self.det_config.get('camera', {})
        target_fps = cam_cfg.get('fps', 30)

        # Initialize camera
        self._source = 'camera'
        self._file_path = ''
        self._reinit_camera()

        start_time = time.time()
        frame_count = 0
        last_status_print = time.time()
        alert_cooldown = 0.0

        # Give camera time to stabilize
        print("[CameraProcessor] Warming up camera (1s)...")
        time.sleep(1.0)
        print("[CameraProcessor] Camera ready. Detection auto-started.")

        while True:
            t_loop_start = time.time()

            # Get frame
            frame = self._get_frame()
            if frame is None:
                time.sleep(0.5)
                continue

            # Always show the current frame (even when paused)
            # Store a "no detection" annotated frame
            annotated = frame.copy()
            ret, jpeg = cv2.imencode('.jpg', annotated)
            if ret:
                with self._lock:
                    self.shared_state['latest_frame'] = jpeg.tobytes()

            # Wait for detection to be started
            with self._detection_cv:
                while not self.running:
                    self._detection_cv.wait(timeout=0.5)
                    # Check if source changed while waiting
                    # (reinit is done in start_detection which notifies)

            # Process frame
            result = self.process_frame(frame)

            # Update FPS
            frame_count += 1
            now = time.time()
            self.shared_state['uptime'] = now - start_time

            if now - last_status_print >= 5.0:
                elapsed = now - start_time
                fps = frame_count / elapsed
                self.shared_state['fps'] = round(fps, 1)
                frame_count = 0
                last_status_print = now

                print(f"[STATUS] FPS={self.shared_state['fps']:.1f} EAR={result['ear']:.3f} "
                      f"P={result['perclos']:.3f} F={result['fatigue_index']:.3f} "
                      f"State={result['state']} Expr={result['expression']}")

            # Update shared state
            with self._lock:
                # Inject the real rolling FPS into the result for the frontend
                result['fps'] = self.shared_state.get('fps', 0.0)
                self.shared_state['latest'] = result

                # Store annotated frame for video streaming
                annotated = frame.copy()
                if result['has_face']:
                    x1, y1, x2, y2 = [int(v) for v in result['face_box']]
                    # Draw face bounding box (green if normal, red if fatigue)
                    color = (0, 0, 255) if result['state'] != 'normal' else (0, 255, 0)
                    cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
                    # Draw EAR, state label
                    label = f"EAR={result['ear']:.2f} {result['expression']}"
                    cv2.putText(annotated, label, (x1, y1 - 8),
                                 cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
                # Store JPEG-compressed frame for video streaming
                ret, jpeg = cv2.imencode('.jpg', annotated)
                if ret:
                    self.shared_state['latest_frame'] = jpeg.tobytes()

                # Add to expression history
                if result['has_face']:
                    self.shared_state['expression_history'].append({
                        'timestamp': result['timestamp'],
                        'expression': result['expression'],
                        'confidence': result['expression_confidence']
                    })
                    # Keep last 100
                    if len(self.shared_state['expression_history']) > 100:
                        self.shared_state['expression_history'].pop(0)

                # Alert detection
                if result['state'] in ('mild', 'severe') and result['has_face']:
                    if time.time() - alert_cooldown > 3.0:
                        alert_entry = {
                            'timestamp': datetime.now().strftime('%H:%M:%S'),
                            'state': result['state'],
                            'fatigue_index': result['fatigue_index'],
                            'expression': result['expression']
                        }
                        self.shared_state['alert_history'].append(alert_entry)
                        alert_cooldown = time.time()
                        print(f"[ALERT] {result['state'].upper()} fatigue detected! "
                              f"Index={result['fatigue_index']:.3f}")

            # Frame rate control
            elapsed = time.time() - t_loop_start
            target = 1.0 / target_fps
            if elapsed < target:
                time.sleep(target - elapsed)


# ======================== Main ========================

def main():
    args = parse_args()

    # Change to project root
    project_root = Path(__file__).parent.parent
    os.chdir(project_root)

    # Load configs
    print("[Main] Loading configuration files...")
    det_config = load_config(args.config)
    model_config = load_config(args.model_config)
    app_config = load_config(args.app_config)

    print("[Main] Configuration loaded")

    # Create Flask app first with processor's shared_state
    web_dir = project_root / 'web'
    flask_app = create_app(str(web_dir), {})

    # Start camera processor in background thread
    processor = CameraProcessor(det_config, model_config, debug=args.debug)
    cam_source = det_config.get('camera', {}).get('source', 0)

    # Point Flask at processor's shared_state so routes read the same dict
    flask_app.state_holder = processor.shared_state
    # Also add detection_cv for Flask→CameraProcessor signaling
    processor.shared_state['detection_cv'] = processor._detection_cv
    # Store processor reference for Flask routes to call control methods
    flask_app.processor = processor

    # Override host/port if provided
    flask_host = args.host or app_config.get('flask', {}).get('host', '0.0.0.0')
    flask_port = args.port or app_config.get('flask', {}).get('port', 5000)

    cam_thread = threading.Thread(
        target=processor.run,
        args=(cam_source, flask_app),
        daemon=True
    )
    cam_thread.start()
    print("[Main] Camera processing thread started")

    # Give camera time to initialize
    time.sleep(2.0)

    # Start Flask (this blocks)
    print(f"[Main] Starting web server at http://{flask_host}:{flask_port}")
    print("[Main] Open http://localhost:5000 in your browser")
    print("[Main] Press Ctrl+C to stop")

    try:
        flask_app.run(host=flask_host, port=flask_port, debug=False, threaded=True)
    except KeyboardInterrupt:
        print("\n[Main] Shutting down...")
        sys.exit(0)


if __name__ == '__main__':
    main()
