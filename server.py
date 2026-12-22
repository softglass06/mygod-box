"""《神说》像素沙盒 · 本机服务入口。

运行：
    python -X utf8 server.py
默认监听 127.0.0.1:19744，打开默认浏览器。
可选参数：--port 19742 --no-browser --data <存档目录>
"""
import argparse
import hashlib
import errno
import http.client
import time
from contextlib import contextmanager
import json
import os
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from game import Game

ROOT = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
WEB = ROOT / 'web'
DEV_DIR = Path(__file__).resolve().parent


def default_data_dir():
    if getattr(sys, 'frozen', False):
        base = Path(os.environ.get('LOCALAPPDATA', Path.home() / '.local' / 'share'))
        target = base / 'ShenShuoSandbox04'
    else:
        target = DEV_DIR / 'data04'
    target.mkdir(parents=True, exist_ok=True)
    return str(target)
ASSETS = {
    '/': ('index.html', 'text/html'),
    '/ui.css': ('ui.css', 'text/css'),
    '/app.js': ('app.js', 'text/javascript'),
}
ACTIONS = {'story','land','probe','silence','archive','enter','leave','walk','talk','journal','start', 'reset', 'speed', 'config', 'intent', 'answer', 'confirm', 'cancel', 'watch', 'monologue', 'prayer', 'oath'}


# 进程启动时缓存标识，磁盘上的程序被更新后仍能识别旧进程。
def build_id():
    files=[Path(sys.executable)] if getattr(sys,'frozen',False) else [
        *sorted(Path(__file__).parent.glob('*.py')),WEB/'app.js',WEB/'ui.css',WEB/'index.html']
    digest=hashlib.sha256()
    for file in files:
        digest.update(file.read_bytes())
    return digest.hexdigest()[:20]

BUILD=build_id()

class Handler(BaseHTTPRequestHandler):
    server_version = 'ShenShuoSandbox'

    def log_message(self, *args):
        pass

    def send(self, code, data, content='application/json'):
        if isinstance(data, dict):
            data = json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        elif isinstance(data, str):
            data = data.encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', content + '; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('X-Shenshuo-Build',BUILD)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def host_ok(self):
        return self.headers.get('Host') == self.server.addr

    def do_GET(self):
        if not self.host_ok():
            return self.send(403, {'error': 'forbidden'})
        path = self.path.split('?')[0]
        if path == '/api/state':
            return self.send(200, self.server.game.state())
        if path not in ASSETS:
            return self.send(404, {'error': 'not found'})
        name, ctype = ASSETS[path]
        try:
            data = (WEB / name).read_bytes()
        except OSError:
            return self.send(404, {'error': 'not found'})
        self.send(200, data, ctype)

    def do_POST(self):
        if not self.host_ok():
            return self.send(403, {'error': 'forbidden'})
        path = self.path.split('?')[0]
        if not path.startswith('/api/'):
            return self.send(404, {'error': 'not found'})
        action = path[5:]
        if action == 'quit':
            with self.server.game.lock:
                self.server.game.close()
            self.send(200, {'ok': True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        if action not in ACTIONS:
            return self.send(404, {'error': '没有此操作'})
        try:
            size = int(self.headers.get('Content-Length', -1))
            if not 0 <= size <= 65536:
                return self.send(413, {'error': '内容过长。'})
            raw = self.rfile.read(size) if size else b'{}'
            body = json.loads(raw.decode('utf-8'))
            if not isinstance(body, dict):
                raise ValueError('格式异常。')
            result = self.server.game.handle(action, body)
            self.send(200, result)
        except ValueError as exc:
            self.send(409, {'error': str(exc)})
        except Exception:
            self.send(500, {'error': '本地服务出了点意外，请稍后再试。'})


class LocalServer(ThreadingHTTPServer):
    allow_reuse_address = False
    daemon_threads = True

    def __init__(self, port, data_dir):
        self.game = None
        super().__init__(('127.0.0.1', port), Handler)
        self.addr = f'127.0.0.1:{self.server_port}'
        try:
            self.game = Game(data_dir)
        except Exception:
            self.server_close()
            raise

    def server_close(self):
        try:
            if self.game is not None:
                self.game.close()
                self.game = None
        finally:
            super().server_close()


def same_build(port):
    conn=http.client.HTTPConnection('127.0.0.1',port,timeout=2)
    try:
        conn.request('GET','/')
        response=conn.getresponse()
        return response.getheader('X-Shenshuo-Build')==BUILD
    finally:
        conn.close()

def identify(port):
    """只检查本机服务标识，兼容没有实例锁的旧版。"""
    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=1)
    try:
        conn.request('GET', '/')
        response = conn.getresponse()
        return response.getheader('Server', '').split(' ')[0] == 'ShenShuoSandbox'
    except (OSError, http.client.HTTPException):
        return None
    finally:
        conn.close()


def read_session_port(directory):
    try:
        port = int((Path(directory) / 'session.port').read_text('ascii'))
        return port if 0 < port <= 65535 else None
    except (OSError, ValueError):
        return None


def request_quit(port, timeout=10):
    """请旧的同一存档实例保存并退出（/api/quit 会先保存世界）。"""
    import urllib.request
    req = urllib.request.Request(f'http://127.0.0.1:{port}/api/quit', data=b'{}',
                                 headers={'Content-Type': 'application/json'}, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.status == 200
    except Exception:
        return False


def retire_old_instance(port, wait=20):
    """旧版本（build 不同）仍在后台跑同一存档时：让它存档退出，给新版本让路。"""
    if not identify(port):
        return True
    if not request_quit(port):
        return False
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        if not identify(port):
            return True
        time.sleep(0.15)
    return False


@contextmanager
def instance(directory):
    # 锁覆盖整个存档会话，进程异常退出时系统自动释放。
    path = Path(directory)
    path.mkdir(parents=True, exist_ok=True)
    with (path / 'session.lock').open('a+b') as lock:
        lock.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (PermissionError, BlockingIOError):
            yield None
        else:
            yield path / 'session.port'


def launch(args, directory):
    directory = str(directory)
    Path(directory).mkdir(parents=True, exist_ok=True)
    retired = False
    for _ in range(40):
        old = read_session_port(directory)
        if old and identify(old):
            if same_build(old):
                return reopen(args, old)
            if not retired:
                retired = True
                if retire_old_instance(old):
                    continue
                raise OSError('后台仍在运行另一版本，且未能自动保存退出。请关闭旧的游戏窗口后再启动。')
        with instance(directory) as marker:
            if marker is None:
                time.sleep(0.15)
                continue
            try:
                srv = LocalServer(args.port, directory)
            except OSError as exc:
                if exc.errno not in (errno.EADDRINUSE, 10048):
                    raise
                owner = identify(args.port)
                if owner and args.data is None:
                    if getattr(sys, 'frozen', False) and os.name == 'nt' and not args.no_browser:
                        import ctypes
                        ctypes.windll.user32.MessageBoxW(None,
                            '检测到一个旧版游戏实例。请先从旧版设置里保存并退出，或关闭旧程序，再重新打开。',
                            '神说 · 检测到旧版', 0x40)
                        return
                    return reopen(args, args.port)
                if owner is None and args.data is None:
                    raise OSError('端口被占用，无法确认旧版是否仍在运行。请退出旧版后重试。')
                srv = LocalServer(0, directory)
            with srv:
                marker.write_text(str(srv.server_port), 'ascii')
                try:
                    reopen(args, srv.server_port)
                    srv.serve_forever(poll_interval=0.25)
                except KeyboardInterrupt:
                    pass
                finally:
                    marker.unlink(missing_ok=True)
            return
    raise OSError('这个世界正在另一个进程中运行，暂时没有响应。请稍后再试。')


def reopen(args, port):
    addr = f'http://127.0.0.1:{port}'
    if sys.stdout:
        print('神说 · 像素沙盒：' + addr, flush=True)
    if not args.no_browser:
        webbrowser.open(addr)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=19744)
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--data', default=None)
    args = parser.parse_args()
    try:
        launch(args, args.data or default_data_dir())
    except OSError as exc:
        if args.no_browser or os.name != 'nt':
            raise
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, str(exc), '神说 · 无法启动', 0x30)


if __name__ == '__main__':
    main()
