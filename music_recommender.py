"""
Music Recommender Module
Loads Spotify dataset and implements emotion-to-song mapping
based on audio features (valence, energy, tempo)
"""

import pandas as pd
import numpy as np
from pathlib import Path
import random

from config import EMOTION_MUSIC_MAPPING, DATASET_PATH


class MusicRecommender:
    """
    Music recommendation engine that maps emotions to songs
    based on Spotify audio features (valence, energy, tempo).
    """
    
    # Audio feature columns expected in the dataset
    REQUIRED_COLUMNS = ['valence', 'energy']
    OPTIONAL_COLUMNS = ['tempo', 'danceability', 'acousticness', 'instrumentalness', 'loudness']
    TRACK_COLUMNS = ['track_name', 'artist_name', 'track_id']
    
    def __init__(self, dataset_path=None):
        """
        Initialize the music recommender.
        
        Args:
            dataset_path: Path to the Spotify dataset CSV file
        """
        self.dataset_path = dataset_path or DATASET_PATH
        self.df = None
        self.is_loaded = False
        
    def load_dataset(self):
        """
        Load and preprocess the Spotify dataset.
        
        Returns:
            bool: True if loaded successfully, False otherwise
        """
        try:
            path = Path(self.dataset_path)
            if not path.exists():
                print(f"Dataset not found at {self.dataset_path}")
                print("Please download from: https://www.kaggle.com/datasets/solomonameh/spotify-music-dataset")
                self._create_sample_dataset()
                return True
            
            self.df = pd.read_csv(self.dataset_path)
            self._preprocess_dataset()
            self.is_loaded = True
            print(f"Loaded {len(self.df)} tracks from dataset")
            return True
            
        except Exception as e:
            print(f"Error loading dataset: {e}")
            self._create_sample_dataset()
            return True
    
    def _preprocess_dataset(self):
        """Preprocess the dataset for emotion mapping."""
        # Standardize column names (handle different naming conventions)
        column_mapping = {
            'track_name': ['track_name', 'name', 'song_name', 'title'],
            'artist_name': ['artist_name', 'artists', 'artist', 'performer', 'track_artist'],
            'track_id': ['track_id', 'id', 'spotify_id'],
            'valence': ['valence'],
            'energy': ['energy'],
            'tempo': ['tempo', 'bpm'],
            'danceability': ['danceability'],
            'acousticness': ['acousticness'],
            'instrumentalness': ['instrumentalness'],
            'loudness': ['loudness']
        }
        
        # Rename columns to standard names
        for standard_name, possible_names in column_mapping.items():
            for col in self.df.columns:
                if col.lower() in [n.lower() for n in possible_names]:
                    self.df = self.df.rename(columns={col: standard_name})
                    break
        
        # Ensure required columns exist
        for col in self.REQUIRED_COLUMNS:
            if col not in self.df.columns:
                raise ValueError(f"Required column '{col}' not found in dataset")
        
        # Convert valence and energy to numeric, coercing errors
        for col in ['valence', 'energy']:
            self.df[col] = pd.to_numeric(self.df[col], errors='coerce')
        
        # Remove rows with missing/invalid values in required columns
        self.df = self.df.dropna(subset=self.REQUIRED_COLUMNS)
        
        # Normalize valence and energy to 0-1 range if needed
        for col in ['valence', 'energy']:
            if self.df[col].max() > 1:
                self.df[col] = self.df[col] / 100.0
        
        # Convert tempo to numeric if present
        if 'tempo' in self.df.columns:
            self.df['tempo'] = pd.to_numeric(self.df['tempo'], errors='coerce').fillna(120)
        
        # Add track_name column if missing
        if 'track_name' not in self.df.columns:
            self.df['track_name'] = [f"Track {i}" for i in range(len(self.df))]
        
        if 'artist_name' not in self.df.columns:
            self.df['artist_name'] = 'Unknown Artist'
    
    def _create_sample_dataset(self):
        """Create a sample dataset for testing when real data is unavailable."""
        print("Creating sample dataset for testing...")
        
        # Sample songs with varied audio features
        sample_data = [
            # Happy songs (high valence, high energy)
            {'track_name': 'Happy', 'artist_name': 'Pharrell Williams', 'valence': 0.96, 'energy': 0.82, 'tempo': 160},
            {'track_name': 'Uptown Funk', 'artist_name': 'Bruno Mars', 'valence': 0.87, 'energy': 0.89, 'tempo': 115},
            {'track_name': "Can't Stop the Feeling", 'artist_name': 'Justin Timberlake', 'valence': 0.93, 'energy': 0.85, 'tempo': 113},
            {'track_name': 'Walking on Sunshine', 'artist_name': 'Katrina and the Waves', 'valence': 0.95, 'energy': 0.88, 'tempo': 108},
            {'track_name': 'Good as Hell', 'artist_name': 'Lizzo', 'valence': 0.85, 'energy': 0.73, 'tempo': 96},
            
            # Sad songs (low valence, low energy)
            {'track_name': 'Someone Like You', 'artist_name': 'Adele', 'valence': 0.18, 'energy': 0.32, 'tempo': 68},
            {'track_name': 'All Too Well', 'artist_name': 'Taylor Swift', 'valence': 0.21, 'energy': 0.35, 'tempo': 93},
            {'track_name': 'Fix You', 'artist_name': 'Coldplay', 'valence': 0.24, 'energy': 0.38, 'tempo': 69},
            {'track_name': 'Hurt', 'artist_name': 'Johnny Cash', 'valence': 0.15, 'energy': 0.25, 'tempo': 72},
            {'track_name': 'Mad World', 'artist_name': 'Gary Jules', 'valence': 0.12, 'energy': 0.22, 'tempo': 88},
            
            # Neutral songs (medium valence, medium energy)
            {'track_name': 'Viva la Vida', 'artist_name': 'Coldplay', 'valence': 0.52, 'energy': 0.55, 'tempo': 138},
            {'track_name': 'Counting Stars', 'artist_name': 'OneRepublic', 'valence': 0.48, 'energy': 0.58, 'tempo': 122},
            {'track_name': 'Believer', 'artist_name': 'Imagine Dragons', 'valence': 0.45, 'energy': 0.52, 'tempo': 125},
            {'track_name': 'Radioactive', 'artist_name': 'Imagine Dragons', 'valence': 0.42, 'energy': 0.55, 'tempo': 136},
            {'track_name': 'Take Me to Church', 'artist_name': 'Hozier', 'valence': 0.50, 'energy': 0.48, 'tempo': 129},
            
            # Angry/Intense songs (low valence, high energy)
            {'track_name': 'In the End', 'artist_name': 'Linkin Park', 'valence': 0.25, 'energy': 0.78, 'tempo': 105},
            {'track_name': 'Killing in the Name', 'artist_name': 'Rage Against the Machine', 'valence': 0.18, 'energy': 0.92, 'tempo': 85},
            {'track_name': 'Bodies', 'artist_name': 'Drowning Pool', 'valence': 0.22, 'energy': 0.95, 'tempo': 149},
            
            # Calm/Relaxing songs (moderate valence, low energy, high acousticness)
            {'track_name': 'Weightless', 'artist_name': 'Marconi Union', 'valence': 0.35, 'energy': 0.18, 'tempo': 60},
            {'track_name': 'Clair de Lune', 'artist_name': 'Debussy', 'valence': 0.42, 'energy': 0.15, 'tempo': 48},
            {'track_name': 'River Flows in You', 'artist_name': 'Yiruma', 'valence': 0.38, 'energy': 0.22, 'tempo': 72},
        ]
        
        self.df = pd.DataFrame(sample_data)
        self.is_loaded = True
        print(f"Created sample dataset with {len(self.df)} tracks")
    
    def get_songs_for_emotion(self, emotion, n=5):
        """
        Get song recommendations based on detected emotion.
        
        Args:
            emotion: Detected emotion string (happy, sad, neutral, etc.)
            n: Number of songs to return
            
        Returns:
            list: List of song dictionaries with track info and audio features
        """
        if not self.is_loaded:
            self.load_dataset()
        
        # Get emotion mapping or default to neutral
        emotion_lower = emotion.lower()
        mapping = EMOTION_MUSIC_MAPPING.get(emotion_lower, EMOTION_MUSIC_MAPPING['neutral'])
        
        # Filter songs by valence and energy ranges
        filtered = self.df[
            (self.df['valence'] >= mapping['valence_min']) &
            (self.df['valence'] <= mapping['valence_max']) &
            (self.df['energy'] >= mapping['energy_min']) &
            (self.df['energy'] <= mapping['energy_max'])
        ]
        
        # If not enough songs found, relax the criteria
        if len(filtered) < n:
            # Expand the search range
            valence_center = (mapping['valence_min'] + mapping['valence_max']) / 2
            energy_center = (mapping['energy_min'] + mapping['energy_max']) / 2
            
            # Sort by distance to the center of the emotion's audio feature space
            self.df['distance'] = np.sqrt(
                (self.df['valence'] - valence_center) ** 2 +
                (self.df['energy'] - energy_center) ** 2
            )
            filtered = self.df.nsmallest(n * 2, 'distance')
        
        # Sample n songs from the filtered results
        if len(filtered) >= n:
            selected = filtered.sample(n=n)
        else:
            selected = filtered
        
        # Format results
        songs = []
        for _, row in selected.iterrows():
            song = {
                'track_name': row.get('track_name', 'Unknown'),
                'artist_name': row.get('artist_name', 'Unknown Artist'),
                'valence': round(row['valence'], 3),
                'energy': round(row['energy'], 3),
                'tempo': row.get('tempo', 120)
            }
            if 'track_id' in row:
                song['track_id'] = row['track_id']
            songs.append(song)
        
        return songs

    def search_tracks(self, query: str, limit: int = 20):
        """Search the loaded dataset by track name or artist name.

        This keeps the search within the same music pool used for recommendations.
        """
        if not self.is_loaded:
            self.load_dataset()

        q = (query or '').strip().lower()
        if not q:
            return []

        # Safe string contains search across track + artist.
        track_series = self.df.get('track_name', pd.Series([], dtype=str)).astype(str).str.lower()
        artist_series = self.df.get('artist_name', pd.Series([], dtype=str)).astype(str).str.lower()

        matches = self.df[track_series.str.contains(q, na=False) | artist_series.str.contains(q, na=False)]
        if matches.empty:
            return []

        # Sample a subset to avoid always returning the same head.
        sample_n = min(int(limit), len(matches))
        selected = matches.sample(n=sample_n) if len(matches) > sample_n else matches

        tracks = []
        for _, row in selected.iterrows():
            tracks.append({
                'track_name': row.get('track_name', 'Unknown'),
                'artist_name': row.get('artist_name', 'Unknown Artist'),
                'valence': round(float(row.get('valence', 0.5)), 3) if pd.notna(row.get('valence', 0.5)) else 0.5,
                'energy': round(float(row.get('energy', 0.5)), 3) if pd.notna(row.get('energy', 0.5)) else 0.5,
                'tempo': float(row.get('tempo', 120)) if pd.notna(row.get('tempo', 120)) else 120,
                'track_id': row.get('track_id') if 'track_id' in selected.columns else None
            })
        return tracks
    
    def get_song_by_features(self, valence, energy, n=5):
        """
        Get songs matching specific audio feature targets.
        
        Args:
            valence: Target valence (0-1)
            energy: Target energy (0-1)
            n: Number of songs to return
            
        Returns:
            list: List of song dictionaries
        """
        if not self.is_loaded:
            self.load_dataset()
        
        # Calculate distance to target features
        self.df['distance'] = np.sqrt(
            (self.df['valence'] - valence) ** 2 +
            (self.df['energy'] - energy) ** 2
        )
        
        # Get closest matches
        closest = self.df.nsmallest(n, 'distance')
        
        songs = []
        for _, row in closest.iterrows():
            songs.append({
                'track_name': row.get('track_name', 'Unknown'),
                'artist_name': row.get('artist_name', 'Unknown Artist'),
                'valence': round(row['valence'], 3),
                'energy': round(row['energy'], 3),
                'tempo': row.get('tempo', 120),
                'distance': round(row['distance'], 4)
            })
        
        return songs
    
    def get_playlist_for_mood_transition(self, start_emotion, end_emotion, n=5):
        """
        Create a playlist that transitions from one mood to another.
        
        Args:
            start_emotion: Starting emotion
            end_emotion: Target emotion
            n: Number of songs in the transition
            
        Returns:
            list: List of songs that gradually transition between moods
        """
        start_mapping = EMOTION_MUSIC_MAPPING.get(start_emotion.lower(), EMOTION_MUSIC_MAPPING['neutral'])
        end_mapping = EMOTION_MUSIC_MAPPING.get(end_emotion.lower(), EMOTION_MUSIC_MAPPING['neutral'])
        
        # Calculate intermediate feature targets
        start_valence = (start_mapping['valence_min'] + start_mapping['valence_max']) / 2
        end_valence = (end_mapping['valence_min'] + end_mapping['valence_max']) / 2
        start_energy = (start_mapping['energy_min'] + start_mapping['energy_max']) / 2
        end_energy = (end_mapping['energy_min'] + end_mapping['energy_max']) / 2
        
        playlist = []
        for i in range(n):
            # Linear interpolation between start and end
            progress = i / (n - 1) if n > 1 else 1
            target_valence = start_valence + progress * (end_valence - start_valence)
            target_energy = start_energy + progress * (end_energy - start_energy)
            
            # Get best matching song
            songs = self.get_song_by_features(target_valence, target_energy, n=1)
            if songs:
                playlist.append(songs[0])
        
        return playlist
    
    def get_all_emotions(self):
        """Get list of supported emotions."""
        return list(EMOTION_MUSIC_MAPPING.keys())
    
    def get_dataset_stats(self):
        """Get statistics about the loaded dataset."""
        if not self.is_loaded:
            return {'loaded': False}
        
        return {
            'loaded': True,
            'total_tracks': len(self.df),
            'valence_range': [round(self.df['valence'].min(), 3), round(self.df['valence'].max(), 3)],
            'energy_range': [round(self.df['energy'].min(), 3), round(self.df['energy'].max(), 3)],
            'columns': list(self.df.columns)
        }


if __name__ == "__main__":
    # Test the music recommender
    print("Testing Music Recommender...")
    
    recommender = MusicRecommender()
    recommender.load_dataset()
    
    print("\nDataset Stats:", recommender.get_dataset_stats())
    
    # Test emotion-based recommendations
    for emotion in ['happy', 'sad', 'neutral', 'angry']:
        print(f"\n{emotion.upper()} songs:")
        songs = recommender.get_songs_for_emotion(emotion, n=3)
        for song in songs:
            print(f"  - {song['track_name']} by {song['artist_name']} "
                  f"(valence: {song['valence']}, energy: {song['energy']})")
    
    # Test mood transition playlist
    print("\nMood transition playlist (sad -> happy):")
    playlist = recommender.get_playlist_for_mood_transition('sad', 'happy', n=5)
    for i, song in enumerate(playlist, 1):
        print(f"  {i}. {song['track_name']} by {song['artist_name']} "
              f"(valence: {song['valence']}, energy: {song['energy']})")
