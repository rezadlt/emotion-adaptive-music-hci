/**
 * Experiment Mode JavaScript
 * Handles both conditions with comprehensive interaction logging
 * Supports session control, questionnaires, and data export
 */

// ==================== CONFIGURATION ====================
// Use mock emotion detection if URL has ?mock=true or if real detection fails.
// Also force mock when not on localhost/127.0.0.1, since most browsers block camera on http://LAN-IP.
const params = new URLSearchParams(window.location.search);
const isLocalhost = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1';
const FORCED_MOCK_BY_HOST = !isLocalhost && !params.has('mock');
const USE_MOCK_EMOTION = params.has('mock') || !isLocalhost;

// Live face monitoring (UI) interval. Music changes are still only decided per-track.
const LIVE_DETECTION_INTERVAL_MS = 1500;

// ==================== EXPERIMENT STATE ====================
const ExperimentState = {
    participantId: null,
    conditionOrder: 'manual-first',
    sessionDuration: 8, // total songs (both conditions)
    currentCondition: null, // 'manual' or 'adaptive'
    conditionIndex: 0, // 0 = first condition, 1 = second condition
    sessionStartTime: null,
    sessionEndTime: null,
    timerInterval: null,

    // Time-based session length (10 minutes per condition)
    conditionDurationMs: 10 * 60 * 1000,
    conditionRemainingMs: 0,

    // Track played songs to avoid repeats
    playedTrackUris: new Set(),
    
    // Detection settings
    emotionDetectionInterval: 30000, // 30 seconds (fixed interval per RQ)
    lastEmotionDetection: 0,
    useMockEmotion: USE_MOCK_EMOTION,
    
    // Playback state
    currentPlaylist: [],
    currentTrackIndex: -1,
    currentEmotion: 'neutral',
    isPlaying: false,
    isChangingTrack: false,

    // Live labeling/monitoring
    currentPlaylistMood: null,
    currentTrackMood: null,

    // Adaptive: start playback once on first detected mood
    hasStartedAdaptivePlayback: false,
    
    // Webcam
    videoStream: null,
    modelsLoaded: false,
    detectionLoop: null,
    faceAcquired: false,
    faceAcquireInterval: 1000,
    failedDetections: 0,
    maxFailedDetections: 5, // Auto-switch to mock after 5 failed detections

    // Adaptive: per-track emotion aggregation
    lastDetectedEmotion: 'neutral',
    lastDetectedConfidence: 0,
    trackEmotionWeights: null,
    trackEmotionSamples: 0,
    trackEmotionStartedAtMs: null,

    // Adaptive: Spotify playback monitoring
    playbackMonitor: null,
    currentSpotifyUri: null,
    previousSpotifyUri: null,
    lastAutoAdvanceAtMs: 0,
    autoAdvanceCooldownMs: 2500,

    // Adaptive: playback monitor bookkeeping
    lastPlaybackProgressMs: null,
    lastPlaybackDurationMs: null,
    lastPlaybackRemainingMs: null,
    lastPlaybackIsPlaying: null,
    lastPlaybackUri: null,
    consecutiveNullPlayback: 0,
    pendingTrackEnd: false,

    // Live face overlay
    overlayCanvas: null,
    overlayCtx: null,

    // Active interaction time (effort proxy)
    isActivelyInteracting: false,
    activeInteractionStartMs: null,
    activeInteractionTotalMs: 0,
    activeIdleTimeoutMs: 5000,
    activeIdleTimer: null
};

const ADAPTIVE_SUPPORTED_EMOTIONS = ['happy', 'sad', 'neutral', 'angry', 'fear', 'surprise', 'disgust'];

// ==================== IN-BROWSER LOGGING (MINIMAL) ====================
// Logs are stored in memory and exported as a file (CSV/JSON) at the end.
const ExperimentLog = {
    meta: {
        participant_id: null,
        condition_order: null,
        session_duration_minutes_total: null,
        started_at_iso: null
    },
    current: {
        condition: null,
        condition_order_index: 1,
        condition_started_at_ms: null
    },
    events: []
};

function nowIso() {
    return new Date().toISOString();
}

function msSinceConditionStart() {
    if (!ExperimentLog.current.condition_started_at_ms) return null;
    return Date.now() - ExperimentLog.current.condition_started_at_ms;
}

function noteUserInteraction() {
    if (!ExperimentState.isActivelyInteracting) {
        ExperimentState.isActivelyInteracting = true;
        ExperimentState.activeInteractionStartMs = Date.now();
    }
    if (ExperimentState.activeIdleTimer) {
        clearTimeout(ExperimentState.activeIdleTimer);
    }
    ExperimentState.activeIdleTimer = setTimeout(() => {
        if (ExperimentState.isActivelyInteracting && ExperimentState.activeInteractionStartMs) {
            ExperimentState.activeInteractionTotalMs += (Date.now() - ExperimentState.activeInteractionStartMs);
        }
        ExperimentState.isActivelyInteracting = false;
        ExperimentState.activeInteractionStartMs = null;
    }, ExperimentState.activeIdleTimeoutMs);
}

function finalizeActiveInteractionWindow() {
    if (ExperimentState.activeIdleTimer) {
        clearTimeout(ExperimentState.activeIdleTimer);
        ExperimentState.activeIdleTimer = null;
    }
    if (ExperimentState.isActivelyInteracting && ExperimentState.activeInteractionStartMs) {
        ExperimentState.activeInteractionTotalMs += (Date.now() - ExperimentState.activeInteractionStartMs);
    }
    ExperimentState.isActivelyInteracting = false;
    ExperimentState.activeInteractionStartMs = null;
}

function logEvent(event_type, actor, details = {}) {
    if (actor === 'user') {
        noteUserInteraction();
    }
    ExperimentLog.events.push({
        participant_id: ExperimentLog.meta.participant_id,
        condition: ExperimentLog.current.condition,
        condition_order: ExperimentLog.meta.condition_order,
        condition_order_index: ExperimentLog.current.condition_order_index,
        ts_iso: nowIso(),
        t_ms: msSinceConditionStart(),
        event_type,
        actor,
        current_emotion: ExperimentState.currentEmotion,
        current_song: getCurrentSongName(),
        details
    });
}

// Emotion mappings
const emotionEmojis = {
    'happy': '😊', 'sad': '😢', 'neutral': '😐',
    'angry': '😠', 'fear': '😰', 'surprise': '😲', 'disgust': '🤢'
};

const emotionMap = {
    'happy': 'happy', 'sad': 'sad', 'neutral': 'neutral',
    'angry': 'angry', 'fearful': 'fear', 'surprised': 'surprise', 'disgusted': 'disgust'
};

// ==================== INITIALIZATION ====================

document.addEventListener('DOMContentLoaded', () => {
    console.log('Experiment page loaded, initializing...');
    
    // Enable start button when consent is given and ID is entered
    const consentCheckbox = document.getElementById('consent-checkbox');
    const participantInput = document.getElementById('participant-id');
    const startBtn = document.getElementById('start-experiment-btn');
    
    if (!consentCheckbox || !participantInput || !startBtn) {
        console.error('Missing required elements:', {consentCheckbox, participantInput, startBtn});
        return;
    }
    
    function updateStartButton() {
        const hasConsent = consentCheckbox.checked;
        const hasId = participantInput.value.trim().length > 0;
        const canStart = hasConsent && hasId;
        
        startBtn.disabled = !canStart;
        
        // Visual feedback
        if (canStart) {
            startBtn.style.opacity = '1';
            startBtn.style.cursor = 'pointer';
        } else {
            startBtn.style.opacity = '0.5';
            startBtn.style.cursor = 'not-allowed';
        }
        
        console.log('Start button status:', {hasConsent, hasId, canStart, disabled: startBtn.disabled});
    }
    
    // Initial check
    updateStartButton();
    
    consentCheckbox.addEventListener('change', updateStartButton);
    participantInput.addEventListener('input', updateStartButton);

    const searchInput = document.getElementById('search-input');
    if (searchInput) {
        searchInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') {
                performSearch();
            }
        });
    }

    const refreshCameraBtn = document.getElementById('refresh-camera-btn');
    if (refreshCameraBtn) {
        refreshCameraBtn.addEventListener('click', async () => {
            refreshCameraBtn.disabled = true;
            const previousText = refreshCameraBtn.textContent;
            refreshCameraBtn.textContent = 'Refreshing…';
            try {
                await refreshCamera();
            } finally {
                refreshCameraBtn.disabled = false;
                refreshCameraBtn.textContent = previousText;
            }
        });
    }
    
    console.log('Experiment initialization complete');
});

function showCameraFallbackNotice(show) {
    const notice = document.getElementById('camera-fallback-notice');
    if (!notice) return;
    notice.style.display = show ? 'block' : 'none';
}

function enterManualFallbackFromCameraFailure() {
    // Stop any camera/detection activity
    stopAdaptiveDetection();
    ExperimentState.failedDetections = 0;
    ExperimentState.faceAcquired = false;

    // Hide adaptive panel and show manual panel so the user can continue
    const manualPanel = document.getElementById('manual-mood-panel');
    const adaptivePanel = document.getElementById('adaptive-emotion-panel');
    if (adaptivePanel) adaptivePanel.style.display = 'none';
    if (manualPanel) manualPanel.style.display = 'block';

    // Update webcam UI if it's visible later
    const placeholder = document.getElementById('webcam-placeholder');
    const videoEl = document.getElementById('video-element');
    if (videoEl) videoEl.style.display = 'none';
    if (placeholder) {
        placeholder.style.display = 'flex';
        placeholder.innerHTML = '<span>📷</span><p>Camera paused</p>';
    }

    // Remove adaptive status message if present
    const statusDiv = document.getElementById('detectionStatus');
    if (statusDiv) statusDiv.remove();

    showCameraFallbackNotice(true);
}

async function refreshCamera() {
    // Only meaningful in adaptive condition
    if (ExperimentState.currentCondition !== 'adaptive') return;

    showCameraFallbackNotice(false);

    // Switch UI back to adaptive panel
    const manualPanel = document.getElementById('manual-mood-panel');
    const adaptivePanel = document.getElementById('adaptive-emotion-panel');
    if (manualPanel) manualPanel.style.display = 'none';
    if (adaptivePanel) adaptivePanel.style.display = 'block';

    // Reset state and try camera again
    stopAdaptiveDetection();
    ExperimentState.useMockEmotion = false;
    ExperimentState.failedDetections = 0;
    ExperimentState.faceAcquired = false;

    const placeholder = document.getElementById('webcam-placeholder');
    if (placeholder) {
        placeholder.style.display = 'flex';
        placeholder.innerHTML = '<span>📷</span><p>Camera initializing...</p>';
    }

    await startAdaptiveDetection();
}

// ==================== LIVE FACE MONITORING (OVERLAY) ====================

function setupFaceOverlay() {
    const video = document.getElementById('video-element');
    const canvas = document.getElementById('face-overlay');
    if (!video || !canvas) return;

    ExperimentState.overlayCanvas = canvas;
    ExperimentState.overlayCtx = canvas.getContext('2d');

    const sync = () => {
        const w = video.videoWidth || 0;
        const h = video.videoHeight || 0;
        if (w > 0 && h > 0) {
            canvas.width = w;
            canvas.height = h;
        }
    };

    video.addEventListener('loadedmetadata', sync);
    window.addEventListener('resize', sync);
    sync();
}

function clearFaceOverlay() {
    const canvas = ExperimentState.overlayCanvas || document.getElementById('face-overlay');
    const ctx = ExperimentState.overlayCtx || (canvas ? canvas.getContext('2d') : null);
    if (!canvas || !ctx) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
}

function drawFaceOverlay(detections, label) {
    const video = document.getElementById('video-element');
    const canvas = ExperimentState.overlayCanvas || document.getElementById('face-overlay');
    const ctx = ExperimentState.overlayCtx || (canvas ? canvas.getContext('2d') : null);
    if (!video || !canvas || !ctx) return;
    if (typeof faceapi === 'undefined') return;

    const w = video.videoWidth || 0;
    const h = video.videoHeight || 0;
    if (w <= 0 || h <= 0) return;

    // Ensure canvas internal resolution matches video.
    if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w;
        canvas.height = h;
    }

    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (!detections) return;

    // Use face-api built-in drawing (handles scaling).
    const dims = { width: w, height: h };
    faceapi.matchDimensions(canvas, dims);
    const resized = faceapi.resizeResults(detections, dims);
    faceapi.draw.drawDetections(canvas, resized);

    // Add a small label above the box.
    const box = resized?.detection?.box;
    if (box && label) {
        ctx.font = '16px sans-serif';
        const pad = 6;
        const textW = ctx.measureText(label).width;
        const x = Math.max(0, box.x);
        const y = Math.max(0, box.y - 24);
        ctx.fillStyle = 'rgba(0, 0, 0, 0.6)';
        ctx.fillRect(x, y, textW + pad * 2, 22);
        ctx.fillStyle = 'rgba(255, 255, 255, 0.95)';
        ctx.fillText(label, x + pad, y + 16);
    }
}

// ==================== EXPERIMENT CONTROL ====================

async function startExperiment() {
    // Get settings
    ExperimentState.participantId = document.getElementById('participant-id').value.trim();
    ExperimentState.conditionOrder = document.getElementById('condition-order').value;
    ExperimentState.sessionDuration = parseInt(document.getElementById('session-duration').value);
    // Each condition is 10 minutes
    ExperimentState.conditionDurationMs = 10 * 60 * 1000;

    ExperimentLog.meta.participant_id = ExperimentState.participantId;
    ExperimentLog.meta.condition_order = ExperimentState.conditionOrder;
    ExperimentLog.meta.session_duration_minutes_total = ExperimentState.sessionDuration;
    ExperimentLog.meta.started_at_iso = nowIso();
    
    // Determine first condition
    ExperimentState.currentCondition = ExperimentState.conditionOrder === 'manual-first' ? 'manual' : 'adaptive';
    ExperimentState.conditionIndex = 0;
    
    // Hide setup, show interface
    document.getElementById('setup-screen').style.display = 'none';
    document.getElementById('experiment-interface').style.display = 'block';
    
    // Update UI
    document.getElementById('display-participant-id').textContent = ExperimentState.participantId;
    
    // Start first condition
    await startCondition(ExperimentState.currentCondition);
}

async function startCondition(condition) {
    ExperimentState.currentCondition = condition;
    ExperimentState.sessionStartTime = Date.now();
    ExperimentState.currentPlaylist = [];
    ExperimentState.currentTrackIndex = -1;
    ExperimentState.currentSpotifyUri = null;
    ExperimentState.playedTrackUris = new Set();
    ExperimentState.conditionRemainingMs = ExperimentState.conditionDurationMs;
    startConditionTimer();

    // Reset live mood label state
    ExperimentState.currentPlaylistMood = null;
    ExperimentState.currentTrackMood = null;
    updateTrackMoodUI();

    // Reset adaptive one-time auto-start per condition
    ExperimentState.hasStartedAdaptivePlayback = false;

    // Reset per-condition active interaction tracking
    finalizeActiveInteractionWindow();
    ExperimentState.activeInteractionTotalMs = 0;

    // Set local logger context
    ExperimentLog.current.condition = condition;
    ExperimentLog.current.condition_order_index = ExperimentState.conditionIndex + 1;
    ExperimentLog.current.condition_started_at_ms = Date.now();
    
    // Update UI for condition
    const badge = document.getElementById('condition-badge');
    const label = document.getElementById('condition-label');
    
    if (condition === 'manual') {
        label.textContent = 'Manual Selection';
        badge.className = 'condition-badge manual';
        document.getElementById('manual-mood-panel').style.display = 'block';
        document.getElementById('adaptive-emotion-panel').style.display = 'none';
    } else {
        label.textContent = 'Emotion-Adaptive';
        badge.className = 'condition-badge adaptive';
        document.getElementById('manual-mood-panel').style.display = 'none';
        document.getElementById('adaptive-emotion-panel').style.display = 'block';
        
        // Start webcam and emotion detection
        await startAdaptiveDetection();
    }
    
    // Log condition start
    await logAction('condition_start', 'system', { condition });
    
    // Song-based design: no timer. Condition ends after song quota.
}

async function endCondition() {
    // Stop timer
    if (ExperimentState.timerInterval) {
        clearInterval(ExperimentState.timerInterval);
    }
    
    // Stop adaptive detection if running
    if (ExperimentState.currentCondition === 'adaptive') {
        stopAdaptiveDetection();
    }

    stopPlaybackMonitor();

    // Finalize active interaction time for this condition
    finalizeActiveInteractionWindow();
    
    // Stop music
    try {
        await fetch('/api/spotify/control', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ action: 'pause' })
        });
    } catch (e) { /* ignore */ }
    
    // Log condition end
    await logAction('condition_end', 'system', {
        condition: ExperimentState.currentCondition,
        duration_seconds: (Date.now() - ExperimentState.sessionStartTime) / 1000,
        active_interaction_ms: ExperimentState.activeInteractionTotalMs
    });
    
    // Show questionnaire
    showQuestionnaire();
}

function startTimer() {
    // Use time-based countdown (10 minutes per condition)
    startConditionTimer();
}

function startConditionTimer() {
    const timerEl = document.getElementById('session-timer');
    if (ExperimentState.timerInterval) {
        clearInterval(ExperimentState.timerInterval);
    }
    
    const updateDisplay = () => {
        const totalSec = Math.max(0, Math.floor(ExperimentState.conditionRemainingMs / 1000));
        const minutes = Math.floor(totalSec / 60);
        const seconds = totalSec % 60;
        if (timerEl) {
            timerEl.textContent = `${minutes}:${seconds.toString().padStart(2, '0')}`;
            if (totalSec <= 60) {
                timerEl.className = 'timer-value critical';
            } else if (totalSec <= 120) {
                timerEl.className = 'timer-value warning';
            } else {
                timerEl.className = 'timer-value';
            }
        }
    };
    
    updateDisplay();
    ExperimentState.timerInterval = setInterval(() => {
        ExperimentState.conditionRemainingMs -= 1000;
        updateDisplay();
        if (ExperimentState.conditionRemainingMs <= 0) {
            endCondition();
        }
    }, 1000);
}

function isTrackAlreadyPlayed(track) {
    const uri = track.track_uri || track.track_id || `${track.track_name}::${track.artist_name}`;
    return ExperimentState.playedTrackUris.has(uri);
}

function markTrackAsPlayed(track) {
    const uri = track.track_uri || track.track_id || `${track.track_name}::${track.artist_name}`;
    ExperimentState.playedTrackUris.add(uri);
}

// ==================== LOGGING ====================

async function logAction(actionType, source, details = {}) {
    const actor = source === 'user' ? 'user' : 'system';
    logEvent(actionType, actor, details);
}

function getCurrentSongName() {
    if (ExperimentState.currentTrackIndex >= 0 && 
        ExperimentState.currentTrackIndex < ExperimentState.currentPlaylist.length) {
        return ExperimentState.currentPlaylist[ExperimentState.currentTrackIndex].track_name;
    }
    return null;
}

function formatMoodLabel(mood) {
    if (!mood) return '—';
    const s = String(mood).trim();
    if (!s) return '—';
    return s.charAt(0).toUpperCase() + s.slice(1);
}

function updateTrackMoodUI() {
    const el = document.getElementById('track-mood-label');
    if (!el) return;
    el.textContent = formatMoodLabel(ExperimentState.currentTrackMood ?? ExperimentState.currentPlaylistMood);
}

// ==================== MANUAL MODE FUNCTIONS ====================

async function selectMood(emotion) {
    console.log('selectMood called with:', emotion);

    // Immediate UI feedback
    const playlistEl = document.getElementById('playlist');
    if (playlistEl) {
        playlistEl.innerHTML = '<p class="placeholder-text">Loading songs…</p>';
    }
    
    // Log user action
    await logAction('mood_select', 'user', { selected_mood: emotion });
    console.log('Action logged');
    
    ExperimentState.currentEmotion = emotion;
    
    // Update UI
    document.querySelectorAll('.mood-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.emotion === emotion);
    });
    document.getElementById('manual-mood-display').textContent = 
        emotion.charAt(0).toUpperCase() + emotion.slice(1);
    console.log('UI updated, fetching playlist...');
    
    // Fetch recommendations
    await fetchPlaylistForEmotion(emotion, 'user');
    console.log('Playlist fetch complete');
}

// ==================== ADAPTIVE MODE FUNCTIONS ====================

async function startAdaptiveDetection() {
    console.log('startAdaptiveDetection called, useMockEmotion:', ExperimentState.useMockEmotion);
    const placeholder = document.getElementById('webcam-placeholder');
    
    // If using mock emotion, skip camera and models
    if (ExperimentState.useMockEmotion) {
        console.log('Using mock emotion detection');
        if (typeof FORCED_MOCK_BY_HOST !== 'undefined' && FORCED_MOCK_BY_HOST) {
            placeholder.innerHTML = '<span>🎭</span><p>Simulated Emotion Detection<br/><small>Open using http://127.0.0.1:5000 to enable camera</small></p>';
        } else {
            placeholder.innerHTML = '<span>🎭</span><p>Simulated Emotion Detection<br/><small>Mock mode enabled</small></p>';
        }
        startMockEmotionDetection();
        return;
    }
    
    const video = document.getElementById('video-element');
    
    // Wait for face-api.js to load if needed
    if (typeof faceapi === 'undefined') {
        console.log('Waiting for face-api.js to load...');
        placeholder.innerHTML = '<span>⏳</span><p>Loading face-api.js...</p>';
        let attempts = 0;
        while (typeof faceapi === 'undefined' && attempts < 50) {
            await new Promise(resolve => setTimeout(resolve, 100));
            attempts++;
        }
        if (typeof faceapi === 'undefined') {
            console.error('face-api.js failed to load, falling back to mock emotion');
            ExperimentState.useMockEmotion = true;
            placeholder.innerHTML = '<span>🎭</span><p>Using simulated emotion detection<br/><small>Camera loading failed</small></p>';
            startMockEmotionDetection();
            return;
        }
        console.log('face-api.js loaded after', attempts * 100, 'ms');
    }
    
    try {
        setupFaceOverlay();
        // Load face-api models
        if (!ExperimentState.modelsLoaded) {
            console.log('Loading face-api models...');
            placeholder.innerHTML = '<span>⏳</span><p>Loading models...</p>';
            const loaded = await loadFaceApiModels();
            if (!loaded) {
                console.error('Failed to load face-api models, falling back to mock emotion');
                ExperimentState.useMockEmotion = true;
                placeholder.innerHTML = '<span>🎭</span><p>Using simulated emotion detection<br/><small>Model loading failed</small></p>';
                startMockEmotionDetection();
                return;
            }
            console.log('Models loaded successfully');
        }
        
        // Request camera
        console.log('Requesting camera access...');
        placeholder.innerHTML = '<span>📷</span><p>Requesting camera...</p>';
        ExperimentState.videoStream = await navigator.mediaDevices.getUserMedia({
            video: { width: { ideal: 320 }, height: { ideal: 240 }, facingMode: 'user' }
        });
        console.log('Camera access granted');
        
        video.srcObject = ExperimentState.videoStream;
        video.style.display = 'block';
        placeholder.style.display = 'none';
        
        await new Promise(resolve => {
            video.onloadedmetadata = () => { 
                video.play(); 
                console.log('Video playing');
                resolve(); 
            };
        });
        
        // Wait a bit for video to stabilize
        await new Promise(resolve => setTimeout(resolve, 1000));
        console.log('Starting face acquisition loop...');
        ExperimentState.faceAcquired = false;
        ExperimentState.failedDetections = 0;
        
        // Show instruction to user
        const adaptivePanel = document.querySelector('.adaptive-panel');
        const statusDiv = document.createElement('div');
        statusDiv.id = 'detectionStatus';
        statusDiv.style.cssText = 'background: #e3f2fd; padding: 8px; border-radius: 4px; margin: 10px 0; font-size: 13px; text-align: center;';
        statusDiv.textContent = '👤 Position your face in frame for detection';
        if (adaptivePanel && !document.getElementById('detectionStatus')) {
            adaptivePanel.insertBefore(statusDiv, adaptivePanel.querySelector('#currentEmotion'));
        }
        
        // Start fast retries until we successfully detect a face,
        // then switch to a frequent interval for live monitoring.
        ExperimentState.detectionLoop = setInterval(async () => {
            const faceDetected = await detectAndUpdateEmotion();
            if (faceDetected && !ExperimentState.faceAcquired) {
                ExperimentState.faceAcquired = true;
                if (ExperimentState.detectionLoop) {
                    clearInterval(ExperimentState.detectionLoop);
                }
                ExperimentState.detectionLoop = setInterval(async () => {
                    await detectAndUpdateEmotion();
                }, LIVE_DETECTION_INTERVAL_MS);
                console.log('Face acquired. Switching to live detection interval:', LIVE_DETECTION_INTERVAL_MS, 'ms');
            }
        }, ExperimentState.faceAcquireInterval);
        
        // Also do initial detection
        console.log('Running initial emotion detection...');
        const faceDetected = await detectAndUpdateEmotion();
        if (faceDetected && !ExperimentState.faceAcquired) {
            ExperimentState.faceAcquired = true;
            if (ExperimentState.detectionLoop) {
                clearInterval(ExperimentState.detectionLoop);
            }
            ExperimentState.detectionLoop = setInterval(async () => {
                await detectAndUpdateEmotion();
            }, LIVE_DETECTION_INTERVAL_MS);
            console.log('Face acquired on initial detection. Switching to live detection interval:', LIVE_DETECTION_INTERVAL_MS, 'ms');
        }
        
    } catch (error) {
        console.error('Camera error:', error);
        placeholder.innerHTML = '<span>❌</span><p>Camera access denied<br/>Please allow camera in browser settings</p>';
    }
}

function stopAdaptiveDetection() {
    if (ExperimentState.detectionLoop) {
        clearInterval(ExperimentState.detectionLoop);
        ExperimentState.detectionLoop = null;
    }
    
    if (ExperimentState.videoStream) {
        ExperimentState.videoStream.getTracks().forEach(track => track.stop());
        ExperimentState.videoStream = null;
    }

    clearFaceOverlay();
}

async function loadFaceApiModels() {
    // Check if face-api.js is loaded
    if (typeof faceapi === 'undefined') {
        console.error('face-api.js not loaded! Make sure the script tag is present and loaded.');
        return false;
    }
    
    // Use the correct model path from jsdelivr (models are in a separate repo)
    const MODEL_URL = 'https://cdn.jsdelivr.net/gh/justadudewhohacks/face-api.js@master/weights';
    console.log('Loading face-api models from:', MODEL_URL);
    console.log('faceapi object:', faceapi);
    
    try {
        console.log('Loading tinyFaceDetector...');
        await faceapi.nets.tinyFaceDetector.loadFromUri(MODEL_URL);
        console.log('tinyFaceDetector loaded');
        
        console.log('Loading faceExpressionNet...');
        await faceapi.nets.faceExpressionNet.loadFromUri(MODEL_URL);
        console.log('faceExpressionNet loaded');
        
        ExperimentState.modelsLoaded = true;
        console.log('All face-api models loaded successfully');
        return true;
    } catch (error) {
        console.error('Error loading models:', error);
        console.error('Error details:', error.message, error.stack);
        return false;
    }
}

// ==================== MOCK EMOTION DETECTION ====================

function startMockEmotionDetection() {
    console.log('Starting mock emotion detection with', ExperimentState.emotionDetectionInterval / 1000, 'second intervals');
    
    // Realistic emotion sequence for testing
    const emotionSequence = ['neutral', 'happy', 'neutral', 'sad', 'neutral', 'happy', 'surprise', 'neutral'];
    let sequenceIndex = 0;
    
    // Start detection loop with same interval as real detection
    ExperimentState.detectionLoop = setInterval(async () => {
        const emotion = emotionSequence[sequenceIndex % emotionSequence.length];
        sequenceIndex++;
        
        console.log('Mock emotion detected:', emotion);
        await updateEmotionUI(emotion, 0.85);
    }, ExperimentState.emotionDetectionInterval);
    
    // Do initial detection
    updateEmotionUI(emotionSequence[0], 0.85);
}

async function updateEmotionUI(emotion, confidence) {
    console.log('Updating emotion UI:', emotion, 'confidence:', confidence);
    
    // Log emotion prediction (system action)
    await logAction('emotion_prediction', 'system', {
        detected_emotion: emotion,
        confidence: confidence,
        detection_method: ExperimentState.useMockEmotion ? 'mock' : 'face-api'
    });
    
    // Update UI
    const emojiEl = document.getElementById('emotion-emoji');
    const labelEl = document.getElementById('emotion-label');
    const confEl = document.getElementById('emotion-confidence');
    if (emojiEl) emojiEl.textContent = emotionEmojis[emotion] || '😐';
    if (labelEl) labelEl.textContent = emotion.charAt(0).toUpperCase() + emotion.slice(1);
    if (confEl) confEl.textContent = `(${Math.round((confidence || 0) * 100)}%)`;
    
    // Track last detection
    ExperimentState.lastDetectedEmotion = emotion;
    ExperimentState.lastDetectedConfidence = confidence;

    // Adaptive mode: keep sampling emotions during the current track
    if (ExperimentState.currentCondition === 'adaptive' && ExperimentState.isPlaying) {
        addTrackEmotionSample(emotion, confidence);
    }

    // In adaptive mode:
    // - On the FIRST detected mood, start playback from that mood (user asked for this).
    // - After playback starts, mood changes only refresh the playlist UI and NEVER interrupt the song (RQ rule).
    if (ExperimentState.currentCondition === 'adaptive') {
        const previousEmotion = ExperimentState.currentEmotion;
        ExperimentState.currentEmotion = emotion;

        // First-time: start playback from the first detected mood
        if (!ExperimentState.hasStartedAdaptivePlayback) {
            ExperimentState.hasStartedAdaptivePlayback = true;
            await fetchPlaylistForEmotion(emotion, 'system', { autoPlayFirst: true });
            return;
        }

        // If emotion changed, just update the UI label - do NOT refresh playlist mid-song
        if (previousEmotion !== emotion) {
            console.log(`Emotion changed from ${previousEmotion} to ${emotion} - updating label only`);
            
            // Show visual feedback for emotion change (but don't interrupt playback)
            const indicator = document.getElementById('change-indicator');
            if (indicator) {
                indicator.className = 'change-indicator system-change';
                document.getElementById('change-icon').textContent = '🎭';
                document.getElementById('change-text').textContent = `Mood: ${emotion}`;
                indicator.style.display = 'flex';
                setTimeout(() => { indicator.style.display = 'none'; }, 2000);
            }
        }
        return;
    }
}

function initTrackEmotionWindow(seedEmotion, seedConfidence) {
    ExperimentState.trackEmotionWeights = {};
    for (const e of ADAPTIVE_SUPPORTED_EMOTIONS) {
        ExperimentState.trackEmotionWeights[e] = 0;
    }
    ExperimentState.trackEmotionSamples = 0;
    ExperimentState.trackEmotionStartedAtMs = Date.now();

    if (seedEmotion) {
        addTrackEmotionSample(seedEmotion, seedConfidence ?? 0);
    }
}

function addTrackEmotionSample(emotion, confidence) {
    if (!ExperimentState.trackEmotionWeights) {
        initTrackEmotionWindow(null, null);
    }
    const e = ADAPTIVE_SUPPORTED_EMOTIONS.includes(emotion) ? emotion : 'neutral';
    const w = Math.max(0, Number(confidence) || 0);
    ExperimentState.trackEmotionWeights[e] = (ExperimentState.trackEmotionWeights[e] || 0) + (w > 0 ? w : 1);
    ExperimentState.trackEmotionSamples += 1;
}

function computeMeanEmotion() {
    const weights = ExperimentState.trackEmotionWeights;
    if (!weights) return 'neutral';
    let bestEmotion = 'neutral';
    let best = -Infinity;
    for (const [e, w] of Object.entries(weights)) {
        if (w > best) {
            best = w;
            bestEmotion = e;
        }
    }
    return bestEmotion;
}

async function advanceAdaptiveSong(reason) {
    const meanEmotion = computeMeanEmotion();
    await logAction('track_emotion_mean', 'system', {
        reason,
        mean_emotion: meanEmotion,
        samples: ExperimentState.trackEmotionSamples,
        weights: ExperimentState.trackEmotionWeights
    });

    // Reset for the upcoming track
    initTrackEmotionWindow(null, null);

    // End-of-track decision point: now it is allowed to start the next song.
    await fetchPlaylistForEmotion(meanEmotion, 'system', { autoPlayFirst: true });
}

async function advanceManualSong() {
    // Manual mode: simply advance to next song in playlist
    console.log('Manual mode: auto-advancing to next song');
    console.log('Current index:', ExperimentState.currentTrackIndex, 'Playlist length:', ExperimentState.currentPlaylist.length);
    
    // Prevent rapid repeated calls
    const now = Date.now();
    if (now - ExperimentState.lastAutoAdvanceAtMs < 2000) {
        console.log('Skipping manual advance (too soon)');
        return;
    }
    ExperimentState.lastAutoAdvanceAtMs = now;
    
    if (ExperimentState.currentPlaylist.length === 0) {
        console.warn('No playlist available for manual advance');
        return;
    }
    
    if (ExperimentState.currentTrackIndex < ExperimentState.currentPlaylist.length - 1) {
        console.log('Advancing to next track:', ExperimentState.currentTrackIndex + 1);
        await selectTrack(ExperimentState.currentTrackIndex + 1, 'system');
    } else {
        // Reached end of playlist - loop back to start
        console.log('Reached end of playlist, looping to start');
        await selectTrack(0, 'system');
    }
}

function startPlaybackMonitor() {
    if (ExperimentState.playbackMonitor) return;
    ExperimentState.playbackMonitor = setInterval(async () => {
        if (!ExperimentState.isPlaying) return;

        try {
            const resp = await fetch('/api/spotify/playback');
            if (!resp.ok) return;
            const data = await resp.json();
            const pb = data.playback;

            // No playback data means track might have ended
            if (!pb) {
                ExperimentState.consecutiveNullPlayback += 1;
                const wasNearEnd = ExperimentState.lastPlaybackRemainingMs && ExperimentState.lastPlaybackRemainingMs <= 5000;
                
                // If we saw the track was near end and now playback is null, song ended
                if (wasNearEnd && ExperimentState.consecutiveNullPlayback >= 2) {
                    console.log('Natural track end detected (null playback after near end)');
                    ExperimentState.consecutiveNullPlayback = 0;
                    
                    if (ExperimentState.currentCondition === 'adaptive') {
                        await advanceAdaptiveSong('track_end_natural');
                    } else if (ExperimentState.currentCondition === 'manual') {
                        await advanceManualSong();
                    }
                }
                return;
            }

            ExperimentState.consecutiveNullPlayback = 0;

            const progress = pb.progress_ms;
            const duration = pb.duration_ms;
            const isPlaying = pb.is_playing;
            const uri = pb.uri;

            // Update tracking state
            if (typeof progress === 'number' && typeof duration === 'number') {
                ExperimentState.lastPlaybackProgressMs = progress;
                ExperimentState.lastPlaybackDurationMs = duration;
                ExperimentState.lastPlaybackRemainingMs = duration - progress;
                ExperimentState.lastPlaybackIsPlaying = isPlaying;
                ExperimentState.lastPlaybackUri = uri;

                // If track is not playing and was very close to the end, it finished naturally
                const nearEnd = ExperimentState.lastPlaybackRemainingMs <= 3000;
                if (!isPlaying && nearEnd) {
                    console.log('Natural track end detected (not playing + near end)', {
                        condition: ExperimentState.currentCondition,
                        remaining: ExperimentState.lastPlaybackRemainingMs,
                        progress,
                        duration
                    });
                    
                    if (ExperimentState.currentCondition === 'adaptive') {
                        await advanceAdaptiveSong('track_end_natural');
                    } else if (ExperimentState.currentCondition === 'manual') {
                        await advanceManualSong();
                    }
                }
            }
        } catch (e) {
            // ignore polling failures
        }
    }, 2000);
}

function stopPlaybackMonitor() {
    if (ExperimentState.playbackMonitor) {
        clearInterval(ExperimentState.playbackMonitor);
        ExperimentState.playbackMonitor = null;
    }
}

async function detectAndUpdateEmotion() {
    console.log('detectAndUpdateEmotion called at', new Date().toLocaleTimeString());
    const video = document.getElementById('video-element');
    if (!video) {
        console.error('Video element not found');
        return false;
    }
    if (!ExperimentState.modelsLoaded) {
        console.error('Models not loaded yet');
        return false;
    }

    // Avoid counting failures while the camera is still initializing.
    if (video.readyState < 2 || video.videoWidth === 0 || video.videoHeight === 0) {
        const statusDiv = document.getElementById('detectionStatus');
        if (statusDiv) {
            statusDiv.style.background = '#e3f2fd';
            statusDiv.textContent = '⏳ Initializing camera...';
        }
        return false;
    }
    
    try {
        console.log('Detecting face and expressions...');
        const detections = await faceapi
            .detectSingleFace(
                video,
                new faceapi.TinyFaceDetectorOptions({ inputSize: 224, scoreThreshold: 0.4 })
            )
            .withFaceExpressions();
        
        if (!detections) {
            ExperimentState.failedDetections++;
            console.warn(`No face detected (${ExperimentState.failedDetections}/${ExperimentState.maxFailedDetections})`);
            
            // Update status message
            const statusDiv = document.getElementById('detectionStatus');
            if (statusDiv) {
                statusDiv.style.background = '#fff3cd';
                statusDiv.textContent = `⚠️ No face detected (${ExperimentState.failedDetections}/${ExperimentState.maxFailedDetections}) - Position your face in camera`;
            }

            clearFaceOverlay();
            
            // After multiple failures, switch to mock mode
            if (ExperimentState.failedDetections >= ExperimentState.maxFailedDetections) {
                console.warn('Too many failed detections, switching to manual selection (with camera refresh option)');
                enterManualFallbackFromCameraFailure();
            }
            return false;
        }
        
        // Reset failed counter on successful detection
        ExperimentState.failedDetections = 0;
        
        // Update status to show success
        const statusDiv = document.getElementById('detectionStatus');
        if (statusDiv) {
            statusDiv.style.background = '#d4edda';
            statusDiv.textContent = '✅ Face detected successfully';
        }
        
        if (detections.expressions) {
            let maxEmotion = 'neutral';
            let maxConfidence = 0;
            
            console.log('Raw emotions:', detections.expressions);
            
            for (const [emotion, confidence] of Object.entries(detections.expressions)) {
                if (confidence > maxConfidence) {
                    maxConfidence = confidence;
                    maxEmotion = emotion;
                }
            }
            
            console.log('Detected emotion:', maxEmotion, 'with confidence:', maxConfidence);
            
            const mappedEmotion = emotionMap[maxEmotion] || 'neutral';
            console.log('Mapped to:', mappedEmotion);

            // Live overlay (bounding box + label)
            drawFaceOverlay(detections, `${mappedEmotion} ${Math.round(maxConfidence * 100)}%`);
            
            // Use the unified update function
            await updateEmotionUI(mappedEmotion, maxConfidence);
        }
        return true;
    } catch (error) {
        console.error('Emotion detection error:', error);
        clearFaceOverlay();
        return false;
    }
}

// ==================== PLAYLIST FUNCTIONS ====================

async function fetchPlaylistForEmotion(emotion, source, options = {}) {
    console.log('fetchPlaylistForEmotion called:', emotion, source);
    const playlistEl = document.getElementById('playlist');
    try {
        if (playlistEl) {
            playlistEl.innerHTML = '<p class="placeholder-text">🎵 Loading songs...</p>';
        }
        
        let response, data;
        
        // Different behavior for manual vs adaptive mode
        if (ExperimentState.currentCondition === 'manual') {
            // Manual mode: fetch only songs for the selected emotion
            response = await fetch(`/api/recommendations/${emotion}?n=all`);
            console.log('Manual mode - Response status:', response.status);
            if (!response.ok) {
                const text = await response.text();
                throw new Error(`Recommendations failed: ${response.status} ${text}`);
            }
            data = await response.json();
        } else {
            // Adaptive mode: fetch ALL songs from all emotions so user has full choice
            response = await fetch(`/api/recommendations/all?n=all`);
            console.log('Adaptive mode - Response status:', response.status);
            if (!response.ok) {
                const text = await response.text();
                throw new Error(`Recommendations failed: ${response.status} ${text}`);
            }
            data = await response.json();
        }
        
        console.log('Received data:', data);
        
        if (data.songs && data.songs.length > 0) {
            // Filter out already-played songs (no repeats)
            const unplayedSongs = data.songs.filter(s => !isTrackAlreadyPlayed(s));
            ExperimentState.currentPlaylist = unplayedSongs.length > 0 ? unplayedSongs : data.songs;

            // Store current emotion for highlighting in adaptive mode
            ExperimentState.currentPlaylistMood = emotion;
            ExperimentState.currentTrackMood = null;
            updateTrackMoodUI();

            renderPlaylist(ExperimentState.currentPlaylist, emotion);
            console.log('Playlist rendered with', ExperimentState.currentPlaylist.length, 'songs');
            
            // Log playlist update
            await logAction('playlist_update', source, {
                emotion: emotion,
                song_count: ExperimentState.currentPlaylist.length
            });
            
            // MANUAL MODE: never auto-play; user must click a song
            // ADAPTIVE MODE: auto-play first matching emotion song when requested
            const isManual = ExperimentState.currentCondition === 'manual';
            const autoPlayFirst = !isManual && (options.autoPlayFirst === true);
            if (autoPlayFirst) {
                // Find first song matching the current emotion
                const matchingIndex = ExperimentState.currentPlaylist.findIndex(s => 
                    s.emotion && s.emotion.toLowerCase() === emotion.toLowerCase()
                );
                const indexToPlay = matchingIndex >= 0 ? matchingIndex : 0;
                await selectTrack(indexToPlay, source);
                console.log('Auto-playing track at index', indexToPlay);
            }
        } else {
            console.warn('No songs in response');
            ExperimentState.currentPlaylist = [];
            ExperimentState.currentTrackIndex = -1;
            ExperimentState.currentPlaylistMood = null;
            updateTrackMoodUI();
            if (playlistEl) {
                playlistEl.innerHTML = `<p class="placeholder-text">No songs available</p>`;
            }
        }
    } catch (error) {
        console.error('Error fetching playlist:', error);
        if (playlistEl) {
            playlistEl.innerHTML = '<p class="placeholder-text">⚠️ Could not load songs. Please try again.</p>';
        }
    }
}

function renderPlaylist(songs, currentEmotion = null) {
    const playlistEl = document.getElementById('playlist');
    
    if (!songs || songs.length === 0) {
        playlistEl.innerHTML = '<p class="placeholder-text">No songs available</p>';
        return;
    }
    
    // In adaptive mode, highlight songs matching the current detected emotion
    const isAdaptive = ExperimentState.currentCondition === 'adaptive';
    
    playlistEl.innerHTML = songs.map((song, index) => {
        const isPlaying = index === ExperimentState.currentTrackIndex;
        const songEmotion = song.emotion ? song.emotion.toLowerCase() : null;
        const matchesEmotion = isAdaptive && currentEmotion && songEmotion === currentEmotion.toLowerCase();
        
        let itemClass = 'playlist-item';
        if (isPlaying) itemClass += ' playing';
        if (matchesEmotion) itemClass += ' emotion-match';
        
        const emotionBadge = matchesEmotion ? ' <span class="emotion-badge">⭐</span>' : '';
        
        return `
        <div class="${itemClass}" 
             data-index="${index}">
            <span class="track-number">${index + 1}</span>
            <div class="track-details">
                <div class="track-title">${song.track_name}${emotionBadge}</div>
                <div class="track-artist">${song.artist_name}</div>
            </div>
        </div>
    `;
    }).join('');
    
    // Add click event listeners to all playlist items
    document.querySelectorAll('.playlist-item').forEach(item => {
        item.addEventListener('click', async function() {
            const index = parseInt(this.dataset.index);
            await selectTrack(index, 'user');
        });
    });
}

async function selectTrack(index, source) {
    if (index < 0 || index >= ExperimentState.currentPlaylist.length) return;
    
    const previousIndex = ExperimentState.currentTrackIndex;
    ExperimentState.currentTrackIndex = index;
    const track = ExperimentState.currentPlaylist[index];

    // Live mood label: track inherits the mood of the playlist it was selected from
    ExperimentState.currentTrackMood = ExperimentState.currentPlaylistMood;
    updateTrackMoodUI();

    // Mark this track as played (for no-repeat filtering)
    markTrackAsPlayed(track);
    
    // Reset debounce timer and track-end detection to prevent immediate auto-advance
    ExperimentState.lastAutoAdvanceAtMs = Date.now();
    ExperimentState.pendingTrackEnd = false;
    ExperimentState.consecutiveNullPlayback = 0;
    
    // Log action
    const actionType = source === 'system' ? 'system_song_change' : 'song_select';
    await logAction(actionType, source, {
        track_name: track.track_name,
        artist_name: track.artist_name,
        track_index: index,
        previous_index: previousIndex,
        initiated_by: source
    });
    
    // Update UI
    document.getElementById('track-name').textContent = track.track_name;
    document.getElementById('artist-name').textContent = track.artist_name;
    
    // Show change indicator
    showChangeIndicator(source);
    
    // Update audio features
    updateAudioFeatures(track);
    
    // Update playlist highlighting
    document.querySelectorAll('.playlist-item').forEach((item, i) => {
        item.classList.toggle('playing', i === index);
    });

    // Adaptive mode: start per-track emotion window (seed with latest detection)
    if (ExperimentState.currentCondition === 'adaptive') {
        initTrackEmotionWindow(ExperimentState.lastDetectedEmotion, ExperimentState.lastDetectedConfidence);
    }
    
    // Update current URI BEFORE playing to prevent playback monitor from detecting false transition
    ExperimentState.currentSpotifyUri = track.uri;
    
    // Start playback monitor for both modes (handles auto-advance)
    startPlaybackMonitor();
    
    // Play on Spotify
    await playTrackOnSpotify(track);
}

function showChangeIndicator(source) {
    const indicator = document.getElementById('change-indicator');
    indicator.className = source === 'system' ? 'change-indicator system-change' : 'change-indicator user-change';
    document.getElementById('change-icon').textContent = source === 'system' ? '🤖' : '👆';
    document.getElementById('change-text').textContent = source === 'system' ? 'Auto-selected' : 'You selected';
    indicator.style.display = 'flex';
    
    // Hide after animation
    setTimeout(() => {
        indicator.style.display = 'none';
    }, 3000);
}

function updateAudioFeatures(track) {
    const valence = track.valence || 0.5;
    const energy = track.energy || 0.5;

    // Valence/Energy UI may be removed; guard to avoid breaking playback.
    const valenceBar = document.getElementById('valence-bar');
    const valenceValue = document.getElementById('valence-value');
    const energyBar = document.getElementById('energy-bar');
    const energyValue = document.getElementById('energy-value');
    if (!valenceBar || !valenceValue || !energyBar || !energyValue) return;
    
    valenceBar.style.width = `${valence * 100}%`;
    valenceValue.textContent = valence.toFixed(2);
    energyBar.style.width = `${energy * 100}%`;
    energyValue.textContent = energy.toFixed(2);
}

async function playTrackOnSpotify(track) {
    try {
        // Search for track
        let searchResponse = await fetch(
            `/api/spotify/search?q=${encodeURIComponent(track.track_name)}&artist=${encodeURIComponent(track.artist_name)}&limit=1`
        );
        if (!searchResponse.ok) {
            const text = await searchResponse.text();
            throw new Error(`Spotify search failed: ${searchResponse.status} ${text}`);
        }
        let searchData = await searchResponse.json();
        
        // Fallback: search without artist
        if (!searchData.tracks || searchData.tracks.length === 0) {
            searchResponse = await fetch(
                `/api/spotify/search?q=${encodeURIComponent(track.track_name)}&limit=5`
            );
            if (!searchResponse.ok) {
                const text = await searchResponse.text();
                throw new Error(`Spotify search failed: ${searchResponse.status} ${text}`);
            }
            searchData = await searchResponse.json();
        }
        
        if (searchData.tracks && searchData.tracks.length > 0) {
            const spotifyTrack = searchData.tracks[0];

            ExperimentState.currentSpotifyUri = spotifyTrack.uri;
            ExperimentState.lastPlaybackUri = spotifyTrack.uri;
            ExperimentState.lastPlaybackProgressMs = null;
            ExperimentState.lastPlaybackDurationMs = null;
            ExperimentState.lastPlaybackRemainingMs = null;
            ExperimentState.lastPlaybackIsPlaying = null;
            ExperimentState.consecutiveNullPlayback = 0;
            ExperimentState.pendingTrackEnd = false;
            
            // Update album art
            if (spotifyTrack.album_art) {
                document.getElementById('album-art').innerHTML = 
                    `<img src="${spotifyTrack.album_art}" alt="Album Art">`;
            }
            
            // Play
            const playResp = await fetch('/api/spotify/play', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ track_uri: spotifyTrack.uri })
            });

            if (!playResp.ok) {
                const text = await playResp.text();
                throw new Error(`Spotify play failed: ${playResp.status} ${text}`);
            }

            const playData = await playResp.json().catch(() => ({}));
            if (!playData.success) {
                throw new Error(playData.error || 'Spotify play failed');
            }
            
            ExperimentState.isPlaying = true;
            // Update previous URI after successful playback start
            ExperimentState.previousSpotifyUri = spotifyTrack.uri;
            updatePlayButton();
        } else {
            console.warn('Spotify search returned no results');
        }
    } catch (error) {
        console.error('Spotify playback error:', error);
        const artistEl = document.getElementById('artist-name');
        if (artistEl) {
            artistEl.textContent = 'Spotify playback failed (see Console)';
        }
    }
}

// ==================== PLAYER CONTROLS ====================

async function togglePlay() {
    const btn = document.getElementById('play-btn');
    if (btn.disabled) return;
    btn.disabled = true;
    
    const action = ExperimentState.isPlaying ? 'pause' : 'resume';
    
    await logAction('play_pause', 'user', { action });
    
    try {
        await fetch('/api/spotify/control', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ action })
        });
        
        ExperimentState.isPlaying = !ExperimentState.isPlaying;
        updatePlayButton();
    } catch (error) {
        console.error('Playback control error:', error);
    } finally {
        const btn = document.getElementById('play-btn');
        if (btn) btn.disabled = false;
    }
}

async function previousTrack() {
    // Prevent double-clicks
    if (ExperimentState.isChangingTrack) return;
    ExperimentState.isChangingTrack = true;
    
    try {
        await logAction('prev_track', 'user', { current_index: ExperimentState.currentTrackIndex });
        
        if (ExperimentState.currentTrackIndex > 0) {
            await selectTrack(ExperimentState.currentTrackIndex - 1, 'user');
        } else if (ExperimentState.currentPlaylist.length > 0) {
            await selectTrack(ExperimentState.currentPlaylist.length - 1, 'user');
        }
    } finally {
        ExperimentState.isChangingTrack = false;
    }
}

async function nextTrack() {
    // Prevent double-clicks
    if (ExperimentState.isChangingTrack) return;
    ExperimentState.isChangingTrack = true;
    
    try {
        await logAction('next_track', 'user', { current_index: ExperimentState.currentTrackIndex });
        
        // This counts as a skip
        await logAction('skip', 'user', { 
            skipped_track: getCurrentSongName(),
            skipped_index: ExperimentState.currentTrackIndex
        });

        // Adaptive mode: advance based on collected emotion samples
        if (ExperimentState.currentCondition === 'adaptive') {
            await advanceAdaptiveSong('user_next');
        } else {
            // Manual mode: cycle through playlist
            if (ExperimentState.currentTrackIndex < ExperimentState.currentPlaylist.length - 1) {
                await selectTrack(ExperimentState.currentTrackIndex + 1, 'user');
            } else if (ExperimentState.currentPlaylist.length > 0) {
                await selectTrack(0, 'user');
            }
        }
    } finally {
        ExperimentState.isChangingTrack = false;
    }
}

async function setVolume(value) {
    await logAction('volume_change', 'user', { volume: value });
    
    try {
        await fetch('/api/spotify/control', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ action: 'volume', value: parseInt(value) })
        });
    } catch (error) {
        console.error('Volume control error:', error);
    }
}

function updatePlayButton() {
    const icon = ExperimentState.isPlaying ? '⏸️' : '▶️';
    document.getElementById('play-btn').textContent = icon;
}

// ==================== QUESTIONNAIRE ====================

function showQuestionnaire() {
    // Show/hide the correct questionnaire based on condition
    const isManual = ExperimentState.currentCondition === 'manual';
    document.getElementById('sus-questionnaire-manual').style.display = isManual ? 'block' : 'none';
    document.getElementById('sus-questionnaire-adaptive').style.display = isManual ? 'none' : 'block';
    
    document.getElementById('questionnaire-modal').style.display = 'flex';
    document.getElementById('questionnaire-title').textContent = 
        `Feedback: ${isManual ? 'Manual Selection' : 'Emotion-Adaptive'} Mode`;
}

async function submitQuestionnaire() {
    // Collect all responses
    const responses = {};
    
    // SUS questions
    for (let i = 1; i <= 10; i++) {
        const selected = document.querySelector(`input[name="sus_${i}"]:checked`);
        if (selected) {
            responses[`sus_${i}`] = selected.value;
        }
    }
    
    // Emotion fit questions (now 5 items)
    for (let i = 1; i <= 5; i++) {
        const selected = document.querySelector(`input[name="fit_${i}"]:checked`);
        if (selected) {
            responses[`fit_${i}`] = selected.value;
        }
    }
    
    // Effort questions
    for (let i = 1; i <= 3; i++) {
        const selected = document.querySelector(`input[name="effort_${i}"]:checked`);
        if (selected) {
            responses[`effort_${i}`] = selected.value;
        }
    }
    
    // Log questionnaire locally
    await logAction('questionnaire', 'user', {
        questionnaire_type: 'combined',
        responses
    });
    
    // Hide questionnaire
    document.getElementById('questionnaire-modal').style.display = 'none';
    
    // Clear questionnaire selections
    document.querySelectorAll('.questionnaire-section input[type="radio"]').forEach(input => {
        input.checked = false;
    });
    
    // Check if there's a second condition
    ExperimentState.conditionIndex++;
    
    if (ExperimentState.conditionIndex < 2) {
        // Start second condition
        const nextCondition = ExperimentState.currentCondition === 'manual' ? 'adaptive' : 'manual';
        
        // Show brief transition message
        alert(`First condition complete!\n\nNow starting: ${nextCondition === 'manual' ? 'Manual Selection' : 'Emotion-Adaptive'} mode.\n\nClick OK to continue.`);
        
        // Reset timer display to 10:00
        document.getElementById('session-timer').textContent = '10:00';
        document.getElementById('session-timer').className = 'timer-value';
        
        // Reset playlist display
        document.getElementById('playlist').innerHTML = 
            '<p class="placeholder-text">Select a mood to see songs</p>';
        document.getElementById('track-name').textContent = 'No track playing';
        document.getElementById('artist-name').textContent = 'Select a mood to begin';
        document.getElementById('album-art').innerHTML = '<span class="placeholder-icon">🎵</span>';
        
        await startCondition(nextCondition);
    } else {
        // Experiment complete
        console.log('Experiment complete, showing completion screen');
        await showCompletionScreen();
    }
}

// ==================== COMPLETION ====================

async function showCompletionScreen() {
    document.getElementById('experiment-interface').style.display = 'none';
    document.getElementById('complete-screen').style.display = 'flex';

    const summaryEl = document.getElementById('experiment-summary');
    if (summaryEl) {
        summaryEl.innerHTML = computeSummaryHtml();
    }
}

async function downloadData(format) {
    try {
        const payload = {
            meta: ExperimentLog.meta,
            events: ExperimentLog.events
        };

        if (!payload.events || payload.events.length === 0) {
            alert('No data to export');
            return;
        }

        const baseName = `experiment_${ExperimentState.participantId || 'participant'}_${Date.now()}`;
        let content;
        let filename;
        let type;

        if (format === 'json') {
            content = JSON.stringify(payload, null, 2);
            filename = `${baseName}.json`;
            type = 'application/json';
        } else {
            content = convertEventsToCSV(payload.events);
            filename = `${baseName}.csv`;
            type = 'text/csv';
        }

        const blob = new Blob([content], { type });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        a.click();
        URL.revokeObjectURL(url);
    } catch (error) {
        console.error('Export error:', error);
        alert('Error exporting data');
    }
}

function computeSummaryHtml() {
    const events = ExperimentLog.events;
    if (!events || events.length === 0) {
        return '<p class="placeholder-text">No events recorded.</p>';
    }

    const conditions = ['manual', 'adaptive'];
    let html = '<table style="width:100%; border-collapse: collapse;">';

    for (const condition of conditions) {
        const condEvents = events.filter(e => e.condition === condition);
        if (condEvents.length === 0) continue;

        const condEnd = condEvents.filter(e => e.event_type === 'condition_end').slice(-1)[0];
        const durationSeconds = condEnd?.details?.duration_seconds ?? null;
        const activeMs = condEnd?.details?.active_interaction_ms ?? null;

        const userEvents = condEvents.filter(e => e.actor === 'user');
        const systemEvents = condEvents.filter(e => e.actor === 'system');

        const searches = userEvents.filter(e => e.event_type === 'search').length;
        const skips = userEvents.filter(e => e.event_type === 'skip').length;
        const userSongChanges = userEvents.filter(e => e.event_type === 'song_select' || e.event_type === 'song_change').length;
        const systemSongChanges = systemEvents.filter(e => e.event_type === 'system_song_change' || e.event_type === 'song_change').length;
        const emotionPredictions = systemEvents.filter(e => e.event_type === 'emotion_prediction').length;

        html += `<tr><td colspan="2"><strong>${condition === 'manual' ? 'Manual Selection' : 'Emotion-Adaptive'}</strong></td></tr>`;
        html += `<tr><td>Duration:</td><td>${durationSeconds != null ? Math.round(durationSeconds / 60) : '-'} minutes</td></tr>`;
        html += `<tr><td>Active interaction time:</td><td>${activeMs != null ? Math.round(activeMs / 1000) : '-'} seconds</td></tr>`;
        html += `<tr><td>User actions:</td><td>${userEvents.length}</td></tr>`;
        html += `<tr><td>System actions:</td><td>${systemEvents.length}</td></tr>`;
        html += `<tr><td>Searches:</td><td>${searches}</td></tr>`;
        html += `<tr><td>Skips:</td><td>${skips}</td></tr>`;
        html += `<tr><td>User song changes:</td><td>${userSongChanges}</td></tr>`;
        html += `<tr><td>System song changes:</td><td>${systemSongChanges}</td></tr>`;
        html += `<tr><td>Emotion predictions:</td><td>${emotionPredictions}</td></tr>`;
        html += '<tr><td colspan="2"><hr></td></tr>';
    }

    html += '</table>';
    return html;
}

function convertEventsToCSV(events) {
    const headers = [
        'participant_id','condition','condition_order','condition_order_index','ts_iso','t_ms','event_type','actor','current_emotion','current_song','details'
    ];
    const lines = [headers.join(',')];

    for (const e of events) {
        const row = [
            e.participant_id,
            e.condition,
            e.condition_order,
            e.condition_order_index,
            e.ts_iso,
            e.t_ms,
            e.event_type,
            e.actor,
            e.current_emotion,
            e.current_song,
            JSON.stringify(e.details || {})
        ].map(v => {
            const s = (v === null || v === undefined) ? '' : String(v);
            return '"' + s.replace(/"/g, '""') + '"';
        });
        lines.push(row.join(','));
    }

    return lines.join('\n');
}

// ==================== DATASET SEARCH (REQUIRED INTERACTION) ====================

async function performSearch() {
    const input = document.getElementById('search-input');
    const query = input ? input.value.trim() : '';
    if (!query) return;

    const playlistEl = document.getElementById('playlist');
    if (playlistEl) {
        playlistEl.innerHTML = '<p class="placeholder-text">Searching…</p>';
    }

    await logAction('search', 'user', { query });

    try {
        const resp = await fetch(`/api/search?q=${encodeURIComponent(query)}&limit=20`);
        if (!resp.ok) {
            const text = await resp.text();
            throw new Error(`Search failed: ${resp.status} ${text}`);
        }
        const data = await resp.json();
        const tracks = data.tracks || [];

        ExperimentState.currentPlaylist = tracks;
        ExperimentState.currentTrackIndex = -1;

        if (tracks.length === 0) {
            if (playlistEl) playlistEl.innerHTML = '<p class="placeholder-text">No search results</p>';
            return;
        }

        renderPlaylist(tracks);
    } catch (err) {
        console.error('Search error:', err);
        if (playlistEl) playlistEl.innerHTML = '<p class="placeholder-text">⚠️ Search failed. Try again.</p>';
    }
}
