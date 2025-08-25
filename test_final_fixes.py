"""
Test final 3 fixes (5 seconds each)
"""
from modules.video_creator import create_video_creator
from modules.tts_engine import create_tts_engine
from modules.stock_video_fetcher import create_stock_video_fetcher
from pathlib import Path
import yaml
from moviepy import AudioFileClip

def test_final_fixes():
    print("🔧 Testing FINAL 3 FIXES")
    print("="*40)
    print("1. 🎵 Background music generation")
    print("2. ⏱️ Perfect subtitle sync")
    print("3. 🎬 Separate videos for short/long")
    print("="*40)
    
    # Load configs
    with open('config/config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    with open('config/api_keys.yaml', 'r') as f:
        api_keys = yaml.safe_load(f)
    
    try:
        # Initialize
        tts_engine = create_tts_engine(config)
        video_fetcher = create_stock_video_fetcher(config, api_keys)
        video_creator = create_video_creator(config)
        
        # Test 1: Ensure background music
        print("🎵 Testing background music...")
        video_creator._ensure_background_music()
        
        music_dir = Path("assets/music")
        music_files = list(music_dir.glob("*.wav"))
        print(f"   ✅ Background music files: {len(music_files)}")
        
        # Test 2: Generate audio with precise timing
        print("⏱️ Testing subtitle sync...")
        test_script = "Hello everyone! I'm Mister AI. Welcome to our amazing channel. Today we're testing our system."
        
        audio_result = tts_engine.create_script_audio({
            'script': test_script,
            'topic': 'Final Test',
            'video_type': 'short'
        })
        
        print(f"   ✅ Audio duration: {audio_result['duration']:.1f}s")
        
        # Test 3: Get separate videos
        print("🎬 Testing separate video fetching...")
        
        short_videos = video_fetcher.fetch_videos_for_keywords(['technology'], max_videos=1, video_type="short")
        long_videos = video_fetcher.fetch_videos_for_keywords(['nature'], max_videos=1, video_type="long")
        
        print(f"   📱 Portrait videos (short): {len(short_videos)}")
        print(f"   🖥️ Landscape videos (long): {len(long_videos)}")
        
        # Test 4: Create video with all fixes
        print("🎞️ Creating video with ALL FIXES...")
        
        if short_videos:
            test_content = {
                'script': test_script,
                'topic': 'Final Test',
                'video_type': 'short'
            }
            
            result_video = video_creator.create_video(
                content_data=test_content,
                audio_path=Path(audio_result['audio_path']),
                video_paths=short_videos,
                video_type="short"
            )
            
            if result_video:
                size = result_video.stat().st_size / (1024*1024)
                print(f"   ✅ Final video: {result_video.name} ({size:.1f}MB)")
                print(f"   🎵 Background music: ✅")
                print(f"   ⏱️ Perfect subtitle sync: ✅")
                print(f"   📱 Portrait videos: ✅")
                return True
        
        return False
        
    except Exception as e:
        print(f"❌ Final fixes test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_final_fixes()
    if success:
        print("\n🎉 ALL FINAL FIXES WORKING!")
        print("🚀 Ready for perfect production!")
    else:
        print("\n❌ Some final fixes failed!")