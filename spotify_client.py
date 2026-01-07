"""
Spotify Client Module
Handles Spotify API integration using Spotipy library
Supports authentication, track search, and playback control
"""

import spotipy
from spotipy.oauth2 import SpotifyOAuth
from typing import Optional, List, Dict, Any

from config import (
    SPOTIFY_CLIENT_ID,
    SPOTIFY_CLIENT_SECRET,
    SPOTIFY_REDIRECT_URI,
    SPOTIFY_SCOPES
)


class SpotifyClient:
    """
    Spotify API client for searching and playing music.
    Uses Spotipy library with OAuth2 authentication.
    """
    
    def __init__(self):
        """Initialize the Spotify client."""
        self.sp = None
        self.is_authenticated = False
        self.current_track = None
        self.device_id = None
        self.last_error = None
        
    def authenticate(self):
        """
        Authenticate with Spotify using OAuth2.
        
        Returns:
            bool: True if authentication successful
        """
        try:
            auth_manager = SpotifyOAuth(
                client_id=SPOTIFY_CLIENT_ID,
                client_secret=SPOTIFY_CLIENT_SECRET,
                redirect_uri=SPOTIFY_REDIRECT_URI,
                scope=' '.join(SPOTIFY_SCOPES),
                cache_path='.spotify_cache'
            )
            
            self.sp = spotipy.Spotify(auth_manager=auth_manager)
            
            # Test authentication by getting current user
            user = self.sp.current_user()
            self.is_authenticated = True
            print(f"Authenticated as: {user['display_name']}")
            
            # Get available devices
            self._update_devices()
            
            return True
            
        except Exception as e:
            print(f"Spotify authentication failed: {e}")
            self.is_authenticated = False
            return False
    
    def _update_devices(self):
        """Update the list of available Spotify devices."""
        if not self.is_authenticated:
            return
            
        try:
            devices = self.sp.devices()
            if devices['devices']:
                # Prefer active device, otherwise use first available with an id.
                # Some devices may have null id or be restricted.
                active = next((d for d in devices['devices'] if d.get('is_active') and d.get('id')), None)
                candidate = active
                if not candidate:
                    candidate = next(
                        (d for d in devices['devices'] if d.get('id') and not d.get('is_restricted')),
                        None
                    )
                if not candidate:
                    candidate = next((d for d in devices['devices'] if d.get('id')), None)

                self.device_id = candidate.get('id') if candidate else None
                if candidate:
                    print(f"Using device: {candidate.get('name', 'Unknown')}")
                else:
                    print("No usable Spotify device found (no device id).")
            else:
                print("No Spotify devices found. Please open Spotify on a device.")
        except Exception as e:
            print(f"Error getting devices: {e}")

    def get_devices(self) -> List[Dict[str, Any]]:
        """Return available devices (for debugging / UI)."""
        if not self.is_authenticated:
            return []

        try:
            devices = self.sp.devices() or {}
            out = []
            for d in devices.get('devices', []) or []:
                out.append({
                    'id': d.get('id'),
                    'name': d.get('name'),
                    'type': d.get('type'),
                    'is_active': bool(d.get('is_active')),
                    'is_private_session': bool(d.get('is_private_session')),
                    'is_restricted': bool(d.get('is_restricted')),
                    'volume_percent': d.get('volume_percent'),
                })
            return out
        except Exception as e:
            self.last_error = f"Error getting devices: {e}"
            return []
    
    def search_track(self, track_name: str, artist_name: Optional[str] = None, limit: int = 5) -> List[Dict]:
        """
        Search for tracks on Spotify.
        
        Args:
            track_name: Name of the track to search
            artist_name: Optional artist name to narrow search
            limit: Maximum number of results
            
        Returns:
            list: List of track dictionaries with id, name, artist, uri
        """
        if not self.is_authenticated:
            print("Not authenticated with Spotify")
            return []
            
        try:
            query = track_name
            if artist_name:
                query += f" artist:{artist_name}"
            
            results = self.sp.search(q=query, type='track', limit=limit)
            
            tracks = []
            for item in results['tracks']['items']:
                tracks.append({
                    'id': item['id'],
                    'name': item['name'],
                    'artist': ', '.join(a['name'] for a in item['artists']),
                    'uri': item['uri'],
                    'album': item['album']['name'],
                    'album_art': item['album']['images'][0]['url'] if item['album']['images'] else None,
                    'duration_ms': item['duration_ms'],
                    'preview_url': item['preview_url']
                })
            
            return tracks
            
        except Exception as e:
            print(f"Search error: {e}")
            return []
    
    def get_track_features(self, track_id: str) -> Optional[Dict]:
        """
        Get audio features for a specific track.
        
        Args:
            track_id: Spotify track ID
            
        Returns:
            dict: Audio features including valence, energy, tempo, etc.
        """
        if not self.is_authenticated:
            return None
            
        try:
            features = self.sp.audio_features(track_id)[0]
            if features:
                return {
                    'valence': features['valence'],
                    'energy': features['energy'],
                    'tempo': features['tempo'],
                    'danceability': features['danceability'],
                    'acousticness': features['acousticness'],
                    'instrumentalness': features['instrumentalness'],
                    'loudness': features['loudness'],
                    'speechiness': features['speechiness']
                }
        except Exception as e:
            print(f"Error getting track features: {e}")
        
        return None
    
    def play_track(self, track_uri: str) -> bool:
        """
        Play a specific track.
        
        Args:
            track_uri: Spotify track URI
            
        Returns:
            bool: True if playback started successfully
        """
        if not self.is_authenticated:
            print("Not authenticated with Spotify")
            self.last_error = "Not authenticated with Spotify"
            return False
            
        try:
            self.last_error = None
            self._update_devices()
            if not self.device_id:
                msg = (
                    "No Spotify device available. Open Spotify (desktop/mobile/web player) "
                    "and start playing something once, then try again."
                )
                print(msg)
                self.last_error = msg
                return False

            # Transfer playback to the selected device to avoid "No active device" errors.
            try:
                self.sp.transfer_playback(device_id=self.device_id, force_play=True)
            except Exception:
                # Transfer may fail for some device types; still try start_playback.
                pass

            try:
                self.sp.start_playback(device_id=self.device_id, uris=[track_uri])
            except Exception:
                # Fallback: try without specifying device_id (uses active device).
                self.sp.start_playback(uris=[track_uri])

            self.current_track = track_uri
            return True
            
        except Exception as e:
            print(f"Playback error: {e}")
            self.last_error = str(e)
            return False
    
    def play_tracks(self, track_uris: List[str]) -> bool:
        """
        Play a list of tracks (create queue).
        
        Args:
            track_uris: List of Spotify track URIs
            
        Returns:
            bool: True if playback started successfully
        """
        if not self.is_authenticated or not track_uris:
            return False
            
        try:
            self.last_error = None
            self._update_devices()
            if not self.device_id:
                self.last_error = (
                    "No Spotify device available. Open Spotify on a device and try again."
                )
                return False

            try:
                self.sp.transfer_playback(device_id=self.device_id, force_play=True)
            except Exception:
                pass

            try:
                self.sp.start_playback(device_id=self.device_id, uris=track_uris)
            except Exception:
                self.sp.start_playback(uris=track_uris)

            self.current_track = track_uris[0]
            return True
            
        except Exception as e:
            print(f"Playback error: {e}")
            self.last_error = str(e)
            return False
    
    def pause(self) -> bool:
        """Pause playback."""
        if not self.is_authenticated:
            return False
            
        try:
            self.sp.pause_playback(device_id=self.device_id)
            return True
        except Exception as e:
            print(f"Pause error: {e}")
            return False
    
    def resume(self) -> bool:
        """Resume playback."""
        if not self.is_authenticated:
            return False
            
        try:
            self.sp.start_playback(device_id=self.device_id)
            return True
        except Exception as e:
            print(f"Resume error: {e}")
            return False
    
    def next_track(self) -> bool:
        """Skip to next track."""
        if not self.is_authenticated:
            return False
            
        try:
            self.sp.next_track(device_id=self.device_id)
            return True
        except Exception as e:
            print(f"Next track error: {e}")
            return False
    
    def previous_track(self) -> bool:
        """Go to previous track."""
        if not self.is_authenticated:
            return False
            
        try:
            self.sp.previous_track(device_id=self.device_id)
            return True
        except Exception as e:
            print(f"Previous track error: {e}")
            return False
    
    def set_volume(self, volume: int) -> bool:
        """
        Set playback volume.
        
        Args:
            volume: Volume level (0-100)
            
        Returns:
            bool: True if volume set successfully
        """
        if not self.is_authenticated:
            return False
            
        try:
            volume = max(0, min(100, volume))
            self.sp.volume(volume, device_id=self.device_id)
            return True
        except Exception as e:
            print(f"Volume error: {e}")
            return False
    
    def get_current_playback(self) -> Optional[Dict]:
        """
        Get current playback state.
        
        Returns:
            dict: Current playback info or None
        """
        if not self.is_authenticated:
            return None
            
        try:
            playback = self.sp.current_playback()
            if playback and playback['item']:
                item = playback['item']
                return {
                    'is_playing': playback['is_playing'],
                    'track_name': item['name'],
                    'artist': ', '.join(a['name'] for a in item['artists']),
                    'album': item['album']['name'],
                    'album_art': item['album']['images'][0]['url'] if item['album']['images'] else None,
                    'progress_ms': playback['progress_ms'],
                    'duration_ms': item['duration_ms'],
                    'uri': item['uri']
                }
        except Exception as e:
            print(f"Playback state error: {e}")
        
        return None
    
    def search_and_play(self, track_name: str, artist_name: Optional[str] = None) -> bool:
        """
        Search for a track and play the first result.
        
        Args:
            track_name: Name of track to search and play
            artist_name: Optional artist name
            
        Returns:
            bool: True if track found and playback started
        """
        tracks = self.search_track(track_name, artist_name, limit=1)
        if tracks:
            return self.play_track(tracks[0]['uri'])
        return False


class MockSpotifyClient:
    """
    Mock Spotify client for testing without API credentials.
    Simulates Spotify functionality for development purposes.
    """
    
    def __init__(self):
        self.is_authenticated = False
        self.current_track = None
        self.is_playing = False
        self.volume = 50
        
        # Sample tracks for mock responses
        self.mock_tracks = [
            {'id': '1', 'name': 'Happy', 'artist': 'Pharrell Williams', 'uri': 'spotify:track:1'},
            {'id': '2', 'name': 'Someone Like You', 'artist': 'Adele', 'uri': 'spotify:track:2'},
            {'id': '3', 'name': 'Viva la Vida', 'artist': 'Coldplay', 'uri': 'spotify:track:3'},
        ]
    
    def authenticate(self) -> bool:
        print("Mock Spotify client authenticated")
        self.is_authenticated = True
        return True
    
    def search_track(self, track_name: str, artist_name: Optional[str] = None, limit: int = 5) -> List[Dict]:
        # Return mock tracks that match the query
        return self.mock_tracks[:limit]
    
    def get_track_features(self, track_id: str) -> Dict:
        return {
            'valence': 0.75,
            'energy': 0.65,
            'tempo': 120,
            'danceability': 0.70,
            'acousticness': 0.15,
            'instrumentalness': 0.02,
            'loudness': -5.5,
            'speechiness': 0.05
        }
    
    def play_track(self, track_uri: str) -> bool:
        self.current_track = track_uri
        self.is_playing = True
        print(f"Mock playing: {track_uri}")
        return True
    
    def play_tracks(self, track_uris: List[str]) -> bool:
        if track_uris:
            self.current_track = track_uris[0]
            self.is_playing = True
        return True
    
    def pause(self) -> bool:
        self.is_playing = False
        return True
    
    def resume(self) -> bool:
        self.is_playing = True
        return True
    
    def next_track(self) -> bool:
        return True
    
    def previous_track(self) -> bool:
        return True
    
    def set_volume(self, volume: int) -> bool:
        self.volume = max(0, min(100, volume))
        return True
    
    def get_current_playback(self) -> Optional[Dict]:
        if self.current_track:
            return {
                'is_playing': self.is_playing,
                'track_name': 'Mock Track',
                'artist': 'Mock Artist',
                'album': 'Mock Album',
                'album_art': None,
                'progress_ms': 30000,
                'duration_ms': 180000,
                'uri': self.current_track
            }
        return None
    
    def search_and_play(self, track_name: str, artist_name: Optional[str] = None) -> bool:
        return self.play_track(f'spotify:track:mock:{track_name}')


def get_spotify_client(use_mock: bool = False) -> SpotifyClient:
    """
    Get a Spotify client instance.
    
    Args:
        use_mock: If True, return a mock client for testing
        
    Returns:
        SpotifyClient or MockSpotifyClient instance
    """
    if use_mock:
        return MockSpotifyClient()
    
    # Check if credentials are configured
    if SPOTIFY_CLIENT_ID == 'your_client_id_here':
        print("Spotify credentials not configured. Using mock client.")
        print("Set up credentials in .env file or config.py")
        return MockSpotifyClient()
    
    return SpotifyClient()


if __name__ == "__main__":
    # Test the Spotify client
    print("Testing Spotify Client...")
    
    client = get_spotify_client(use_mock=True)
    client.authenticate()
    
    # Test search
    tracks = client.search_track("Happy", "Pharrell")
    print(f"\nSearch results: {tracks}")
    
    # Test playback
    if tracks:
        client.play_track(tracks[0]['uri'])
        print(f"\nCurrent playback: {client.get_current_playback()}")
