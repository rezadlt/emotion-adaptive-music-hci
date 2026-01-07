<!-- Emotion-Adaptive Music Interface Prototype -->

# Project: Emotion-Adaptive Music Interface

A webcam-based emotion-adaptive music player that automatically adjusts playlists and UI complexity based on real-time facial emotion detection.

## Tech Stack
- Python 3.9+
- Flask (Web Framework)
- DeepFace + OpenCV (Emotion Detection)
- Spotipy (Spotify Integration)
- Pandas (Data Processing)

## Project Structure
```
emotion-music-app/
├── app.py                 # Main Flask app
├── emotion_detector.py    # Webcam + DeepFace emotion detection
├── music_recommender.py   # Dataset loading + emotion-to-song mapping
├── spotify_client.py      # Spotipy integration
├── ui_controller.py       # Adaptive UI logic
├── config.py              # Configuration and API credentials
├── data/
│   └── spotify_dataset.csv
├── templates/
│   ├── baseline.html
│   └── adaptive.html
├── static/
│   ├── css/
│   └── js/
└── requirements.txt
```

## Emotion-to-Music Mapping
| Emotion | Valence | Energy | Tempo |
|---------|---------|--------|-------|
| Happy | >0.6 | >0.6 | Fast |
| Sad | <0.4 | <0.4 | Slow |
| Neutral | 0.4-0.6 | 0.4-0.6 | Medium |
| Stressed | Low | High acousticness | Slow |

## Setup Instructions
1. Install dependencies: `pip install -r requirements.txt`
2. Set up Spotify credentials in `.env` file
3. Download dataset to `data/` folder
4. Run: `python app.py`
