"""exe 冒烟测试：启动 dist/神说沙盒.exe，走一遍 状态 → 开始 → 神谕 → 落言 → 退出。"""
import json
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
EXE = BASE / 'dist' / '神说沙盒.exe'
PORT = 19755


def post(base, action, body):
    req = urllib.request.Request(base + '/api/' + action, data=json.dumps(body, ensure_ascii=False).encode('utf-8'),
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=10) as res:
        return res.status, json.loads(res.read())


def get(base, path):
    with urllib.request.urlopen(base + path, timeout=10) as res:
        return res.status, json.loads(res.read())


def main():
    if not EXE.is_file():
        print('缺少 dist/神说沙盒.exe，请先运行 python -X utf8 package.py')
        sys.exit(1)
    with tempfile.TemporaryDirectory() as tmp:
        proc = subprocess.Popen([str(EXE), '--no-browser', '--port', str(PORT), '--data', tmp])
        base = f'http://127.0.0.1:{PORT}'
        try:
            ready = False
            for _ in range(120):
                time.sleep(0.25)
                try:
                    st, data = get(base, '/api/state')
                    if st == 200 and data.get('started') is False:
                        ready = True
                        break
                except Exception:
                    continue
            assert ready, 'exe 服务未能启动'
            st, data = post(base, 'start', {'mode': 'free', 'names': ['a', 'b', 'c', 'd']})
            assert st == 200 and data['started'] and len(data['people']) == 4
            assert len(data['wild']['spirits'])==40 and len(data['wild']['rocks'])>10
            assert 'town' in data and 'danger' in data
            st,s=post(base,'watch',{'id':'p1','aware':True})
            assert st==200 and s['people'][0]['awareWatch']
            st,s=post(base,'story',{'op':'build','kind':'图书馆','wonder':True})
            assert st==200 and s['town']['books']
            again = subprocess.run([str(EXE), '--no-browser', '--port', str(PORT), '--data', tmp],timeout=20)
            assert again.returncode==0
            assert get(base,'/api/state')[1]['started']
            print('PASS repeat launch')
            st, r = post(base, 'decree', {'text': '让b爱上c'})
            assert r['status'] == 'question' and r['question']['field'] == 'layer', r
            st, r2 = post(base, 'answer', {'token': r['token'], 'field': 'layer', 'value': '情感'})
            assert r2['status'] == 'preview' and r2['preview']['action'] == 'twist_love', r2
            st, s = post(base, 'confirm', {'token': r2['token']})
            assert st == 200 and any(0 < len(p['twists']) for p in s['people'])
            _,visit=post(base,'enter',{'kind':'host','aware':True,'id':'p1'})
            assert visit['visit']['aware']
            _,s=post(base,'leave',{})
            assert not s['visit']
            post(base, 'quit', {})
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.terminate()
            print('PASS exe', data['mode'], 'day', s['day'])
        finally:
            if proc.poll() is None:
                proc.terminate()


if __name__ == '__main__':
    main()
