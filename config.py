"""
Configuration file for Emotion-Adaptive Music Interface
Contains Spotify API credentials and application settings
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Spotify API Configuration
SPOTIFY_CLIENT_ID = os.getenv('SPOTIFY_CLIENT_ID', 'your_client_id_here')
SPOTIFY_CLIENT_SECRET = os.getenv('SPOTIFY_CLIENT_SECRET', 'your_client_secret_here')
SPOTIFY_REDIRECT_URI = os.getenv('SPOTIFY_REDIRECT_URI', 'http://127.0.0.1:5000/callback')

# Spotify API Scopes
SPOTIFY_SCOPES = [
    'user-read-playback-state',
    'user-modify-playback-state',
    'user-read-currently-playing',
    'streaming',
    'playlist-read-private',
    'playlist-read-collaborative'
]

# Emotion Detection Configuration
EMOTION_DETECTION_INTERVAL = 1.0  # seconds between emotion detection
EMOTION_SMOOTHING_FRAMES = 5  # number of frames to average for stable detection
WEBCAM_INDEX = 0  # default webcam

# Emotion-to-Music Mapping Thresholds
EMOTION_MUSIC_MAPPING = {
    'happy': {
        'valence_min': 0.6,
        'valence_max': 1.0,
        'energy_min': 0.6,
        'energy_max': 1.0,
        'tempo_preference': 'fast'
    },
    'sad': {
        'valence_min': 0.0,
        'valence_max': 0.4,
        'energy_min': 0.0,
        'energy_max': 0.4,
        'tempo_preference': 'slow'
    },
    'neutral': {
        'valence_min': 0.4,
        'valence_max': 0.6,
        'energy_min': 0.4,
        'energy_max': 0.6,
        'tempo_preference': 'medium'
    },
    'angry': {
        'valence_min': 0.0,
        'valence_max': 0.4,
        'energy_min': 0.6,
        'energy_max': 1.0,
        'tempo_preference': 'fast'
    },
    'fear': {
        'valence_min': 0.0,
        'valence_max': 0.3,
        'energy_min': 0.3,
        'energy_max': 0.6,
        'tempo_preference': 'slow'
    },
    'surprise': {
        'valence_min': 0.5,
        'valence_max': 0.8,
        'energy_min': 0.6,
        'energy_max': 0.9,
        'tempo_preference': 'fast'
    },
    'disgust': {
        'valence_min': 0.0,
        'valence_max': 0.3,
        'energy_min': 0.2,
        'energy_max': 0.5,
        'tempo_preference': 'slow'
    }
}

# Stress detection triggers UI simplification
STRESS_EMOTIONS = ['angry', 'fear', 'disgust']

# UI Configuration
UI_MODES = ['baseline', 'adaptive']
DEFAULT_UI_MODE = 'adaptive'

# Flask Configuration
FLASK_HOST = '0.0.0.0'
FLASK_PORT = 5000
FLASK_DEBUG = True

# Dataset Configuration
DATASET_PATH = 'data/spotify_dataset.csv'
