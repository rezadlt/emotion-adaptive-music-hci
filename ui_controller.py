"""
UI Controller Module
Manages adaptive UI logic for the emotion-adaptive music interface
Handles UI simplification based on stress detection and emotion state
"""

from typing import Dict, Any, Optional
from dataclasses import dataclass, field
from enum import Enum

from config import STRESS_EMOTIONS, UI_MODES


class UIMode(Enum):
    """Available UI modes."""
    BASELINE = 'baseline'
    ADAPTIVE = 'adaptive'
    MINIMAL = 'minimal'  # Simplified UI for stress


@dataclass
class UIState:
    """Represents the current state of the UI."""
    mode: UIMode = UIMode.ADAPTIVE
    is_simplified: bool = False
    show_emotion_display: bool = True
    show_audio_features: bool = True
    show_playlist: bool = True
    show_controls: bool = True
    theme: str = 'default'
    animation_enabled: bool = True
    
    # Emotion-related state
    current_emotion: str = 'neutral'
    emotion_confidence: float = 0.0
    stress_level: float = 0.0
    
    # Track history for stress detection
    emotion_history: list = field(default_factory=list)


class UIController:
    """
    Controls the adaptive UI based on detected emotions.
    Implements UI simplification for stress reduction.
    """
    
    # Emotion to theme mapping
    EMOTION_THEMES = {
        'happy': {'bg_color': '#FFF9E6', 'accent_color': '#FFD700', 'theme': 'warm'},
        'sad': {'bg_color': '#E6F0FF', 'accent_color': '#6495ED', 'theme': 'cool'},
        'neutral': {'bg_color': '#F5F5F5', 'accent_color': '#808080', 'theme': 'default'},
        'angry': {'bg_color': '#FFE6E6', 'accent_color': '#DC143C', 'theme': 'intense'},
        'fear': {'bg_color': '#E6E6FA', 'accent_color': '#9370DB', 'theme': 'calm'},
        'surprise': {'bg_color': '#FFFACD', 'accent_color': '#FF8C00', 'theme': 'bright'},
        'disgust': {'bg_color': '#E8F5E9', 'accent_color': '#228B22', 'theme': 'muted'}
    }
    
    # Stress threshold for UI simplification
    STRESS_THRESHOLD = 0.6
    STRESS_HISTORY_LENGTH = 10
    
    def __init__(self):
        """Initialize the UI controller."""
        self.state = UIState()
        self.callbacks = {}
        
    def set_mode(self, mode: str):
        """
        Set the UI mode.
        
        Args:
            mode: 'baseline', 'adaptive', or 'minimal'
        """
        try:
            self.state.mode = UIMode(mode.lower())
            self._update_ui_for_mode()
            self._trigger_callback('mode_changed', self.state.mode.value)
        except ValueError:
            print(f"Invalid mode: {mode}. Using adaptive.")
            self.state.mode = UIMode.ADAPTIVE
    
    def update_emotion(self, emotion: str, confidence: float):
        """
        Update UI based on detected emotion.
        
        Args:
            emotion: Detected emotion string
            confidence: Confidence score (0-1)
        """
        self.state.current_emotion = emotion.lower()
        self.state.emotion_confidence = confidence
        
        # Track emotion history for stress detection
        self.state.emotion_history.append({
            'emotion': emotion.lower(),
            'confidence': confidence
        })
        
        # Keep history length limited
        if len(self.state.emotion_history) > self.STRESS_HISTORY_LENGTH:
            self.state.emotion_history.pop(0)
        
        # Calculate stress level
        self._calculate_stress_level()
        
        # Update UI based on mode
        if self.state.mode == UIMode.ADAPTIVE:
            self._adapt_ui_to_emotion()
        
        self._trigger_callback('emotion_updated', {
            'emotion': emotion,
            'confidence': confidence,
            'stress_level': self.state.stress_level
        })
    
    def _calculate_stress_level(self):
        """Calculate overall stress level from emotion history."""
        if not self.state.emotion_history:
            self.state.stress_level = 0.0
            return
        
        # Count stress-related emotions in recent history
        stress_count = sum(
            1 for e in self.state.emotion_history
            if e['emotion'] in STRESS_EMOTIONS
        )
        
        self.state.stress_level = stress_count / len(self.state.emotion_history)
    
    def _adapt_ui_to_emotion(self):
        """Adapt UI elements based on current emotion and stress level."""
        # Check if stress level exceeds threshold
        if self.state.stress_level >= self.STRESS_THRESHOLD:
            self._simplify_ui()
        else:
            self._restore_ui()
        
        # Update theme based on emotion
        self._update_theme()
    
    def _simplify_ui(self):
        """Simplify UI for stress reduction."""
        if not self.state.is_simplified:
            self.state.is_simplified = True
            self.state.show_emotion_display = False
            self.state.show_audio_features = False
            self.state.show_playlist = False
            self.state.animation_enabled = False
            self.state.theme = 'minimal'
            
            self._trigger_callback('ui_simplified', True)
            print("UI simplified due to stress detection")
    
    def _restore_ui(self):
        """Restore full UI when stress level decreases."""
        if self.state.is_simplified:
            self.state.is_simplified = False
            self.state.show_emotion_display = True
            self.state.show_audio_features = True
            self.state.show_playlist = True
            self.state.animation_enabled = True
            
            self._update_theme()
            self._trigger_callback('ui_simplified', False)
            print("UI restored to full mode")
    
    def _update_ui_for_mode(self):
        """Update UI visibility based on current mode."""
        if self.state.mode == UIMode.BASELINE:
            # Baseline mode: full UI, no adaptive features
            self.state.show_emotion_display = False
            self.state.show_audio_features = True
            self.state.show_playlist = True
            self.state.show_controls = True
            self.state.animation_enabled = True
            self.state.theme = 'default'
            self.state.is_simplified = False
            
        elif self.state.mode == UIMode.ADAPTIVE:
            # Adaptive mode: emotion-driven UI
            self.state.show_emotion_display = True
            self.state.show_audio_features = True
            self.state.show_playlist = True
            self.state.show_controls = True
            self.state.animation_enabled = True
            self._update_theme()
            
        elif self.state.mode == UIMode.MINIMAL:
            # Minimal mode: essential controls only
            self._simplify_ui()
    
    def _update_theme(self):
        """Update theme based on current emotion."""
        theme_data = self.EMOTION_THEMES.get(
            self.state.current_emotion,
            self.EMOTION_THEMES['neutral']
        )
        self.state.theme = theme_data['theme']
    
    def get_ui_config(self) -> Dict[str, Any]:
        """
        Get current UI configuration for rendering.
        
        Returns:
            dict: UI configuration including visibility flags, theme, etc.
        """
        theme_data = self.EMOTION_THEMES.get(
            self.state.current_emotion,
            self.EMOTION_THEMES['neutral']
        )
        
        return {
            'mode': self.state.mode.value,
            'is_simplified': self.state.is_simplified,
            'show_emotion_display': self.state.show_emotion_display,
            'show_audio_features': self.state.show_audio_features,
            'show_playlist': self.state.show_playlist,
            'show_controls': self.state.show_controls,
            'animation_enabled': self.state.animation_enabled,
            'theme': self.state.theme,
            'current_emotion': self.state.current_emotion,
            'emotion_confidence': round(self.state.emotion_confidence, 3),
            'stress_level': round(self.state.stress_level, 3),
            'bg_color': theme_data['bg_color'],
            'accent_color': theme_data['accent_color']
        }
    
    def get_css_variables(self) -> Dict[str, str]:
        """
        Get CSS custom properties for theming.
        
        Returns:
            dict: CSS variable names and values
        """
        theme_data = self.EMOTION_THEMES.get(
            self.state.current_emotion,
            self.EMOTION_THEMES['neutral']
        )
        
        return {
            '--bg-color': theme_data['bg_color'],
            '--accent-color': theme_data['accent_color'],
            '--animation-speed': '0.3s' if self.state.animation_enabled else '0s',
            '--ui-opacity': '1' if not self.state.is_simplified else '0.9'
        }
    
    def register_callback(self, event: str, callback):
        """
        Register a callback for UI events.
        
        Args:
            event: Event name ('mode_changed', 'emotion_updated', 'ui_simplified')
            callback: Function to call when event occurs
        """
        if event not in self.callbacks:
            self.callbacks[event] = []
        self.callbacks[event].append(callback)
    
    def _trigger_callback(self, event: str, data: Any):
        """Trigger registered callbacks for an event."""
        for callback in self.callbacks.get(event, []):
            try:
                callback(data)
            except Exception as e:
                print(f"Callback error for {event}: {e}")
    
    def force_simplify(self):
        """Manually force UI simplification."""
        self._simplify_ui()
    
    def force_restore(self):
        """Manually restore full UI."""
        self._restore_ui()
    
    def reset(self):
        """Reset UI state to defaults."""
        self.state = UIState()
        self._trigger_callback('ui_reset', None)


if __name__ == "__main__":
    # Test the UI controller
    print("Testing UI Controller...")
    
    controller = UIController()
    
    # Test mode switching
    print("\nTesting mode switching:")
    for mode in ['baseline', 'adaptive', 'minimal']:
        controller.set_mode(mode)
        config = controller.get_ui_config()
        print(f"  {mode}: simplified={config['is_simplified']}, theme={config['theme']}")
    
    # Reset to adaptive
    controller.set_mode('adaptive')
    
    # Test emotion updates
    print("\nTesting emotion updates:")
    emotions = [
        ('happy', 0.9),
        ('neutral', 0.7),
        ('angry', 0.85),
        ('angry', 0.9),
        ('fear', 0.75),
        ('angry', 0.8),
        ('fear', 0.85),
        ('angry', 0.88),
        ('fear', 0.9),
        ('angry', 0.85)
    ]
    
    for emotion, confidence in emotions:
        controller.update_emotion(emotion, confidence)
        config = controller.get_ui_config()
        print(f"  {emotion} ({confidence}): stress={config['stress_level']:.2f}, simplified={config['is_simplified']}")
    
    # Test CSS variables
    print("\nCSS Variables:")
    css_vars = controller.get_css_variables()
    for var, value in css_vars.items():
        print(f"  {var}: {value}")
