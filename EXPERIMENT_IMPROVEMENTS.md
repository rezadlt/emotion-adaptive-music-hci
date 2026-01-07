# Experiment System Improvements - Dec 17, 2025

## Overview
Comprehensive revision to make the emotion-adaptive music interface more reliable and robust for HCI experiments.

## Key Improvements

### 1. **Automatic Fallback System**
- Added intelligent fallback to simulated emotion detection if real detection fails
- Graceful degradation: camera → models → mock detection
- No experiment interruption due to technical issues
- Logs detection method used for analysis

### 2. **Mock Emotion Detection Mode**
- Realistic emotion sequence: neutral → happy → neutral → sad → neutral → happy → surprise → neutral
- Uses same 30-second interval as real detection
- Perfect for testing experiment flow without camera
- Activate with `?mock=true` URL parameter or automatic fallback

### 3. **Fixed Timer Issues**
- Corrected counterbalanced timing: total duration split equally between conditions
- 10 minutes total = 5 minutes per condition (testing)
- 20 minutes total = 10 minutes per condition (default)
- 30 minutes total = 15 minutes per condition
- Clear labeling in UI

### 4. **Enhanced Error Handling**
- Multiple fallback attempts before giving up
- User-friendly error messages with clear explanations
- Console logging for debugging
- Automatic recovery when possible

### 5. **Better User Communication**
- Info banner explaining emotion detection and fallback
- Visual indicators showing detection method (camera vs simulated)
- Clear status messages during loading
- Instructions for testing mode

## Usage

### Normal Operation
1. Open: `http://localhost:5000/experiment`
2. System attempts webcam-based emotion detection
3. Automatically falls back to simulation if needed

### Testing Mode (Recommended)
1. Open: `http://localhost:5000/experiment?mock=true`
2. Forces simulated emotion detection (no camera needed)
3. Perfect for development and testing
4. Same experiment flow and data logging

### For Participants
1. Manual mode: Works perfectly, no changes needed
2. Adaptive mode: 
   - Requests camera permission (if not using mock)
   - Shows "🎭 Simulated Emotion Detection" if fallback occurs
   - Experiment continues normally either way

## Technical Details

### Detection Methods Priority
1. **Face-api.js with webcam** (preferred for real studies)
   - Loads models from GitHub CDN
   - Real-time facial expression detection
   - 30-second fixed intervals

2. **Mock/Simulated detection** (fallback/testing)
   - Predefined emotion sequence
   - Same timing and behavior
   - Labeled in logs for transparency

### Logged Metadata
All emotion detections now include:
- `detection_method`: 'face-api' or 'mock'
- `confidence`: Detection confidence (0.85 for mock)
- `detected_emotion`: The emotion identified
- `timestamp`: When detection occurred

### Error Recovery
- Camera permission denied → mock mode
- Models fail to load → mock mode
- face-api.js not loaded → mock mode
- Video stream error → mock mode

## Recommendations for Real Studies

1. **Pre-test camera setup**: Have participants test camera before experiment
2. **Use Safari or Chrome**: Better webcam support than VS Code browser
3. **Inform participants**: Explain the fallback system in consent form
4. **Log analysis**: Filter by `detection_method` to separate real vs mock data
5. **Testing phase**: Use `?mock=true` for all pilot testing

## Development Testing

```bash
# Test with mock emotion (no camera)
open "http://localhost:5000/experiment?mock=true"

# Test with real camera (may fallback to mock)
open "http://localhost:5000/experiment"

# Check console for:
# - "Using mock emotion detection" or "Loading face-api models..."
# - Emotion change logs every 30 seconds
# - Playlist updates triggered by emotion changes
```

## Files Modified
- `static/js/experiment.js`: Added mock detection, fallback logic, error handling
- `templates/experiment.html`: Added info banner, updated duration options
- All changes backward compatible with existing logs

## Benefits for HCI Research
✅ Robust experiment execution (no crashes due to camera issues)
✅ Consistent timing for within-subjects design
✅ Transparent data logging (method documented)
✅ Easy testing without hardware requirements
✅ Production-ready for real participants
