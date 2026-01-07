#!/bin/bash
# Run the HCI Experiment prototype (Flask + Spotipy + dataset search)
# Note: Emotion detection is browser-based (face-api.js). No DeepFace server dependency.

cd "$(dirname "$0")"

# Kill any existing process on port 5000
pids=$(lsof -ti:5000 2>/dev/null || true)
if [ -n "$pids" ]; then
	kill -9 $pids 2>/dev/null || true
fi
sleep 1

# Run with Python 3.11 virtual environment
echo "Starting HCI Experiment server..."
.venv311/bin/python app.py --real

