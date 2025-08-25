"""
Check music download status
"""
from pathlib import Path
import requests

def check_music_status():
    print("🎵 Checking background music status...")
    
    music_dir = Path("assets/music")
    
    # Check existing files
    mp3_files = list(music_dir.glob("*.mp3"))
    wav_files = list(music_dir.glob("*.wav"))
    
    print(f"📁 Music directory: {music_dir}")
    print(f"🎵 MP3 files: {len(mp3_files)}")
    print(f"🎵 WAV files: {len(wav_files)}")
    
    if mp3_files:
        print("\n📱 MP3 Files:")
        for file in mp3_files:
            size = file.stat().st_size / (1024*1024)
            print(f"   {file.name} ({size:.1f}MB)")
    
    if wav_files:
        print("\n🔊 WAV Files:")
        for file in wav_files:
            size = file.stat().st_size / (1024*1024)
            print(f"   {file.name} ({size:.1f}MB)")
    
    # Test download URLs
    print("\n🌐 Testing download URLs...")
    
    test_urls = [
        "https://cdn.pixabay.com/audio/2022/05/27/audio_1808fbf07a.mp3",
        "https://cdn.pixabay.com/audio/2022/03/23/audio_4e5f0c0b90.mp3",
        "https://cdn.pixabay.com/audio/2021/08/04/audio_12c0d2c7b8.mp3"
    ]
    
    for i, url in enumerate(test_urls):
        try:
            response = requests.head(url, timeout=10)
            print(f"   URL {i+1}: {response.status_code} ({'✅ OK' if response.status_code == 200 else '❌ FAIL'})")
        except Exception as e:
            print(f"   URL {i+1}: ❌ ERROR - {str(e)}")

if __name__ == "__main__":
    check_music_status()