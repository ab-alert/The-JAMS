"""Reproduce audio sync and the continuous first/third-person escape edit.

This module uses Python's standard library and FFmpeg. Importing it performs no
media edits. Run --add-audio after the third-person movie exists, or --edit once
both source movies have finished rendering. The first-person source is never
modified. Third-person scene frame 0 equals first-person scene frame 48.
"""
from pathlib import Path
import argparse
import json
import os
import shutil
import subprocess
import tempfile

OUT = Path(__file__).resolve().parent
FPS = 24
FIRST = OUT / 'Seattle_FirstPerson_Earthquake_16s.mp4'
THIRD = OUT / 'Seattle_ThirdPerson_Collapse_12s.mp4'
FOLEY = OUT / 'Seattle_FirstPerson_Earthquake_Foley.wav'
MIXED = OUT / 'Seattle_Escape_Mixed_16s.mp4'

# Half-open frame ranges: each end frame is excluded. The intervals preserve
# the physical timeline because third-person frame T maps to first-person T+48.
CUTS = (
    {'view': 'first_person', 'input': 0, 'start_frame': 0, 'end_frame': 48},
    {'view': 'third_person', 'input': 1, 'start_frame': 0, 'end_frame': 144},
    {'view': 'first_person', 'input': 0, 'start_frame': 192, 'end_frame': 240},
    {'view': 'third_person', 'input': 1, 'start_frame': 192, 'end_frame': 288},
    {'view': 'first_person', 'input': 0, 'start_frame': 336, 'end_frame': 384},
)


def find_ffmpeg():
    executable = shutil.which('ffmpeg')
    if executable:
        return executable
    installed = Path(r'C:\Jianying\JianyingPro\11.6.0.14552\ffmpeg.exe')
    if installed.is_file():
        return str(installed)
    raise FileNotFoundError('FFmpeg was not found in PATH or the installed Jianying directory')


def require_file(path):
    path = Path(path).resolve()
    if not path.is_file() or path.stat().st_size == 0:
        raise FileNotFoundError('Required rendered media is missing or empty: ' + str(path))
    return path


def temporary_movie(target):
    target.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(prefix=target.stem + '_', suffix='.tmp.mp4', dir=str(target.parent))
    os.close(descriptor)
    return Path(name)


def h264_options(executable=None):
    executable = executable or find_ffmpeg()
    available = subprocess.run([executable, '-hide_banner', '-encoders'],
        capture_output=True, text=True, errors='replace',
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout
    if 'libx264' in available:
        return ['-c:v', 'libx264', '-crf', '17', '-preset', 'medium']
    if 'h264_nvenc' in available:
        return ['-c:v', 'h264_nvenc', '-preset', 'p5', '-profile:v', 'high',
                '-b:v', '12M', '-maxrate', '18M', '-bufsize', '24M']
    return ['-c:v', 'h264_mf', '-b:v', '12M']


def run_atomic(command, temporary, target):
    """Replace the target only after FFmpeg reports a complete successful file."""
    try:
        subprocess.run(command, check=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if not temporary.is_file() or temporary.stat().st_size < 100000:
            raise RuntimeError('FFmpeg did not produce a usable MP4: ' + str(temporary))
        temporary.replace(target)
    finally:
        if temporary.exists():
            temporary.unlink()


def add_thirdperson_audio(video_path=THIRD, audio_path=FOLEY):
    """Attach Foley 2..14 seconds, copying the 12-second third-person video."""
    video = require_file(video_path)
    audio = require_file(audio_path)
    temporary = temporary_movie(video)
    command = [
        find_ffmpeg(), '-hide_banner', '-y', '-i', str(video),
        '-ss', '2', '-i', str(audio),
        '-map', '0:v:0', '-map', '1:a:0',
        '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ac', '2', '-ar', '48000',
        '-t', '12', '-movflags', '+faststart', str(temporary),
    ]
    run_atomic(command, temporary, video)
    result = {'video': str(video), 'video_reencoded': False, 'audio_source': str(audio),
              'audio_source_start_seconds': 2, 'duration_seconds': 12,
              'audio_codec': 'AAC', 'audio_bitrate': '192k', 'audio_channels': 2}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def edit_mixed(first_path=FIRST, third_path=THIRD, audio_path=FOLEY, output_path=MIXED):
    """Create a 384-frame continuous edit, switching viewpoints five times."""
    first = require_file(first_path)
    third = require_file(third_path)
    audio = require_file(audio_path)
    output = Path(output_path).resolve()
    if output in (first, third):
        raise ValueError('The mixed edit must have a separate output filename')
    filters = []
    cutlist = []
    frame_cursor = 0
    for index, cut in enumerate(CUTS):
        start, end = cut['start_frame'], cut['end_frame']
        filters.append(
            f"[{cut['input']}:v:0]trim=start_frame={start}:end_frame={end},"
            f"setpts=PTS-STARTPTS,setsar=1[v{index}]"
        )
        length = end - start
        source_offset = 48 if cut['input'] == 1 else 0
        # These assertions prove every cut continues the same physical instant.
        assert start + source_offset == frame_cursor
        cutlist.append({
            'view': cut['view'], 'source': str(first if cut['input'] == 0 else third),
            'source_start_frame': start, 'source_end_frame_exclusive': end,
            'output_start_frame': frame_cursor,
            'output_end_frame_exclusive': frame_cursor + length,
            'output_start_seconds': frame_cursor / FPS,
            'output_end_seconds': (frame_cursor + length) / FPS,
            'physical_first_person_start_frame': start + source_offset,
            'physical_first_person_end_frame_exclusive': end + source_offset,
        })
        frame_cursor += length
    assert frame_cursor == 384
    filters.append(''.join(f'[v{i}]' for i in range(len(CUTS))) + 'concat=n=5:v=1:a=0[video]')
    filters.append('[2:a:0]atrim=start=0:end=16,asetpts=PTS-STARTPTS[audio]')
    temporary = temporary_movie(output)
    command = [
        find_ffmpeg(), '-hide_banner', '-y',
        '-i', str(first), '-i', str(third), '-i', str(audio),
        '-filter_complex', ';'.join(filters), '-map', '[video]', '-map', '[audio]',
        *h264_options(),
        '-pix_fmt', 'yuv420p', '-r', '24', '-frames:v', '384',
        '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
        '-c:a', 'aac', '-b:a', '192k', '-ac', '2', '-ar', '48000',
        '-t', '16', '-movflags', '+faststart', str(temporary),
    ]
    run_atomic(command, temporary, output)
    result = {'output': str(output), 'fps': FPS, 'frames': frame_cursor, 'duration_seconds': 16,
              'resolution': [1280, 720], 'video_codec': 'H.264', 'pixel_format': 'yuv420p',
              'color_space': 'BT.709', 'audio_source': str(audio), 'audio_codec': 'AAC',
              'audio_bitrate': '192k', 'physical_time_continuous': True, 'cuts': cutlist}
    report = output.with_name(output.stem + '_Cutlist.json')
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--add-audio', action='store_true', help='Attach Foley 2..14s to the third-person video')
    parser.add_argument('--edit', action='store_true', help='Export the mixed 16-second escape edit and cutlist JSON')
    args = parser.parse_args()
    if not (args.add_audio or args.edit):
        parser.error('Choose --add-audio and/or --edit after the rendered source videos are ready')
    if args.add_audio:
        add_thirdperson_audio()
    if args.edit:
        edit_mixed()
