"""
Validate that all dependencies and models are available.
Run this before starting the system.
"""

import sys
import os
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))


def check_python_packages():
    """Check all required Python packages"""
    print("=" * 50)
    print("Checking Python packages...")
    print("=" * 50)

    packages = {
        'flask': 'Flask web server',
        'werkzeug': 'Werkzeug (Flask dependency)',
        'mediapipe': 'MediaPipe face mesh',
        'cv2': 'OpenCV',
        'numpy': 'NumPy',
        'PIL': 'Pillow',
        'yaml': 'PyYAML',
        'loguru': 'Loguru logger',
    }

    all_ok = True
    for pkg, name in packages.items():
        try:
            __import__(pkg)
            print(f"  [OK] {name}")
        except ImportError:
            print(f"  [MISSING] {name} - run: pip install {pkg}")
            all_ok = False

    return all_ok


def check_optional_packages():
    """Check optional packages"""
    print("\nOptional packages:")
    optional = {
        'tensorflow': 'TensorFlow (for expression CNN training)',
        'sklearn': 'Scikit-learn (for training)',
    }
    for pkg, name in optional.items():
        try:
            __import__(pkg)
            print(f"  [OK] {name}")
        except ImportError:
            print(f"  [WARN] {name} - not installed (training will fail)")


def check_camera():
    """Check camera access"""
    print("\n" + "=" * 50)
    print("Checking camera...")
    print("=" * 50)

    try:
        import cv2
        cap = cv2.VideoCapture(0)
        if cap.isOpened():
            ret, frame = cap.read()
            if ret:
                h, w = frame.shape[:2]
                print(f"  [OK] Camera 0: {w}x{h}")
            else:
                print("  [WARN] Camera opens but cannot read frame")
            cap.release()
            return True
        else:
            print("  [WARN] Camera 0 not accessible")
            return False
    except Exception as e:
        print(f"  [ERROR] Camera check failed: {e}")
        return False


def check_models():
    """Check for model files"""
    print("\n" + "=" * 50)
    print("Checking model files...")
    print("=" * 50)

    project_root = Path(__file__).parent.parent
    face_onnx = project_root / 'models' / 'yolov8n-face.onnx'
    landmarker = project_root / 'models' / 'face_landmarker.task'
    emotion_model = project_root / 'models' / 'emotion_model' / 'model.h5'

    all_ok = True

    if landmarker.exists():
        size_mb = landmarker.stat().st_size / 1024 / 1024
        print(f"  [OK] Face landmarker model: {landmarker} ({size_mb:.1f} MB)")
    else:
        print(f"  [INFO] Face landmarker model not found (will download automatically)")
        all_ok = False

    if face_onnx.exists():
        size_mb = face_onnx.stat().st_size / 1024 / 1024
        print(f"  [OK] YOLOv8n face model (ONNX): {face_onnx} ({size_mb:.1f} MB)")
    else:
        print(f"  [INFO] YOLOv8n face model not found: {face_onnx}")
        print("         (MediaPipe face mesh will be used for detection)")
        all_ok = False

    if emotion_model.exists():
        size_mb = emotion_model.stat().st_size / 1024 / 1024
        print(f"  [OK] Expression CNN model: {emotion_model} ({size_mb:.1f} MB)")
    else:
        print(f"  [INFO] Expression CNN model not found: {emotion_model}")
        print("         The system uses landmark-based fatigue state estimation instead.")
        print("         (This does NOT affect fatigue detection accuracy.)")
        print("         No training needed for the current expression system.")

    return all_ok


def check_config_files():
    """Check config files exist"""
    print("\n" + "=" * 50)
    print("Checking config files...")
    print("=" * 50)

    project_root = Path(__file__).parent.parent
    configs = [
        'config/detection_config.yaml',
        'config/model_config.yaml',
        'config/app_config.yaml',
    ]

    all_ok = True
    for cfg in configs:
        path = project_root / cfg
        if path.exists():
            print(f"  [OK] {cfg}")
        else:
            print(f"  [MISSING] {cfg}")
            all_ok = False

    return all_ok


def check_mediapipe():
    """Test MediaPipe face mesh loading using the Tasks API (used by the actual code)"""
    print("\n" + "=" * 50)
    print("Testing MediaPipe Face Mesh (Tasks API)...")
    print("=" * 50)

    try:
        import mediapipe as mp
        print(f"  MediaPipe version: {mp.__version__}")

        from detection.face_mesh import FaceMeshDetector
        fm = FaceMeshDetector()
        print("  [OK] MediaPipe FaceLandmarker initialized successfully")

        # Test with camera frame
        import cv2
        cap = cv2.VideoCapture(0)
        ret, frame = cap.read()
        cap.release()

        if ret:
            result = fm.detect(frame)
            if result:
                print(f"  [OK] Face detected in test frame! Landmarks: {len(result[0]['landmarks'])} pts")
            else:
                print(f"  [OK] MediaPipe works (no face in test frame)")
        else:
            print(f"  [WARN] Could not capture test frame")

        return True

    except Exception as e:
        print(f"  [ERROR] MediaPipe test failed: {e}")
        return False


def main():
    print("\n" + "=" * 50)
    print("Driver Fatigue Detection - Environment Validation")
    print("=" * 50 + "\n")

    results = {}

    results['packages'] = check_python_packages()
    check_optional_packages()
    results['camera'] = check_camera()
    results['models'] = check_models()
    results['configs'] = check_config_files()
    results['mediapipe'] = check_mediapipe()

    print("\n" + "=" * 50)
    print("Summary")
    print("=" * 50)

    all_ok = all(results.values())
    for k, v in results.items():
        status = "PASS" if v else "FAIL"
        print(f"  [{status}] {k}")

    print()

    if all_ok:
        print("All checks passed! You can run the system:")
        print("  python src/main.py")
        print("  Then open http://localhost:5000 in your browser")
    else:
        print("Some checks failed. Please fix the issues above.")
        print("For quick testing without camera, the system can still run.")

    return 0 if all_ok else 1


if __name__ == '__main__':
    sys.exit(main())
