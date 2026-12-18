"""로컬 가짜 웹훅 수신기: POST 본문을 received.jsonl 에 한 줄씩 저장.

진짜 디스코드로 보내지 않고 알림 내용을 확인할 때 쓴다. 내 컴퓨터(127.0.0.1)에서만 받음.
    python hook_receiver.py      # 끌 때는 Ctrl+C
"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

LOG = Path(__file__).with_name("received.jsonl")


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8")
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"path": self.path, "body": json.loads(body)}, ensure_ascii=False) + "\n")
        self.send_response(204)
        self.end_headers()

    def log_message(self, *a):
        pass


HTTPServer(("127.0.0.1", 8799), H).serve_forever()
