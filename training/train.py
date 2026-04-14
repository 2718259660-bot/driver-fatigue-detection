"""
Train Facial Expression Recognition Model on FER2013.
Architecture: MobileNetV2 (pretrained) + custom classification head.
Saves: models/emotion_model/model.h5
"""

import os
import sys
import numpy as np
from pathlib import Path

# Suppress TensorFlow warnings
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'

import tensorflow as tf
from tensorflow import keras
from tensorflow.keras import layers, Model
from tensorflow.keras.callbacks import ModelCheckpoint, EarlyStopping, ReduceLROnPlateau
from sklearn.model_selection import train_test_split


# ===================== Config =====================
IMG_SIZE = 48
NUM_CLASSES = 7
EMOTION_CLASSES = ['angry', 'disgust', 'fear', 'happy', 'sad', 'surprise', 'neutral']
BATCH_SIZE = 64
EPOCHS = 50
LEARNING_RATE = 1e-3
MODEL_SAVE_PATH = 'models/emotion_model/model.h5'
DATA_DIR = 'data/fer2013'


# ===================== Data Loading =====================
def load_data(data_dir: str):
    """Load FER2013 data from .npz files"""
    data_dir = Path(data_dir)

    train_path = data_dir / 'train.npz'
    val_path = data_dir / 'val.npz'

    if not train_path.exists() or not val_path.exists():
        print("[ERROR] Processed data not found!")
        print(f"Expected: {train_path} and {val_path}")
        print("\nRun 'python training/data_prep.py' first to prepare the dataset.")
        sys.exit(1)

    print("[Loading] Training data...")
    train_data = np.load(train_path)
    X_train = train_data['images']
    y_train = train_data['labels']

    print("[Loading] Validation data...")
    val_data = np.load(val_path)
    X_val = val_data['images']
    y_val = val_data['labels']

    print(f"Training: {X_train.shape}, Validation: {X_val.shape}")

    # Normalize to [0, 1]
    X_train = X_train.astype(np.float32) / 255.0
    X_val = X_val.astype(np.float32) / 255.0

    # Add channel dimension (grayscale -> 3 channel for pretrained model)
    X_train = np.stack([X_train] * 3, axis=-1)
    X_val = np.stack([X_val] * 3, axis=-1)

    print(f"Final shapes: X_train={X_train.shape}, X_val={X_val.shape}")

    return X_train, y_train, X_val, y_val


# ===================== Model =====================
def build_model(input_shape=(48, 48, 3), num_classes=7):
    """
    Build expression recognition model.
    Uses MobileNetV2 as feature extractor + custom classification head.
    """
    # Load pretrained MobileNetV2 (lightweight, good for real-time)
    base_model = keras.applications.MobileNetV2(
        input_shape=input_shape,
        include_top=False,
        weights='imagenet',
        pooling='avg'
    )

    # Freeze early layers, fine-tune last few
    for layer in base_model.layers[:-20]:
        layer.trainable = False
    for layer in base_model.layers[-20:]:
        layer.trainable = True

    # Classification head
    inputs = keras.Input(shape=input_shape)
    x = base_model(inputs, training=False)
    x = layers.Dropout(0.3)(x)
    x = layers.Dense(256, activation='relu')(x)
    x = layers.Dropout(0.3)(x)
    outputs = layers.Dense(num_classes, activation='softmax')(x)

    model = Model(inputs, outputs)

    return model


# ===================== Data Augmentation =====================
def augment_data(X, y, augment_factor=2):
    """Simple data augmentation"""
    from tensorflow.keras.preprocessing.image import ImageDataGenerator

    datagen = ImageDataGenerator(
        rotation_range=15,
        width_shift_range=0.1,
        height_shift_range=0.1,
        horizontal_flip=True,
        brightness_range=[0.8, 1.2],
        zoom_range=0.1
    )

    augmented_images = []
    augmented_labels = []

    print(f"[Augmenting] Generating {augment_factor}x augmented data...")
    for i in range(0, augment_factor):
        for batch in datagen.flow(X, y, batch_size=BATCH_SIZE):
            augmented_images.extend(batch[0])
            augmented_labels.extend(batch[1])
            if len(augmented_images) >= len(X) * augment_factor:
                break
        if len(augmented_images) >= len(X) * augment_factor:
            break

    X_aug = np.array(augmented_images[:len(X) * augment_factor])
    y_aug = np.array(augmented_labels[:len(X) * augment_factor])

    print(f"Augmented: {X_aug.shape}")

    return X_aug, y_aug


# ===================== Training =====================
def train():
    print("=" * 60)
    print("Facial Expression Recognition Training")
    print("=" * 60)

    # Load data
    X_train, y_train, X_val, y_val = load_data(DATA_DIR)

    # Optionally augment training data
    X_train_aug, y_train_aug = augment_data(X_train, y_train, augment_factor=2)
    X_train_all = np.concatenate([X_train, X_train_aug], axis=0)
    y_train_all = np.concatenate([y_train, y_train_aug], axis=0)

    print(f"\nTotal training samples: {len(X_train_all)}")

    # Build model
    print("\n[Building] Model...")
    model = build_model(input_shape=(IMG_SIZE, IMG_SIZE, 3), num_classes=NUM_CLASSES)

    # Compile
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=LEARNING_RATE),
        loss='sparse_categorical_crossentropy',
        metrics=['accuracy']
    )

    model.summary()

    # Callbacks
    model_dir = Path(MODEL_SAVE_PATH).parent
    model_dir.mkdir(parents=True, exist_ok=True)

    callbacks = [
        ModelCheckpoint(
            MODEL_SAVE_PATH,
            monitor='val_accuracy',
            save_best_only=True,
            mode='max',
            verbose=1
        ),
        EarlyStopping(
            monitor='val_accuracy',
            patience=10,
            mode='max',
            verbose=1
        ),
        ReduceLROnPlateau(
            monitor='val_loss',
            factor=0.5,
            patience=3,
            min_lr=1e-6,
            verbose=1
        )
    ]

    # Train
    print("\n[Training] Starting training...")
    history = model.fit(
        X_train_all, y_train_all,
        validation_data=(X_val, y_val),
        epochs=EPOCHS,
        batch_size=BATCH_SIZE,
        callbacks=callbacks,
        verbose=1
    )

    # Save final model
    if os.path.exists(MODEL_SAVE_PATH):
        print(f"\n[OK] Best model saved to: {MODEL_SAVE_PATH}")
    else:
        model.save(MODEL_SAVE_PATH)
        print(f"\n[OK] Model saved to: {MODEL_SAVE_PATH}")

    # Evaluate
    print("\n[Evaluating] Final evaluation...")
    eval_result = model.evaluate(X_val, y_val, verbose=1)
    print(f"Val accuracy: {eval_result[1]:.4f}")
    print(f"Val loss: {eval_result[0]:.4f}")

    # Save class names
    import json
    classes_path = model_dir / 'class_names.json'
    with open(classes_path, 'w') as f:
        json.dump(EMOTION_CLASSES, f)
    print(f"[OK] Class names saved to: {classes_path}")

    print("\n[DONE] Training complete!")
    print(f"Model location: {MODEL_SAVE_PATH}")
    print("\nTo use in detection system, set in config/model_config.yaml:")
    print(f"  expression.model_path: '{MODEL_SAVE_PATH}'")


if __name__ == '__main__':
    train()
