"""Exercise the launcher against real HTTP and subprocess boundaries."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import shlex
import socket
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]


class LauncherTests(unittest.TestCase):
    def test_manager_request_and_listener_cleanup(self):
        requests = []
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                requests.append((self.path, self.headers.get("Authorization")))
                self.rfile.read(int(self.headers.get("Content-Length", 0)))
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                body = {"candidates": [{"content": {"parts": [{"text": "transport-ok"}]},
                                         "finishReason": "STOP"}]}
                self.wfile.write(("data: " + json.dumps(body) + "\n\n").encode())
            def log_message(self, *args):
                pass
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copy2(ROOT / "agy", root / "agy")
            shutil.copytree(ROOT / "lib", root / "lib", ignore=shutil.ignore_patterns("__pycache__"))
            (root / "bin").mkdir()
            (root / "venv/bin").mkdir(parents=True)
            python = root / "venv/bin/python"
            python.write_text("#!/bin/sh\nexec " + shlex.quote(sys.executable) + ' "$@"\n')
            python.chmod(0o755)
            native = root / "bin/agy-native"
            native.write_text('''#!/usr/bin/env python3
import json,os,urllib.request
base=os.environ["GOOGLE_GEMINI_BASE_URL"]
req=urllib.request.Request(base+"/v1beta/models/gemini-3.1-flash-lite-preview:generateContent",data=b"{}",headers={"x-goog-api-key":os.environ["GEMINI_API_KEY"],"Content-Type":"application/json"})
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
with opener.open(req,timeout=10) as r:
 print(json.dumps({"base":base,"reply":json.load(r)}))
''')
            native.chmod(0o755)
            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                (root / "key").write_text("test-upstream-secret")
                (root / "config.json").write_text(json.dumps({"mode": "manager",
                    "base_url": f"http://127.0.0.1:{server.server_port}", "api_key_file": "key"}))
                result = subprocess.run([sys.executable, str(root / "agy"), "-p", "probe"],
                    env=dict(os.environ, AGY_CONFIG_FILE=str(root / "config.json")),
                    capture_output=True, text=True, timeout=25)
                self.assertEqual(result.returncode, 0, result.stderr)
                payload = json.loads(result.stdout)
                self.assertEqual(payload["reply"]["candidates"][0]["content"]["parts"][0]["text"], "transport-ok")
                self.assertEqual(requests, [("/v1beta/models/gemini-3.5-flash-lite:streamGenerateContent?alt=sse",
                                             "Bearer test-upstream-secret")])
                port = int(payload["base"].rsplit(":", 1)[1])
                with socket.socket() as client:
                    client.settimeout(1)
                    self.assertNotEqual(client.connect_ex(("127.0.0.1", port)), 0,
                                        "Compatibility listener must close when the CLI exits")
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
