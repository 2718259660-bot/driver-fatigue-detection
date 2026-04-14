# Driver Fatigue Detection System - Setup Guide

## Prerequisites

- Python 3.9 or higher
- Webcam (built-in or USB)
- ~2GB free disk space

## Step 1: Create Virtual Environment

```bash
cd driver-fatigue-detection
python -m venv venv
.\venv\Scripts\activate
```

## Step 2: Install Dependencies

```bash
pip install -r REQUIREMENTS.txt
```

This installs:
- **flask** - Web server
- **mediapipe** - Face mesh detection (auto-downloads model files)
- **opencv-python** - Camera capture and image processing
- **tensorflow** - For training expression model (optional)
- **numpy, pillow, pyyaml, loguru** - Utilities

## Step 3: Validate Environment

```bash
python scripts\validate_setup.py
```

This checks:
- All Python packages installed correctly
- Camera accessible
- MediaPipe face mesh working
- Config files present

## Step 4: Run the System

```bash
python src\main.py
```

Or double-click `RUN.bat`.

Open **http://localhost:5000** in your browser.

## Optional: Train Expression Model

For better expression recognition accuracy, train on FER2013:

### 4.1 Get FER2013 Dataset

The dataset cannot be automatically downloaded (Kaggle requires authentication).

1. Visit: https://www.kaggle.com/datasets/ashishjangra/teczj-ss-02
   (or search "FER2013 kaggle")
2. Download `fer2013.csv`
3. Place it in: `data/fer2013/fer2013.csv`

### 4.2 Prepare Data

```bash
python training\data_prep.py
```

This converts the CSV to `.npz` files for faster loading.

### 4.3 Train Model

```bash
python training\train.py
```

Training takes ~30-60 minutes on CPU. The model is saved to:
`models/emotion_model/model.h5`

## Troubleshooting

### Q: "ModuleNotFoundError: No module named 'mediapipe'"
```bash
pip install mediapipe
```

### Q: Camera not accessible
- Check if another app is using the camera
- Try changing camera index in `config/detection_config.yaml`:
  ```yaml
  camera:
    source: 0  # Try 0, 1, 2 if you have multiple cameras
  ```

### Q: Web page shows "Connecting..."
- Make sure Flask is running (check terminal)
- Try http://127.0.0.1:5000 instead
- Check firewall is not blocking port 5000

### Q: Low FPS
- Reduce camera resolution in `config/detection_config.yaml`:
  ```yaml
  camera:
    width: 320
    height: 240
    fps: 20
  ```

### Q: Expression recognition always says "neutral"
- This is expected without a trained model
- The landmark-based fallback provides basic estimation
- Train the CNN model on FER2013 for better accuracy (see Optional step above)

## Project Configuration

All settings are in `config/` YAML files:

| File | Purpose |
|------|---------|
| `detection_config.yaml` | EAR/MAR thresholds, PERCLOS window, fatigue weights |
| `model_config.yaml` | MediaPipe settings, expression model path |
| `app_config.yaml` | Flask port, push interval, alert settings |

## Architecture

```
Camera (OpenCV)
    |
    v
MediaPipe Face Mesh (468 landmarks)
    |
    +-- Eye Analyzer (EAR)
    +-- Mouth Analyzer (MAR)
    +-- Expression Model (CNN or landmark-based)
    |
    v
Fatigue Scorer (multi-index fusion)
    |
    v
Fatigue Judger (state machine)
    |
    v
Flask Server -- HTTP --> Web Dashboard (Charts + UI)
```

## Citation

If you use this system in your research, please cite:

- MediaPipe Face Mesh: https://google.github.io/mediapipe/
- FER2013 Dataset: https://www.kaggle.com/datasets/ashishjangra/teczj-ss-02
