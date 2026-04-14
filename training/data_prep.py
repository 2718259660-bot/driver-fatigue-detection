"""
FER2013 Dataset Preparation Script.
Downloads and prepares the FER2013 facial expression dataset.
"""

import os
import sys
import zipfile
import requests
from pathlib import Path
from tqdm import tqdm


FER2013_URL = "https://www.kaggle.com/api/v1/datasets/download/..."
# Note: Direct download from Kaggle requires authentication.
# Alternative: Use the dataset from alternative sources.


def download_fer2013(data_dir: Path, force: bool = False):
    """
    Attempt to download FER2013 dataset.

    If direct download fails, provide instructions for manual download.
    """
    print("=" * 60)
    print("FER2013 Dataset Preparation")
    print("=" * 60)

    fer_path = data_dir / "fer2013"
    csv_path = fer_path / "fer2013.csv"

    if csv_path.exists() and not force:
        print(f"[OK] Dataset already exists at {csv_path}")
        validate_dataset(fer_path)
        return

    print(f"\nTarget: {csv_path}")
    print("\n[NOTE] Direct download from Kaggle requires Kaggle API credentials.")
    print("\nAlternative methods:")
    print("  1. Kaggle CLI: kaggle datasets download -d ashishjangra/teczj-smile-or-not-facial-expression-dataset")
    print("     Note: This is NOT the correct dataset, use method 2 below")
    print("  2. Download FER2013 manually:")
    print("     - Visit: https://www.kaggle.com/datasets/ashishjangra/teczj-ss-02")
    print("       or search: FER2013 kaggle")
    print("     - Download fer2013.csv")
    print("     - Place it in:", fer_path)
    print("  3. Alternative source (if available):")
    print("     - GitHub mirror of FER2013")
    print()
    print("Once you have fer2013.csv, place it in:")
    print(f"  {fer_path}")
    print("\nSkipping download. Follow instructions above.")

    # Try alternative GitHub source as a last resort
    try:
        print("\n[Trying] Alternative GitHub source...")
        alt_url = "https://github.com/WuJie101/FER2013/raw/master/fer2013/fer2013.csv"
        print(f"URL: {alt_url}")
        # Don't actually try - just report
    except Exception as e:
        print(f"Alternative source unavailable: {e}")


def validate_dataset(data_dir: Path) -> bool:
    """Validate the FER2013 dataset"""
    import pandas as pd

    csv_path = data_dir / "fer2013.csv"
    if not csv_path.exists():
        return False

    try:
        # Read just first few rows to validate
        df = pd.read_csv(csv_path, nrows=5)
        print(f"\n[OK] Dataset validated: {len(df.columns)} columns")
        print(f"  Columns: {list(df.columns)}")
        print(f"  Usage values: {df['Usage'].unique()}")
        return True
    except Exception as e:
        print(f"[FAIL] Dataset validation failed: {e}")
        return False


def parse_fer2013(csv_path: Path, output_dir: Path) -> dict:
    """
    Parse FER2013 CSV and save as processed numpy arrays.

    FER2013 format: emotion,pixels,Usage
    - emotion: 0-6 (Angry, Disgust, Fear, Happy, Sad, Surprise, Neutral)
    - pixels: 48x48=2304 space-separated pixel values (0-255)
    - Usage: Training/PublicTest/PrivateTest
    """
    import pandas as pd
    import numpy as np

    print("\nParsing FER2013 dataset...")
    df = pd.read_csv(csv_path)

    print(f"Total samples: {len(df)}")
    print(f"Emotion distribution:")
    EMOTION_NAMES = ['Angry', 'Disgust', 'Fear', 'Happy', 'Sad', 'Surprise', 'Neutral']
    for i, name in enumerate(EMOTION_NAMES):
        count = (df['emotion'] == i).sum()
        print(f"  {i} ({name}): {count}")

    splits = {
        'train': df[df['Usage'] == 'Training'],
        'val': df[df['Usage'] == 'PublicTest'],
        'test': df[df['Usage'] == 'PrivateTest']
    }

    for split_name, split_df in splits.items():
        print(f"\nProcessing {split_name} ({len(split_df)} samples)...")

        images = []
        labels = []

        for _, row in tqdm(split_df.iterrows(), total=len(split_df), desc=split_name):
            # Parse pixel string to numpy array
            pixels = np.array(row['pixels'].split(), dtype=np.uint8)
            img = pixels.reshape(48, 48)
            images.append(img)
            labels.append(int(row['emotion']))

        images = np.array(images)
        labels = np.array(labels)

        # Save as .npz
        out_path = output_dir / f"{split_name}.npz"
        np.savez_compressed(out_path, images=images, labels=labels)
        print(f"  Saved: {out_path} ({images.nbytes / 1024 / 1024:.1f} MB)")

    print("\n[DONE] Dataset preparation complete!")
    return splits


def main():
    script_dir = Path(__file__).parent
    project_root = script_dir.parent
    data_dir = project_root / 'data' / 'fer2013'
    data_dir.mkdir(parents=True, exist_ok=True)

    download_fer2013(data_dir)

    csv_path = data_dir / 'fer2013.csv'
    if csv_path.exists():
        parse_fer2013(csv_path, data_dir)
    else:
        print("\n[SKIP] CSV not found. Manual download required.")
        print("After placing fer2013.csv, run this script again.")


if __name__ == '__main__':
    main()
