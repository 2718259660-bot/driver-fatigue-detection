"""
export_yolov8.py
Export YOLOv8n to ONNX using ultralytics
"""

import sys
from pathlib import Path

script_dir = Path(__file__).parent
project_root = script_dir.parent
models_dir = project_root / "models"
models_dir.mkdir(exist_ok=True)

print("Downloading YOLOv8n model...")
try:
    from ultralytics import YOLOv8
    print("Exporting to ONNX format...")
    model = YOLOv8("yolov8n.pt")
    model.export(format="onnx", imgsz=640)
    print("Export done!")
except ImportError:
    print("ERROR: ultralytics not installed")
    sys.exit(1)
except Exception as e:
    print(f"ERROR: {e}")
    sys.exit(1)
