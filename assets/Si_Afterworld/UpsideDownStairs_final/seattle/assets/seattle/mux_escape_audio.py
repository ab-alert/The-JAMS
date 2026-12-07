"""Combine the Composer render and procedural Foley without re-encoding video."""
from pathlib import Path
import json
import shutil
import subprocess

OUT = Path(__file__).resolve().parent


def mux(video=None):
    video = Path(video) if video else OUT / 'Seattle_FirstPerson_Earthquake_16s.mp4'
    audio = OUT / 'Seattle_FirstPerson_Earthquake_Foley.wav'
    executable = shutil.which('ffmpeg')
    if executable is None:
        installed = Path(r'C:\Jianying\JianyingPro\11.6.0.14552\ffmpeg.exe')
        if installed.is_file():
            executable = str(installed)
    if executable is None:
        raise FileNotFoundError('Install FFmpeg or add ffmpeg.exe to PATH to combine the supplied WAV with the MP4')
    if not video.is_file() or not audio.is_file():
        raise FileNotFoundError('Both the rendered MP4 and the Foley WAV must exist')
    target = video.with_name(video.stem + '_with_audio.mp4')
    command = [executable, '-v', 'error', '-y', '-i', str(video), '-i', str(audio),
               '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', '-c:a', 'aac',
               '-b:a', '192k', '-ar', '48000', '-t', '16', '-movflags', '+faststart', str(target)]
    result = subprocess.run(command, capture_output=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if result.returncode:
        raise RuntimeError(result.stderr.decode('utf-8', errors='replace')[-3000:])
    assert target.stat().st_size > 100000
    target.replace(video)
    return {'file': str(video), 'audio': 'AAC stereo 48kHz 192kbps', 'video': 'Original Composer H.264 stream copied unchanged', 'bytes': video.stat().st_size}


if __name__ == '__main__':
    print(json.dumps(mux()))
