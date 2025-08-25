"""
Simple test for fixes (no complex setup)
"""
from modules.video_creator import create_video_creator
from pathlib import Path
import yaml

def test_simple_fixes():
    print("🔧 Simple fixes test...")
    
    # Load config
    with open('config/config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    try:
        # Test music generation
        print("🎵 Testing background music creation...")
        video_creator = create_video_creator(config)
        
        # Check if music was created
        music_dir = Path("assets/music")
        music_files = list(music_dir.glob("*.wav"))
        
        print(f"   ✅ Music files created: {len(music_files)}")
        for music_file in music_files:
            print(f"      🎵 {music_file.name}")
        
        return len(music_files) > 0
        
    except Exception as e:
        print(f"❌ Simple test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_simple_fixes()
    if success:
        print("🎉 Background music fix working!")
    else:
        print("❌ Background music fix failed!")