"""
Download/verify models for the fatigue detection system.
Checks MediaPipe installation and expression model.
"""

import sys
from pathlib import Path


def check_mediapipe():
    """Check MediaPipe installation and auto-download model files"""
    print("=" * 50)
    print("Checking MediaPipe Face Mesh...")
    print("=" * 50)

    try:
        import mediapipe as mp
        print(f"[OK] MediaPipe installed: {mp.__version__}")
    except ImportError:
        print("[ERROR] MediaPipe not installed")
        print("Run: pip install mediapipe")
        return False

    try:
        # Initialize to trigger model download
        fm = mp.solutions.face_mesh
        detector = fm.FaceMesh(max_num_faces=1)
        print("[OK] MediaPipe Face Mesh initialized successfully")
        detector.close()
        return True
    except Exception as e:
        print(f"[ERROR] MediaPipe initialization failed: {e}")
        return False


def check_expression_model():
    """Check if expression model exists"""
    print("\n" + "=" * 50)
    print("Checking Expression Model...")
    print("=" * 50)

    project_root = Path(__file__).parent.parent
    model_path = project_root / 'models' / 'emotion_model' / 'model.h5'

    if model_path.exists():
        size_mb = model_path.stat().st_size / 1024 / 1024
        print(f"[OK] Expression model found: {model_path} ({size_mb:.1f} MB)")
        print("[INFO] CNN-based expression recognition will be used")
        return True
    else:
        print(f"[INFO] Expression model not found: {model_path}")
        print("[INFO] System will use MediaPipe landmark-based expression estimation")
        print("[INFO] This works well for basic expression detection")
        print("\nTo train your own expression model:")
        print("  1. Download FER2013 dataset")
        print("  2. Run: python training/data_prep.py")
        print("  3. Run: python training/train.py")
        return False


def main():
    print("\nDriver Fatigue Detection - Model Checker")
    print("=" * 50 + "\n")

    mp_ok = check_mediapipe()
    expr_ok = check_expression_model()

    print("\n" + "=" * 50)
    print("Result:")
    print("=" * 50)

    if mp_ok:
        print("[OK] System ready to run!")
        print("    python src/main.py")
        print("    Open: http://localhost:5000")
    else:
        print("[ERROR] Please fix the issues above before running")

    if not expr_ok:
        print("\n[NOTE] Without a trained expression model, the system uses")
        print("       a landmark-based expression estimator.")
        print("       This provides basic emotion detection.")


if __name__ == '__main__':
    main()
