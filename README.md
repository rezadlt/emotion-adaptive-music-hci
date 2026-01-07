# HCI Experiment: Emotion-Adaptive Music Interface

**Research Question:**  
How does automatic emotion-based music playback compare to direct music selection in terms of interaction effort, music-emotion fit, and usability?

## Overview

This is an experimental prototype for HCI research comparing two music selection methods:

- **Condition A (Manual)**: User directly selects music by mood
- **Condition B (Emotion-Adaptive)**: System detects emotion via webcam and auto-selects music

The interface supports controlled experimentation with comprehensive interaction logging, questionnaires, and data export.

## Features

### Experimental Design
- **Within-subjects design**: Each participant experiences both conditions
- **Counterbalancing**: Order randomization to control for learning effects
- **Fixed duration**: Each condition runs for equal time (e.g., 5 minutes each)
- **Automatic transitions**: System manages condition switches

### Condition A: Manual Selection
- 6 mood buttons (Happy, Sad, Energetic, Calm, Focused, Melancholic)
- User browses and selects songs directly
- Full control over music choices

### Condition B: Emotion-Adaptive
- Webcam-based facial emotion detection (face-api.js)
- Automatic fallback to mock detection if camera unavailable
- System automatically selects music matching detected emotion
- 30-second detection intervals

### Data Collection
- **Action logging**: All user interactions and system actions timestamped
- **Session metrics**: Duration, action counts, condition order
- **Questionnaires**: 
  - System Usability Scale (SUS)
  - Emotion-fit ratings
  - Perceived effort
- **Export formats**: CSV and JSON for analysis

### Emotion-to-Music Mapping

| Emotion | Valence | Energy | Tempo |
|---------|---------|--------|-------|
| Happy | >0.6 | >0.6 | Fast |
| Sad | <0.4 | <0.4 | Slow |
| Neutral | 0.4-0.6 | 0.4-0.6 | Medium |
| Energetic | >0.6 | >0.7 | Fast |
| Calm | 0.4-0.6 | <0.4 | Slow |

## Project Structure

```
Spotify/
├── app.py                      # Flask app (experiment UI + APIs)
├── music_recommender.py        # Emotion-to-song mapping
├── spotify_client.py           # Spotify integration
├── config.py                   # Configuration
├── data/
│   └── spotify_dataset.csv     # 4,830 tracks with audio features
├── experiment_data/            # Logged experiment data (auto-created)
├── templates/
│   └── experiment.html         # Unified experiment interface
└── static/
    ├── css/
    │   └── experiment.css      # Three-column layout styling
    └── js/
        └── experiment.js       # Experiment control logic
```

## Installation

### Prerequisites

- Python 3.11 (for TensorFlow/DeepFace compatibility)
- Webcam (for Condition B - or use mock mode)
- Spotify Premium account (recommended for playback control)

### Setup Steps

1. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Set up Spotify credentials** (if using real Spotify)
   
   a. Go to [Spotify Developer Dashboard](https://developer.spotify.com/dashboard)
   b. Create a new application
   c. Add `http://localhost:5000/callback` to Redirect URIs
   d. Edit `.env` with your credentials:
   ```
   SPOTIFY_CLIENT_ID=your_client_id_here
   SPOTIFY_CLIENT_SECRET=your_client_secret_here
   SPOTIFY_REDIRECT_URI=http://localhost:5000/callback
   ```

3. **Prepare dataset**
   
   Dataset should be in `data/spotify_dataset.csv` with columns: `track_name`, `track_artist`, `valence`, `energy`, `tempo`, `acousticness`

## Running the Experiment

### Start the server

```bash
python app.py
```

Or with real Spotify:
```bash
python app.py --real
```

### Open in browser
```
http://localhost:5000
```

### Running a session

1. **Setup Screen:**
   - Enter Participant ID (e.g., P001)
   - Select condition order (A→B or B→A for counterbalancing)
   - Set session duration (default: 10 min = 5 min per condition)
   - Check consent checkbox
   - Click "Start Experiment"

2. **Condition Execution:**
   - Each condition runs for half the session duration
   - Timer shows remaining time
   - Visual indicators show user vs system changes
   - System automatically transitions between conditions

3. **Questionnaires:**
   - After both conditions, questionnaire appears
   - Complete all questions
   - Click "Submit & Export Data"

4. **Data Export:**
   - Browser downloads CSV/JSON at the end of the session
   - Exports include: event logs, per-condition metrics, questionnaire responses

## Mock Mode (No Camera Required)

The experiment includes automatic fallback to mock emotion detection if:
- Camera access denied
- face-api.js models fail to load
- Running on device without webcam

Mock mode uses a predefined emotion sequence for reliable testing.

## Key API Endpoints

| Endpoint | Description |
|----------|-------------|
| `/` | Experiment interface |
| `/api/recommendations/<emotion>` | Get songs for emotion |
| `/api/search` | Search tracks within local dataset |
| `/api/spotify/search` | Search tracks |
| `/api/spotify/play` | Play track |
| `/api/spotify/control` | Control playback |

## Technologies

- **Backend**: Flask, Python 3.11
- **Music Data**: Spotify API (Spotipy), Kaggle dataset (4,830 tracks)
- **Emotion Detection**: face-api.js (browser-based)
- **Logging**: in-browser event log + CSV/JSON download
- **Frontend**: HTML, CSS, JavaScript

## License

This project is for educational purposes as part of an HCI course.

## Acknowledgments

- [DeepFace](https://github.com/serengil/deepface) (legacy module; not used in current experiment UI)
- [Spotipy](https://spotipy.readthedocs.io/) for Spotify integration
- [Spotify Audio Features](https://developer.spotify.com/documentation/web-api/reference/get-audio-features) documentation
