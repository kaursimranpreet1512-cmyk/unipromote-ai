import os
from pathlib import Path
import imageio_ffmpeg

os.environ["IMAGEIO_FFMPEG_EXE"] = imageio_ffmpeg.get_ffmpeg_exe()

from moviepy import ImageClip, AudioFileClip

Path("storage/outputs").mkdir(parents=True, exist_ok=True)

img = next(Path("storage/uploads/1").glob("*.jpg"))
audio = AudioFileClip("storage/processed/test_voice.mp3")

clip = ImageClip(str(img)).with_duration(audio.duration).with_audio(audio)
clip = clip.resized(height=720)
clip.write_videofile("storage/outputs/test.mp4", fps=24, codec="libx264", audio_codec="aac")
print("done")