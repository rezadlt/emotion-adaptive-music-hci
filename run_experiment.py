"""
Quick start script for HCI experiment
Runs in mock mode (no webcam/Spotify required)
"""

import sys
sys.path.append('.')

from app import app, initialize_app

if __name__ == '__main__':
    print("\n" + "="*60)
    print("HCI EXPERIMENT: Emotion-Adaptive Music Interface")
    print("="*60)
    print("\nInitializing in MOCK MODE (no webcam/Spotify needed)...")
    
    # Initialize with mock data
    initialize_app(use_mock=False)
    
    print("\n" + "="*60)
    print("✓ Server ready!")
    print("="*60)
    print("\nOpen in browser: http://localhost:5000")
    print("\nPress Ctrl+C to stop\n")
    
    # Run Flask app
    app.run(host='0.0.0.0', port=5000, debug=False)
