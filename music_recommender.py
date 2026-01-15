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
                raise FileNotFoundError(
                    f"Dataset not found at {self.dataset_path}\n"
                    f"Please ensure the Spotify dataset CSV is placed in the correct location."
                )
            
            # Read with explicit quoting to handle commas in artist names
            self.df = pd.read_csv(self.dataset_path, quoting=1, escapechar=None)
            self._preprocess_dataset()
            self.is_loaded = True
            print(f"Loaded {len(self.df)} tracks from dataset")
            return True
            
        except Exception as e:
            print(f"Error loading dataset: {e}")
            raise
    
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
        
        # Remove rows with missing/invalid values OR values out of reasonable range (0-100)
        self.df = self.df.dropna(subset=self.REQUIRED_COLUMNS)
        for col in ['valence', 'energy']:
            self.df = self.df[(self.df[col] >= 0) & (self.df[col] <= 100)]
        
        # Normalize valence and energy to 0-1 range if needed (check median to avoid outliers)
        for col in ['valence', 'energy']:
            if self.df[col].median() > 1:
                self.df[col] = self.df[col] / 100.0
        
        # Convert tempo to numeric if present
        if 'tempo' in self.df.columns:
            self.df['tempo'] = pd.to_numeric(self.df['tempo'], errors='coerce').fillna(120)
        
        # Add track_name column if missing
        if 'track_name' not in self.df.columns:
            self.df['track_name'] = [f"Track {i}" for i in range(len(self.df))]
        
        if 'artist_name' not in self.df.columns:
            self.df['artist_name'] = 'Unknown Artist'
    
    def get_songs_for_emotion(self, emotion, n=5):
        """
        Get song recommendations based on detected emotion.
        
        Args:
            emotion: Detected emotion string (happy, sad, neutral, etc.)
            n: Number of songs to return (None for all songs)
            
        Returns:
            list: List of song dictionaries with track info and audio features
        """
        if not self.is_loaded:
            self.load_dataset()
        
        # Get emotion mapping or default to neutral
        emotion_lower = emotion.lower()
        mapping = EMOTION_MUSIC_MAPPING.get(emotion_lower, EMOTION_MUSIC_MAPPING['neutral'])
        
        # Filter songs by valence and energy ranges (strict matching)
        filtered = self.df[
            (self.df['valence'] >= mapping['valence_min']) &
            (self.df['valence'] <= mapping['valence_max']) &
            (self.df['energy'] >= mapping['energy_min']) &
            (self.df['energy'] <= mapping['energy_max'])
        ]
        
        # Only relax criteria if requesting specific number and not enough songs
        if n is not None and len(filtered) < n:
            # Expand the search range
            valence_center = (mapping['valence_min'] + mapping['valence_max']) / 2
            energy_center = (mapping['energy_min'] + mapping['energy_max']) / 2
            
            # Sort by distance to the center of the emotion's audio feature space
            self.df['distance'] = np.sqrt(
                (self.df['valence'] - valence_center) ** 2 +
                (self.df['energy'] - energy_center) ** 2
            )
            filtered = self.df.nsmallest(n * 2, 'distance')
        
        # Sample n songs from the filtered results.
        # IMPORTANT: when requesting ALL songs (n is None), shuffle the order.
        # Otherwise the API returns the dataset's fixed CSV order, so every new test
        # starts with the same first tracks.
        if n is None:
            selected = filtered.sample(frac=1) if not filtered.empty else filtered
        elif len(filtered) >= n:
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
    
    def get_all_songs_with_emotions(self, n=None):
        """
        Get all songs from dataset with their predicted emotion labels.
        
        Args:
            n: Maximum number of songs to return (None for all)
            
        Returns:
            list: List of song dictionaries with emotion labels
        """
        if not self.is_loaded:
            self.load_dataset()
        
        # Sample songs
        if n is None:
            selected = self.df.sample(frac=1)  # Shuffle all
        else:
            selected = self.df.sample(n=min(n, len(self.df)))
        
        # Assign emotion label to each song based on its features
        songs = []
        for _, row in selected.iterrows():
            valence = row['valence']
            energy = row['energy']
            
            # Find best matching emotion
            best_emotion = 'neutral'
            best_score = float('inf')
            
            for emotion, mapping in EMOTION_MUSIC_MAPPING.items():
                v_center = (mapping['valence_min'] + mapping['valence_max']) / 2
                e_center = (mapping['energy_min'] + mapping['energy_max']) / 2
                distance = np.sqrt((valence - v_center)**2 + (energy - e_center)**2)
                
                if distance < best_score:
                    best_score = distance
                    best_emotion = emotion
            
            song = {
                'track_name': row.get('track_name', 'Unknown'),
                'artist_name': row.get('artist_name', 'Unknown Artist'),
                'valence': round(row['valence'], 3),
                'energy': round(row['energy'], 3),
                'tempo': row.get('tempo', 120),
                'emotion': best_emotion
            }
            if 'track_id' in row:
                song['track_id'] = row['track_id']
            songs.append(song)
        
        return songs

    def search_tracks(self, query: str, limit: int = 100):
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
