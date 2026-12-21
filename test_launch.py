import tempfile, unittest, threading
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
                with patch.object(server,'identify',return_value=True), patch.object(server,'same_build',return_value=False), patch.object(server,'reopen') as reopen:
                    with self.assertRaisesRegex(OSError,'另一版本'):
                        server.launch(args,tmp)
                    reopen.assert_not_called()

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
