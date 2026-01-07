"""
Experiment Logger Module
Comprehensive logging for HCI experiment data collection
Tracks all user interactions, system events, and session metrics
"""

import os
import json
import csv
from datetime import datetime
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field, asdict
from enum import Enum
import threading


class ActionType(Enum):
    """Types of logged actions."""
    # User-initiated actions
    CLICK = "click"
    SKIP = "skip"
    SEARCH = "search"
    SONG_SELECT = "song_select"
    MOOD_SELECT = "mood_select"
    PLAY_PAUSE = "play_pause"
    VOLUME_CHANGE = "volume_change"
    PREV_TRACK = "prev_track"
    NEXT_TRACK = "next_track"
    
    # System-initiated actions
    SYSTEM_SONG_CHANGE = "system_song_change"
    EMOTION_DETECTED = "emotion_detected"
    PLAYLIST_UPDATE = "playlist_update"
    
    # Session events
    SESSION_START = "session_start"
    SESSION_END = "session_end"
    CONDITION_START = "condition_start"
    CONDITION_END = "condition_end"
    
    # Questionnaire events
    QUESTIONNAIRE_START = "questionnaire_start"
    QUESTIONNAIRE_SUBMIT = "questionnaire_submit"


class Condition(Enum):
    """Experimental conditions."""
    MANUAL = "manual"          # Condition A - Direct Selection
    ADAPTIVE = "adaptive"      # Condition B - Emotion-Adaptive


@dataclass
class LogEntry:
    """Single log entry for an action or event."""
    timestamp: str
    participant_id: str
    condition: str
    action_type: str
    action_source: str  # "user" or "system"
    details: Dict[str, Any] = field(default_factory=dict)
    
    # Additional context
    current_emotion: Optional[str] = None
    emotion_confidence: Optional[float] = None
    current_song: Optional[str] = None
    session_elapsed_seconds: float = 0.0


@dataclass
class SessionMetrics:
    """Aggregated metrics for a session."""
    participant_id: str
    condition: str
    start_time: str
    end_time: Optional[str] = None
    duration_seconds: float = 0.0
    
    # Interaction counts
    total_clicks: int = 0
    total_skips: int = 0
    total_searches: int = 0
    total_song_selections: int = 0
    total_mood_selections: int = 0
    total_play_pauses: int = 0
    total_prev_tracks: int = 0
    total_next_tracks: int = 0
    
    # System actions
    total_system_song_changes: int = 0
    total_emotion_detections: int = 0
    total_playlist_updates: int = 0
    
    # Derived metrics
    user_initiated_actions: int = 0
    system_initiated_actions: int = 0
    interaction_time_seconds: float = 0.0


@dataclass
class QuestionnaireResponse:
    """Questionnaire response data."""
    timestamp: str
    participant_id: str
    condition: str
    questionnaire_type: str  # "sus", "emotion_fit", "effort"
    responses: Dict[str, Any] = field(default_factory=dict)
    
    # SUS score (calculated)
    sus_score: Optional[float] = None


class ExperimentLogger:
    """
    Comprehensive experiment logger for HCI study.
    Logs all interactions, computes metrics, and exports data.
    """
    
    def __init__(self, data_dir: str = "experiment_data"):
        """Initialize the experiment logger."""
        self.data_dir = data_dir
        self.logs: List[LogEntry] = []
        self.sessions: Dict[str, SessionMetrics] = {}
        self.questionnaires: List[QuestionnaireResponse] = []
        
        # Current session state
        self.current_participant: Optional[str] = None
        self.current_condition: Optional[Condition] = None
        self.session_start_time: Optional[datetime] = None
        self.last_interaction_time: Optional[datetime] = None
        
        # Thread safety
        self._lock = threading.Lock()
        
        # Ensure data directory exists
        os.makedirs(data_dir, exist_ok=True)
    
    def start_session(self, participant_id: str, condition: str, order: int = 1) -> Dict:
        """
        Start a new experimental session.
        
        Args:
            participant_id: Unique participant identifier
            condition: 'manual' or 'adaptive'
            order: 1 or 2 (for counterbalancing)
        """
        with self._lock:
            self.current_participant = participant_id
            self.current_condition = Condition(condition)
            self.session_start_time = datetime.now()
            
            session_key = f"{participant_id}_{condition}"
            self.sessions[session_key] = SessionMetrics(
                participant_id=participant_id,
                condition=condition,
                start_time=self.session_start_time.isoformat()
            )
            
            # Log session start
            self._log_action(
                ActionType.SESSION_START,
                "system",
                {"order": order, "condition": condition}
            )
            
            return {
                "status": "started",
                "participant_id": participant_id,
                "condition": condition,
                "start_time": self.session_start_time.isoformat()
            }
    
    def end_session(self) -> Dict:
        """End the current session and compute final metrics."""
        with self._lock:
            if not self.current_participant or not self.current_condition:
                return {"status": "error", "message": "No active session"}
            
            end_time = datetime.now()
            session_key = f"{self.current_participant}_{self.current_condition.value}"
            
            if session_key in self.sessions:
                session = self.sessions[session_key]
                session.end_time = end_time.isoformat()
                session.duration_seconds = (end_time - self.session_start_time).total_seconds()
                
                # Calculate user vs system actions
                session.user_initiated_actions = (
                    session.total_clicks + session.total_skips + session.total_searches +
                    session.total_song_selections + session.total_mood_selections +
                    session.total_play_pauses + session.total_prev_tracks + session.total_next_tracks
                )
                session.system_initiated_actions = (
                    session.total_system_song_changes + session.total_playlist_updates
                )
            
            # Log session end
            self._log_action(ActionType.SESSION_END, "system", {
                "duration_seconds": session.duration_seconds if session_key in self.sessions else 0
            })
            
            # Save data
            self._save_session_data()
            
            result = {
                "status": "ended",
                "session_key": session_key,
                "metrics": asdict(self.sessions[session_key]) if session_key in self.sessions else {}
            }
            
            # Reset state
            self.current_participant = None
            self.current_condition = None
            self.session_start_time = None
            
            return result
    
    def log_user_action(self, action_type: str, details: Dict = None,
                        current_emotion: str = None, current_song: str = None) -> Dict:
        """Log a user-initiated action."""
        return self._log_action(
            ActionType(action_type),
            "user",
            details or {},
            current_emotion,
            current_song
        )
    
    def log_system_action(self, action_type: str, details: Dict = None,
                          current_emotion: str = None, emotion_confidence: float = None,
                          current_song: str = None) -> Dict:
        """Log a system-initiated action."""
        return self._log_action(
            ActionType(action_type),
            "system",
            details or {},
            current_emotion,
            current_song,
            emotion_confidence
        )
    
    def _log_action(self, action_type: ActionType, source: str, details: Dict,
                    current_emotion: str = None, current_song: str = None,
                    emotion_confidence: float = None) -> Dict:
        """Internal method to log an action."""
        with self._lock:
            now = datetime.now()
            elapsed = 0.0
            if self.session_start_time:
                elapsed = (now - self.session_start_time).total_seconds()
            
            entry = LogEntry(
                timestamp=now.isoformat(),
                participant_id=self.current_participant or "unknown",
                condition=self.current_condition.value if self.current_condition else "unknown",
                action_type=action_type.value,
                action_source=source,
                details=details,
                current_emotion=current_emotion,
                emotion_confidence=emotion_confidence,
                current_song=current_song,
                session_elapsed_seconds=elapsed
            )
            
            self.logs.append(entry)
            
            # Update session metrics
            self._update_session_metrics(action_type, source)
            
            # Track interaction time
            if source == "user":
                self.last_interaction_time = now
            
            return {"status": "logged", "entry_id": len(self.logs)}
    
    def _update_session_metrics(self, action_type: ActionType, source: str):
        """Update session metrics based on action type."""
        if not self.current_participant or not self.current_condition:
            return
        
        session_key = f"{self.current_participant}_{self.current_condition.value}"
        if session_key not in self.sessions:
            return
        
        session = self.sessions[session_key]
        
        # Map action types to metric counters
        metric_map = {
            ActionType.CLICK: "total_clicks",
            ActionType.SKIP: "total_skips",
            ActionType.SEARCH: "total_searches",
            ActionType.SONG_SELECT: "total_song_selections",
            ActionType.MOOD_SELECT: "total_mood_selections",
            ActionType.PLAY_PAUSE: "total_play_pauses",
            ActionType.PREV_TRACK: "total_prev_tracks",
            ActionType.NEXT_TRACK: "total_next_tracks",
            ActionType.SYSTEM_SONG_CHANGE: "total_system_song_changes",
            ActionType.EMOTION_DETECTED: "total_emotion_detections",
            ActionType.PLAYLIST_UPDATE: "total_playlist_updates",
        }
        
        if action_type in metric_map:
            attr = metric_map[action_type]
            setattr(session, attr, getattr(session, attr) + 1)
    
    def log_questionnaire(self, questionnaire_type: str, responses: Dict) -> Dict:
        """Log questionnaire responses."""
        with self._lock:
            now = datetime.now()
            
            # Calculate SUS score if applicable
            sus_score = None
            if questionnaire_type == "sus":
                sus_score = self._calculate_sus_score(responses)
            
            response = QuestionnaireResponse(
                timestamp=now.isoformat(),
                participant_id=self.current_participant or "unknown",
                condition=self.current_condition.value if self.current_condition else "unknown",
                questionnaire_type=questionnaire_type,
                responses=responses,
                sus_score=sus_score
            )
            
            self.questionnaires.append(response)
            
            # Log the event
            self._log_action(
                ActionType.QUESTIONNAIRE_SUBMIT,
                "user",
                {"questionnaire_type": questionnaire_type, "sus_score": sus_score}
            )
            
            return {
                "status": "submitted",
                "questionnaire_type": questionnaire_type,
                "sus_score": sus_score
            }
    
    def _calculate_sus_score(self, responses: Dict) -> float:
        """
        Calculate SUS (System Usability Scale) score.
        
        SUS has 10 questions rated 1-5.
        Odd questions: score = response - 1
        Even questions: score = 5 - response
        Total = sum of scores * 2.5
        """
        try:
            scores = []
            for i in range(1, 11):
                key = f"sus_{i}"
                if key in responses:
                    response = int(responses[key])
                    if i % 2 == 1:  # Odd questions (1, 3, 5, 7, 9)
                        scores.append(response - 1)
                    else:  # Even questions (2, 4, 6, 8, 10)
                        scores.append(5 - response)
            
            if len(scores) == 10:
                return sum(scores) * 2.5
            return None
        except (ValueError, TypeError):
            return None
    
    def _save_session_data(self):
        """Save all session data to files."""
        if not self.current_participant:
            return
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        participant = self.current_participant
        
        # Save logs as JSON
        logs_file = os.path.join(
            self.data_dir,
            f"logs_{participant}_{timestamp}.json"
        )
        with open(logs_file, 'w') as f:
            json.dump([asdict(log) for log in self.logs], f, indent=2)
        
        # Save logs as CSV
        logs_csv = os.path.join(
            self.data_dir,
            f"logs_{participant}_{timestamp}.csv"
        )
        if self.logs:
            with open(logs_csv, 'w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=asdict(self.logs[0]).keys())
                writer.writeheader()
                for log in self.logs:
                    row = asdict(log)
                    row['details'] = json.dumps(row['details'])
                    writer.writerow(row)
        
        # Save session metrics
        metrics_file = os.path.join(
            self.data_dir,
            f"metrics_{participant}_{timestamp}.json"
        )
        with open(metrics_file, 'w') as f:
            json.dump({k: asdict(v) for k, v in self.sessions.items()}, f, indent=2)
        
        # Save questionnaires
        if self.questionnaires:
            quest_file = os.path.join(
                self.data_dir,
                f"questionnaires_{participant}_{timestamp}.json"
            )
            with open(quest_file, 'w') as f:
                json.dump([asdict(q) for q in self.questionnaires], f, indent=2)
    
    def export_all_data(self) -> Dict:
        """Export all collected data."""
        with self._lock:
            return {
                "logs": [asdict(log) for log in self.logs],
                "sessions": {k: asdict(v) for k, v in self.sessions.items()},
                "questionnaires": [asdict(q) for q in self.questionnaires]
            }
    
    def get_session_metrics(self, participant_id: str = None) -> Dict:
        """Get session metrics for analysis."""
        with self._lock:
            if participant_id:
                return {
                    k: asdict(v) for k, v in self.sessions.items()
                    if v.participant_id == participant_id
                }
            return {k: asdict(v) for k, v in self.sessions.items()}
    
    def clear_data(self):
        """Clear all logged data (use with caution)."""
        with self._lock:
            self.logs = []
            self.sessions = {}
            self.questionnaires = []
            self.current_participant = None
            self.current_condition = None
            self.session_start_time = None


# Global logger instance
experiment_logger = ExperimentLogger()


def get_experiment_logger() -> ExperimentLogger:
    """Get the global experiment logger instance."""
    return experiment_logger
