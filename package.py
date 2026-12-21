"""打包为 Windows 单文件：dist/神说沙盒.exe（PyInstaller）。"""
import math
import struct
import subprocess
import sys
import zlib
from pathlib import Path

BASE = Path(__file__).resolve().parent


def chunk(name, raw):
    return struct.pack('>I', len(raw)) + name + raw + struct.pack('>I', zlib.crc32(name + raw))


def badge(size):
    """深色圆底 + 金色像素环 + 中央一点光。"""
    data = bytearray()
    for j in range(size):
        data.append(0)
        for i in range(size):
            x, y = (2 * i + 1) / size - 1, (2 * j + 1) / size - 1
            r = math.hypot(x, y)
            color = (10, 17, 27, 255 if r < 0.99 else 0)
            if abs(r - 0.86) < max(0.02, 1 / size):
                color = (230, 200, 149, 255)
            # 十字星
            if abs(x) < 0.07 or abs(y) < 0.07:
                if r < 0.58:
                    color = (232, 200, 138, 255)
            if r < 0.16:
                color = (250, 235, 200, 255)
            elif r < 0.30:
                color = (232, 200, 138, 255)
            data.extend(color)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(data)) + chunk(b'IEND', b''))


def build():
    cache = BASE / '.build'
    cache.mkdir(exist_ok=True)
    icon = cache / 'shenshuo_sandbox.ico'
    sizes = [16, 32, 48, 64, 128, 256]
    body = b''
    head = struct.pack('<HHH', 0, 1, len(sizes))
    for n in sizes:
        part = badge(n)
        head += struct.pack('<BBBBHHII', n % 256, n % 256, 0, 0, 1, 32, len(part), 6 + 16 * len(sizes) + len(body))
        body += part
    icon.write_bytes(head + body)
    subprocess.run([
        sys.executable, '-m', 'PyInstaller', '--noconfirm', '--onefile', '--windowed',
        '--name', '神说沙盒', '--log-level', 'WARN', '--icon', str(icon),
        '--add-data', str(BASE / 'web') + ';web',
        '--workpath', str(cache / 'work'), '--specpath', str(cache),
        '--distpath', str(BASE / 'dist'), str(BASE / 'server.py'),
    ], cwd=BASE, check=True)


if __name__ == '__main__':
    build()
