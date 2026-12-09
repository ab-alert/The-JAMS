"""Combine the Composer weather captures and the existing collapse edit."""
import argparse
from array import array
from datetime import datetime
from pathlib import Path
import math
import random
import subprocess
import wave

from PIL import Image, ImageDraw, ImageFont

from seattle_weather import FPS, ROOT, STEP_SECONDS, load, states


WIDTH, HEIGHT = 1920, 1080
SAMPLE_RATE = 48000
RENDERS = ROOT / 'assets' / 'seattle' / 'renders'
RUNTIME = ROOT / '.local' / 'weather_export'


def titles(rows, graphics):
    fonts = Path('C:/Windows/Fonts')
    regular = fonts / 'segoeui.ttf'
    bold = fonts / 'segoeuib.ttf'
    small = ImageFont.truetype(str(regular), 23)
    label = ImageFont.truetype(str(bold), 21)
    title = ImageFont.truetype(str(bold), 38)
    value = ImageFont.truetype(str(bold), 42)
    white = (244, 249, 247, 255)
    secondary = (209, 224, 224, 255)

    def heading(phase, detail, accent):
        card = Image.new('RGBA', (WIDTH, HEIGHT))
        draw = ImageDraw.Draw(card)
        draw.rounded_rectangle((62, 47, 530, 160), 9, fill=(10, 23, 27, 229))
        draw.rectangle((62, 57, 66, 150), fill=accent)
        draw.text((86, 60), phase, font=title, fill=white)
        draw.text((88, 113), detail, font=label, fill=accent)
        return card, draw

    accent = (165, 227, 226, 255)
    for index, row in enumerate(rows):
        card, draw = heading('BEFORE THE COLLAPSE', 'SEATTLE  /  OBSERVED WEATHER', accent)
        draw.rounded_rectangle((62, 827, 639, 1020), 9, fill=(10, 23, 27, 232))
        observed = datetime.fromisoformat(row['DATE'])
        timestamp = observed.strftime('%d %b %Y   %H:%M PST').upper()
        draw.text((87, 844), timestamp, font=label, fill=accent)
        draw.text((613, 844), 'NOAA NCEI  /  KSEA', font=label, fill=secondary, anchor='rt')
        draw.line((87, 884, 613, 884), fill=(224, 245, 243, 105))
        draw.text((87, 894), f"{row['rain']:.2f} mm", font=value, fill=white)
        draw.text((355, 894), f"{row['visibility_km']:.2f} km", font=value, fill=white)
        draw.text((87, 955), 'Past-hour rainfall', font=small, fill=secondary)
        draw.text((355, 955), 'Visibility', font=small, fill=secondary)
        draw.text((87, 987), 'Replay  /  1 observed hour per 2 seconds', font=label, fill=accent)
        card.save(graphics / f'card_{index:02d}.png')

    after, _ = heading('AFTER THE COLLAPSE', 'SEATTLE  /  FICTIONAL DISASTER', (255, 195, 154, 255))
    after.save(graphics / 'after.png')


def atmosphere(rows, path):
    values = list(states(rows))
    total = len(values) * SAMPLE_RATE // FPS
    random_source = random.Random(724)
    samples = array('h')
    low = [0., 0.]
    hiss = [0., 0.]
    for i in range(total):
        t = i / SAMPLE_RATE
        frame = i * FPS // SAMPLE_RATE
        state = values[frame]
        fade = min(1., t / .35, (total - i - 1) / SAMPLE_RATE / .22)
        wind = .013 + .001 * math.hypot(state['east'], state['north'])
        rain = .035 * state['intensity']
        for channel in (0, 1):
            noise = random_source.uniform(-1., 1.)
            low[channel] += .008 * (noise - low[channel])
            hiss[channel] += .11 * (noise - hiss[channel])
            air = low[channel] * wind * (1.4 + .2 * math.sin(2.3 * t + channel))
            drops = (.56 * noise + .44 * hiss[channel]) * rain
            samples.append(int((air + drops) * fade * 32767))
    with wave.open(str(path), 'wb') as out:
        out.setparams((2, 2, SAMPLE_RATE, total, 'NONE', 'not compressed'))
        out.writeframes(samples.tobytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ffmpeg', type=Path, required=True)
    parser.add_argument('--frames-dir', type=Path, default=RUNTIME / 'frames')
    parser.add_argument('--collapse', type=Path,
                        default=RENDERS / 'Seattle_Cinematic_Camera_1080p_NoRunner.mp4')
    parser.add_argument('--output', type=Path,
                        default=RENDERS / 'Seattle_Before_After_NOAA_1080p.mp4')
    args = parser.parse_args()
    rows = load()
    num_frames = len(rows) * STEP_SECONDS * FPS
    for frame in range(num_frames):
        if not (args.frames_dir / f'frame_{frame:04d}.png').is_file():
            parser.error(f'Missing weather frame {frame:04d}.')
    graphics = RUNTIME / 'graphics'
    graphics.mkdir(parents=True, exist_ok=True)
    titles(rows, graphics)
    weather_audio = RUNTIME / 'weather.wav'
    atmosphere(rows, weather_audio)

    after_seconds = 16
    filters = (
        '[0:v]setpts=PTS-STARTPTS,setsar=1[city];'
        '[1:v]setpts=PTS-STARTPTS[cards];'
        '[city][cards]overlay=format=auto,format=yuv420p[before];'
        '[3:v]setpts=PTS-STARTPTS,setsar=1[collapse];'
        "[collapse][4:v]overlay=enable='lt(t,3)':format=auto,format=yuv420p[after];"
        '[before][after]concat=n=2:v=1:a=0[video];'
        '[2:a]aresample=48000,asetpts=PTS-STARTPTS[weather_audio];'
        f'[3:a]aresample=48000,apad=whole_dur={after_seconds},'
        f'atrim=duration={after_seconds},asetpts=PTS-STARTPTS[collapse_audio];'
        '[weather_audio][collapse_audio]concat=n=2:v=0:a=1[audio]'
    )
    partial = args.output.with_name(f'{args.output.stem}.encoding.mp4')
    subprocess.run([str(args.ffmpeg), '-v', 'error', '-y',
                    '-framerate', str(FPS), '-i', str(args.frames_dir / 'frame_%04d.png'),
                    '-framerate', f'1/{STEP_SECONDS}', '-i', str(graphics / 'card_%02d.png'),
                    '-i', str(weather_audio), '-i', str(args.collapse), '-i', str(graphics / 'after.png'),
                    '-filter_complex', filters, '-map', '[video]', '-map', '[audio]',
                    '-r', str(FPS), '-c:v', 'h264_nvenc', '-preset', 'p5', '-profile:v', 'high',
                    '-b:v', '18M', '-maxrate', '26M', '-bufsize', '36M', '-pix_fmt', 'yuv420p',
                    '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
                    '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', str(partial)], check=True)
    partial.replace(args.output)
    print(args.output)


if __name__ == '__main__':
    main()
