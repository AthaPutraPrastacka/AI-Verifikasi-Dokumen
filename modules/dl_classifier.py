# modules/dl_classifier.py

import tensorflow as tf
import numpy as np
import os
import json
from functools import lru_cache
import cv2
from PIL import Image

MODEL_PATH = 'document_classifier_model.keras'
CLASS_NAMES_FILENAME = 'class_names.json'
IMAGE_SIZE = (224, 224)  # Increased from 160x160 for better accuracy

# Global variables untuk model caching
model = None
class_names = []
model_loaded = False

def load_model_once():
    """Load model sekali saja untuk efficiency"""
    global model, class_names, model_loaded
    
    if model_loaded:
        return model is not None
    
    try:
        if os.path.exists(MODEL_PATH):
            print("Loading deep learning model...")
            model = tf.keras.models.load_model(MODEL_PATH)
            
            if os.path.exists(CLASS_NAMES_FILENAME):
                with open(CLASS_NAMES_FILENAME, 'r') as f:
                    class_names = json.load(f)
                print(f"Model loaded successfully with {len(class_names)} classes")
                model_loaded = True
                return True
            else:
                print(f"KRITIS: File '{CLASS_NAMES_FILENAME}' tidak ditemukan.")
                model = None
        else:
            print(f"KRITIS: Model file tidak ditemukan di '{MODEL_PATH}'.")
            
    except Exception as e:
        print(f"Error loading model: {e}")
        model = None
    
    model_loaded = True
    return model is not None

def preprocess_image_for_model(image_path: str):
    """Enhanced image preprocessing untuk deep learning"""
    try:
        # Load dan resize image
        img = tf.keras.utils.load_img(image_path, target_size=IMAGE_SIZE)
        img_array = tf.keras.utils.img_to_array(img)
        img_array = tf.expand_dims(img_array, 0)
        
        # Advanced preprocessing
        # 1. Normalize
        preprocessed_img = tf.keras.applications.mobilenet_v2.preprocess_input(img_array)
        
        # 2. Optional: Data augmentation untuk robustness (hanya jika diperlukan)
        # preprocessed_img = tf.image.random_brightness(preprocessed_img, 0.1)
        
        return preprocessed_img
        
    except Exception as e:
        print(f"Error preprocessing image: {e}")
        return None

@lru_cache(maxsize=100)
def predict_page_class_cached(page_image_path: str) -> str:
    """Cached prediction untuk avoid redundant processing"""
    return predict_page_class_internal(page_image_path)

def predict_page_class_internal(page_image_path: str) -> str:
    """Internal prediction function"""
    if not load_model_once():
        return "ERROR_MODEL_NOT_LOADED"
    
    try:
        preprocessed_img = preprocess_image_for_model(page_image_path)
        if preprocessed_img is None:
            return "ERROR_PREPROCESSING"
        
        # Prediction dengan confidence
        predictions = model.predict(preprocessed_img, verbose=0)
        probabilities = tf.nn.softmax(predictions[0])
        
        # Get top prediction
        top_class_idx = np.argmax(probabilities)
        confidence = float(probabilities[top_class_idx])
        class_name = class_names[top_class_idx]
        
        # Return dengan confidence threshold
        if confidence < 0.5:  # Low confidence threshold
            return "UNKNOWN_LOW_CONFIDENCE"
        
        return class_name
        
    except Exception as e:
        print(f"Error dalam prediksi DL: {e}")
        return "ERROR_PREDICTION"

def predict_page_class(page_image_path: str) -> str:
    """Main function untuk page classification"""
    return predict_page_class_cached(page_image_path)

def predict_batch(image_paths: list) -> list:
    """Batch prediction untuk efficiency"""
    if not load_model_once():
        return ["ERROR_MODEL_NOT_LOADED"] * len(image_paths)
    
    try:
        # Preprocess semua images
        batch_images = []
        valid_paths = []
        
        for path in image_paths:
            preprocessed = preprocess_image_for_model(path)
            if preprocessed is not None:
                batch_images.append(preprocessed[0])  # Remove batch dimension
                valid_paths.append(path)
        
        if not batch_images:
            return ["ERROR_PREPROCESSING"] * len(image_paths)
        
        # Batch prediction
        batch_array = np.array(batch_images)
        predictions = model.predict(batch_array, verbose=0)
        probabilities = tf.nn.softmax(predictions, axis=1)
        
        results = []
        for i, path in enumerate(image_paths):
            if path in valid_paths:
                idx = valid_paths.index(path)
                top_class_idx = np.argmax(probabilities[idx])
                confidence = float(probabilities[idx][top_class_idx])
                
                if confidence < 0.5:
                    results.append("UNKNOWN_LOW_CONFIDENCE")
                else:
                    results.append(class_names[top_class_idx])
            else:
                results.append("ERROR_PREPROCESSING")
        
        return results
        
    except Exception as e:
        print(f"Error dalam batch prediction: {e}")
        return ["ERROR_PREDICTION"] * len(image_paths)

def get_model_info():
    """Get informasi tentang model yang di-load"""
    if not load_model_once():
        return {"status": "not_loaded", "classes": 0}
    
    return {
        "status": "loaded",
        "classes": len(class_names),
        "class_names": class_names,
        "input_shape": IMAGE_SIZE,
        "model_path": MODEL_PATH
    }

def clear_cache():
    """Clear prediction cache jika diperlukan"""
    predict_page_class_cached.cache_clear()
    print("Prediction cache cleared")

# Preload model saat module di-import (optional)
if __name__ != "__main__":
    load_model_once()
