#!/usr/bin/env python3
"""Forward WSL loopback requests to the Windows-only Qwen 4 listener."""

import http.client
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WINDOWS_CURL = "/mnt/c/Windows/System32/curl.exe"
UPSTREAM = "http://127.0.0.1:" + os.environ.get("BENCH_PORT", "18094")
HOP_HEADERS = {"connection", "keep-alive", "transfer-encoding", "trailer", "upgrade"}


class Relay(BaseHTTPRequestHandler):
    def forward(self):
        if self.path != "/health" and not self.path.startswith("/v1/"):
            self.send_error(404)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_error(400)
            return
        if self.headers.get("Transfer-Encoding") or not 0 <= size <= 32 * 1024 * 1024:
            self.send_error(413)
            return
        body = self.rfile.read(size)
        if self.command == "POST" and self.path == "/v1/chat/completions":
            payload = json.loads(body)
            payload.update(temperature=0, seed=42)
            body = json.dumps(payload).encode()
        command = [
            WINDOWS_CURL, "--disable", "--noproxy", "*", "--silent", "--show-error",
            "--include", "--no-buffer", "--globoff", "--connect-timeout", "5",
            "--request", self.command,
        ]
        if self.command == "POST":
            content_type = self.headers.get("Content-Type", "application/json")
            command += ["--header", f"Content-Type: {content_type}", "--data-binary", "@-"]
        command.append(UPSTREAM + self.path)
        try:
            child = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        except OSError:
            self.send_error(502, "Windows interop is unavailable")
            return
        try:
            if self.command == "POST":
                try:
                    child.stdin.write(body)
                    child.stdin.close()
                except BrokenPipeError:
                    pass
            status = child.stdout.readline().split(None, 2)
            if len(status) < 2 or not status[1].isdigit():
                self.send_error(502, "Start the Windows Qwen 4 server on port 8094")
                return
            headers = http.client.parse_headers(child.stdout)
            self.send_response(int(status[1]))
            for name, value in headers.items():
                if name.lower() not in HOP_HEADERS | {"server", "date"}:
                    self.send_header(name, value)
            self.end_headers()
            while data := child.stdout.read1(64 * 1024):
                self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            if child.poll() is None:
                child.terminate()
            child.wait()

    do_GET = do_POST = forward


if __name__ == "__main__":
    try:
        server = ThreadingHTTPServer(("127.0.0.1", 18111), Relay)
    except OSError as error:
        sys.exit(f"Could not bind the Pi relay on port 18111: {error}")
    with server:
        if sys.argv[1:] == ["--serve"]:
            server.serve_forever()
            sys.exit(0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            child = subprocess.Popen(sys.argv[1:])
            while True:
                try:
                    sys.exit(child.wait())
                except KeyboardInterrupt:
                    # Pi handles Ctrl+C on the same terminal.
                    continue
        finally:
            server.shutdown()
