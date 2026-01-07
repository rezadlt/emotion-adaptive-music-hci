"""
Download Spotify dataset from Kaggle using kagglehub
Run this script to automatically download and set up the dataset
"""

import os
import shutil

def download_dataset():
    """Download and set up the Spotify dataset from Kaggle."""
    try:
        import kagglehub
    except ImportError:
        print("Installing kagglehub...")
        os.system("pip install kagglehub")
        import kagglehub
    
    print("Downloading Spotify dataset from Kaggle...")
    path = kagglehub.dataset_download("solomonameh/spotify-music-dataset")
    print(f"Downloaded to: {path}")
    
    # Copy files to data directory
    data_dir = os.path.join(os.path.dirname(__file__), "data")
    os.makedirs(data_dir, exist_ok=True)
    
    # Find and copy CSV files
    csv_files = []
    for f in os.listdir(path):
        if f.endswith('.csv'):
            src = os.path.join(path, f)
            dst = os.path.join(data_dir, f)
            shutil.copy(src, dst)
            csv_files.append(f)
            print(f"Copied: {f}")
    
    # Merge into single dataset
    if csv_files:
        print("\nMerging datasets...")
        merged_path = os.path.join(data_dir, "spotify_dataset.csv")
        with open(merged_path, 'w') as outfile:
            first_file = True
            for csv_file in csv_files:
                with open(os.path.join(data_dir, csv_file), 'r') as infile:
                    lines = infile.readlines()
                    if first_file:
                        outfile.writelines(lines)
                        first_file = False
                    else:
                        # Skip header for subsequent files
                        outfile.writelines(lines[1:])
        
        print(f"Created merged dataset: {merged_path}")
        
        # Count tracks
        with open(merged_path, 'r') as f:
            track_count = sum(1 for _ in f) - 1  # Subtract header
        print(f"Total tracks: {track_count}")
    
    print("\nDataset setup complete!")
    return True


if __name__ == "__main__":
    download_dataset()
