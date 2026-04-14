# Driver Fatigue Detection System

Real-time driver fatigue detection using MediaPipe Face Mesh and facial expression recognition.

## Features

- **Real-time face detection** using MediaPipe Face Mesh (468 landmarks)
- **Eye Aspect Ratio (EAR)** for blink detection and PERCLOS calculation
- **Mouth Aspect Ratio (MAR)** for yawning detection
- **Facial Expression Recognition** (7 emotions: Angry, Disgust, Fear, Happy, Sad, Surprise, Neutral)
- **Multi-index fatigue scoring** (PERCLOS + EAR + MAR + head pose fusion)
- **Modern web dashboard** (real-time charts, expression bars, fatigue gauge)
- **Flask backend** with REST API

## Quick Start

### 1. Install Dependencies

```bash
# Create virtual environment (recommended)
python -m venv venv
.\venv\Scripts\activate

# Install dependencies
pip install -r REQUIREMENTS.txt
```

### 2. Validate Setup

```bash
python scripts\validate_setup.py
```

### 3. Run

```bash
python src\main.py
```

Or simply double-click `RUN.bat`.

Then open **http://localhost:5000** in your browser.

## Project Structure

```
driver-fatigue-detection/
├── src/
│   ├── main.py                    # Main entry + Flask server
│   ├── detection/
│   │   ├── face_mesh.py           # MediaPipe Face Mesh wrapper
│   │   ├── eye_analyzer.py        # EAR calculation from landmarks
│   │   ├── mouth_analyzer.py       # MAR calculation + yawn detection
│   │   ├── perclos.py             # PERCLOS rolling window
│   │   └── expression_model.py     # Expression recognition (CNN or fallback)
│   ├── fatigue/
│   │   ├── scorer.py              # Multi-index fatigue fusion
│   │   └── judger.py             # State judgment with anti-chatter
│   ├── server/
│   │   └── app.py                # Flask web server
│   └── utils/
│       ├── config_loader.py
│       └── logger.py
├── web/
│   ├── index.html                # Dashboard UI
│   ├── style.css                 # Dark theme styles
│   └── app.js                   # Frontend JavaScript
├── config/
│   ├── detection_config.yaml     # Detection parameters
│   ├── model_config.yaml         # Model settings
│   └── app_config.yaml           # Flask/UI settings
├── training/
│   ├── data_prep.py             # FER2013 dataset preparation
│   └── train.py                 # Train expression recognition model
├── models/                      # Model files (download or train)
├── scripts/
│   └── validate_setup.py         # Environment validation
├── RUN.bat                      # One-click launcher
├── REQUIREMENTS.txt
└── SETUP.md                    # Detailed setup guide
```

## Configuration

Edit `config/detection_config.yaml` to tune:

- `ear.threshold`: EAR threshold for eye open/close (default: 0.25)
- `perclos.threshold`: PERCLOS fatigue threshold (default: 0.15)
- `fatigue.thresholds.mild/severe`: Fatigue state thresholds
- `fatigue.weights`: Indicator fusion weights

## Training Expression Model (Optional)

The system works without a trained expression model (uses MediaPipe landmark-based fallback).
For higher accuracy, train on FER2013:

```bash
# 1. Download FER2013 dataset manually
#    Visit: https://www.kaggle.com/datasets/ashishjangra/teczj-ss-02
#    Place fer2013.csv in data/fer2013/

# 2. Prepare dataset
python training/data_prep.py

# 3. Train model
python training/train.py
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Main dashboard |
| `/api/frame-data` | GET | Current frame analysis |
| `/api/status` | GET | System status |
| `/api/expression-history` | GET | Recent expressions |
| `/api/alert-history` | GET | Recent alerts |

## Hardware Requirements

- CPU: Intel i5+ (Real-time processing ~30 FPS)
- RAM: 4GB+
- Camera: Any working webcam

Works on Windows, macOS, Linux.
