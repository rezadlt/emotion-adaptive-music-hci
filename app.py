"""
HCI Experiment: Emotion-Adaptive Music Interface
Simplified version - Only experiment-related functionality

Research Question:
How does automatic emotion-based music playback compare to direct music 
selection in terms of interaction effort, music-emotion fit, and usability?
"""

import os
from flask import Flask, render_template, jsonify, request

from config import FLASK_HOST, FLASK_PORT, FLASK_DEBUG
from music_recommender import MusicRecommender
from spotify_client import get_spotify_client

# Initialize Flask app
app = Flask(__name__)
app.secret_key = os.urandom(24)

# Initialize components
music_recommender = MusicRecommender()
spotify_client = None


def initialize_app(use_mock=True):
    """Initialize application components."""
    global spotify_client
    
    # Initialize Spotify client
    spotify_client = get_spotify_client(use_mock=use_mock)
    
    # Auto-authenticate with Spotify if in real mode
    if not use_mock and spotify_client:
        print("Authenticating with Spotify...")
        if spotify_client.authenticate():
            print(f"Authenticated as: {spotify_client.sp.me()['display_name']}")
            devices = spotify_client.sp.devices()
            if devices['devices']:
                print(f"Using device: {devices['devices'][0]['name']}")
            print("Spotify authentication successful!")
        else:
            print("Spotify authentication failed. Check your credentials.")
    
    # Load music dataset
    music_recommender.load_dataset()
    print("Application initialized successfully")


# ==================== Routes ====================

@app.route('/')
def index():
    """Redirect to experiment page."""
    return render_template('experiment.html')


# ==================== Core API Endpoints for Experiment ====================

@app.route('/api/recommendations/<emotion>')
def get_recommendations(emotion):
    """Get music recommendations for a specific emotion or all songs."""
    n_param = request.args.get('n', '5')
    n = None if n_param == 'all' else int(n_param)
    
    # Special endpoint to get all songs with emotion labels
    if emotion.lower() == 'all':
        songs = music_recommender.get_all_songs_with_emotions(n=n)
        return jsonify({'emotion': 'all', 'songs': songs})
    
    songs = music_recommender.get_songs_for_emotion(emotion, n=n)
    return jsonify({'emotion': emotion, 'songs': songs})


@app.route('/api/search')
def search_dataset():
    """Search the local dataset (same music pool for both conditions)."""
    query = request.args.get('q', '').strip()
    limit = request.args.get('limit', 20, type=int)

    if not query:
        return jsonify({'tracks': []})

    tracks = music_recommender.search_tracks(query, limit=limit)
    return jsonify({'tracks': tracks})


# ==================== Spotify Integration ====================

@app.route('/api/spotify/search')
def spotify_search():
    """Search for tracks on Spotify."""
    query = request.args.get('q', '')
    artist = request.args.get('artist', None)
    limit = request.args.get('limit', 5, type=int)
    
    if spotify_client and query:
        tracks = spotify_client.search_track(query, artist, limit)
        return jsonify({'tracks': tracks})
    
    return jsonify({'error': 'Invalid request'}), 400


@app.route('/api/spotify/play', methods=['POST'])
def spotify_play():
    """Play a track on Spotify."""
    data = request.get_json()
    # Accept both keys (frontend historically used `uri`)
    track_uri = (data or {}).get('track_uri') or (data or {}).get('uri')
    
    if spotify_client and track_uri:
        ok = spotify_client.play_track(track_uri)
        if ok:
            return jsonify({'success': True})
        return jsonify({'success': False, 'error': getattr(spotify_client, 'last_error', None)})
    
    return jsonify({'error': 'Invalid request'}), 400


@app.route('/api/spotify/devices')
def spotify_devices():
    """List available Spotify Connect devices (debug helper)."""
    if not spotify_client:
        return jsonify({'success': False, 'error': 'Spotify not initialized'}), 500

    devices = []
    if hasattr(spotify_client, 'get_devices'):
        devices = spotify_client.get_devices() or []

    return jsonify({'success': True, 'devices': devices, 'selected_device_id': getattr(spotify_client, 'device_id', None)})


@app.route('/api/spotify/control', methods=['POST'])
def spotify_control():
    """Control Spotify playback (play, pause, next, previous)."""
    data = request.get_json()
    action = data.get('action')
    
    if not spotify_client:
        return jsonify({'error': 'Spotify not initialized'}), 500
    
    try:
        # Map UI actions to client methods. Keep aliases for stability.
        if action in ('play', 'resume'):
            ok = spotify_client.resume()
        elif action == 'pause':
            ok = spotify_client.pause()
        elif action == 'next':
            ok = spotify_client.next_track()
        elif action == 'previous':
            ok = spotify_client.previous_track()
        elif action == 'volume':
            value = int((data or {}).get('value', 50))
            ok = spotify_client.set_volume(value)
        else:
            return jsonify({'error': 'Invalid action'}), 400
        
        return jsonify({'success': bool(ok), 'action': action})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/spotify/playback')
def spotify_playback():
    """Get current Spotify playback state (for client-side polling)."""
    if not spotify_client:
        return jsonify({'success': False, 'error': 'Spotify not initialized'}), 500

    playback = spotify_client.get_current_playback()
    if playback is None:
        return jsonify({'success': True, 'playback': None})

    return jsonify({'success': True, 'playback': playback})


# ==================== Main ====================

if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='HCI Experiment: Emotion-Adaptive Music Interface')
    parser.add_argument('--real', action='store_true', help='Use real Spotify (not mock)')
    args = parser.parse_args()
    
    use_mock = not args.real
    initialize_app(use_mock=use_mock)
    
    mode_str = "MOCK MODE (testing)" if use_mock else "REAL MODE (Spotify)"
    
    print(f"\n{'='*60}")
    print("HCI Experiment: Emotion-Adaptive Music Interface")
    print(f"Mode: {mode_str}")
    print(f"{'='*60}")
    print(f"Open in browser: http://localhost:{FLASK_PORT}")
    print(f"\n✅ Condition A: Manual Selection (mood buttons)")
    print(f"✅ Condition B: Emotion-Adaptive (webcam detection)")
    print(f"✅ Logging: Browser collects events; export CSV/JSON at the end")
    print(f"✅ Questionnaires: SUS + Emotion-Fit + Effort (exported with logs)")
    if not use_mock:
        print(f"\n⚠️  Open in Safari/Chrome for camera access")
    print(f"{'='*60}\n")
    
    app.run(
        host=FLASK_HOST,
        port=FLASK_PORT,
        debug=FLASK_DEBUG,
        use_reloader=False,
        threaded=True
    )
