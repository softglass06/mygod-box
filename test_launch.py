import tempfile, unittest, threading, time
from pathlib import Path
from http.server import HTTPServer,BaseHTTPRequestHandler
from types import SimpleNamespace
from unittest.mock import patch
import server

class Launch(unittest.TestCase):
    def test_locked_old_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            args=SimpleNamespace(port=19744,data=tmp,no_browser=True)
            with server.instance(tmp) as marker:
                marker.write_text('19744',encoding='ascii')
                with patch.object(server,'identify',return_value=True), patch.object(server,'same_build',return_value=False), patch.object(server,'request_quit',return_value=False), patch.object(server,'reopen') as reopen:
                    with self.assertRaisesRegex(OSError,'另一版本'):
                        server.launch(args,tmp)
                    reopen.assert_not_called()

    def test_auto_retire_old_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            old=server.LocalServer(0,tmp)
            worker=threading.Thread(target=old.serve_forever,daemon=True)
            worker.start()
            try:
                deadline=time.time()+3
                while server.identify(old.server_port) is not True and time.time()<deadline:
                    time.sleep(0.05)
                (Path(tmp)/'session.port').write_text(str(old.server_port),'ascii')
                args=SimpleNamespace(port=0,data=tmp,no_browser=True)
                seen={}
                def fake_serve(self,*a,**k):
                    seen['port']=self.server_port
                with patch.object(server,'same_build',return_value=False), patch.object(server,'reopen') as reopen, patch.object(server.LocalServer,'serve_forever',fake_serve):
                    server.launch(args,tmp)
                worker.join(5)
                self.assertFalse(worker.is_alive(),'旧实例应已保存退出')
                reopen.assert_called_once()
                self.assertNotEqual(seen.get('port'),old.server_port)
            finally:
                if worker.is_alive():
                    old.shutdown()
                old.server_close()

    def test_occupied(self):
        with tempfile.TemporaryDirectory() as tmp:
            with HTTPServer(('127.0.0.1',0),BaseHTTPRequestHandler) as other:
                threading.Thread(target=other.serve_forever,daemon=True).start()
                args=SimpleNamespace(port=other.server_port,data=None,no_browser=False)
                try:
                    with self.assertRaises(OSError):
                        server.LocalServer(args.port,tmp)
                    with patch.object(server.webbrowser,'open') as opened, patch.object(server.LocalServer,'serve_forever'):
                        server.launch(args,tmp)
                        opened.assert_called_once()
                        self.assertNotEqual(opened.call_args.args[0],'http://127.0.0.1:'+str(args.port))
                finally:
                    other.shutdown()

    def test_legacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            with server.LocalServer(0,tmp) as existing:
                threading.Thread(target=existing.serve_forever,daemon=True).start()
                args=SimpleNamespace(port=existing.server_port,data=None,no_browser=False)
                try:
                    with patch.object(server.webbrowser,'open') as opened:
                        server.launch(args,tmp)
                        opened.assert_called_once_with('http://'+existing.addr)
                finally:
                    existing.shutdown()
