"""
Emotion Detector Module
Real-time facial emotion detection using DeepFace and OpenCV
"""

import os
import warnings

# Suppress TensorFlow and other warnings BEFORE importing DeepFace
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
os.environ['TF_ENABLE_ONEDNN_OPTS'] = '0'
warnings.filterwarnings('ignore', category=DeprecationWarning)
warnings.filterwarnings('ignore', category=FutureWarning)

import cv2
import numpy as np
from collections import deque
from threading import Thread, Lock
import time
import importlib

# DeepFace is optional. Import lazily when starting the legacy detector.
DeepFace = None
DEEPFACE_AVAILABLE = False

from config import (
    EMOTION_SMOOTHING_FRAMES,
    EMOTION_DETECTION_INTERVAL,
    WEBCAM_INDEX
)


class EmotionDetector:
    """
    Real-time emotion detector using webcam and DeepFace.
    Implements frame smoothing to reduce prediction flickering.
    """
    
    EMOTIONS = ['angry', 'disgust', 'fear', 'happy', 'sad', 'surprise', 'neutral']
    
    def __init__(self, smoothing_frames=None, detection_interval=None):
        self.smoothing_frames = smoothing_frames or EMOTION_SMOOTHING_FRAMES
        self.detection_interval = detection_interval or EMOTION_DETECTION_INTERVAL
        
        # Emotion history for smoothing
        self.emotion_history = deque(maxlen=self.smoothing_frames)
        
        # Current detected emotion and confidence
        self.current_emotion = 'neutral'
        self.current_confidence = 0.0
        self.emotion_scores = {emotion: 0.0 for emotion in self.EMOTIONS}
        
        # Webcam capture
        self.cap = None
        self.is_running = False
        self.detection_thread = None
        self.lock = Lock()
        
        # Last frame and detection time
        self.last_frame = None
        self.last_detection_time = 0
        
    def start(self):
        """Start the webcam capture and emotion detection thread."""
        global DeepFace, DEEPFACE_AVAILABLE
        if not DEEPFACE_AVAILABLE:
            try:
                deepface_module = importlib.import_module('deepface')
                DeepFace = getattr(deepface_module, 'DeepFace')
                DEEPFACE_AVAILABLE = True
            except Exception as e:
                raise RuntimeError(
                    "DeepFace is not available. Install it with `pip install deepface` "
                    "or use the browser-based face-api.js detector (recommended for this prototype). "
                    f"Original import error: {e}"
                )
            
        try:
            self.cap = cv2.VideoCapture(WEBCAM_INDEX)
            if not self.cap.isOpened():
                raise RuntimeError(f"Could not open webcam at index {WEBCAM_INDEX}")
                
            self.is_running = True
            self.detection_thread = Thread(target=self._detection_loop, daemon=True)
            self.detection_thread.start()
            print("Emotion detector started")
            
        except Exception as e:
            self.stop()
            raise RuntimeError(f"Failed to start emotion detector: {e}")
    
    def stop(self):
        """Stop the webcam capture and emotion detection."""
        self.is_running = False
        if self.detection_thread:
            self.detection_thread.join(timeout=2.0)
        if self.cap:
            self.cap.release()
        print("Emotion detector stopped")
    
    def _detection_loop(self):
        """Main detection loop running in a separate thread."""
        while self.is_running:
            current_time = time.time()
            
            # Check if enough time has passed since last detection
            if current_time - self.last_detection_time < self.detection_interval:
                time.sleep(0.1)
                continue
            
            ret, frame = self.cap.read()
            if not ret:
                continue
                
            with self.lock:
                self.last_frame = frame.copy()
            
            # Perform emotion detection
            try:
                self._detect_emotion(frame)
                self.last_detection_time = current_time
            except Exception as e:
                print(f"Emotion detection error: {e}")
    
    def _detect_emotion(self, frame):
        """Detect emotion from a single frame using DeepFace."""
        try:
            result = DeepFace.analyze(
                frame,
                actions=['emotion'],
                enforce_detection=False,
                silent=True
            )
            
            if isinstance(result, list):
                result = result[0]
            
            # Extract and normalize emotion scores
            emotion_scores = result.get('emotion', {})
            emotion_scores = {k: v / 100.0 for k, v in emotion_scores.items()}
            
            self.emotion_history.append(emotion_scores)
            self._calculate_smoothed_emotion()
            
        except Exception as e:
            # If face detection fails, maintain previous state
            print(f"DeepFace analysis failed: {e}")
    
    def _calculate_smoothed_emotion(self):
        """Calculate the smoothed emotion based on recent history."""
        if not self.emotion_history:
            return
        
        # Average emotion scores over the history
        avg_scores = {emotion: 0.0 for emotion in self.EMOTIONS}
        
        for scores in self.emotion_history:
            for emotion in self.EMOTIONS:
                avg_scores[emotion] += scores.get(emotion, 0.0)
        
        # Normalize by history length
        num_frames = len(self.emotion_history)
        for emotion in avg_scores:
            avg_scores[emotion] /= num_frames
        
        # Find dominant emotion
        with self.lock:
            self.emotion_scores = avg_scores
            self.current_emotion = max(avg_scores, key=avg_scores.get)
            self.current_confidence = avg_scores[self.current_emotion]
    
    def get_current_emotion(self):
        """Get the current detected emotion and confidence."""
        with self.lock:
            return {
                'emotion': self.current_emotion,
                'confidence': round(self.current_confidence, 3),
                'all_scores': {k: round(v, 3) for k, v in self.emotion_scores.items()}
            }
    
    def get_current_frame(self):
        """Get the current webcam frame."""
        with self.lock:
            return self.last_frame.copy() if self.last_frame is not None else None
    
    def get_frame_with_emotion(self):
        """Get the current frame with emotion text overlay."""
        frame = self.get_current_frame()
        if frame is None:
            return None
        
        emotion_data = self.get_current_emotion()
        text = f"{emotion_data['emotion'].upper()} ({emotion_data['confidence']:.1%})"
        cv2.putText(frame, text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        
        return frame


def get_emotion_detector(use_mock=False):
    """Get an emotion detector instance."""
    if use_mock or not DEEPFACE_AVAILABLE:
        # Simple mock detector for testing
        class MockDetector:
            def __init__(self):
                self.current_emotion = 'neutral'
                self.confidence = 0.85
                self.is_running = False
            
            def start(self):
                self.is_running = True
                print("Mock emotion detector started")
            
            def stop(self):
                self.is_running = False
                print("Mock emotion detector stopped")
            
            def set_emotion(self, emotion, confidence=0.85):
                self.current_emotion = emotion
                self.confidence = confidence
            
            def get_current_emotion(self):
                return {'emotion': self.current_emotion, 'confidence': self.confidence, 'all_scores': {}}
            
            def get_current_frame(self):
                return np.zeros((480, 640, 3), dtype=np.uint8)
            
            def get_frame_with_emotion(self):
                return self.get_current_frame()
        
        return MockDetector()
    
    return EmotionDetector()
