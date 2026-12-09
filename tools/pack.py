"""Package the Blender passes as responsive WebP stills and walk-cycle atlases."""
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

ROOT = Path(os.environ.get('MATTER_WORK', '/tmp/matter')) / 'renders'
PUBLIC = Path(__file__).resolve().parents[1] / 'public' / 'media'
KEYS = 'smoke salt lacquer silk chrome clay glass ash velvet'.split()


def denoise(image):
    tool = os.environ.get('MATTER_OIDN')
    if not tool:
        return image
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / 'source.pfm'
        output = Path(tmp) / 'filtered.pfm'
        with source.open('wb') as f:
            f.write(f'PF\n{image.width} {image.height}\n-1.0\n'.encode())
            f.write((np.asarray(image.convert('RGB'), dtype='<f4')[::-1] / 255).tobytes())
        subprocess.run([tool, '--device', 'cpu', '--threads', '2', '--ldr', str(source),
                        '--srgb', '--output', str(output)], check=True, stdout=subprocess.DEVNULL)
        with output.open('rb') as f:
            _, _, scale = [f.readline() for _ in range(3)]
            data = np.frombuffer(f.read(), '<f4' if float(scale) < 0 else '>f4').reshape(image.height, image.width, 3)[::-1]
        clean = Image.fromarray((np.clip(data, 0, 1) * 255 + .5).astype(np.uint8), 'RGB')
        if image.mode == 'RGBA':
            clean.putalpha(image.getchannel('A'))
        return clean


def write(image, key, variant='', quality=88):
    image.save(PUBLIC / f'{key}{variant}.webp', quality=quality, method=6)


def compose(room, actor):
    w, h = room.size
    composition = room.convert('RGBA')
    y, x = np.ogrid[0:h, 0:w]
    distance = np.sqrt(((x - .509*w)/(.095*w))**2 + ((y - .831*h)/(.031*h))**2)
    shadow = Image.new('RGBA', (w, h), '#07050d')
    shadow.putalpha(Image.fromarray((np.clip((1-distance)/.95, 0, 1)*168).astype('uint8')))
    composition.alpha_composite(shadow)
    composition.alpha_composite(actor.resize((round(.20*w), round(.54*h)), Image.Resampling.LANCZOS),
                                (round(.42*w), round(.31*h)))
    return composition.convert('RGB')


def package(key):
    count = 16 if key == 'smoke' else 12
    room = denoise(Image.open(ROOT / f'{key}.png').convert('RGB'))
    frames = [denoise(Image.open(ROOT / f'{key}-model-{i:02}.png').convert('RGBA')) for i in range(count)]
    w, h = frames[0].size
    atlas = Image.new('RGBA', (w*4, h*math.ceil(count/4)))
    for i, frame in enumerate(frames):
        atlas.paste(frame, (i % 4 * w, i // 4 * h))

    poster = compose(room, frames[0])
    write(room, key)
    write(poster, key, '-cover')
    write(poster.resize((560, 280), Image.Resampling.LANCZOS), key, '-thumb', 85)
    write(atlas, key, '-walk', 86)
    print(f'Packed {key}')


if __name__ == '__main__':
    PUBLIC.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or KEYS:
        package(name)
